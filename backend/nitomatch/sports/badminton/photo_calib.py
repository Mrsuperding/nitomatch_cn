"""Calibration from a still photo instead of four clicks.

A pano shot taken before recording is a much better input than a video frame: nothing moves,
so the painted lines can be found, the four corners come out of the line model, and the
players visible in it give the trackers their starting slots. The photo is only usable while
the camera stays where it was for the shot: `compare()` tells whether a live frame still
matches the photo (same rig, same zoom, same framing).
"""

from __future__ import annotations

import itertools

import cv2
import numpy as np

from nitomatch.core.config import settings
from .court import COURT_CORNERS, Court, court_lines
from .court_detect import line_mask
from nitomatch.core.pose import PoseDetector, foot_point
from .tracker import TrackerConfig, initial_players, tracked_side, unclear_pick

FALLBACK_IMGSZ = 1600  # same idea as pipeline: far players only come out larger
MAX_SIDE = 1600  # the size the detection runs at: the painted lines are ~2px wide here, and a
# JPEG photo keeps them; at 1280 the compression halo blurs them into the floor (measured: a
# 2304px photo calibrated to 7px at 1600 against 58px at 1280)


# --------------------------------------------------------------- line sampling
def _line_points(step: float = 0.12, offset: float = 0.35):
    """Points on the court's painted lines, the same points pushed off the lines
    (perpendicular, both sides), and which line each point belongs to.

    The per-line identity matters: a court shifted by one line spacing still puts every model
    line on *some* paint, so scoring must look at the weakest line (the centre line only exists
    on the two ends of the court) and not just at the average.
    """
    on, off, ids = [], [], []
    for k, (p0, p1) in enumerate(court_lines()):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        length = float(np.linalg.norm(d))
        if length < 1e-6:
            continue
        n = max(2, int(length / step))
        t = np.linspace(0.0, 1.0, n)[:, None]
        seg = p0 + (p1 - p0) * t
        nrm = np.array([-d[1], d[0]]) / length
        on.append(seg)
        ids.append(np.full(n, k))
        off.append(seg + nrm * offset)
        off.append(seg - nrm * offset)
    return np.concatenate(on), np.concatenate(off), np.concatenate(ids), len(ids)


ON_PTS, OFF_PTS, LINE_ID, N_LINES = _line_points()


def _shrink(frame: np.ndarray, max_side: int = MAX_SIDE) -> tuple[np.ndarray, float]:
    h, w = frame.shape[:2]
    scale = max_side / max(h, w)
    if scale >= 1.0:
        return frame, 1.0
    return cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA), scale


def _soft_mask(frame: np.ndarray, dark: bool, sigma: float = 2.0) -> np.ndarray:
    mask = line_mask(frame, tophat_min=12, sat_max=120, dark=dark).astype(np.float32)
    soft = cv2.GaussianBlur(mask, (0, 0), sigma)
    return soft / max(float(soft.max()), 1e-6)


def _sample(soft: np.ndarray, pts_court: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Project court points through the quad's homography and read the soft mask there."""
    h_mat = cv2.getPerspectiveTransform(COURT_CORNERS.astype(np.float32), quad.astype(np.float32))
    img = cv2.perspectiveTransform(pts_court.reshape(-1, 1, 2).astype(np.float32), h_mat).reshape(1, -1, 2)
    return cv2.remap(
        soft,
        img[..., 0].astype(np.float32),
        img[..., 1].astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    ).ravel()


def contrast(quad: np.ndarray, soft: np.ndarray) -> float:
    """How much better the model's lines fit than the floor right next to them.

    The plain mean of `court_detect.score` rewards any bright quad (LED boards, text, crowds);
    requiring the pixels just off the lines to be dark, and the *worst* line to fit as well as
    the best, is what makes a still photo work.
    """
    h, w = soft.shape
    q = np.asarray(quad, float)
    if not np.isfinite(q).all():
        return -1.0
    if (q[:, 0].min() < -0.2 * w) or (q[:, 0].max() > 1.2 * w):
        return -1.0
    if (q[:, 1].min() < -0.2 * h) or (q[:, 1].max() > 1.2 * h):
        return -1.0
    on = _sample(soft, ON_PTS, q)
    off = _sample(soft, OFF_PTS, q)
    per_line = np.bincount(LINE_ID, weights=on, minlength=N_LINES) / np.maximum(
        np.bincount(LINE_ID, minlength=N_LINES), 1
    )
    return float(0.55 * per_line.mean() + 0.45 * np.percentile(per_line, 20) - 0.6 * off.mean())


# ------------------------------------------------------------------ candidates
def _support(line, mask: np.ndarray, shape) -> float:
    """How much paint sits on this infinite line (pixels of support, not votes)."""
    h, w = shape[:2]
    a, b, c = line
    p0 = np.array([-c * a, -c * b])
    d = np.array([-b, a])
    span = 1.4 * max(h, w)
    ts = np.linspace(-span, span, 700)
    pts = p0 + d * ts[:, None]
    inside = (pts[:, 0] >= 0) & (pts[:, 0] < w) & (pts[:, 1] >= 0) & (pts[:, 1] < h)
    if inside.sum() < 20:
        return 0.0
    vals = cv2.remap(
        mask,
        pts[:, 0].reshape(1, -1).astype(np.float32),
        pts[:, 1].reshape(1, -1).astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    ).ravel()
    return float(vals[inside].sum())


def _polish(line, mask: np.ndarray, shape) -> tuple[float, float, float]:
    """Nudge (theta, rho) so the line sits on the middle of the paint, not on an edge of it."""
    a, b, c = line
    theta = np.arctan2(b, a)
    rho = -c
    best, best_s = (theta, rho), _support(line, mask, shape)
    for dth in np.deg2rad(np.arange(-2.0, 2.01, 0.5)):
        for dr in np.arange(-3.0, 3.01, 1.0):
            th, r = theta + dth, rho + dr
            cand = (float(np.cos(th)), float(np.sin(th)), -float(r))
            s = _support(cand, mask, shape)
            if s > best_s + 0.5:
                best, best_s = (th, r), s
    th, r = best
    return float(np.cos(th)), float(np.sin(th)), -float(r)


def _lines(mask: np.ndarray, shape, per_bucket: int = 6, cap: int = 32) -> list[tuple[float, float, float]]:
    """The strongest painted lines of the photo as (a, b, c), one entry per line.

    Ranking purely by how many painted pixels sit on a line would return only the horizontal
    edges of the background (LED boards, advertising), which are longer than any court line.
    Keeping the best few per direction guarantees the sidelines are in the pool.
    """
    h, w = shape[:2]
    edges = cv2.Canny((mask * 255).astype(np.uint8), 50, 150)
    found = cv2.HoughLines(edges, 1, np.pi / 360, threshold=int(0.10 * max(h, w)))
    if found is None:
        return []
    raw = np.asarray(found).reshape(-1, 2)[:400]  # OpenCV returns them by votes, best first
    rhos = raw[:, 0]
    thetas = raw[:, 1]
    a, b, c = np.cos(thetas), np.sin(thetas), -rhos
    flip = (a < 0) | ((np.abs(a) < 1e-6) & (b < 0))
    a, b, c = np.where(flip, -a, a), np.where(flip, -b, b), np.where(flip, -c, c)
    # one line per painted line: same direction and same distance => same line
    theta_deg = np.degrees(np.arctan2(b, a)) % 180
    keys = {}
    for i in range(len(raw)):
        key = (int(theta_deg[i] // 2), int(round(c[i] / 8.0)))
        keys.setdefault(key, []).append(i)
    unique = []
    for idxs in keys.values():
        best, best_s = None, -1.0
        for i in idxs:
            line = (float(a[i]), float(b[i]), float(c[i]))
            s = _support(line, mask, shape)
            if s > best_s:
                best, best_s = line, s
        if best is not None:
            unique.append((best_s, best))
    buckets: dict[int, list[tuple[float, tuple[float, float, float]]]] = {}
    for support, line in unique:
        theta = np.degrees(np.arctan2(line[1], line[0])) % 180
        buckets.setdefault(int(theta // 15), []).append((support, line))
    picked = []
    for bucket in buckets.values():
        bucket.sort(key=lambda t: -t[0])
        picked.extend(bucket[:per_bucket])
    picked.sort(key=lambda t: -t[0])
    return [_polish(line, mask, shape) for _, line in picked[:cap]]


def _candidates(small: np.ndarray, soft: np.ndarray, dark: bool, keep: int = 6) -> list[tuple[float, np.ndarray]]:
    """Every court the strong lines can make: two sidelines across two baselines, scored.

    Which of the lines are the sidelines is not assumed: the court model decides, and its
    contrast score rejects a court shifted by one line spacing (the centre line then has
    nothing under it).
    """
    mask = line_mask(small, tophat_min=12, sat_max=120, dark=dark)
    lines = _lines(mask, small.shape, per_bucket=4, cap=28)
    if len(lines) < 4:
        return []
    steep = [line for line in lines if abs(line[0]) > 0.55][:12]
    shallow = [line for line in lines if abs(line[0]) <= 0.55][:12]
    if len(steep) < 2 or len(shallow) < 2:
        return []
    scored = []
    for l1, l2 in itertools.combinations(steep, 2):
        for l3, l4 in itertools.combinations(shallow, 2):
            corners = [
                _intersect(l1, l3),
                _intersect(l1, l4),
                _intersect(l2, l3),
                _intersect(l2, l4),
            ]
            if any(pt is None for pt in corners):
                continue
            quad = _order(np.array(corners))
            if not _sane(quad, small.shape):
                continue
            s0 = contrast(quad, soft)
            if s0 > 0.15:
                scored.append((s0, quad))
    scored.sort(key=lambda t: -t[0])
    return scored[:keep]


def _intersect(l1, l2) -> np.ndarray | None:
    a1, b1, c1 = l1[:3]
    a2, b2, c2 = l2[:3]
    det = a1 * b2 - a2 * b1
    if abs(det) < 1e-9:
        return None
    return np.array([(b1 * c2 - b2 * c1) / det, (c1 * a2 - c2 * a1) / det], float)


def _order(pts: np.ndarray) -> np.ndarray:
    """[near-right, near-left, far-left, far-right]: the order the UI and Court expect."""
    pts = sorted([tuple(p) for p in pts], key=lambda p: -p[1])
    near = sorted(pts[:2], key=lambda p: -p[0])
    far = sorted(pts[2:], key=lambda p: -p[0])
    return np.array([near[0], near[1], far[1], far[0]], float)


def _sane(quad: np.ndarray, shape) -> bool:
    h, w = shape[:2]
    edges = np.roll(quad, -1, axis=0) - quad
    if np.linalg.norm(edges, axis=1).min() < 0.10 * max(h, w):
        return False
    area = 0.5 * abs(np.dot(quad[:, 0], np.roll(quad[:, 1], -1)) - np.dot(quad[:, 1], np.roll(quad[:, 0], -1)))
    if area < 0.05 * h * w:
        return False
    cross = edges[:, 0] * np.roll(edges, -1, axis=0)[:, 1] - edges[:, 1] * np.roll(edges, -1, axis=0)[:, 0]
    return bool(np.all(cross > 0) or np.all(cross < 0))


def _refine(quad: np.ndarray, soft: np.ndarray) -> np.ndarray:
    """Coordinate search on the contrast score: pull each corner onto the painted corner."""
    best, best_s = quad.copy(), contrast(quad, soft)
    for radius, step in ((10, 5), (4, 2), (2, 1)):
        improved = True
        while improved:
            improved = False
            for k in range(4):
                for dx in range(-radius, radius + 1, step):
                    for dy in range(-radius, radius + 1, step):
                        if dx == 0 and dy == 0:
                            continue
                        cand = best.copy()
                        cand[k] += (dx, dy)
                        s = contrast(cand, soft)
                        if s > best_s + 1e-4:
                            best, best_s, improved = cand, s, True
    return best


# ----------------------------------------------------------------------- public
def detect_corners(frame: np.ndarray) -> dict:
    """The four court corners of a still photo, best first.

    Returns up to three quads with their confidence: the court model cannot tell, on a busy
    photo, a court from the same court shifted by one line spacing, so the UI shows the runner-
    ups and lets the user pick or nudge. `ok` False means nothing convincing was found.
    """
    small, scale = _shrink(frame)
    found: list[tuple[float, np.ndarray, bool]] = []
    for dark in (False, True):
        soft = _soft_mask(small, dark)
        for _, quad in _candidates(small, soft, dark):
            quad = _refine(quad, soft)
            found.append((contrast(quad, soft), quad, dark))
    found.sort(key=lambda t: -t[0])
    picked: list[tuple[float, np.ndarray, bool]] = []
    for score, quad, dark in found:
        if all(np.mean(np.linalg.norm(quad - q, axis=1)) > 0.04 * max(small.shape[:2]) for _, q, _ in picked):
            picked.append((score, quad, dark))
        if len(picked) >= 3:
            break
    if not picked:
        return {"ok": False, "corners": None, "score": 0.0, "candidates": []}
    return {
        "ok": bool(picked[0][0] >= 0.30),
        "score": round(float(picked[0][0]), 3),
        "dark_lines": picked[0][2],
        "corners": (picked[0][1] / scale).round(1).tolist(),
        "candidates": [
            {"corners": (quad / scale).round(1).tolist(), "score": round(float(score), 3)} for score, quad, _ in picked
        ],
    }


def players_on_court(frame: np.ndarray, corners, mode: str = "singles") -> dict:
    """Who stands where on the court in the photo: the trackers' starting slots."""
    court = Court(np.array(corners, float))
    pps = 1 if mode == "singles" else 2

    def run(imgsz: int | None):
        dets = PoseDetector.shared(imgsz).detect([frame])[0]
        for d in dets:
            d.foot_img = foot_point(d.bbox, d.kpts)
        pts = court.to_court(np.array([d.foot_img for d in dets])) if dets else np.zeros((0, 2))
        for d, p in zip(dets, pts):
            d.court = p
        init = None if unclear_pick(dets, pps) else initial_players(dets, pps, court.mirrored)
        return dets, init

    dets, init = run(None)
    if init is None and settings.pose_imgsz < FALLBACK_IMGSZ:
        hi_dets, hi_init = run(FALLBACK_IMGSZ)
        if hi_init is not None or len(hi_dets) > len(dets):
            dets, init = hi_dets, hi_init

    cfg = TrackerConfig(players_per_side=pps)
    people = [
        {
            "bbox": d.to_json()["bbox"],
            "court": d.to_json()["court"],
            "conf": round(d.conf, 3),
            "side": tracked_side(d, cfg),
        }
        for d in dets
    ]
    if init is None:
        return {"ok": False, "players": [], "detections": people}
    players = [{"pid": pid, "side": side, **dets[i].to_json()} for pid, (side, i) in enumerate(init)]
    return {"ok": True, "players": players, "detections": people}


def compare(photo: np.ndarray, frame: np.ndarray) -> dict:
    """Does a live frame still show the same camera view as the calibration photo?

    ORB features + RANSAC homography: a moved tripod, a zoom or a new camera all break it,
    and then the photo's corners must not be trusted any more.
    """
    g1 = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    k1 = max(400, g1.shape[1] // 2)
    if max(g1.shape[:2]) > 1400:
        g1 = cv2.resize(
            g1, None, fx=1400 / max(g1.shape[:2]), fy=1400 / max(g1.shape[:2]), interpolation=cv2.INTER_AREA
        )
    if max(g2.shape[:2]) > 1400:
        g2 = cv2.resize(
            g2, None, fx=1400 / max(g2.shape[:2]), fy=1400 / max(g2.shape[:2]), interpolation=cv2.INTER_AREA
        )
    orb = cv2.ORB_create(nfeatures=k1)
    kp1, des1 = orb.detectAndCompute(g1, None)
    kp2, des2 = orb.detectAndCompute(g2, None)
    if des1 is None or des2 is None or len(kp1) < 20 or len(kp2) < 20:
        return {"ok": False, "reason": "too few features", "inliers": 0, "ratio": 0.0, "homography": None}
    matches = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(des1, des2, k=2)
    good = []
    for pair in matches:
        if len(pair) < 2:  # a feature with only one neighbour in the other image
            continue
        m, n = pair
        if m.distance < 0.78 * n.distance:
            good.append(m)
    if len(good) < 12:
        return {"ok": False, "reason": "too few matches", "inliers": 0, "ratio": 0.0, "homography": None}
    src = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    h_mat, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if h_mat is None or mask is None:
        return {"ok": False, "reason": "no homography", "inliers": 0, "ratio": 0.0, "homography": None}
    inliers = int(mask.sum())
    ratio = inliers / float(len(good))
    return {
        "ok": bool(inliers >= 25 and ratio >= 0.25),
        "reason": "" if inliers >= 25 and ratio >= 0.25 else "the camera view does not match the photo",
        "inliers": inliers,
        "ratio": round(ratio, 3),
        "matches": len(good),
        "homography": h_mat.tolist(),
    }
