"""Z-score e multiplicador leave-one-out no índice discovery."""

from app.utils.discovery_channel_baseline import (
    MIN_CHANNEL_VIDEOS_IN_INDEX,
    MIN_LOO_PEERS_FOR_RATIO,
    loo_baseline_from_peer_views,
    performance_ratio_vs_channel,
    z_score_vs_peers,
)


def _peers(*pairs: tuple[str, int]) -> list[tuple[str, int]]:
    return list(pairs)


def test_loo_excludes_self_from_mean():
    peers = _peers(
        ("v1", 2_300_000),
        ("v2", 400_000),
        ("v3", 350_000),
        ("v4", 320_000),
    )
    mean, _, n = loo_baseline_from_peer_views(peers, exclude_video_id="v1", video_id="v1")
    assert n == 3
    assert mean == 356_666.6666666667
    mult = performance_ratio_vs_channel(2_300_000, peers, video_id="v1")
    assert mult is not None and mult > 5.0


def test_underperformer_has_negative_z():
    peers = _peers(("a", 7_400_000), ("b", 6_000_000), ("c", 2_600_000))
    z = z_score_vs_peers(2_600_000, peers, video_id="c")
    assert z is not None and z < 0


def test_outperformer_has_z_at_least_one():
    peers = _peers(("a", 200_000), ("b", 180_000), ("c", 500_000))
    z = z_score_vs_peers(500_000, peers, video_id="c")
    assert z is not None and z >= 1.0


def test_performance_ratio_requires_min_peers_and_channel_sample():
    sparse = _peers(("v1", 231_000), ("v2", 900), ("v3", 1_100))
    assert performance_ratio_vs_channel(231_000, sparse, video_id="v1") is None
    dense = _peers(
        ("v1", 231_000),
        ("v2", 180_000),
        ("v3", 200_000),
        ("v4", 190_000),
        ("v5", 175_000),
    )
    mult = performance_ratio_vs_channel(231_000, dense, video_id="v1")
    assert mult is not None
    assert mult < 50
    assert MIN_LOO_PEERS_FOR_RATIO >= 3
    assert MIN_CHANNEL_VIDEOS_IN_INDEX >= 4
