import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NB_PATH = ROOT / "notebooks" / "gpu_hub_worker.ipynb"


def test_worker_notebook_implements_all_handlers_and_safety_guards():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    source = "\n".join("".join(c.get("source", [])) for c in nb["cells"])

    assert "NotImplementedError" not in source
    assert "ngrok" not in source.lower()
    assert "cloudflared" not in source.lower()

    for task in (
        "hello_gpu",
        "llm_batch",
        "comfy_still",
        "comfy_clip",
        "tts_batch",
        "xtts_batch",
        "whisper_transcribe",
        "musetalk_lipsync",
        "blender_render",
        "python_script",
    ):
        assert task in source, f"missing handler for {task}"

    for profile in ("free_t4", "free_tpu_v5e1", "pro_l4", "pro_a100"):
        assert profile in source, f"missing hardware profile {profile}"

    assert "qwen3_tts" in source
    assert "ENABLE_MUSETALK" in source
    assert "ensure_musetalk" in source
    assert "release_vram" in source
    assert "threading.Thread" in source
    assert "STOP" in source
    assert "runtime.unassign()" in source
    assert "STAGE_ORDER" in source
