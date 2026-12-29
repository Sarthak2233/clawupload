import numpy as np
from PIL import Image


def zoom_in_effect(clip, zoom_ratio: float = 0.04):
    """
    Ken Burns zoom-in effect: slowly enlarges the image over the clip's duration
    and centre-crops it back to the original resolution.
    """
    def effect(get_frame, t):
        img = Image.fromarray(get_frame(t))
        base_size = img.size
        new_size = [
            int(img.size[0] * (1 + zoom_ratio * t)),
            int(img.size[1] * (1 + zoom_ratio * t)),
        ]
        img = img.resize(new_size, Image.Resampling.LANCZOS)
        x = int((img.size[0] - base_size[0]) / 2)
        y = int((img.size[1] - base_size[1]) / 2)
        img = img.crop((x, y, x + base_size[0], y + base_size[1]))
        return np.array(img)

    return clip.fl(effect)


def zoom_out_effect(clip, zoom_ratio: float = 0.02):
    """Subtle director-requested pull-back zoom out while preserving exact frame size."""
    duration = max(float(getattr(clip, "duration", 1.0) or 1.0), 0.1)

    def effect(get_frame, t):
        img = Image.fromarray(np.asarray(get_frame(t), dtype=np.uint8))
        base_size = img.size
        progress = min(max(t / duration, 0.0), 1.0)
        scale = 1.0 + zoom_ratio * duration * (1.0 - progress)
        new_size = [max(base_size[0], int(base_size[0] * scale)), max(base_size[1], int(base_size[1] * scale))]
        img = img.resize(new_size, Image.Resampling.LANCZOS)
        x = int((img.size[0] - base_size[0]) / 2)
        y = int((img.size[1] - base_size[1]) / 2)
        img = img.crop((x, y, x + base_size[0], y + base_size[1]))
        return np.array(img)

    return clip.fl(effect)


def pan_effect(clip, *, direction: str = "left", shift_ratio: float = 0.04):
    """Subtle director-requested horizontal pan while preserving exact frame size."""
    duration = max(float(getattr(clip, "duration", 1.0) or 1.0), 0.1)
    shift_ratio = max(0.0, min(shift_ratio, 0.2))

    def effect(get_frame, t):
        img = Image.fromarray(np.asarray(get_frame(t), dtype=np.uint8))
        base_w, base_h = img.size
        pad_w = max(base_w + 2, int(base_w * (1.0 + shift_ratio)))
        pad_h = max(base_h, int(base_h * (1.0 + shift_ratio)))
        img = img.resize((pad_w, pad_h), Image.Resampling.LANCZOS)
        travel = pad_w - base_w
        progress = min(max(t / duration, 0.0), 1.0)
        x = int(travel * (1.0 - progress)) if direction == "left" else int(travel * progress)
        y = int((pad_h - base_h) / 2)
        img = img.crop((x, y, x + base_w, y + base_h))
        return np.array(img)

    return clip.fl(effect)
