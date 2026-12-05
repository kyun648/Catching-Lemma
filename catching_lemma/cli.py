"""pip으로 설치했을 때 쓰는 실행 명령: catching-lemma

catching_lemma/app.py를 streamlit run으로 실행한다. 뒤에 붙인 옵션(예: --server.port 8502)은 그대로 streamlit에 넘긴다.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP = Path(__file__).with_name("app.py")

# 저장소의 .streamlit/config.toml과 같은 설정. 설치해서 실행하면 그 파일이 없으므로 환경 변수로 준다.
# 처음 실행할 때 나오는 이메일 질문(Enter를 눌러야 앱이 시작됨)과 사용 통계 전송을 끈다. 환경 변수로 이미 정한 값은 그대로 둔다.
# Streamlit은 환경 변수를 config.toml보다 우선하므로, config.toml에만 적은 값은 이 기본값에 덮인다
# (바꾸려면 환경 변수나 명령줄 옵션으로 준다. 예: catching-lemma --browser.gatherUsageStats true).
STREAMLIT_ENV = {
    "STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false",
    "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
}


def streamlit_argv(extra: list[str]) -> list[str]:
    """streamlit에 넘길 명령줄."""
    return ["streamlit", "run", str(APP), *extra]


def main() -> None:
    for name, value in STREAMLIT_ENV.items():
        os.environ.setdefault(name, value)
    from streamlit.web import cli as streamlit_cli

    sys.argv = streamlit_argv(sys.argv[1:])
    sys.exit(streamlit_cli.main())
