"""HUD logic that needs no picture: the smash radar and the shuttle's comet trail."""

import numpy as np
import pytest

from nitomatch.sports.badminton.events import Hit
from nitomatch.sports.badminton.hud import SHUTTLE_TRAIL_S, SMASH_RADAR_S, HudOptions, radar_smash, shuttle_trail

FPS = 30.0


def smash(t: float, kmh: float) -> Hit:
    return Hit(frame=int(t * FPS), pid=0, side=0, score=1.0, shot="smash", speed_kmh=kmh)


def test_radar_shows_the_last_smash_for_at_least_a_second():
    assert SMASH_RADAR_S >= 1.0
    first, second = smash(10.0, 210), smash(11.0, 250)
    hits = [first, second]
    assert radar_smash(hits, int(9.9 * FPS), FPS) is None  # nothing before the first smash
    assert radar_smash(hits, int(10.0 * FPS), FPS) is first  # from the very frame of the hit
    assert radar_smash(hits, int(10.9 * FPS), FPS) is first
    assert radar_smash(hits, int(11.0 * FPS), FPS) is second  # a new smash takes over at once
    assert radar_smash(hits, int((11.0 + SMASH_RADAR_S) * FPS) - 1, FPS) is second
    assert radar_smash(hits, int((11.0 + SMASH_RADAR_S) * FPS), FPS) is None
    assert radar_smash([], 100, FPS) is None


def test_the_shuttle_and_its_trail_are_on_by_default():
    assert HudOptions().show_shuttle is True


@pytest.mark.parametrize("fps", [24, 30, 60])
def test_the_trail_lasts_the_same_time_whatever_the_frame_rate(fps):
    n = int(2 * fps)
    xy = np.stack([np.arange(n, dtype=float) * 4.0, np.full(n, 90.0)], axis=1)
    i = int(1.5 * fps)
    segments = shuttle_trail(xy, i, fps)
    span = max(6, int(round(SHUTTLE_TRAIL_S * fps)))
    assert len(segments) == span
    assert segments[-1][2] == pytest.approx(1.0)
    assert segments[0][2] < segments[-1][2]
    assert np.allclose(segments[-1][1], xy[i])


def test_a_long_hole_in_the_track_breaks_the_trail():
    xy = np.stack([np.arange(120, dtype=float) * 4.0, np.zeros(120)], axis=1)
    xy[110:116] = np.nan
    segments = shuttle_trail(xy, 119, 30.0)
    assert segments
    assert all(not np.isnan(b).any() for _, b, _ in segments)
    # no segment jumps across the missing 6 frames
    assert all(not (a[0] <= xy[109, 0] and b[0] >= xy[116, 0]) for a, b, _ in segments)
