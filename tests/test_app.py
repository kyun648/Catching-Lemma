"""화면(catching_lemma/app.py) 동작 검사. Streamlit AppTest로 브라우저 없이 화면을 실행하고 버튼·입력을 조작한다.

DFA·NFA 장은 채점까지, Pumping Rally 장의 두 게임(정규·문맥자유)은 두 역할로 경기가 끝날 때까지 진행한다.
경기 결과가 매번 같도록, 이기는 수가 정해진 스테이지와 수만 고른다
(컴퓨터의 실수는 무작위지만, 아래 수는 컴퓨터가 어떻게 두든 결과가 같다).
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from catching_lemma import api
from catching_lemma import app  # 화면 모듈. 직접 실행할 때만 main()을 부르므로 가져와도 화면이 실행되지 않는다

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "app.py")  # 저장소에서 실행하는 입구 (catching_lemma.app.main을 부름)
PACKAGE_APP = str(ROOT / "catching_lemma" / "app.py")  # 설치한 catching-lemma 명령이 실행하는 파일
BREAK = "깨는 쪽 (Lemma에 반박)"
DEFEND = "막는 쪽 (Lemma 편)"
MAX_POINTS = 5  # 3포인트 선승이라 경기는 길어야 5포인트


def open_chapter(chapter: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    at.sidebar.radio[0].set_value(chapter).run()
    assert not at.exception, at.exception
    return at


def open_stage(chapter: str, stage_id: str) -> AppTest:
    """장을 열고 사이드바에서 스테이지를 고른다. 스테이지를 고르기 전에는 장의 규칙만 보인다."""
    at = open_chapter(chapter)
    at.sidebar.selectbox[0].set_value(stage_id).run()
    assert not at.exception, at.exception
    return at


PUMPING_CHAPTER = "5. Pumping Rally"
KINDS = {"pumping": "정규 펌핑 게임 (w = xyz)", "cfl_pumping": "문맥자유 펌핑 게임 (w = uvxyz)"}  # catching_lemma/app.py의 KINDS


def open_game(kind: str, stage_id: str, role: str) -> AppTest:
    """Pumping Rally 장을 열고 사이드바에서 게임 종류, 스테이지, 역할을 고른다."""
    at = open_chapter(PUMPING_CHAPTER)
    at.radio(key="pumping-kind").set_value(KINDS[kind]).run()
    assert not at.exception, at.exception
    # 선택 상자의 선택지는 스테이지 id다 (화면에는 format_func로 'id · 제목'이 보인다).
    at.sidebar.selectbox[0].set_value(stage_id).run()
    at.radio(key="pumping-role").set_value(role).run()
    assert not at.exception, at.exception
    return at


def messages(at: AppTest) -> list[str]:
    return [m.value for m in list(at.success) + list(at.error) + list(at.info) + list(at.warning)]


def button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def finished(at: AppTest) -> bool:
    return any(b.label == "다시 하기" for b in at.button)


def play_break(at: AppTest, template: str, smash_i: int) -> list[str]:
    for _ in range(MAX_POINTS):
        at.text_input[0].set_value(template)
        button(at, "리시브").click().run()
        assert not at.exception, at.exception
        next(r for r in at.radio if r.label.startswith("4구")).set_value(smash_i)
        button(at, "스매시").click().run()
        assert not at.exception, at.exception
        if finished(at):
            return messages(at)
        button(at, "다음 포인트").click().run()
    raise AssertionError("경기가 끝나지 않았어요")


def play_defend(at: AppTest, stage_id: str, m: int, guard) -> list[str]:
    """guard(at, word)가 수비 슬라이더를 맞춘다."""
    for _ in range(MAX_POINTS):
        at.number_input[0].set_value(m)
        button(at, "서브").click().run()
        assert not at.exception, at.exception
        guard(at, at.session_state[f"{stage_id}-defend-game"]["word"])
        button(at, "수비").click().run()
        assert not at.exception, at.exception
        if finished(at):
            return messages(at)
        button(at, "다음 포인트").click().run()
    raise AssertionError("경기가 끝나지 않았어요")


# ---------- 시작과 설계 장 ----------


def test_app_starts_with_five_chapters():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    assert at.sidebar.radio[0].options == ["1. DFA", "2. NFA", "3. NPDA", "4. 튜링 머신", PUMPING_CHAPTER]


def test_installed_entry_runs_the_same_screen():
    """설치한 catching-lemma 명령이 실행하는 catching_lemma/app.py도 저장소 입구(app.py)와 같은 첫 화면을 띄운다."""
    screens = []
    for path in (APP, PACKAGE_APP):
        at = AppTest.from_file(path, default_timeout=60)
        at.run()
        assert not at.exception, at.exception
        screens.append((
            at.sidebar.radio[0].options,
            [m.value for m in at.title], [m.value for m in at.caption], [m.value for m in at.markdown], [m.value for m in at.info],
        ))
    assert screens[0] == screens[1]


@pytest.mark.parametrize("stage_id, first_counterexample", [("tm-01", "b"), ("tm-02", "ab"), ("tm-03", "abc")])
def test_tm_chapter_grades_and_runs(stage_id, first_counterexample):
    """튜링 머신 장: 기본 입력(상태 q0, q1, 전이 없음)은 아무것도 받아들이지 않으므로, 가장 짧은 받아들일 문자열이 반례다.
    반례가 나오면 '문자열 직접 실행해보기'에 그 문자열이 채워지고 실행 결과(멈춤)가 보인다."""
    at = open_chapter("4. 튜링 머신")
    at.sidebar.selectbox[0].set_value(stage_id).run()
    assert not at.exception, at.exception
    button(at, "채점하기").click().run()
    assert not at.exception, at.exception
    texts = messages(at)
    assert any(f"반례: `{first_counterexample}`" in t and "받아들여야" in t for t in texts)
    assert any("거부 (종료 상태가 아닌 곳에서 멈춤)" in m.value for m in at.markdown)


def test_tm_extra_tape_symbol_underscore_is_the_blank():
    """추가 테이프 기호에 _를 적어도 □가 하나 더 생기지 않는다 (_는 빈칸을 키보드로 적는 기호)."""
    at = open_stage("4. 튜링 머신", "tm-01")
    tape_input = next(t for t in at.text_input if t.label.startswith("추가 테이프 기호"))
    tape_input.set_value("x, _").run()
    assert not at.exception, at.exception
    # _가 테이프 기호로 들어가면 검증이 "'_'는 빈칸 …" 오류를 낸다. 걸러졌으면 오류가 없다
    assert not any("빈칸 □을 키보드로 적는 기호" in t for t in messages(at)), messages(at)


def test_tm_rules_highlight_underscore_for_blank():
    """튜링 머신 규칙은 □를 _로 적는 법을 굵은 글씨의 따로 된 줄로 알려준다 (키보드로 □를 적기 어려워서)."""
    at = open_chapter("4. 튜링 머신")
    rules = next(e for e in at.expander if e.label.startswith("튜링 머신 규칙"))
    text = " ".join(m.value for m in rules.markdown)
    assert f"- **빈칸 {api.BLANK}은 키보드의 `_`(밑줄)로 적으면 돼요.**" in text


def test_tm_run_input_is_capped():
    """직접 실행 입력칸은 MAX_TM_WORD_LENGTH글자까지만 받는다. 더 긴 값은 Streamlit이 잘라서, api.run의 ValueError에 닿지 않는다."""
    at = open_stage("4. 튜링 머신", "tm-01")

    def word_input():
        return next(t for t in at.text_input if t.label.startswith("입력 문자열"))

    assert word_input().max_chars == api.MAX_TM_WORD_LENGTH
    word_input().set_value("a" * (api.MAX_TM_WORD_LENGTH + 1)).run()
    assert not at.exception, at.exception
    assert len(word_input().value) == api.MAX_TM_WORD_LENGTH
    assert any("거부 (종료 상태가 아닌 곳에서 멈춤)" in m.value for m in at.markdown)  # 잘린 입력으로 실행됨


CHAPTER_RULES = {"1. DFA": "DFA 규칙", "2. NFA": "NFA 규칙", "3. NPDA": "NPDA 규칙", "4. 튜링 머신": "튜링 머신 규칙",
                 PUMPING_CHAPTER: "공통 규칙"}


@pytest.mark.parametrize("chapter", list(CHAPTER_RULES))
def test_chapter_shows_rules_until_a_stage_is_picked(chapter):
    """장을 열면 규칙만 펼쳐져 있고 스테이지는 고르기 전까지 보이지 않는다. 고르면 규칙은 접히고 스테이지가 나온다."""
    at = open_chapter(chapter)
    rules = next(e for e in at.expander if e.label.startswith(CHAPTER_RULES[chapter]))
    assert rules.proto.expanded
    assert at.sidebar.selectbox[0].value is None
    assert any("스테이지를 고르면" in t for t in messages(at))
    assert not any(b.label in ("채점하기", "리시브") for b in at.button) and not at.subheader
    at.sidebar.selectbox[0].set_value(at.sidebar.selectbox[0].options[0]).run()
    assert not at.exception, at.exception
    rules = next(e for e in at.expander if e.label.startswith(CHAPTER_RULES[chapter]))
    assert not rules.proto.expanded
    assert at.subheader


def test_picked_stage_survives_switching_chapters():
    """다른 장에 다녀와도 고른 스테이지가 그대로다 (선택 상자 값은 Streamlit이 지우지만 따로 기억해 둔다)."""
    at = open_stage("1. DFA", "dfa-03")
    at.sidebar.radio[0].set_value("4. 튜링 머신").run()
    at.sidebar.radio[0].set_value("1. DFA").run()
    assert not at.exception, at.exception
    assert at.sidebar.selectbox[0].value == "dfa-03"


def test_lemma_serve_rises_but_varies():
    """Lemma의 m은 포인트마다 한 칸씩 올라가는 창(3칸) 안에서 무작위다. m_values 밖의 m은 나오지 않는다."""
    values = [3, 4, 5, 6, 7]
    for point, window in [(0, {3, 4, 5}), (1, {4, 5, 6}), (2, {5, 6, 7}), (3, {6, 7}), (4, {7}), (9, {7})]:
        assert {app.lemma_serve(values, point) for _ in range(200)} == window


def test_rally_table_image_differs_on_every_render():
    """탁구대 그림은 렌더링마다 번호가 달라서, 내용이 같아도 브라우저가 지난 그림(애니메이션이 끝난)을 재사용하지 않는다."""
    game = app.new_game("break", "pumping")
    assert app.table_svg(game, render_id=1) != app.table_svg(game, render_id=2)


@pytest.mark.parametrize("stage_id, first_counterexample", [("npda-01", ""), ("npda-02", ""), ("npda-03", "aa")])
def test_npda_chapter_grades_and_runs(stage_id, first_counterexample):
    """NPDA 장: 기본 입력(상태 q0, q1, 전이 없음)은 아무것도 받아들이지 않으므로, 가장 짧은 받아들일 문자열이 반례다.
    반례가 나오면 '문자열 직접 실행해보기'에 그 문자열이 채워지고 거부 결과가 보인다."""
    at = open_stage("3. NPDA", stage_id)
    button(at, "채점하기").click().run()
    assert not at.exception, at.exception
    shown = "λ (빈 문자열)" if first_counterexample == "" else f"`{first_counterexample}`"
    assert any(f"반례: {shown}" in t and "받아들여야" in t for t in messages(at)), messages(at)
    assert any("**거부**" in m.value for m in at.markdown)


NPDA_ANBN_ROWS = [["q0", "a", "z", "q0", "1z"], ["q0", "a", "1", "q0", "11"], ["q0", "b", "1", "q1", ""],
                  ["q1", "b", "1", "q1", ""], ["q0", "λ", "z", "q2", "z"], ["q1", "λ", "z", "q2", "z"]]


def open_npda_with_rows(rows) -> AppTest:
    """npda-01을 열고 전이 목록을 채운다. AppTest는 표를 직접 편집할 수 없어서, 앱이 기억해 두는 줄('{key}-rows')로 넣는다.
    상태를 바꾸면 표가 새로 만들어지면서 이 줄로 채워진다 (상태를 바꿔도 전이가 사라지지 않게 하는 것과 같은 경로)."""
    at = open_stage("3. NPDA", "npda-01")
    at.session_state["npda-01-rows"] = rows
    at.text_input[0].set_value("q0, q1, q2").run()  # 상태가 바뀌어 표가 새로 만들어진다
    at.text_input[1].set_value("1").run()  # 추가 스택 기호
    at.multiselect[0].set_value(["q2"]).run()
    assert not at.exception, at.exception
    return at


def test_npda_rules_survive_state_changes_and_grade():
    at = open_npda_with_rows(NPDA_ANBN_ROWS)
    button(at, "채점하기").click().run()
    assert any("정답이에요. 상태 3개" in t for t in messages(at)), messages(at)


def test_npda_remembered_rules_are_forgotten_after_leaving_the_stage():
    at = open_npda_with_rows(NPDA_ANBN_ROWS)
    at.sidebar.selectbox[0].set_value("npda-02").run()
    at.sidebar.selectbox[0].set_value("npda-01").run()
    assert not at.exception, at.exception
    assert at.text_input[0].value == "q0, q1"
    assert "npda-01-rows" not in at.session_state or not any(any(r) for r in at.session_state["npda-01-rows"])


def test_npda_counterexample_mentions_stack_height_cut():
    """빈 문자열을 받아들이려면 스택을 13칸 쌓아야 하는 기계: 반례 아래에 스택 높이 상한 안내가 붙는다."""
    at = open_npda_with_rows([["q0", "λ", "z", "q2", "1" * 13 + "z"]])
    button(at, "채점하기").click().run()
    assert not at.exception, at.exception
    assert any("반례: λ (빈 문자열)" in t for t in messages(at)), messages(at)
    assert any("스택이 12(입력 길이 × 3 + 12)보다 높아지는 갈래는 살펴보지 않았어요" in c.value for c in at.caption)


def test_npda_row_errors_block_grading():
    at = open_npda_with_rows([["q0", "a", "", "q0", "1z"]])
    assert any("1번째 줄" in t for t in messages(at))
    button(at, "채점하기").click().run()
    assert any("위의 오류를 먼저 고쳐주세요" in t for t in messages(at))


def test_npda_run_input_is_capped():
    """NPDA 직접 실행 입력칸도 MAX_NPDA_WORD_LENGTH글자까지만 받는다."""
    at = open_stage("3. NPDA", "npda-01")
    word_input = next(t for t in at.text_input if t.label.startswith("입력 문자열"))
    assert word_input.max_chars == api.MAX_NPDA_WORD_LENGTH


def test_pumping_chapter_shows_common_rules_then_kind_rules():
    """Pumping Rally 장: 공통 규칙이 먼저 나오고, 고른 게임의 규칙과 스테이지가 그 아래에 바뀌어 나온다."""
    at = open_chapter(PUMPING_CHAPTER)
    assert at.expander[0].label.startswith("공통 규칙")
    for kind, prefix, other in [("pumping", "pump-", "w = uvxyz"), ("cfl_pumping", "cfl-", "w = xyz$")]:
        at.radio(key="pumping-kind").set_value(KINDS[kind]).run()
        assert not at.exception, at.exception
        assert all(o.startswith(prefix) for o in at.sidebar.selectbox[0].options)
        kind_rules = [m.value for m in at.markdown if m.value.strip().startswith("**" + KINDS[kind].split(" (")[0])]
        assert len(kind_rules) == 1 and other not in kind_rules[0]


@pytest.mark.parametrize("chapter", ["1. DFA", "2. NFA"])
def test_design_chapter_grades_default_machine(chapter):
    """기본 입력(상태 q0, q1, 전이 없음)을 채점하면 오류 없이 결과(정답 또는 반례)가 나온다."""
    at = open_stage(chapter, "dfa-01" if chapter == "1. DFA" else "nfa-01")
    button(at, "채점하기").click().run()
    assert not at.exception, at.exception
    assert any("반례" in t or "정답" in t for t in messages(at))


DESIGN_STAGES = [(chapter, st["id"]) for chapter, key in [("1. DFA", "dfa"), ("2. NFA", "nfa")]
                 for st in api.list_stages(key)]


@pytest.mark.parametrize("chapter, stage_id", DESIGN_STAGES)
def test_every_design_stage_opens_and_grades(chapter, stage_id):
    """모든 DFA·NFA 스테이지(알파벳이 0, 1인 dfa-05 포함)가 열리고, 기본 입력을 채점하면 반례가 나온다."""
    at = open_chapter(chapter)
    at.sidebar.selectbox[0].set_value(stage_id).run()
    assert not at.exception, at.exception
    button(at, "채점하기").click().run()
    assert not at.exception, at.exception
    assert any("반례" in t for t in messages(at))  # 기본 입력(전이 없음)은 어느 스테이지의 정답도 아니다


EVEN_A = {"type": "dfa", "states": ["even", "odd"], "alphabet": ["a", "b"], "start": "even", "accept": ["even"],
          "transitions": {"even": {"a": "odd", "b": "even"}, "odd": {"a": "even", "b": "odd"}}}


def test_loaded_machine_fills_editor_and_grades_correct():
    """불러온 기계(업로드 파일을 api.load_machine으로 확인한 결과)가 상태·시작·종료·전이표에 그대로 들어가서 채점된다.

    AppTest는 파일 업로드를 흉내 낼 수 없어서, 업로드가 확인을 마친 뒤 넣어두는 '{key}-pending' 값으로 시험한다.
    """
    at = open_chapter("1. DFA")
    at.sidebar.selectbox[0].set_value("dfa-02").run()
    loaded = api.load_machine(api.machine_json(EVEN_A), "dfa", ["a", "b"])
    assert loaded["ok"]
    at.session_state["dfa-02-pending"] = loaded["machine"]
    at.run()
    assert not at.exception, at.exception
    assert at.text_input[0].value == "even, odd"
    button(at, "채점하기").click().run()
    assert any("정답이에요" in t for t in messages(at))


def test_loaded_machine_without_start_leaves_start_empty():
    """시작 상태가 비어 있는 파일을 불러오면 시작 상태를 고르지 않은 채로 두고 '시작 상태를 정해주세요'를 보여준다.

    첫 상태를 대신 고르면, 그대로 저장했을 때 파일에 없던 시작 상태가 들어간다.
    """
    at = open_chapter("1. DFA")
    at.sidebar.selectbox[0].set_value("dfa-02").run()
    loaded = api.load_machine(api.machine_json({**EVEN_A, "start": ""}), "dfa", ["a", "b"])
    assert loaded["ok"]
    at.session_state["dfa-02-pending"] = loaded["machine"]
    at.run()
    assert not at.exception, at.exception
    assert at.selectbox(key="dfa-02-start-2-1").value is None
    assert any("시작 상태를 정해주세요" in t for t in messages(at))
    at.selectbox(key="dfa-02-start-2-1").set_value("even").run()  # 사용자가 고르면 그 값을 쓴다
    button(at, "채점하기").click().run()
    assert any("정답이에요" in t for t in messages(at))


def run_trace(at: AppTest, key: str, word: str) -> str:
    """DFA·NFA 장의 '문자열 직접 실행해보기'에 word를 넣고 실행 과정 캡션을 돌려준다."""
    at.text_input(key=f"{key}-try").set_value(word).run()
    assert not at.exception, at.exception
    return next(c.value for c in at.caption if c.value.startswith(("지나간 상태", "활성 상태")))


def test_dfa_transitions_survive_changing_states():
    """상태를 더하거나 빼도, 지금도 있는 상태의 전이는 남는다. 없어진 상태를 가리키던 칸만 비워진다.

    상태 목록이 바뀌면 전이표 위젯은 새로 만들어지지만, 기억해 둔 칸('{key}-cells')으로 다시 채운다.
    AppTest는 전이표를 편집할 수 없어서, 편집한 뒤에 기억되는 값을 넣어서 시험한다.
    """
    at = open_stage("1. DFA", "dfa-02")
    at.session_state["dfa-02-cells"] = {("q0", "a"): "q1", ("q1", "a"): "q0", ("q0", "b"): "q0", ("q1", "b"): "q1"}
    at.text_input[0].set_value("q0, q1, q2").run()  # 상태 하나 더하기
    assert run_trace(at, "dfa-02", "ab") == "지나간 상태: q0 → q1 → q1"
    at.text_input[0].set_value("q0, q2").run()  # q1 빼기: q1로 가던 칸은 비워진다
    assert run_trace(at, "dfa-02", "ab") == "지나간 상태: q0 → (전이 없음)"
    assert run_trace(at, "dfa-02", "b") == "지나간 상태: q0 → q0"


def test_nfa_transitions_survive_changing_states():
    """NFA 칸에 적은 도착 상태도 남고, 없어진 상태만 빠진다."""
    at = open_stage("2. NFA", "nfa-01")
    at.session_state["nfa-01-cells"] = {("q0", "a"): "q0, q1"}
    at.text_input[0].set_value("q0, q1, q2").run()
    assert run_trace(at, "nfa-01", "a") == "활성 상태: {q0} → {q0,q1}"
    at.text_input[0].set_value("q0, q2").run()
    assert run_trace(at, "nfa-01", "a") == "활성 상태: {q0} → {q0}"


def test_tm_transitions_survive_adding_a_tape_symbol():
    """튜링 머신에서 추가 테이프 기호를 적어도 이미 채운 칸이 남는다 (기호가 바뀌면 전이표가 새로 만들어진다)."""
    at = open_stage("4. 튜링 머신", "tm-01")
    at.session_state["tm-01-cells"] = {("q0", "a"): "q1, x, R"}
    next(t for t in at.text_input if t.label.startswith("추가 테이프 기호")).set_value("x").run()
    assert not at.exception, at.exception
    next(t for t in at.text_input if t.label.startswith("입력 문자열")).set_value("a").run()
    assert any("x [q1]" in c.value for c in at.code), [c.value for c in at.code]


def test_practice_transitions_survive_changing_the_alphabet():
    """자유 연습에서 알파벳을 바꿔도 남아 있는 기호의 칸은 그대로다."""
    at = open_chapter("1. DFA")
    at.sidebar.radio[1].set_value("자유 연습").run()
    at.session_state["dfa-free-cells"] = {("q0", "a"): "q1", ("q0", "b"): "q0"}
    at.text_input(key="dfa-free-alphabet").set_value("a, c").run()
    assert not at.exception, at.exception
    table = results_table(at).set_index("문자열")
    assert table.loc["ab", "과정"] == "알파벳에 없는 글자: b"
    at.text_area[0].set_value("a\nca").run()
    table = results_table(at).set_index("문자열")
    assert table.loc["a", "과정"] == "지나간 상태: q0 → q1"
    assert table.loc["ca", "과정"] == "지나간 상태: q0 → (전이 없음)"  # b 칸은 사라지고 c 칸은 비어 있다


def test_state_names_are_not_read_as_markdown_in_traces():
    """상태 이름의 *, ` 같은 글자가 실행 과정 캡션과 자유 연습 표에서 서식으로 바뀌지 않게 이스케이프한다."""
    at = open_stage("1. DFA", "dfa-02")
    at.text_input[0].set_value("s*1, s*2").run()
    assert run_trace(at, "dfa-02", "a") == "지나간 상태: s\\*1 → (전이 없음)"
    at = open_chapter("2. NFA")
    at.sidebar.radio[1].set_value("자유 연습").run()
    at.text_input(key="nfa-free-states").set_value("s*1, `q`").run()
    assert results_table(at).set_index("문자열").loc["ab", "과정"] == "활성 상태: {s\\*1} → ∅ → ∅"


def test_design_run_box_warns_about_unknown_letters():
    """DFA·NFA의 직접 실행도 튜링 머신·NPDA처럼 입력 기호가 아닌 글자를 알려주고 실행하지 않는다."""
    for chapter, key in (("1. DFA", "dfa-02"), ("2. NFA", "nfa-01")):
        at = open_stage(chapter, key)
        at.text_input(key=f"{key}-try").set_value("abz").run()
        assert not at.exception, at.exception
        assert any("입력 기호(a, b)가 아닌 글자가 있어요: z" in w.value for w in at.warning), [w.value for w in at.warning]
        assert not any(c.value.startswith(("지나간 상태", "활성 상태")) for c in at.caption)


def test_loaded_machine_is_forgotten_after_leaving_the_stage():
    """다른 스테이지에 다녀오면 입력칸이 기본값으로 돌아가므로, 예전에 불러온 기계도 다시 채워지면 안 된다.

    상태 이름이 기본값과 같은 q0, q1인 기계로 시험한다 (되살아나기 가장 쉬운 경우).
    """
    at = open_chapter("1. DFA")

    def pick(stage_id):
        at.sidebar.selectbox[0].set_value(stage_id).run()

    pick("dfa-02")
    q0q1 = {**EVEN_A, "states": ["q0", "q1"], "start": "q0", "accept": ["q0"],
            "transitions": {"q0": {"a": "q1", "b": "q0"}, "q1": {"a": "q0", "b": "q1"}}}
    at.session_state["dfa-02-pending"] = api.load_machine(api.machine_json(q0q1), "dfa", ["a", "b"])["machine"]
    at.run()
    assert at.multiselect[0].value == ["q0"]  # 불러온 직후에는 채워짐
    pick("dfa-01")
    pick("dfa-02")
    assert not at.exception, at.exception
    assert at.text_input[0].value == "q0, q1" and at.multiselect[0].value == []
    button(at, "채점하기").click().run()
    assert any("반례" in t for t in messages(at))  # 빈 편집기로 채점됨


def test_loaded_machine_sets_practice_alphabet():
    """자유 연습에서 불러오면 알파벳 입력칸도 파일의 알파벳으로 바뀐다."""
    at = open_chapter("2. NFA")
    at.sidebar.radio[1].set_value("자유 연습").run()
    machine = {"type": "nfa", "states": ["p", "q"], "alphabet": ["0", "1"], "start": "p", "accept": ["q"],
               "transitions": {"p": {"0": ["p"], "1": ["p", "q"]}}}
    loaded = api.load_machine(api.machine_json(machine), "nfa")
    assert loaded["ok"]
    at.session_state["nfa-free-pending"] = loaded["machine"]
    at.run()
    assert not at.exception, at.exception
    assert at.text_input[0].value == "0, 1"
    assert at.text_input[1].value == "p, q"
    assert any("받아들이는 문자열: `1`" in m.value for m in at.markdown)  # 1로 끝나는 문자열을 받는 기계가 그대로 들어감


def results_table(at: AppTest):
    """자유 연습의 실행 결과 표 (긴 과정도 줄바꿈되도록 st.table로 그리고, 문자열을 행 이름으로 쓴다)."""
    if not at.table:
        return None
    table = at.table[0].value
    return table.reset_index() if table.index.name == "문자열" else table


@pytest.mark.parametrize("chapter", ["1. DFA", "2. NFA"])
def test_practice_mode_runs_words_and_checks_alphabet(chapter):
    """자유 연습: 기본 입력(상태 q0, q1, 전이 없음)으로 문자열 목록을 실행하고, 잘못된 알파벳은 막는다."""
    at = open_chapter(chapter)
    at.sidebar.radio[1].set_value("자유 연습").run()
    assert not at.exception, at.exception
    table = results_table(at)
    assert list(table["문자열"]) == ["λ", "ab", "ba"]
    assert set(table["결과"]) == {"거부"}  # 종료 상태가 없으니 모두 거부
    assert any("받아들이는 문자열: (없음)" in m.value for m in at.markdown)

    at.text_area[0].set_value("ab\nac\n" + "a" * 60 + "\na b").run()
    table = results_table(at)
    assert list(table["결과"]) == ["거부", "실행 안 함", "실행 안 함", "실행 안 함"]
    assert table["과정"].iloc[3] == "알파벳에 없는 글자: (빈칸)"

    at.text_input[0].set_value("ab, c").run()
    assert not at.exception, at.exception
    assert any("한 글자" in m for m in messages(at))
    assert results_table(at) is None


# ---------- 정규 펌핑 게임 ----------


def test_regular_break_wins_with_anbn():
    # aⁿbⁿ에 a^m b^m, i = 0: Lemma가 어떤 분할로 막아도 뚫리므로 언제나 3 : 0
    at = open_game("pumping", "pump-01", BREAK)
    texts = play_break(at, "a^m b^m", 0)
    assert any("스테이지 클리어" in t for t in texts)
    assert any("정규 언어가 아니에요" in t for t in texts)
    assert any("기록지 → 증명문" in m.value for m in at.markdown)
    assert len(at.get("download_button")) == 1  # 경기 기록 내려받기 (내용은 test_api의 pumping_game_record 테스트가 확인)


def test_regular_defend_wins_on_even_a():
    # (aa)*에서 y = aa: 펌핑해도 a의 개수가 짝수로 남아서 언제나 막는다
    at = open_game("pumping", "pump-03", DEFEND)
    texts = play_defend(at, "pump-03", 3, lambda at, word: at.slider[0].set_value((0, 2)).run())
    assert any("Lemma를 지켰어요" in t for t in texts)
    assert any("정규 언어예요" in t for t in texts)


# ---------- 문맥자유 펌핑 게임 ----------


def test_cfl_break_wins_with_anbncn_and_shows_case_report():
    # aⁿbⁿcⁿ에 a^m b^m c^m, i = 0: 모든 경우가 i = 0으로 뚫린다
    at = open_game("cfl_pumping", "cfl-01", BREAK)
    texts = play_break(at, "a^m b^m c^m", 0)
    assert any("스테이지 클리어" in t for t in texts)
    assert any("문맥자유 언어가 아니에요" in t for t in texts)
    assert any("기록지 → 경우별 정리" in m.value for m in at.markdown)


def straddle_ab(at: AppTest, word: str) -> None:
    """v = 마지막 a, y = 첫 b (슬라이더 ①로 vxy, ②로 그 안의 x를 빈 문자열로)."""
    k = word.index("b")
    at.slider[0].set_value((k - 1, k + 1)).run()
    at.slider[1].set_value((k, k)).run()


def test_cfl_defend_wins_on_anbn():
    # aⁿbⁿ은 문맥자유 언어: v = a, y = b로 두면 컴퓨터가 어떤 w를 보내도 막는다
    at = open_game("cfl_pumping", "cfl-04", DEFEND)
    texts = play_defend(at, "cfl-04", 4, straddle_ab)
    assert any("Lemma를 지켰어요" in t for t in texts)
    assert any("문맥자유 언어예요" in t for t in texts)


# ---------- 경기 끝 안내 문구 ----------


@pytest.mark.parametrize(
    "kind, stage_id, template, made, missing",
    [
        # 증명문을 만들 수 있는 리시브 / 없는 리시브 (지수가 m의 일차식이 아님)
        ("pumping", "pump-01", "a^m b^m", "증명문이에요", "자동으로 쓸 수 없어요"),
        ("pumping", "pump-01", "a^(m*m) b^(m*m)", "자동으로 쓸 수 없어요", "증명문이에요"),
        # 정리 표를 만들 수 있는 리시브 / 없는 리시브 (m에 따라 늘지 않는 블록)
        ("cfl_pumping", "cfl-01", "a^m b^m c^m", "정리 표예요", "만들 수 없어요"),
        ("cfl_pumping", "cfl-01", "a^7 b^7 c^7", "만들 수 없어요", "정리 표예요"),
    ],
)
def test_break_win_message_matches_whether_proof_was_made(kind, stage_id, template, made, missing):
    """이긴 뒤 안내 줄('아래는 … 증명문/정리 표예요')과 아래 상자의 내용이 서로 어긋나지 않는다."""
    at = open_game(kind, stage_id, BREAK)
    texts = play_break(at, template, 0)
    assert any("스테이지 클리어" in t for t in texts)
    assert any("가 아니에요" in t for t in texts)
    assert any(made in t for t in texts)
    assert not any(missing in t for t in texts)


# ---------- 설계 장 공통 화면: 스테이지 머리말, 채점 결과, 직접 실행, 오류 표시 ----------
#
# 튜링 머신·NPDA 장의 채점 결과와 직접 실행 화면을 글자 그대로 확인한다 (두 장이 같은 화면 함수를 나눠 쓰므로).
# AppTest는 최소 지원 버전(1.61)에서 표 편집기(st.data_editor)를 조작할 수 없어서, 편집기 함수(build_tm, build_npda)를
# 정해 둔 기계를 돌려주는 함수로 잠시 바꿔서 장을 실행한다. session_state["machine"]으로 기계를 고른다.

TM_STAGE = api.list_stages("tm")[0]  # tm-01, 알파벳 a, b
NPDA_STAGE = api.list_stages("npda")[0]  # npda-01, 알파벳 a, b


def reference_machine(stage_id: str) -> dict:
    from catching_lemma.stages import load_stages
    return next(s for s in load_stages() if s.id == stage_id).reference.to_dict()


def editor_stub_app(chapter: str, builder: str, machines: dict, stage_id: str) -> AppTest:
    """machines: {이름: (기계, 편집기 오류 목록)}. 처음에는 "a" 기계를 쓴다."""
    def script(chapter, builder, machines):
        import streamlit as st

        from catching_lemma import app as screen
        original = getattr(screen, builder)
        name = st.session_state.get("machine", "a")
        setattr(screen, builder, lambda stage, key: (machines[name][0], list(machines[name][1])))
        try:
            getattr(screen, chapter)()
        finally:
            setattr(screen, builder, original)

    at = AppTest.from_function(script, args=(chapter, builder, machines), default_timeout=60)
    at.run()
    at.sidebar.selectbox[0].set_value(stage_id).run()
    assert not at.exception, at.exception
    return at


def run_input(at: AppTest):
    return next(t for t in at.text_input if t.label.startswith("입력 문자열"))


def run_expander(at: AppTest):
    return next(e for e in at.expander if e.label == "문자열 직접 실행해보기")


TM_EMPTY = {"type": "tm", "states": ["q0", "q1"], "alphabet": ["a", "b"], "tape_alphabet": ["a", "b", "□"],
            "start": "q0", "accept": [], "transitions": {}}
TM_RUNAWAY = dict(TM_EMPTY, transitions={"q0": {s: ["q0", s, "R"] for s in ("a", "b", "□")}})  # 오른쪽으로 끝없이


def tm_app(**extra) -> AppTest:
    machines = {"a": (TM_EMPTY, []), "correct": (reference_machine("tm-01"), []), "runaway": (TM_RUNAWAY, []),
                "broken": (TM_EMPTY, ["δ(q0, a) — 'q0, x' 형식이 아니에요 (*예시*)"]), **extra}
    return editor_stub_app("tm_chapter", "build_tm", machines, "tm-01")


def test_design_stage_header_shows_title_description_and_hint():
    at = tm_app()
    assert [s.value for s in at.subheader] == [TM_STAGE["title"]]
    assert TM_STAGE["description"] in [m.value for m in at.markdown]
    hint = next(e for e in at.expander if e.label == "힌트")
    assert [m.value for m in hint.markdown] == [TM_STAGE["hint"]]


def test_tm_correct_result_and_checked_range():
    at = tm_app()
    at.session_state["machine"] = "correct"
    button(at, "채점하기").click().run()
    graded = api.grade("tm-01", reference_machine("tm-01"))
    assert [s.value for s in at.success] == [f"정답이에요. 상태 {graded['used_states']}개"]
    assert not at.error
    assert (f"길이 1~{graded['checked_length']}인 모든 문자열을 정답 기계와 비교했어요. 두 튜링 머신이 같은 언어를 받아들이는지는 "
            "일반적으로 판정할 수 없는 문제라서, 채점은 이 범위 안에서의 확인이에요.") in [c.value for c in at.caption]
    assert not run_expander(at).proto.expanded and run_input(at).value == ""


def test_tm_counterexample_fills_run_box():
    at = tm_app()
    button(at, "채점하기").click().run()
    assert [e.value for e in at.error] == ["반례: `b` — 이 문자열은 받아들여야 하는데, 만든 기계는 거부해요."]
    assert run_expander(at).proto.expanded
    assert run_input(at).value == "b" and run_input(at).key == "tm-01-try-b"
    assert "`b`: **거부 (종료 상태가 아닌 곳에서 멈춤)**, 0번 이동" in [m.value for m in at.markdown]


def test_tm_not_halting_counterexample():
    at = tm_app()
    at.session_state["machine"] = "runaway"
    button(at, "채점하기").click().run()
    graded = api.grade("tm-01", TM_RUNAWAY)
    assert graded["not_halting"]
    should = "받아들여야" if graded["expected"] else "거부해야"
    assert [e.value for e in at.error] == [
        f"반례: `{graded['counterexample']}` — 이 문자열은 {should} 하는데, 만든 기계는 {api.TM_CHECK_STEPS:,}번 이동해도 멈추지 않아요."]


def test_tm_editor_errors_block_grading_and_running():
    at = tm_app()
    at.session_state["machine"] = "broken"
    at.run()
    assert [e.value for e in at.error] == ["δ\\(q0, a\\) — 'q0, x' 형식이 아니에요 \\(\\*예시\\*\\)"]
    button(at, "채점하기").click().run()
    assert at.error[-1].value == "위의 오류를 먼저 고쳐주세요."
    assert "위의 오류를 고치면 실행할 수 있어요." in [c.value for c in at.caption]


def test_tm_run_box_warns_about_unknown_letters_and_empty_word():
    at = tm_app()
    at.session_state["machine"] = "correct"
    run_input(at).set_value("ac").run()
    assert [w.value for w in at.warning] == ["입력 기호(a, b)가 아닌 글자가 있어요: c"]
    run_input(at).set_value("").run()
    assert "빈 문자열은 따지지 않아요. 문자열을 적어주세요." in [c.value for c in at.caption]


def test_result_is_hidden_after_the_machine_changes():
    at = tm_app()
    button(at, "채점하기").click().run()
    assert at.error
    at.session_state["machine"] = "correct"
    at.run()
    assert not at.error and not at.success  # 채점 뒤에 기계가 바뀌면 지난 결과는 보여주지 않는다
    at.session_state["machine"] = "a"
    at.run()
    assert [e.value for e in at.error] == ["반례: `b` — 이 문자열은 받아들여야 하는데, 만든 기계는 거부해요."]  # 같은 기계로 돌아오면 다시 보인다


NPDA_EMPTY = {"type": "npda", "states": ["q0", "q1"], "alphabet": ["a", "b"], "stack_alphabet": ["z"],
              "start": "q0", "accept": [], "transitions": []}
# 빈 문자열을 받아들이려면 스택을 20칸 쌓아야 한다: 스택 높이 상한(입력 길이 × 3 + 12)에 걸린다
NPDA_TALL = dict(NPDA_EMPTY, stack_alphabet=["z", "1"], states=["q0", "q2"], accept=["q2"],
                 transitions=[["q0", "λ", "z", "q2", "1" * 19 + "z"]])
# λ 전이로 1, 2, 3을 마구 쌓는다: 순간 표현이 탐색 상한을 넘는다
NPDA_BLOW = dict(NPDA_EMPTY, stack_alphabet=["z", "1", "2", "3"],
                 transitions=[["q0", "λ", t, "q0", s + t] for t in ("z", "1", "2", "3") for s in ("1", "2", "3")])


def npda_app() -> AppTest:
    machines = {"a": (NPDA_EMPTY, []), "correct": (reference_machine("npda-01"), []), "tall": (NPDA_TALL, []),
                "blow": (NPDA_BLOW, []), "broken": (NPDA_EMPTY, ["1번째 줄 — 상태를 골라주세요 (예: q0)."])}
    return editor_stub_app("npda_chapter", "build_npda", machines, "npda-01")


def test_npda_correct_result_and_accepting_run():
    at = npda_app()
    at.session_state["machine"] = "correct"
    button(at, "채점하기").click().run()
    graded = api.grade("npda-01", reference_machine("npda-01"))
    assert [s.value for s in at.success] == [f"정답이에요. 상태 {graded['used_states']}개"]
    assert (f"길이 0~{graded['checked_length']}인 모든 문자열을 정답 기계와 비교했어요. 두 NPDA가 같은 언어를 받아들이는지는 "
            "일반적으로 판정할 수 없는 문제라서, 채점은 이 범위 안에서의 확인이에요.") in [c.value for c in at.caption]
    run_input(at).set_value("ab").run()
    assert "`ab`: **받아들임**" in [m.value for m in at.markdown]
    assert at.code[0].value.startswith("(q0, ab, z)\n⊢ ")
    assert "받아들이는 갈래 하나의 순간 표현이에요 (상태, 남은 입력, 스택). 스택은 맨 왼쪽이 맨 위예요." in [c.value for c in at.caption]


def test_npda_counterexample_and_rejecting_run():
    at = npda_app()
    button(at, "채점하기").click().run()
    assert [e.value for e in at.error] == ["반례: λ (빈 문자열) — 이 문자열은 받아들여야 하는데, 만든 기계는 거부해요."]
    assert run_expander(at).proto.expanded and run_input(at).value == "" and run_input(at).key == "npda-01-try-"
    assert ("λ (빈 문자열): **거부** — 입력을 끝까지 읽고 종료 상태에 닿는 갈래가 없어요 (순간 표현 1개를 살펴봤어요)."
            in [m.value for m in at.markdown])


def test_npda_search_limit_counterexample():
    at = npda_app()
    at.session_state["machine"] = "blow"
    button(at, "채점하기").click().run()
    assert [e.value for e in at.error] == [
        f"반례: λ (빈 문자열) — 이 문자열은 받아들여야 하는데, 만든 기계는 순간 표현을 {api.NPDA_CHECK_CONFIGS:,}개 살펴봐도 판정이 끝나지 않아요."]
    assert (f"λ (빈 문자열): **판정하지 못함** — 순간 표현을 {api.MAX_NPDA_CONFIGS:,}개 살펴봐도 끝나지 않았어요."
            in [m.value for m in at.markdown])


def test_npda_stack_height_notes_use_the_engine_limit():
    """스택 높이 상한 안내의 숫자: 빈 문자열은 12, 두 글자는 18 (입력 길이 × 3 + 12)."""
    at = npda_app()
    at.session_state["machine"] = "tall"
    button(at, "채점하기").click().run()
    captions = [c.value for c in at.caption]
    assert ("이 문자열에서 스택이 12(입력 길이 × 3 + 12)보다 높아지는 갈래는 살펴보지 않았어요. "
            "스택을 그보다 높이 쌓아야만 받아들이는 설계라면 덜 쌓도록 바꿔보세요.") in captions
    assert "스택이 12보다 높아지는 갈래는 살펴보지 않았어요. λ 전이로 스택을 끝없이 쌓는 곳이 있는지 확인해보세요." in captions
    run_input(at).set_value("ab").run()
    assert ("스택이 18보다 높아지는 갈래는 살펴보지 않았어요. λ 전이로 스택을 끝없이 쌓는 곳이 있는지 확인해보세요."
            in [c.value for c in at.caption])


def test_npda_editor_errors_and_unknown_letters():
    at = npda_app()
    at.session_state["machine"] = "broken"
    at.run()
    assert [e.value for e in at.error] == ["1번째 줄 — 상태를 골라주세요 \\(예: q0\\)\\."]
    button(at, "채점하기").click().run()
    assert at.error[-1].value == "위의 오류를 먼저 고쳐주세요."
    assert "위의 오류를 고치면 실행할 수 있어요." in [c.value for c in at.caption]
    at.session_state["machine"] = "a"
    run_input(at).set_value("a_c").run()
    assert [w.value for w in at.warning] == ["입력 기호(a, b)가 아닌 글자가 있어요: \\_, c"]


def test_dfa_stage_header_and_result_hidden_after_loading_another_machine():
    stage = next(s for s in api.list_stages("dfa") if s["id"] == "dfa-02")
    at = open_stage("1. DFA", "dfa-02")
    assert [s.value for s in at.subheader] == [stage["title"]]
    assert stage["description"] in [m.value for m in at.markdown]
    button(at, "채점하기").click().run()
    assert any("반례" in e.value for e in at.error)
    at.session_state["dfa-02-pending"] = api.load_machine(api.machine_json(EVEN_A), "dfa", ["a", "b"])["machine"]
    at.run()
    assert not any("반례" in e.value for e in at.error) and not at.success


@pytest.mark.parametrize("role, hint_key", [(BREAK, "hint"), (DEFEND, "hint_defend")])
def test_pumping_stage_header_shows_notation_and_role_hint(role, hint_key):
    stage = api.list_pumping_stages("pumping")[0]
    at = open_game("pumping", stage["id"], role)
    assert [s.value for s in at.subheader] == [stage["title"]]
    values = [m.value for m in at.markdown]
    assert f"$${stage['notation']}$$" in values and stage["description"] in values
    assert values.index(f"$${stage['notation']}$$") < values.index(stage["description"])
    hint = next(e for e in at.expander if e.label == "힌트")
    assert [m.value for m in hint.markdown] == [stage[hint_key]]


# ---------- 장 머리말과 규칙 문장 ----------


CHAPTER_HEADERS = {"1. DFA": ("DFA", "DFA 규칙"), "2. NFA": ("NFA", "NFA 규칙"), "3. NPDA": ("NPDA", "NPDA 규칙"),
                   "4. 튜링 머신": ("튜링 머신", "튜링 머신 규칙"), PUMPING_CHAPTER: ("Pumping Rally", "공통 규칙")}


@pytest.mark.parametrize("chapter", list(CHAPTER_HEADERS))
def test_every_chapter_opens_with_its_header_and_rules_label(chapter):
    """메뉴의 모든 장이 자기 화면으로 이어진다 ('준비 중' 안내가 나오는 장이 없다)."""
    at = open_chapter(chapter)
    header, rules = CHAPTER_HEADERS[chapter]
    assert [h.value for h in at.header] == [header]
    assert [e.label for e in at.expander][0] == f"{rules} (처음이라면 먼저 읽어보세요)"
    assert not any("준비 중" in t for t in messages(at))


PRACTICE_RULES_TEXT = """**연습 방식** (사이드바)
- 스테이지: 주어진 언어의 {name}를 만들어요.
- 자유 연습: 알파벳과 기계를 직접 정해서 문자열을 실행해봐요.
- 만든 기계는 JSON 파일로 저장하고 다시 불러올 수 있어요."""


@pytest.mark.parametrize("chapter, name", [("1. DFA", "DFA"), ("2. NFA", "NFA")])
def test_design_rules_end_with_practice_modes(chapter, name):
    at = open_chapter(chapter)
    rules = next(e for e in at.expander if e.label.startswith(f"{name} 규칙"))
    assert rules.markdown[0].value.rstrip().endswith(PRACTICE_RULES_TEXT.format(name=name))


def test_pumping_rules_state_points_and_mistake_rates():
    at = open_chapter(PUMPING_CHAPTER)
    rules = next(e for e in at.expander if e.label.startswith("공통 규칙")).markdown[0].value
    assert "- 스매시가 들어가면(펌핑한 문자열 $\\notin L$) 깨는 쪽, 막히면 막는 쪽이 득점해요.\n- **먼저 3포인트**를 따면 이겨요." in rules
    assert "- 컴퓨터는 최선의 수를 두지만, 처음 두 포인트에서는 가끔 실수해요 (1포인트 20%, 2포인트 10%)." in rules
    assert "- 막는 쪽에서 컴퓨터는 $i = 0, 2, 3, 4, 5$를 시험해요. 모두 $L$ 안이면 막은 거예요." in rules


# ---------- 포인트 결과 (막는 쪽): 컴퓨터의 최선 리시브 안내 ----------


def point_result_app(best: dict) -> AppTest:
    def script(best):
        from catching_lemma import app as screen
        split = {"start": 0, "end": 1, "x": "", "y": "a", "z": "aa"}
        game = {"role": "defend", "m": 3, "kind": "pumping", "split": split, "best": best, "computer_mode": "best",
                "smash": {"landed": False, "i": None, "pumped": None},
                "analysis": {"ok": True, "splits": [{**split, "breaking": []}], "total": 1, "beaten": 0}}
        screen.show_point_result(game)

    at = AppTest.from_function(script, args=(best,), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


@pytest.mark.parametrize("best, expected", [
    ({"ok": False}, []),
    ({"ok": True, "winning_count": 2, "winning_words": ["aaa", "aaaa"]},
     ["m = 3에서 컴퓨터의 최선 리시브: `aaa`, `aaaa` 같은 w는 어떤 수비도 뚫어요."]),
    ({"ok": True, "winning_count": 0, "winning_words": []}, ["m = 3에서는 컴퓨터가 어떤 w를 보내도 막을 코스가 있어요."]),
])
def test_defend_point_result_mentions_best_receive_only_when_known(best, expected):
    at = point_result_app(best)
    assert [s.value for s in at.success] == ["수비 성공 — 컴퓨터가 i = 0, 2, 3, 4, 5 중 어떤 i로 쳐도 $xy^{i}z$가 L 안이에요. 득점!"]
    captions = [c.value for c in at.caption]
    assert [c for c in captions if c.startswith("m = ")] == expected


def test_proof_after_winning_with_i_2_explains_its_own_i():
    """경기에서 i = 2로 이겨도 aⁿbⁿ 증명문은 i = 0을 쓴다. 화면의 증명문 끝에 i를 따로 고른다는 안내가 붙는다."""
    at = open_game("pumping", "pump-01", BREAK)
    texts = play_break(at, "a^m b^m", 2)
    assert any("스테이지 클리어" in t for t in texts)
    proof = " ".join(m.value for m in at.markdown)
    assert "$i = 0$일 때" in proof
    assert ("i는 경기에서 스매시한 값과 상관없이 i = 0, 2, 3, 4, 5를 차례로 시험해서, "
            "확인한 모든 m과 모든 분할에서 L 밖으로 보내는 첫 값(i = 0)을 골랐어요." in proof)
