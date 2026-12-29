import json

from typer.testing import CliRunner

from cli.main import app


def test_hub_status_export_ingest_stop_clean(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    runner = CliRunner()

    r_status = runner.invoke(app, ["hub", "status"])
    assert r_status.exit_code == 0
    assert "Offline" in r_status.stdout

    r_exp = runner.invoke(
        app,
        [
            "hub",
            "export",
            "--task",
            "comfy_still",
            "--prompt",
            "neon city rain",
            "--job-id",
            "cli_job_1",
        ],
    )
    assert r_exp.exit_code == 0
    job_file = tmp_path / "jobs" / "pending" / "clawupload_cli_job_1.json"
    assert job_file.is_file()
    data = json.loads(job_file.read_text(encoding="utf-8"))
    assert data["inputs"]["prompt"] == "neon city rain"

    out_dir = tmp_path / "outputs" / "clawupload" / "cli_job_1"
    out_dir.mkdir(parents=True)
    (out_dir / "still.png").write_bytes(b"PNG")
    dest = tmp_path / "ingested"
    r_ing = runner.invoke(app, ["hub", "ingest", "--job-id", "cli_job_1", "--dest", str(dest)])
    assert r_ing.exit_code == 0
    assert (dest / "still.png").read_bytes() == b"PNG"

    r_stop = runner.invoke(app, ["hub", "stop"])
    assert r_stop.exit_code == 0
    assert (tmp_path / "STOP").is_file()

    r_resume = runner.invoke(app, ["hub", "resume"])
    assert r_resume.exit_code == 0
    assert not (tmp_path / "STOP").exists()

    r_clean = runner.invoke(app, ["hub", "clean", "--yes"])
    assert r_clean.exit_code == 0
    assert not job_file.exists()
