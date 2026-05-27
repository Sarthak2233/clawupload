import numpy as np
from PIL import Image


def zoom_in_effect(clip, zoom_ratio: float = 0.04):
    """
    Ken Burns zoom effect: slowly enlarges the image over the clip's duration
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
