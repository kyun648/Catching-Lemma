# 상한값 한눈에 보기

[README로 돌아가기](../README.md)

계산이 너무 오래 걸리거나 메모리를 많이 쓰지 않도록 둔 상한값입니다.
값은 각 파일의 상수 한 곳에만 있고, 화면의 안내 문장(예: 컴퓨터가 시험하는 i 목록)도 그 상수로 만듭니다.

값을 바꿀 때 함께 확인할 것:
- README 본문(기능 현황, 펌핑 게임 언어 추가하기)에도 같은 숫자가 적혀 있으니 함께 고칩니다.
- 오른쪽 열의 이유와 테스트를 같이 확인합니다.

위치는 `catching_lemma/` 폴더 기준입니다 (`app.py`는 저장소 맨 위).

## DFA·NFA

| 상한 | 값 | 위치 | 이유·확인하는 테스트 |
|---|---|---|---|
| NFA → DFA 변환 상태 수 | 2,000 | `engine/nfa.py` `MAX_DFA_STATES` | 부분집합 구성은 상태 수가 2ⁿ까지 늘 수 있음. 넘으면 채점하지 않고 안내 |
| 자유 연습 알파벳 | 한 글자 기호 6개 | `api.py` `PRACTICE_MAX_SYMBOLS` | 짧은 문자열 예시를 찾는 계산량 |
| 자유 연습 문자열 예시 | 5,000개 안에 전부 드는 길이까지 살펴봄 (기호 1~3개는 길이 6, 4·5개는 5, 6개는 4) | `api.py` `PRACTICE_SAMPLE_LENGTH`, `PRACTICE_SAMPLE_WORDS` | 같은 이유 |
| 자유 연습 실행 | 한 번에 20개, 하나에 50글자 | `app.py` `PRACTICE_MAX_WORDS`, `PRACTICE_MAX_WORD_LENGTH` | 화면 표 크기 |
| 불러오는 기계 파일 | 2만 글자, 상태 30개 | `api.py` `MAX_LOADED_MACHINE_CHARS`, `MAX_LOADED_STATES` | 전이표 화면 크기와 확인 시간 |

DFA·NFA의 상태 수와 전이표 크기, "문자열 직접 실행해보기"의 입력 길이에는 아직 상한이 없습니다.
각자 자기 PC에서 실행하는 것을 전제로 해서, 여러 사람이 동시에 접속하는 배포를 할 때 함께 정할 예정입니다.

## NPDA

| 상한 | 값 | 위치 | 이유·확인하는 테스트 |
|---|---|---|---|
| 스택 높이 | 입력 길이 × 3 + 12 | `engine/npda.py` `STACK_PER_SYMBOL`, `MAX_STACK_EXTRA` | λ 전이로 스택을 끝없이 쌓는 갈래를 끊음. 넘는 갈래는 버리고 거부로 봄 (한 글자에 기호를 3개까지 쌓는 설계는 잘리지 않음) |
| 실행 (화면) | 순간 표현 20,000개, 입력 100글자 | `engine/npda.py` `MAX_NPDA_CONFIGS`, `MAX_NPDA_WORD_LENGTH` | 넘으면 "판정하지 못함"으로 표시. 입력칸이 100글자까지만 받고 `api.run`도 더 긴 입력은 거부 |
| 채점 | 문자열 하나에 순간 표현 5,000개, 1,100개 안에 전부 드는 길이(최대 9)까지의 모든 문자열(빈 문자열 포함) | `engine/npda.py` `NPDA_CHECK_CONFIGS`, `NPDA_CHECK_WORDS`, `NPDA_CHECK_MAX_LENGTH` | 기호 2개는 길이 9, 3개는 6. 정답 기계는 확인 문자열마다 순간 표현 43개 이하. 제출한 기계에만 있는 글자가 섞인 문자열은 두 알파벳을 합친 기호 수로 정한 길이까지 더 확인 (`engine/finite_check.py`) |

## 튜링 머신

| 상한 | 값 | 위치 | 이유·확인하는 테스트 |
|---|---|---|---|
| 실행 (화면) | 2,000번 이동, 순간 표현은 앞쪽 200개 | `engine/tm.py` `MAX_TM_STEPS` | 멈추지 않는 기계가 있어서. 넘으면 "멈추지 않음"으로 표시 |
| 실행 입력 (화면) | 100글자 | `engine/tm.py` `MAX_TM_WORD_LENGTH` | 순간 표현 하나가 테이프 전체를 담아서 입력 길이 × 200개만큼 글자를 만듦. 입력칸이 이 길이까지만 받고, `api.run`도 더 긴 입력은 거부 (채점은 길이 8 이하라 영향 없음) |
| 채점 | 문자열 하나에 1,000번 이동, 1,100개 안에 전부 드는 길이(최대 8)까지의 모든 문자열 | `engine/tm.py` `TM_CHECK_STEPS`, `TM_CHECK_WORDS`, `TM_CHECK_MAX_LENGTH` | 기호 2개는 길이 8, 3개는 6. 정답 기계가 모든 확인 문자열에서 멈추는지 `tests/test_stages.py`가 확인. 제출한 기계에만 있는 글자가 섞인 문자열은 두 알파벳을 합친 기호 수로 정한 길이까지 더 확인 (`engine/finite_check.py`) |

## Pumping Rally

| 상한 | 값 | 위치 | 이유·확인하는 테스트 |
|---|---|---|---|
| 펌핑 판정 문자열 길이 | 200글자 | `engine/pumping_common.py` `MAX_WORD_LENGTH` | 큰 지수(`a^(m*m*m)` 등)로 판정이 느려지지 않게 |
| 리시브 w 길이 | 200 − 4m글자 | `engine/pumping_common.py` `max_receive_length` | i = 5로 펌핑해도 판정 상한(200)을 넘지 않게 |
| w 템플릿 입력 | 100글자 | `engine/pumping_common.py` `MAX_TEMPLATE_LENGTH` | 입력 하나로 계산기가 오래 돌지 않게 |
| 스매시 i | 0, 2, 3, 4, 5 | `engine/pumping_common.py` `SMASH_VALUES` | 컴퓨터가 시험하는 i. 막았다는 판정은 이 범위 안의 확인 |
| api가 받는 m (정규) | 20 | `api.py` `MAX_PUMPING_LENGTH` | 리시브 길이 상한(200 − 4m)이 충분히 남도록 |
| api가 받는 m (문맥자유) | 스테이지마다 max(`max_serve`, `m_values`) | `api.py` `cfl_max_m` | 문맥자유 분할 수는 \|w\| × m³에 비례 (m = 20이면 15초) |
| 막는 쪽 서브 m | 기본 8, 스테이지 JSON `max_serve`로 낮춤 | `stages.py` `MAX_SERVE` | 컴퓨터의 리시브 계산 시간 |
| 정규 컴퓨터 리시브 후보 | 길이 m ~ 2m + 3, `max_serve`에서 300개 이하 | `engine/pumping.py` `MAX_RECEIVE_CANDIDATES` | `tests/test_pumping_stages.py`가 스테이지마다 확인 |
| 문맥자유 컴퓨터 리시브 계산량 | 길이 m ~ 3m + 3, `max_serve`에서 Σ(후보마다 분할 수) 40만 이하 | `engine/cfl_pumping.py` `MAX_CFL_RECEIVE_WORK` | 첫 리시브 1~2초. `tests/test_cfl_stages.py`가 확인 |
| 경우별 정리 표의 최소 m | 3 | `engine/cfl_pumping.py` `MIN_CASE_REPORT_M` | m = 1, 2에서는 v = ab, y = b처럼 이웃한 두 블록에 걸치는 경우가 나타나지 않아 경우 목록이 불완전해짐 |
| 문맥자유 분석 표 행 수 | 300 | `api.py` `CFL_ANALYSIS_ROWS` | 전체 분할은 2만 개가 넘을 수 있어 화면에 보내는 양을 제한 |
| 캐시 | 리시브 점수 128(정규·문맥자유 각각) / 문맥자유 분할 분석 8 / 경우별 정리 표 16 | `api.py` (`lru_cache`, `CFL_SPLIT_CACHE_SIZE`, `CFL_CASE_REPORT_CACHE_SIZE`) | 분할 분석 하나가 최대 약 3.4MB라 작게 둠 |
