"""Filtro de exclusão de música / Topic / heurísticas de título na descoberta YouTube."""
from app.services.youtube_outlier_discovery import _is_probable_music_for_exclusion


def _ex(**kw):
    return _is_probable_music_for_exclusion(
        video_snippet=kw.get("video_snippet", {}),
        channel_title=kw.get("channel_title"),
        title=kw.get("title"),
        duration_seconds=kw.get("duration_seconds"),
    )


def test_music_category_10():
    assert _ex(video_snippet={"categoryId": "10"}, channel_title="Qualquer", title="Qualquer coisa") is True


def test_non_music_category():
    assert _ex(video_snippet={"categoryId": "22"}, channel_title="Blog de Tech", title="Como instalar Linux") is False


def test_topic_channel_suffix():
    assert _ex(video_snippet={"categoryId": "10"}, channel_title="Taylor Swift - Topic", title="X") is True
    assert _ex(video_snippet={"categoryId": "22"}, channel_title="Some Artist - Topic", title="Track") is True


def test_topic_suffix_case_insensitive():
    assert _ex(video_snippet={}, channel_title="Band Name - TOPIC", title="") is True


def test_vevo_in_channel_name():
    assert _ex(video_snippet={"categoryId": "22"}, channel_title="WeloVEVO", title="Clip qualquer") is True


def test_title_letra_and_official_video():
    assert (
        _ex(
            video_snippet={"categoryId": "22"},
            channel_title="Cereluv",
            title="Maluma - Borró Cassette (Letra)",
        )
        is True
    )
    assert (
        _ex(
            video_snippet={"categoryId": "22"},
            channel_title="Canal Genérico",
            title="Foo - Bar (Official Video)",
        )
        is True
    )


def test_channel_name_contains_lyrics():
    assert _ex(video_snippet={"categoryId": "22"}, channel_title="Echo Lyrics", title="Qualquer") is True


def test_title_lyrics_with_double_slash():
    assert (
        _ex(
            video_snippet={"categoryId": "22"},
            channel_title="PLAYER ONE",
            title="AKON - SONG // PLAYER ONE (Lyrics)",
        )
        is True
    )


def test_long_mix_title_with_music_words_not_excluded():
    assert (
        _ex(
            video_snippet={"categoryId": "22"},
            channel_title="Luca Travel & MPB",
            title="Música Popular Brasileira Antiga - MPB Acustico",
            duration_seconds=7200,
        )
        is False
    )


def test_official_video_short_still_excluded():
    assert (
        _ex(
            video_snippet={"categoryId": "22"},
            channel_title="Canal",
            title="Foo - Bar (Official Video)",
            duration_seconds=240,
        )
        is True
    )


def test_diversify_scans_full_list_not_only_prefix():
    from app.services.youtube_outlier_discovery import MAX_VIDEOS_PER_CHANNEL, _diversify_by_channel

    same = [
        {"channel_id": "A", "video_id": str(i), "title": None}
        for i in range(100)
    ]
    tail = [{"channel_id": "B", "video_id": "z", "title": None}]
    rows = same + tail
    out = _diversify_by_channel(rows, stop_at=None)
    assert len(out) == MAX_VIDEOS_PER_CHANNEL + 1
    assert out[-1]["channel_id"] == "B"
