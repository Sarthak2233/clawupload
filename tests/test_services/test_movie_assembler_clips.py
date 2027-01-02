import os
from unittest.mock import patch

from services.cinema.movie_assembler import compose_movie_mp4


class FakeBackend:
    def __init__(self):
        self.clips = []
        self.stills = []

    def generate_still(self, prompt, *, aspect_ratio, refs, output_path, video_config=None):
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"png")
        self.stills.append({"aspect": aspect_ratio, "refs": refs, "path": output_path})
        return output_path

    def generate_clip(
        self,
        prompt,
        *,
        aspect_ratio,
        duration_sec,
        output_path,
        still_path=None,
        video_config=None,
        **_,
    ):
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"mp4")
        self.clips.append(output_path)
        return output_path


def test_assembler_generates_clips_and_passes_aspect(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAWUPLOAD_NO_CATALOG", "1")
    backend = FakeBackend()
    beat = {
        "premise": "Signal",
        "scenes": [{"index": 0, "narration": "Hello", "visual_prompt": "A hero"}],
    }
    shots = {"scenes": [{"index": 0, "focus_character": "hero", "media": "video"}]}

    def fake_compose(*args, **kwargs):
        scenes = kwargs["scenes"]
        assert scenes[0].media_type == "video"
        out = os.path.join(kwargs["output_dir"], "final.mp4")
        os.makedirs(kwargs["output_dir"], exist_ok=True)
        with open(out, "wb") as f:
            f.write(b"final")
        return out

    with patch("services.cinema.movie_assembler.create_video", side_effect=fake_compose):
        path = compose_movie_mp4(
            beat_sheet=beat,
            video_config={"aspect_ratio": "16:9", "profile_id": "movie_16x9"},
            output_dir=str(tmp_path / "out"),
            temp_root=str(tmp_path / "temp"),
            shot_list=shots,
            visual_backend=backend,
            character_refs={"hero": ["refs/hero.png"]},
        )
    assert path.endswith("final.mp4")
    assert backend.stills[0]["aspect"] == "16:9"
    assert backend.stills[0]["refs"] == ["refs/hero.png"]
    assert backend.clips
