# Catching Lemma

> 만들고, 틀리고, 증명하는 오토마타 퍼즐

조건에 맞는 오토마타를 직접 설계해서 푸는 퍼즐 게임입니다.\
난해한 부분이 많은 오토마타 이론을 직접 설계하고 풀어보며 이해를 높이는 것을 목적으로 합니다.

![처음 실행했을 때의 화면: 사이드바의 챕터 메뉴와 DFA 규칙](docs/images/screenshot.png)

<br>

## 구성
**DFA / NFA** - 조건에 맞는 DFA / NFA를 설계하는 스테이지와 자유 연습\
**NPDA / 튜링 머신** - 조건에 맞는 NPDA / 튜링 머신을 설계하는 스테이지\
**Pumping Rally** - 정규(Regular)·문맥자유(Context-Free) 언어의 Pumping Lemma(펌핑 보조정리) 게임을 탁구 랠리 형식으로 진행

<br>

## 설치와 실행

Python 3.10 이상과 Streamlit 1.61 이상이 필요합니다 (`requirements.txt`로 함께 설치됩니다). 화면 테스트(`tests/test_app.py`)가 쓰는 Streamlit AppTest가 1.60 이하에서는 화면 전환 뒤 사라진 위젯을 남겨둬서 실패하기 때문입니다.

```bash
git clone https://github.com/kyun648/Catching-Lemma.git
cd Catching-Lemma
python -m venv .venv
```

가상환경 활성화:

```bash
# Windows (PowerShell)
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

> Windows PowerShell에서 "스크립트를 실행할 수 없습니다" 오류가 나면
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`를 한 번 실행한 뒤 다시 시도하세요.

패키지 설치와 실행:

```bash
pip install -r requirements.txt
streamlit run app.py
```

브라우저에서 `http://localhost:8501`이 열립니다.

### pip으로 설치해서 실행하기

저장소를 받지 않고 설치해서 실행할 수도 있습니다. 위와 같이 가상환경을 만들고 활성화한 뒤 아래 명령을 실행합니다. [Git](https://git-scm.com)이 필요합니다.

```bash
pip install git+https://github.com/kyun648/Catching-Lemma.git
catching-lemma
```

`catching-lemma` 뒤에 Streamlit 옵션을 붙일 수 있습니다 (예: `catching-lemma --server.port 8502`).

<br>

## 사용 방법

### 설계 챕터 (DFA·NFA·NPDA·튜링 머신)

![DFA 스테이지에서 기계를 만들고, 반례를 보고 고친 뒤 정답을 받는 과정](docs/images/dfa-flow.gif)

1. 사이드바에서 챕터와 스테이지를 고릅니다. 고르기 전에는 그 챕터의 규칙이 펼쳐져 있으니 처음이라면 먼저 읽어보세요.
2. 상태 이름을 쉼표로 적고, 시작 상태와 종료 상태를 고릅니다.\
    NPDA는 추가 스택 기호, 튜링 머신은 추가 테이프 기호도 적습니다.
3. 전이표(NPDA는 전이 목록)를 채웁니다. 오른쪽 다이어그램이 바로 바뀝니다.
4. **채점하기**를 누릅니다. 틀리면 가장 짧은 반례가 나오고 그 반례를 실행한 과정을 볼 수 있습니다.\
    DFA는 정답일 때 최소 상태 수와 비교해 줍니다.
5. **문자열 직접 실행해보기**에서 원하는 문자열을 실행해 볼 수 있습니다.


### Pumping Rally

![Pumping Rally에서 깨는 쪽으로 한 포인트를 따는 과정](docs/images/pumping-rally.gif)

1. 사이드바에서 게임 종류(정규·문맥자유), 스테이지, 역할(깨는 쪽·막는 쪽)을 고릅니다.
2. 게임은 탁구 4구 랠리로 진행합니다: 1구 서브(m) → 2구 리시브(w) → 3구 수비(분할) → 4구 스매시(i)\
   깨는 쪽은 2구와 4구를, 막는 쪽은 1구와 3구를 직접 고르고 나머지는 컴퓨터가 고릅니다.\
   깨는 쪽은 어떤 분할로 나눠도 펌핑하면 L 밖으로 나가는 w를 리시브하고, 그 분할에 맞는 i로 스매시하는 것이 목표입니다.\
   막는 쪽은 m과 분할을 골라, 컴퓨터가 시험하는 i(0, 2, 3, 4, 5)로 펌핑해도 문자열이 L 안에 남게 하는 것이 목표입니다.
3. 스매시가 성공하면 깨는 쪽, 방어에 성공하면 막는 쪽이 득점합니다. 먼저 3포인트를 얻은 쪽이 승리합니다.
4. 포인트가 끝날 때마다 수비 코스(가능한 분할) 분석이 나오고, 깨는 쪽으로 이기면 경기 끝에 증명문(정규) 또는 경우별 정리 표(문맥자유)가 나옵니다. 경기 기록은 Markdown 파일로 내려받을 수 있습니다.

<br>

## 기능 현황

| 챕터 | 내용 | 상태 |
|---|---|---|
| 1. DFA | 전이표로 DFA 설계, 자동 다이어그램(밝은·어두운 테마에 맞춘 색), 최단 반례, 최소 상태 수 비교 | 동작 |
| 2. NFA | λ 전이를 포함한 NFA 설계, 실행 중 활성 상태 집합 추적, 부분집합 구성으로 변환한 DFA 보기 (다이어그램 색은 DFA와 같이 테마에 맞춤) | 동작 |
| └ 자유 연습 (DFA·NFA) | 사이드바의 '연습 방식'에서 선택. 스테이지 없이 알파벳(한 글자 기호 최대 6개)과 기계를 직접 정하고, 문자열 여러 개(최대 20개)를 한 번에 실행, 받아들이는·거부하는 짧은 문자열 예시와 같은 언어의 최소 DFA 상태 수 보기 | 동작 |
| └ 기계 저장·불러오기 (DFA·NFA) | 스테이지와 자유 연습 모두, 만든 기계를 JSON 파일로 저장하고 다시 불러오기. 불러온 파일은 형식·알파벳·상태 수(30개)·크기(2만 글자)를 확인합니다 | 동작 |
| 3. NPDA | 비결정적 푸시다운 오토마타 설계 스테이지 3개(aⁿbⁿ, a와 b의 개수가 같은 문자열, wwᴿ). 추가 스택 기호를 정하고, 전이 목록에 한 줄씩 `상태, 읽을 기호(또는 λ), 스택 맨 위 → 다음 상태, 넣을 문자열`을 적음(넣을 문자열의 맨 왼쪽이 새 맨 위). 입력을 다 읽고 종료 상태에 있는 갈래가 하나라도 있으면 받아들이고, 받아들이는 갈래 하나를 순간 표현 `(q, 남은 입력, 스택)`으로 보여줌. 채점은 빈 문자열부터 길이 N까지의 모든 문자열을 정답 기계와 비교하는 유한 확인 (두 NPDA가 같은 언어인지는 판정할 수 없는 문제) | 동작 |
| 4. 튜링 머신 | 표준 튜링 머신(결정적, 양쪽으로 무한한 테이프, 이동 L/R) 설계 스테이지 3개(a의 개수가 짝수, aⁿbⁿ, aⁿbⁿcⁿ). 추가 테이프 기호를 정하고 전이표에 `다음 상태, 쓸 기호, L 또는 R`을 적음 (빈칸 □은 키보드로 적기 쉽게 `_`로 적어도 □로 바뀜. 그래서 `_`는 테이프 기호로 쓸 수 없음). 문자열을 순간 표현(`ab [q1] cd`)으로 한 단계씩 실행. 채점은 길이 1~N의 모든 문자열을 정답 기계와 비교하는 유한 확인 (두 튜링 머신이 같은 언어인지는 판정할 수 없는 문제). 채점에서는 확인하는 문자열마다 1,000번 이동 안에 멈춰야 합니다 (거부도 멈춰서 해야 함. 교재의 정의로는 멈추지 않는 것도 거부지만 끝까지 기다릴 수 없기 때문) | 동작 |
| 5. Pumping Rally | 탁구 4구 랠리 방식의 Pumping Lemma 게임 (깨는 쪽·막는 쪽 역할 선택). 사이드바에서 게임 종류(정규·문맥자유), 스테이지, 역할을 고르고, 화면에는 공통 규칙과 고른 게임의 규칙이 나옵니다. 탁구대 위에 공이 서브(양쪽 코트), 리시브부터(상대 코트) 튀는 모습과 스매시 결과(밖으로 나감/받아넘김)를 차례로 보여줍니다. 경기가 끝나면 기록(점수, 포인트별 수, 정답, 증명문·경우별 정리 표)을 Markdown 파일로 내려받을 수 있습니다 | 동작 |
| └ 정규 펌핑 게임 | w = xyz 분할, 정규·비정규 언어 스테이지, 수비 코스(분할) 분석, 증명문 생성 | 동작 |
| └ 문맥자유 펌핑 게임 | w = uvxyz 분할, 문맥자유·비문맥자유 언어 스테이지, 수비 코스의 경우별 자동 분류, 경우별 정리 표 | 동작 |

계산이 너무 오래 걸리지 않도록 둔 상한값(입력 길이, 채점에서 확인하는 문자열 범위, 탐색하는 순간 표현 수 등)은 [상한값 한눈에 보기](docs/limits.md)에 정리했습니다.

<br>

## 프로젝트 구조

```
catching-lemma/
├── app.py                      # 저장소에서 실행하는 입구 (catching_lemma/app.py의 main()을 부름)
├── catching_lemma/
│   ├── app.py                  # Streamlit 화면 (catching_lemma.api만 사용)
│   ├── cli.py                  # pip으로 설치했을 때의 실행 명령 catching-lemma
│   ├── api.py                  # 화면과 엔진 사이 창구 (dict로 주고받기)
│   ├── engine/
│   │   ├── dfa.py              # DFA 표현, 검증, 실행, 최단 반례, 최소 상태 수
│   │   ├── nfa.py              # NFA 표현, λ-closure, 실행, 부분집합 구성
│   │   ├── tm.py               # 튜링 머신: 실행(순간 표현), 검증, 유한 확인 채점
│   │   ├── npda.py             # NPDA: 비결정 탐색(너비 우선), 받아들이는 갈래의 순간 표현, 유한 확인 채점
│   │   ├── finite_check.py     # NPDA·튜링 머신 유한 확인에서 확인할 문자열 (두 기계의 알파벳을 합쳐서)
│   │   ├── validation.py       # 네 기계가 같이 쓰는 설계 검사 (상태 이름, 시작·종료 상태)
│   │   ├── pumping_common.py   # 두 펌핑 게임 공통: 계산기, 블록 언어, w 템플릿, 수비·리시브 선택
│   │   ├── pumping.py          # 정규 펌핑: xyz 분할 분석, 리시브 점수, 증명문
│   │   └── cfl_pumping.py      # 문맥자유 펌핑: uvxyz 분할 분석, 경우 분류, 경우별 정리 표
│   ├── stages.py               # 스테이지 불러오기와 채점
│   ├── diagram.py              # DFA·NFA·NPDA·튜링 머신 → Graphviz DOT 변환
│   └── stage_data/
│       ├── dfa/*.json          # DFA 스테이지 정의
│       ├── nfa/*.json          # NFA 스테이지 정의
│       ├── tm/*.json           # 튜링 머신 스테이지 정의
│       ├── npda/*.json         # NPDA 스테이지 정의
│       ├── pumping/*.json      # 정규 펌핑 게임 언어 정의
│       └── cfl_pumping/*.json  # 문맥자유 펌핑 게임 언어 정의
├── docs/
│   ├── images/                 # README의 스크린샷과 데모 GIF
│   └── limits.md               # 상한값 한눈에 보기
├── pyproject.toml              # pip 설치 설정 (의존성, 스테이지 JSON 포함, catching-lemma 명령)
├── requirements.txt            # 저장소에서 실행할 때 설치하는 패키지 (pytest 포함)
└── tests/                      # pytest 테스트 (test_app.py는 Streamlit AppTest로 화면 동작을 확인)
```

표기는 교재(Linz 6판)를 따릅니다. 빈 문자열은 λ, 펌핑 길이는 m, 펌핑할 문자열은 w, 분할은 w = xyz(정규)와 w = uvxyz(문맥자유)입니다.\
튜링 머신은 정의 9.1~9.3의 표준 튜링 머신입니다: M = (Q, Σ, Γ, δ, q₀, □, F), δ: Q × Γ → Q × Γ × {L, R}. 종료 상태에 들어가면 받아들이고, 빈 문자열은 언어에서 뺍니다.

<br>

## 테스트

```bash
pytest
```

GitHub Actions가 PR과 main 브랜치에서 같은 테스트를 Python 3.10·3.13(최신 Streamlit)과, Python 3.10·Streamlit 1.61.0(최소 버전) 조합으로 돌립니다.

<br>

## 스테이지 추가하기

`catching_lemma/stage_data/<챕터>/`에 아래 형식의 JSON 파일을 넣으면 목록에 자동으로 나타납니다.

```json
{
  "id": "nfa-99",
  "chapter": "nfa",
  "title": "스테이지 제목",
  "description": "문제 설명",
  "hint": "힌트 (선택)",
  "alphabet": ["a", "b"],
  "examples": { "accept": ["ab"], "reject": ["ba"] },
  "reference": { "type": "nfa", "states": [], "alphabet": ["a", "b"], "start": "", "accept": [], "transitions": {} }
}
```

- `id`: 스테이지 ID. 같은 챕터의 마지막 번호 다음 번호를 사용
- `chapter`: 스테이지가 속하는 챕터. `dfa`, `nfa`, `npda`, `tm` 중 하나
- `title`, `description`: 스테이지 제목과 문제 설명
- `hint` (선택): 문제 아래에 펼쳐 볼 수 있는 힌트
- `alphabet`: 입력 기호 목록. `reference`의 `alphabet`과 같아야 합니다.
- `examples`: 설명에 적은 예시 문자열. 테스트가 정답 기계의 판정과 맞는지 확인합니다.
- `reference`: 정답 기계. 같은 언어를 받아들이면 설계 모양이 달라도 정답입니다.
  - `type`, `states`, `start`, `accept`: 기계 종류(`chapter`와 같음), 상태 목록, 시작 상태, 종료 상태 목록
  - `transitions`: 전이. 기계마다 형식이 다릅니다.
    - DFA: `{"q0": {"a": "q1", "b": "q0"}}` (모든 상태에서 모든 기호의 전이를 채운 완전한 DFA)
    - NFA: `{"q0": {"a": ["q0", "q1"], "λ": ["q1"]}}` (도착 상태 목록, λ 전이는 `"λ"` 키)
    - 튜링 머신: `{"q0": {"a": ["q1", "x", "R"]}}` (`tape_alphabet`도 적음)
      - 전이는 `[다음 상태, 쓸 기호, "L" 또는 "R"]` 입니다.
      - `tape_alphabet`에는 입력 기호와 빈칸 □을 포함합니다.
      - 정답 기계는 확인하는 모든 문자열에서 멈춰야 합니다. (테스트가 확인)
    - NPDA: `[["q0", "a", "z", "q0", "1z"]]` (`stack_alphabet`도 적음)
      - 전이는 `[상태, 읽을 기호 또는 "λ", 스택 맨 위, 다음 상태, 넣을 문자열]`입니다.
      - 넣을 문자열이 `""`이면 꺼내기만 합니다.
      - `stack_alphabet`에는 추가로 쓰는 스택 기호를 적습니다. 스택 시작 기호 `z`는 적지 않아도 자동으로 들어갑니다.
      - `tests/test_stages.py`의 `NPDA_LANGUAGES`에 언어 정의를 추가합니다. (테스트가 정답 기계와 대조)

<br>

## 펌핑 게임 언어 추가하기

펌핑 게임의 언어는 **블록 언어** L = { a^n0 b^n1 … | 조건 } 으로 정의합니다.\
`catching_lemma/stage_data/pumping/`(정규),\
`catching_lemma/stage_data/cfl_pumping/`(문맥자유)에 아래 형식의 JSON 파일을 넣으면 목록에 자동으로 나타납니다.

```json
{
  "id": "pump-99",
  "chapter": "pumping",
  "title": "aⁿb²ⁿ",
  "description": "문제 설명",
  "hint": "깨는 쪽 힌트",
  "hint_defend": "막는 쪽 힌트",
  "regular": false,
  "language": {
    "notation": "L = \\{\\, a^n b^{2n} \\mid n \\ge 0 \\,\\}",
    "blocks": ["a", "b"],
    "constraint": "n1 == 2 * n0",
    "condition_text": "b의 개수가 a의 개수의 두 배다"
  },
  "m_values": [3, 4, 5, 6, 7],
  "max_serve": 8,
  "examples": { "accept": ["", "abb"], "reject": ["ab", "ba"] },
  "sample_receive": "a^m b^(2m)",
  "auto_proof": true
}
```

- `id`: 스테이지 ID. 같은 챕터의 마지막 번호 다음 번호를 사용
- `chapter`: 스테이지가 속하는 챕터. `pumping`(정규) 또는 `cfl_pumping`(문맥자유)
- `title`, `description`: 스테이지 제목과 문제 설명
- `hint`, `hint_defend`: 깨는 쪽과 막는 쪽 힌트
- `regular`: 정규 언어인지 여부. 화면에는 경기가 끝난 뒤에만 보여줍니다. (문맥자유는 대신 `context_free`)
  - 정규가 아닌 언어는 m = 1 ~ `max_serve`에서 어떤 수비든 뚫는 리시브가 있어야 하고, 정규 언어는 `m_values`의 모든 m에서 그런 리시브가 없어야 합니다. (테스트가 확인, 문맥자유도 같은 기준)
- `language`: 블록 언어의 정의
  - `notation`: 화면에 보여줄 언어 표기(LaTeX)
  - `blocks`: 블록 글자 순서. 같은 글자가 다시 나와도 됩니다. (예: `["a", "b", "a"]`)
  - `constraint`: 블록 길이 `n0`, `n1`, …에 대한 조건식
    - 정수 사칙연산(`+ - * // %`), 비교, `and/or/not`, `is_square()`, `is_prime()`을 쓸 수 있습니다.
  - `condition_text`: 증명문의 "조건을 만족하지 않는다" 문장에 들어갈 설명
- `m_values`: 깨는 쪽 게임에서 포인트마다 Lemma가 서브하는 m. 5개 이상 적습니다.
  - 3포인트 선승이라 5포인트까지 갈 수 있기 때문입니다.
- `max_serve` (선택): 막는 쪽 게임에서 서브할 수 있는 m의 최대값. 기본값은 8이고, 8 이하로 적습니다. (테스트가 확인)
- `examples`: 설명에 적은 예시 문자열. 테스트가 언어 조건과 맞는지 확인합니다.
  - `accept`와 `reject`를 모두 하나 이상 적습니다.
- `sample_receive`: 정규(문맥자유)가 아닌 언어에서 이기는 w의 예시. 화면에는 보내지 않고 테스트에서만 씁니다.
  - 지수에는 플레이어 입력처럼 정수, `m`, `+ - *`, 괄호만 쓸 수 있습니다.
- `auto_proof` (선택): 증명문(문맥자유는 경우별 정리 표)의 자동 생성 여부. 자동으로 만들 수 없는 언어는 `false`로 적습니다.

<br>

## 참고자료

이 프로젝트의 코드는 직접 작성했으며, 아래 자료의 아이디어와 설계를 참고했습니다.

- P. Linz, *An Introduction to Formal Languages and Automata*, 6th ed., Jones & Bartlett Learning, 2017\
 용어와 표기(λ, 펌핑 길이 m, w = xyz, w = uvxyz)\
 Pumping Lemma의 서술(정리 4.8, 8.1)\
 표준 튜링 머신의 정의와 순간 표현(정의 9.1~9.3)\
 튜링 머신 스테이지 tm-02·tm-03의 언어(예제 9.7, 9.8)\
 비결정적 푸시다운 오토마타의 정의와 순간 표현(정의 7.1, 7.2)\
 NPDA 스테이지의 언어와 정답 기계(npda-01은 예제 7.2에서 {a}를 뺀 aⁿbⁿ, npda-02는 예제 7.4, npda-03은 예제 7.5)

- **JFLAP** (Duke University), https://www.jflap.org \
 오토마타 시뮬레이터와 정규·문맥자유 Pumping Lemma 게임\
 게임 진행 흐름, 두 역할 구성, 언어별 m 범위, 문맥자유 게임의 경우(case) 분류 방식 참고\
 &nbsp;([문맥자유 Pumping Lemma 튜토리얼](https://www.jflap.org/tutorial/pumpinglemma/context_free/index.html))\
 Pumping Rally 스테이지 `pump-06` ~ `pump-08`, `cfl-06` ~ `cfl-09` (`pump-08`은 상수를 줄임)

- **The Pumping Game** (Edmund Weitz), https://weitz.de/pump : 정규 언어 Pumping Lemma 브라우저 게임
- **FSM Builder** (2024), https://arxiv.org/abs/2405.01717 : DFA·NFA 자동 채점과 반례 피드백 도구
- L. D'Antoni et al., "How Can Automatic Feedback Help Students Construct Automata?", *ACM TOCHI* 22(2), 2015 : 반례 피드백의 학습 효과

<br>

## 사용 라이브러리

| 라이브러리 | 용도 | 라이선스 |
|---|---|---|
| [Streamlit](https://github.com/streamlit/streamlit) | 웹 화면, 다이어그램 표시 | Apache-2.0 |
| [pandas](https://github.com/pandas-dev/pandas) | 전이표 편집, 자유 연습 결과 표, 경기 기록 표 | BSD-3-Clause |
| [pytest](https://github.com/pytest-dev/pytest) | 테스트 | MIT |

<br>

## 라이선스

[MIT License](LICENSE)
