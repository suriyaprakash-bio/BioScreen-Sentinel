from typing import Any, Optional
import mss
from PIL import Image
import imagehash
import pygetwindow as gw  # type: ignore

class EdgeObserver:
    def __init__(self, hash_threshold: int = 1) -> None:
        self.last_hash: Optional[Any] = None
        self.hash_threshold: int = hash_threshold

    def capture_if_changed(self) -> Optional[Image.Image]:
        """Captures screen whenever visual content changes."""
        with mss.mss() as sct:  # type: ignore
            monitor: Any = sct.monitors[1]  # type: ignore
            raw: Any = sct.grab(monitor)  # type: ignore
            img: Image.Image = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")  # type: ignore
            thumb: Image.Image = img.resize((1280, 720))
            curr_hash: Any = imagehash.phash(thumb)  # type: ignore

            if self.last_hash is None or int(curr_hash - self.last_hash) >= self.hash_threshold:
                self.last_hash = curr_hash
                return thumb

        return None
