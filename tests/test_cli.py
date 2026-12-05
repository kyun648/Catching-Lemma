"""설치용 실행 명령(catching-lemma, catching_lemma/cli.py)과 설치 설정(pyproject.toml) 검사."""

import os
from pathlib import Path

import pytest

from catching_lemma import cli

ROOT = Path(__file__).resolve().parent.parent


def test_command_runs_package_app_with_extra_options():
    argv = cli.streamlit_argv(["--server.port", "8502"])
    assert argv[:2] == ["streamlit", "run"]
    assert Path(argv[2]) == ROOT / "catching_lemma" / "app.py"
    assert argv[3:] == ["--server.port", "8502"]


def test_main_turns_off_first_run_prompt_and_passes_argv(monkeypatch):
    from streamlit.web import cli as streamlit_cli

    seen = {}

    def fake_main():
        seen["argv"] = list(cli.sys.argv)
        seen["env"] = {name: os.environ.get(name) for name in cli.STREAMLIT_ENV}
        return 0

    for name in cli.STREAMLIT_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "true")  # 사용자가 정한 값은 바꾸지 않는다
    monkeypatch.setattr(cli.sys, "argv", ["catching-lemma", "--server.headless", "true"])
    monkeypatch.setattr(streamlit_cli, "main", fake_main)
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 0
    assert seen["argv"] == cli.streamlit_argv(["--server.headless", "true"])
    assert seen["env"] == {"STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false", "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "true"}


def test_package_data_pattern_covers_every_stage_file():
    """pyproject.toml의 package-data가 stage_data/<장>/<파일>.json 모양만 담으므로 스테이지 파일이 그 깊이에만 있어야 한다."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'catching_lemma = ["stage_data/*/*.json"]' in text
    stage_dir = ROOT / "catching_lemma" / "stage_data"
    files = [p for p in stage_dir.rglob("*") if p.is_file()]
    assert files and all(p.suffix == ".json" and len(p.relative_to(stage_dir).parts) == 2 for p in files)


def test_dependencies_match_requirements():
    """requirements.txt(저장소에서 실행)와 pyproject.toml(설치)의 실행 의존성이 같다. pytest는 테스트용이라 requirements.txt에만 있다."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    required = [line.strip() for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines() if line.strip()]
    runtime = [r for r in required if not r.startswith("pytest")]
    assert "dependencies = [" + ", ".join(f'"{r}"' for r in runtime) + "]" in text
