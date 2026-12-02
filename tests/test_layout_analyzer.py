import pytest

from factory.clip.engine.services.layout_analyzer import (
    Box,
    LayoutType,
    ShotLayout,
    bridge_face_dropouts,
    detection_pool,
    evenly,
    shutdown_detection_pool,
    simplify_path,
    smooth_focus_path,
)


def test_simplify_path_handles_empty_short_and_duplicate_timestamps():
    assert simplify_path([]) == []
    assert simplify_path([(0, 0.5, 0.5)]) == [(0, 0.5, 0.5)]
    assert simplify_path([(0, 0.2, 0.5), (1000, 0.8, 0.5)]) == [
        (0, 0.2, 0.5),
        (1000, 0.8, 0.5),
    ]
    # Equal endpoints with interior point must not divide by zero
    dup = [(0, 0.2, 0.5), (500, 0.9, 0.5), (0, 0.4, 0.5)]
    assert simplify_path(dup) == [(0, 0.2, 0.5), (0, 0.4, 0.5)]


def test_simplify_path_preserves_motion_reversal():
    path = [
        (0, 0.2, 0.5),
        (500, 0.5, 0.5),
        (1000, 0.8, 0.5),
        (1500, 0.5, 0.5),
        (2000, 0.2, 0.5),
    ]
    simplified = simplify_path(path)
    assert simplified[0] == (0, 0.2, 0.5)
    assert (1000, 0.8, 0.5) in simplified
    assert simplified[-1] == (2000, 0.2, 0.5)


def test_smooth_focus_path_filters_single_frame_spike_and_caps_pan_speed():
    samples = [
        (0, Box(0.4, 0.2, 0.2, 0.3)),
        (250, Box(0.4, 0.2, 0.2, 0.3)),
        (500, Box(0.9, 0.2, 0.2, 0.3)),  # single-frame outlier
        (750, Box(0.4, 0.2, 0.2, 0.3)),
        (1000, Box(0.4, 0.2, 0.2, 0.3)),
    ]
    path = smooth_focus_path(samples, duration_ms=1250, crop_w_frac=0.3164)
    assert len(path) >= 1
    assert all(abs(cx - 0.5) < 0.05 for _, cx, _ in path)


def test_bridge_face_dropouts_uses_part_start_ms_for_monotone_focus_path():
    face = Box(0.4, 0.2, 0.2, 0.3)
    before = ShotLayout(
        start_ms=0,
        end_ms=2000,
        layout=LayoutType.TALKING_HEAD,
        people=[face],
        focus_path=[(0, 0.35, 0.35), (1000, 0.45, 0.35)],
    )
    gap = ShotLayout(
        start_ms=2000,
        end_ms=3000,
        layout=LayoutType.SCREEN,
        source="heuristic",
    )
    after = ShotLayout(
        start_ms=3000,
        end_ms=5000,
        layout=LayoutType.TALKING_HEAD,
        people=[face],
        focus_path=[(0, 0.55, 0.35), (1500, 0.60, 0.35)],
    )

    merged = bridge_face_dropouts([before, gap, after], scene_cuts=set())
    assert len(merged) == 1
    shot = merged[0]
    assert shot.start_ms == 0
    assert shot.end_ms == 5000
    times = [t for t, _, _ in shot.focus_path]
    assert times == sorted(times)
    assert times[0] == 0
    assert times[-1] == 4500


def test_bridge_face_dropouts_handles_leading_gap_before_talking_head():
    face = Box(0.4, 0.2, 0.2, 0.3)
    gap = ShotLayout(
        start_ms=1000,
        end_ms=2000,
        layout=LayoutType.SCREEN,
        source="heuristic",
    )
    after = ShotLayout(
        start_ms=2000,
        end_ms=4000,
        layout=LayoutType.TALKING_HEAD,
        people=[face],
        focus_path=[(0, 0.5, 0.35), (1000, 0.55, 0.35)],
    )

    merged = bridge_face_dropouts([gap, after], scene_cuts=set())
    assert len(merged) == 1
    assert merged[0].start_ms == 1000
    assert merged[0].end_ms == 4000
    assert merged[0].focus_path[0][0] == 0
    assert merged[0].focus_path[-1][0] == 2000


def test_evenly_bounds():
    assert evenly([1, 2, 3], 0) == []
    assert evenly([1, 2, 3], 1) == [2]
    assert evenly([1, 2, 3], 5) == [1, 2, 3]
    assert evenly(list(range(10)), 3) == [0, 4, 9] or evenly(list(range(10)), 3) == [0, 5, 9]


def test_shutdown_detection_pool_recreates_cleanly():
    pool1 = detection_pool()
    shutdown_detection_pool(wait=True)
    pool2 = detection_pool()
    assert pool2 is not pool1
    shutdown_detection_pool(wait=True)
