"""Testes do catálogo de idiomas de roteiro, whitelist via platform_settings e gates nas APIs."""

import json

import pytest
from fastapi import HTTPException

from app.models.platform_setting import PlatformSetting


class TestResolveCanonicalLocale:
    def test_empty_returns_default(self):
        from app.core.script_locale_catalog import resolve_canonical_locale

        assert resolve_canonical_locale(None) == "pt-BR"
        assert resolve_canonical_locale("   ") == "pt-BR"

    def test_case_insensitive_pt_br(self):
        from app.core.script_locale_catalog import resolve_canonical_locale

        assert resolve_canonical_locale("pt-br") == "pt-BR"
        assert resolve_canonical_locale("PT-BR") == "pt-BR"

    def test_fr_and_unknown(self):
        from app.core.script_locale_catalog import resolve_canonical_locale

        assert resolve_canonical_locale("fr") == "fr"
        with pytest.raises(ValueError, match="não suportado"):
            resolve_canonical_locale("not-a-locale-xyz")


class TestPlatformSettingsScriptLocales:
    def test_no_row_returns_full_catalog(self, db_session):
        from app.services.platform_settings_service import get_effective_script_locale_catalog
        from app.core.script_locale_catalog import SCRIPT_LOCALE_CATALOG

        out = get_effective_script_locale_catalog(db_session)
        assert len(out) == len(SCRIPT_LOCALE_CATALOG)
        assert out[0]["value"] == "pt-BR"

    def test_whitelist_subset(self, db_session):
        from app.services.platform_settings_service import (
            ENABLED_SCRIPT_LOCALE_VALUES_KEY,
            get_effective_script_locale_catalog,
        )

        db_session.add(
            PlatformSetting(
                key=ENABLED_SCRIPT_LOCALE_VALUES_KEY,
                value=json.dumps(["en-US", "pt-BR"]),
            )
        )
        db_session.commit()

        out = get_effective_script_locale_catalog(db_session)
        assert [e["value"] for e in out] == ["pt-BR", "en-US"]

    def test_set_all_enabled_clears_row(self, db_session):
        from app.services.platform_settings_service import (
            set_enabled_script_locale_values,
            get_enabled_script_locale_values_raw,
        )
        from app.core.script_locale_catalog import VALID_SCRIPT_LOCALE_VALUES, SCRIPT_LOCALE_CATALOG

        all_vals = list(VALID_SCRIPT_LOCALE_VALUES)
        result = set_enabled_script_locale_values(db_session, all_vals)
        assert len(result) == len(SCRIPT_LOCALE_CATALOG)
        assert get_enabled_script_locale_values_raw(db_session) is None

    def test_set_empty_raises(self, db_session):
        from app.services.platform_settings_service import set_enabled_script_locale_values

        with pytest.raises(ValueError, match="pelo menos um"):
            set_enabled_script_locale_values(db_session, [])


class TestResolveAndCheckScriptLocale:
    def test_allowed_when_whitelist_matches(self, db_session):
        from app.api.script_locale_access import resolve_and_check_script_locale
        from app.services.platform_settings_service import (
            ENABLED_SCRIPT_LOCALE_VALUES_KEY,
        )

        db_session.add(
            PlatformSetting(
                key=ENABLED_SCRIPT_LOCALE_VALUES_KEY,
                value=json.dumps(["pt-BR", "fr"]),
            )
        )
        db_session.commit()

        assert resolve_and_check_script_locale(db_session, "pt-br", default="pt-BR") == "pt-BR"
        assert resolve_and_check_script_locale(db_session, "fr", default="pt-BR") == "fr"

    def test_blocked_when_not_in_whitelist(self, db_session):
        from app.api.script_locale_access import resolve_and_check_script_locale
        from app.services.platform_settings_service import ENABLED_SCRIPT_LOCALE_VALUES_KEY

        db_session.add(
            PlatformSetting(
                key=ENABLED_SCRIPT_LOCALE_VALUES_KEY,
                value=json.dumps(["pt-BR"]),
            )
        )
        db_session.commit()

        with pytest.raises(HTTPException) as ei:
            resolve_and_check_script_locale(db_session, "en-US", default="pt-BR")
        assert ei.value.status_code == 400


class TestStarterScriptLocalesEndpoint:
    def test_get_script_locales_authenticated(self, client, auth_headers):
        r = client.get("/api/starter/script-locales", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert "locales" in data
        assert isinstance(data["locales"], list)
        assert len(data["locales"]) >= 1
        assert "value" in data["locales"][0]
        assert "label" in data["locales"][0]


class TestAdminScriptLocalesEndpoint:
    def test_get_requires_admin(self, client, auth_headers):
        r = client.get("/api/admin/script-locales", headers=auth_headers)
        assert r.status_code == 403

    def test_get_put_roundtrip(self, client, auth_headers_admin, db_session):
        from app.services.platform_settings_service import (
            ENABLED_SCRIPT_LOCALE_VALUES_KEY,
            get_enabled_script_locale_values_raw,
        )

        r = client.get("/api/admin/script-locales", headers=auth_headers_admin)
        assert r.status_code == 200
        body = r.json()
        assert "catalog" in body and "enabled_values" in body
        assert len(body["catalog"]) >= 2

        pick = [body["catalog"][0]["value"], body["catalog"][1]["value"]]
        r2 = client.put(
            "/api/admin/script-locales",
            headers=auth_headers_admin,
            json={"enabled_locale_values": pick},
        )
        assert r2.status_code == 200
        assert set(r2.json()["enabled_values"]) == set(pick)

        raw = get_enabled_script_locale_values_raw(db_session)
        assert raw is not None
        assert set(raw) == set(pick)

        # Restaurar “todos”: enviar lista completa remove a linha da BD
        all_codes = [e["value"] for e in body["catalog"]]
        r3 = client.put(
            "/api/admin/script-locales",
            headers=auth_headers_admin,
            json={"enabled_locale_values": all_codes},
        )
        assert r3.status_code == 200
        assert get_enabled_script_locale_values_raw(db_session) is None

        # Limpar chave se o teste deixou dados (idempotência)
        row = (
            db_session.query(PlatformSetting)
            .filter(PlatformSetting.key == ENABLED_SCRIPT_LOCALE_VALUES_KEY)
            .first()
        )
        if row:
            db_session.delete(row)
            db_session.commit()


class TestGanchoTruncationHeuristic:
    def test_detects_comma_and_single_letter_end(self):
        from app.api.llm import _gancho_body_looks_truncated

        assert _gancho_body_looks_truncated(
            "Oubliez ce que vous pensez savoir sur les gros chèques et les stars. Il y a des accords qui défient toute logique, d"
        )

    def test_detects_long_text_ending_mid_sentence_no_punctuation(self):
        from app.api.llm import _gancho_body_looks_truncated

        assert _gancho_body_looks_truncated(
            "J'ai plongé dans les entrailles des contrats NFL de 2024, et ce que j'ai déterré va "
            "complètement bouleverser votre perception de la valeur d'un joueur. Vous pensez que les "
            "gros chiffres sont réservés aux quarterbacks stars et aux receveurs de Pro Bowl ? "
            "Préparez-vous à être choqué. On va décortiquer"
        )

    def test_complete_sentence_not_truncated(self):
        from app.api.llm import _gancho_body_looks_truncated

        assert not _gancho_body_looks_truncated(
            "Voici un gancho complet avec assez de mots pour passer le test "
            "et une phrase finale qui se termine correctement."
        )


class TestRegexTailWordCount:
    def test_empty_sections_zero_words(self):
        from app.api.llm import _regex_tail_word_count

        script = (
            "[GANCHO]\nfoo bar baz word.\n\n[DESENVOLVIMENTO]\n\n"
            "[CONTEÚDO PRINCIPAL]\n\n[FECHAMENTO]\n"
        )
        assert _regex_tail_word_count(script) == 0


class TestNormalizeTypoMarkedScriptMarkers:
    def test_desenvolvolvement_and_duplicate_marker_removed(self):
        from app.api.llm import normalize_typo_marked_script_markers

        raw = (
            "[GANCHO]\nA\n[DESENVOLVEMENT]\nB\n[DESENVOLVIMENTO]\n\n"
            "[CONTEÚDO PRINCIPAL]\nC\n[FECHAMENTO]\nE"
        )
        out = normalize_typo_marked_script_markers(raw)
        assert "[DESENVOLVEMENT]" not in out
        assert out.count("[DESENVOLVIMENTO]") == 1

    def test_fechement_inline(self):
        from app.api.llm import normalize_typo_marked_script_markers

        raw = "[CONTEÚDO PRINCIPAL]\nc. [FECHEMENT] d\n[FECHAMENTO]\n"
        out = normalize_typo_marked_script_markers(raw)
        assert "[FECHEMENT]" not in out
        assert "d" in out

    def test_desenvoloppement_et_fermeture(self):
        from app.api.llm import normalize_typo_marked_script_markers

        raw = (
            "[GANCHO]\na\n[DESENVOLOPPEMENT]\nb\n[DESENVOLVIMENTO]\n\n"
            "[CONTEÚDO PRINCIPAL]\nc\n[FERMETURE]\nd\n[FECHAMENTO]\n"
        )
        out = normalize_typo_marked_script_markers(raw)
        assert "[DESENVOLOPPEMENT]" not in out
        assert "[FERMETURE]" not in out
        assert out.count("[DESENVOLVIMENTO]") == 1
