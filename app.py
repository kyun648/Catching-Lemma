"""저장소에서 바로 실행하는 입구: streamlit run app.py

화면 코드는 catching_lemma/app.py에 있고, 여기서는 그 main()만 부른다.
pip으로 설치했다면 catching-lemma 명령이 같은 화면을 실행한다 (catching_lemma/cli.py).
"""

from catching_lemma.app import main

if __name__ == "__main__":
    main()
