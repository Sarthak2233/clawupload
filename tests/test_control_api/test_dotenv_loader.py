from control_api.main import load_dotenv_file


def test_load_dotenv_file_parses_quotes_and_preserves_existing(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "# comment line",
                "",
                'TEST_DOTENV_QUOTED="abc=123"',
                "TEST_DOTENV_SINGLE='single_val'",
                "export TEST_DOTENV_EXPORT=exported",
                "TEST_DOTENV_EXISTING=from_file",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.delenv("TEST_DOTENV_QUOTED", raising=False)
    monkeypatch.delenv("TEST_DOTENV_SINGLE", raising=False)
    monkeypatch.delenv("TEST_DOTENV_EXPORT", raising=False)
    monkeypatch.setenv("TEST_DOTENV_EXISTING", "already_set")

    count = load_dotenv_file(env_file)
    assert count == 3
    import os

    assert os.environ["TEST_DOTENV_QUOTED"] == "abc=123"
    assert os.environ["TEST_DOTENV_SINGLE"] == "single_val"
    assert os.environ["TEST_DOTENV_EXPORT"] == "exported"
    assert os.environ["TEST_DOTENV_EXISTING"] == "already_set"


def test_load_dotenv_file_missing_returns_zero(tmp_path):
    assert load_dotenv_file(tmp_path / "does_not_exist.env") == 0
