"""Z-score e multiplicador leave-one-out no índice discovery."""

from app.utils.discovery_channel_baseline import (
    loo_baseline_from_peer_views,
    performance_ratio_vs_channel,
    z_score_vs_peers,
)


def _peers(*pairs: tuple[str, int]) -> list[tuple[str, int]]:
    return list(pairs)


def test_loo_excludes_self_from_mean():
    peers = _peers(("v1", 2_300_000), ("v2", 400_000), ("v3", 350_000))
    mean, _, n = loo_baseline_from_peer_views(peers, exclude_video_id="v1", video_id="v1")
    assert n == 2
    assert mean == 375_000.0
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
