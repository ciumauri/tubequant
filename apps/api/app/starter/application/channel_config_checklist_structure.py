"""
Checklist de configuração do canal (Meu Lançamento).
Cada item pode ter subitens; progresso é persistido em user_launch_progress com task_id.
task_id: channel_config_{item_idx} para item sem subitens; channel_config_{item_idx}_{sub_idx} para subitens.
"""
from typing import Any

# Prefixo para task_id no banco
CHANNEL_CONFIG_PREFIX = "channel_config_"

# Estrutura: lista de itens; cada item tem id (índice), title, e opcionalmente sub_items
CHANNEL_CONFIG_ITEMS: list[dict[str, Any]] = [
    {
        "id": "google_account",
        "title": "Criar conta Google",
        "sub_items": [
            {"id": "password_manager", "title": "Usar gerenciador de senhas (ex.: Bitwarden)"},
            {"id": "2fa", "title": "Ativar autenticação em dois fatores (2FA)"},
        ],
    },
    {
        "id": "create_channel",
        "title": "Criar canal no YouTube",
        "sub_items": [],
    },
    {
        "id": "profile_picture",
        "title": "Adicionar foto de perfil",
        "sub_items": [],
    },
    {
        "id": "channel_art",
        "title": "Adicionar banner (channel art)",
        "sub_items": [],
    },
    {
        "id": "watermark",
        "title": "Adicionar watermark",
        "sub_items": [],
    },
    {
        "id": "verify_phone",
        "title": "Verificar canal com telefone",
        "sub_items": [],
    },
    {
        "id": "further_verification",
        "title": "Fazer verificação adicional (se disponível)",
        "sub_items": [],
    },
    {
        "id": "description",
        "title": "Escrever descrição do canal",
        "sub_items": [],
    },
    {
        "id": "country",
        "title": "Escolher país",
        "sub_items": [],
    },
    {
        "id": "keywords",
        "title": "Adicionar palavras-chave do canal",
        "sub_items": [],
    },
    {
        "id": "auto_subscribe",
        "title": "Adicionar link de inscrição automática (opcional)",
        "sub_items": [],
    },
    {
        "id": "upload_defaults",
        "title": "Definir padrões de upload (categoria e idioma do vídeo)",
        "sub_items": [],
    },
    {
        "id": "made_for_kids",
        "title": "Definir se o canal é para crianças",
        "sub_items": [],
    },
    {
        "id": "popular_uploads",
        "title": "Configurar seção de uploads mais populares",
        "sub_items": [],
    },
    {
        "id": "permissions",
        "title": "Configurar permissões (colaboradores, se houver)",
        "sub_items": [],
    },
]


def _collect_task_ids() -> set[str]:
    out: set[str] = set()
    for i, item in enumerate(CHANNEL_CONFIG_ITEMS):
        out.add(f"{CHANNEL_CONFIG_PREFIX}{i}")  # sempre um task_id por item (marcar item como feito)
        for j in range(len(item.get("sub_items") or [])):
            out.add(f"{CHANNEL_CONFIG_PREFIX}{i}_{j}")
    return out


CHANNEL_CONFIG_VALID_TASK_IDS = _collect_task_ids()


def get_checklist_with_task_ids() -> list[dict[str, Any]]:
    """Retorna a estrutura com task_id preenchido em cada item/subitem para progresso."""
    result: list[dict[str, Any]] = []
    for i, item in enumerate(CHANNEL_CONFIG_ITEMS):
        entry: dict[str, Any] = {
            "item_id": item["id"],
            "title": item["title"],
            "task_id": f"{CHANNEL_CONFIG_PREFIX}{i}",
            "sub_items": [],
        }
        for j, sub in enumerate(item.get("sub_items") or []):
            entry["sub_items"].append({
                "id": sub["id"],
                "title": sub["title"],
                "task_id": f"{CHANNEL_CONFIG_PREFIX}{i}_{j}",
            })
        result.append(entry)
    return result


def get_parent_to_children_task_ids() -> dict[str, list[str]]:
    """Mapeia task_id do item principal -> lista de task_id dos subitens (apenas itens com subitens)."""
    structure = get_checklist_with_task_ids()
    out: dict[str, list[str]] = {}
    for item in structure:
        sub_ids = [s["task_id"] for s in item["sub_items"]]
        if sub_ids:
            out[item["task_id"]] = sub_ids
    return out
