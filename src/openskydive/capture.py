"""Screen capture: downscaled JPEG plus the scale to map model pixels to screen points."""
from __future__ import annotations

import base64
import hashlib
import io
from dataclasses import dataclass

MAX_SIDE = 1280


@dataclass
class Frame:
    jpeg_b64: str
    width: int          # screenshot pixels the model sees
    height: int
    scale_x: float      # screen points per screenshot pixel
    scale_y: float
    digest: str

    def to_screen(self, x: int, y: int) -> tuple[int, int]:
        return round(x * self.scale_x), round(y * self.scale_y)


def encode(img, screen_w: int, screen_h: int) -> Frame:
    from PIL import Image
    img = img.convert("RGB")
    s = min(1.0, MAX_SIDE / max(img.size))
    if s < 1.0:
        img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=70)
    raw = buf.getvalue()
    return Frame(base64.b64encode(raw).decode(), img.width, img.height,
                 screen_w / img.width, screen_h / img.height, hashlib.md5(raw).hexdigest())


def grab(monitor: int = 1) -> Frame:
    import mss
    from PIL import Image
    with mss.mss() as sct:
        m = sct.monitors[monitor]
        shot = sct.grab(m)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        # mss monitor dims are in points; shot.size may be Retina pixels.
        return encode(img, m["width"], m["height"])
