from unittest.mock import MagicMock, patch

from services.production_harness.comfyui_client import inject_prompt, queue_prompt


def test_inject_prompt_placeholder():
    wf = {"3": {"inputs": {"text": "{{PROMPT}}"}}}
    out = inject_prompt(wf, "hello world")
    assert out["3"]["inputs"]["text"] == "hello world"


def test_queue_prompt_returns_id(monkeypatch):
    resp = MagicMock()
    resp.ok = True
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"prompt_id": "abc-123"}
    with patch("services.production_harness.comfyui_client.requests.post", return_value=resp) as post:
        pid = queue_prompt("http://127.0.0.1:8188", {"1": {}})
    assert pid == "abc-123"
    post.assert_called_once()
    assert "prompt" in post.call_args.kwargs.get("json", {})