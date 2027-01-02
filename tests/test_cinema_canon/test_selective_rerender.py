"""TDD tests for cache-safe selective dirty_shots re-render in movie_assembler."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from services.cinema.movie_assembler import compose_movie_mp4


class _RecordingBackend:
    def __init__(self) -> None:
        self.stills: list[str] = []
        self.clips: list[tuple[str, str | None]] = []

    def generate_still(self, prompt: str, *, aspect_ratio: str, refs: list[str], output_path: str, video_config=None) -> str:
        self.stills.append(output_path)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"png")
        return output_path

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        still_path: str | None = None,
        video_config=None,
    ) -> str:
        self.clips.append((output_path, still_path))
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"mp4")
        return output_path


def test_compose_movie_caches_clips_and_regenerates_only_dirty_shots(tmp_path: Path):
    temp_root = tmp_path / "temp"
    out_dir = tmp_path / "out"
    (temp_root / "images").mkdir(parents=True)
    (temp_root / "clips").mkdir(parents=True)
    # Pre-seed cached stills and clips for shots 0 and 1
    for i in (0, 1):
        (temp_root / "images" / f"scene_{i:03d}.png").write_bytes(b"cached-png")
        (temp_root / "clips" / f"scene_{i:03d}.mp4").write_bytes(b"cached-mp4")

    beat_sheet = {
        "premise": "Test",
        "scenes": [
            {"index": 0, "narration": "Shot zero.", "visual_prompt": "Zero", "location_id": "alley"},
            {"index": 1, "narration": "Shot one.", "visual_prompt": "One", "location_id": "alley"},
        ],
    }
    shot_list = {
        "scenes": [
            {"index": 0, "location_id": "alley", "media": "video"},
            {"index": 1, "location_id": "alley", "media": "video"},
        ]
    }
    backend = _RecordingBackend()
    chain_png = temp_root / "images" / "chain_001.png"

    def fake_extract(video_path: str, output_png: str) -> str:
        Path(output_png).write_bytes(b"last-frame")
        return output_png

    with (
        patch("services.cinema.movie_assembler.extract_last_frame", side_effect=fake_extract),
        patch("services.cinema.movie_assembler.create_video", return_value=str(out_dir / "final_v2.mp4")),
        patch("services.cinema.movie_assembler.cinema_catalog_enabled", return_value=False),
    ):
        res = compose_movie_mp4(
            beat_sheet=beat_sheet,
            shot_list=shot_list,
            video_config={"aspect_ratio": "16:9", "video_resolution": "480p"},
            output_dir=str(out_dir),
            temp_root=str(temp_root),
            visual_backend=backend,
            render_mode="all_video",
            dirty_shots={1},
            shot_overrides={1: {"prompt_patch": "steady close-up"}},
            output_filename="final_v2.mp4",
        )
    assert res == str(out_dir / "final_v2.mp4")
    # Shot 0 stayed cached (zero regen); shot 1 regenerated and chained from cached shot 0!
    assert len(backend.stills) == 1 and backend.stills[0].endswith("scene_001.png")
    assert len(backend.clips) == 1
    assert backend.clips[0][0].endswith("scene_001.mp4")
    assert backend.clips[0][1] == str(chain_png)
    assert (out_dir / "timeline_map.json").is_file()
