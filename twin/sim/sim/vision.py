"""Camera inspection on generated images.

render() draws a camera frame of one part, optionally with a defect.
detect() is classical OpenCV: find the part, compare it with a good part drawn
at the same position, and outline whatever differs. Two parts are built in:
a bolt (fastener plant) and a moulded cover (moulding plant). Swap render() for
a real camera and the rest stays the same.
"""
from __future__ import annotations

import cv2
import numpy as np

W, H = 640, 360
BACK = (22, 16, 11)
DEFECTS = {"bolt": ("none", "head_crack", "thread_damage", "bare_patch"), "cover": ("none", "short_shot", "burn_mark", "flash")}
NAMES = {"head": "Head crack", "shank": "Bare patch", "thread": "Thread damage", "corner": "Short shot", "burn": "Burn mark", "flash": "Flash"}
EXPECTED = {"none": [], "head_crack": ["head"], "thread_damage": ["thread"], "bare_patch": ["shank"],
            "short_shot": ["corner"], "burn_mark": ["burn"], "flash": ["flash"]}
COVER_W, COVER_H = 400, 220


def _bolt(img: np.ndarray, x0: int, cy: int, defect: str) -> None:
    head = np.array([[x0, cy - 46], [x0 + 14, cy - 62], [x0 + 72, cy - 62], [x0 + 86, cy - 46],
                     [x0 + 86, cy + 46], [x0 + 72, cy + 62], [x0 + 14, cy + 62], [x0, cy + 46]], np.int32)
    cv2.fillPoly(img, [head], (179, 167, 154))
    cv2.rectangle(img, (x0 + 86, cy - 30), (x0 + 226, cy + 30), (201, 191, 180), -1)
    cv2.rectangle(img, (x0 + 226, cy - 30), (x0 + 440, cy + 30), (188, 177, 165), -1)
    for x in range(x0 + 232, x0 + 436, 11):
        cv2.line(img, (x, cy - 29), (x + 6, cy + 29), (136, 124, 111), 2)
    cv2.rectangle(img, (x0 + 86, cy - 22), (x0 + 440, cy - 17), (225, 218, 210), -1)
    if defect == "head_crack":
        pts = np.array([[x0 + 30, cy - 56], [x0 + 41, cy - 30], [x0 + 34, cy - 10], [x0 + 47, cy + 16]], np.int32)
        cv2.polylines(img, [pts], False, (40, 34, 28), 4)
    elif defect == "thread_damage":
        cv2.rectangle(img, (x0 + 318, cy - 30), (x0 + 362, cy - 6), (96, 84, 72), -1)
        cv2.rectangle(img, (x0 + 322, cy - 27), (x0 + 358, cy - 20), (140, 128, 116), -1)
    elif defect == "bare_patch":
        cv2.ellipse(img, (x0 + 152, cy + 8), (24, 12), 12, 0, 360, (86, 138, 196), -1)


def _cover(img: np.ndarray, x0: int, cy: int, defect: str) -> None:
    """A moulded cover seen from above: rounded plate, raised ribs, a label recess and four screw bosses."""
    x1, y0, y1, r = x0 + COVER_W, cy - COVER_H // 2, cy + COVER_H // 2, 26
    body = (150, 146, 140)
    cv2.rectangle(img, (x0 + r, y0), (x1 - r, y1), body, -1)
    cv2.rectangle(img, (x0, y0 + r), (x1, y1 - r), body, -1)
    for cx, cyy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        cv2.circle(img, (cx, cyy), r, body, -1)
    for x in range(x0 + 70, x1 - 150, 34):                                # ribs
        cv2.rectangle(img, (x, y0 + 34), (x + 8, y1 - 34), (174, 170, 164), -1)
    cv2.rectangle(img, (x1 - 130, cy - 34), (x1 - 46, cy + 34), (128, 124, 119), -1)   # label recess
    for cx, cyy in ((x0 + 30, y0 + 30), (x1 - 30, y0 + 30), (x0 + 30, y1 - 30), (x1 - 30, y1 - 30)):
        cv2.circle(img, (cx, cyy), 11, (104, 100, 96), -1)
        cv2.circle(img, (cx, cyy), 5, (40, 36, 32), -1)
    if defect == "short_shot":      # the far corner did not fill
        cv2.ellipse(img, (x1 + 6, y1 + 6), (92, 70), 0, 180, 270, BACK, -1)
    elif defect == "burn_mark":     # trapped gas scorched the end of fill
        cv2.ellipse(img, (x1 - 74, y0 + 26), (30, 13), -18, 0, 360, (58, 74, 96), -1)
        cv2.ellipse(img, (x1 - 70, y0 + 25), (17, 7), -18, 0, 360, (36, 46, 62), -1)
    elif defect == "flash":         # a thin fin of plastic squeezed out along the parting line
        cv2.rectangle(img, (x0 + 120, y0 - 7), (x0 + 236, y0), (190, 186, 180), -1)


DRAW = {"bolt": _bolt, "cover": _cover}


def render(defect: str = "none", seed: int = 0, origin: tuple[int, int] | None = None, noise: bool = True, part: str = "bolt") -> np.ndarray:
    rng = np.random.default_rng(seed)
    base_x = 110 if part == "bolt" else 120
    x0, cy = origin or (base_x + int(rng.integers(-8, 9)), H // 2 + int(rng.integers(-6, 7)))
    img = np.full((H, W, 3), BACK, np.uint8)
    DRAW[part](img, x0, cy, defect)
    if noise:
        img = np.clip(img.astype(np.int16) + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8)
        img = cv2.GaussianBlur(img, (3, 3), 0)
    return img


def locate(frame: np.ndarray, part: str = "bolt") -> tuple[int, int] | None:
    """Left edge and centre line of the part."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    mask = cv2.morphologyEx((gray > 90).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    if not mask.any():
        return None
    if part == "cover":
        # Use only the rows and columns that are mostly part, so a fin of flash cannot shift the outline.
        rows, cols = mask.sum(axis=1), mask.sum(axis=0)
        ys, xs = np.where(rows > 0.6 * rows.max())[0], np.where(cols > 0.6 * cols.max())[0]
        return int(xs[0]), int((ys[0] + ys[-1] + 1) // 2)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    x, y, w, h = cv2.boundingRect(max(contours, key=cv2.contourArea))
    return x, y + h // 2


def detect(frame: np.ndarray, part: str = "bolt") -> list[dict]:
    origin = locate(frame, part)
    if origin is None:
        return []
    x0, _ = origin
    good = cv2.GaussianBlur(render("none", origin=origin, noise=False, part=part), (3, 3), 0)
    gray, good_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.cvtColor(good, cv2.COLOR_BGR2GRAY)
    diff = cv2.absdiff(gray, good_gray)
    solid = (good_gray > 90).astype(np.uint8)
    inside = cv2.erode(solid, np.ones((7, 7), np.uint8))
    # ignore the outline itself, where a one-pixel shift always shows up
    look = inside if part == "bolt" else (inside | (1 - cv2.dilate(solid, np.ones((5, 5), np.uint8))))
    hot = ((cv2.GaussianBlur(diff, (5, 5), 0) > 34) & (look > 0)).astype(np.uint8)
    hot = cv2.morphologyEx(hot, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    out = []
    contours, _ = cv2.findContours(hot, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        area = cv2.contourArea(c)
        if area < 90:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if part == "bolt":
            zone = "head" if x + w / 2 < x0 + 86 else "shank" if x + w / 2 < x0 + 226 else "thread"
        else:
            region = np.zeros_like(hot)
            cv2.drawContours(region, [c], -1, 1, -1)
            on_part = float(solid[region > 0].mean())                    # share of the region that lies on a good part
            zone = "flash" if on_part < 0.5 else "corner" if float(gray[region > 0].mean()) < 45 else "burn"
        strength = float(diff[y:y + h, x:x + w].mean())
        out.append({"defect": NAMES[zone], "zone": zone, "box": [int(x) - 6, int(y) - 6, int(w) + 12, int(h) + 12],
                    "score": round(min(0.99, 0.55 + strength / 120 + area / 6000), 2)})
    return out


def annotate(frame: np.ndarray, found: list[dict], lot: str = "") -> np.ndarray:
    img = frame.copy()
    for d in found:
        x, y, w, h = d["box"]
        cv2.rectangle(img, (x, y), (x + w, y + h), (68, 68, 239), 2)
        label = f'{d["defect"]} {d["score"]:.2f}'
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        top = max(y, th + 12)
        cv2.rectangle(img, (x, top - th - 10), (x + tw + 8, top), (68, 68, 239), -1)
        cv2.putText(img, label, (x + 4, top - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    if not found:
        cv2.rectangle(img, (W - 78, 12), (W - 12, 38), (153, 211, 52), -1)
        cv2.putText(img, "OK", (W - 58, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (13, 19, 4), 2, cv2.LINE_AA)
    if lot:
        cv2.putText(img, f"Lot {lot}  camera 1", (12, H - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (184, 163, 148), 1, cv2.LINE_AA)
    return img


def frame(seed: int, part: str = "bolt") -> tuple[bytes, dict]:
    """One inspected frame as JPEG, plus what was found."""
    rng = np.random.default_rng(seed)
    kinds = DEFECTS[part]
    defect = "none" if rng.random() < 0.7 else str(rng.choice(kinds[1:]))
    lot = f"L-{420 + seed // 6 % 20:04d}" if part == "bolt" else f"M-{2230 + seed // 6 % 6}"
    img = render(defect, seed, part=part)
    found = detect(img, part)
    ok, jpg = cv2.imencode(".jpg", annotate(img, found, lot), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return jpg.tobytes(), {"seed": seed, "part": part, "lot": lot, "planted": defect, "found": found}


def self_test(part: str, n: int = 300) -> int:
    """How many of n generated frames the detector gets exactly right."""
    return sum([f["zone"] for f in frame(s, part)[1]["found"]] == EXPECTED[frame(s, part)[1]["planted"]] for s in range(n))


if __name__ == "__main__":
    for part in DEFECTS:
        print(f"{part}: detector agreed with the planted defect on {self_test(part)} of 300 generated frames")
