"""화면(app.py) 동작 검사. Streamlit AppTest로 브라우저 없이 화면을 실행하고 버튼·입력을 조작한다.

DFA·NFA 장은 채점까지, Pumping Rally 장의 두 게임(정규·문맥자유)은 두 역할로 경기가 끝날 때까지 진행한다.
경기 결과가 매번 같도록, 이기는 수가 정해진 스테이지와 수만 고른다
(컴퓨터의 실수는 무작위지만, 아래 수는 컴퓨터가 어떻게 두든 결과가 같다).
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import app  # app.py는 직접 실행할 때만 main()을 부르므로 가져와도 화면이 실행되지 않는다
from catching_lemma import api

APP = str(Path(__file__).resolve().parent.parent / "app.py")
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
KINDS = {"pumping": "정규 펌핑 게임 (w = xyz)", "cfl_pumping": "문맥자유 펌핑 게임 (w = uvxyz)"}  # app.py의 KINDS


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
    assert at.sidebar.radio[0].options == ["1. DFA", "2. NFA", "3. NPDA", "4. 튜링 기계", PUMPING_CHAPTER]


@pytest.mark.parametrize("stage_id, first_counterexample", [("tm-01", "b"), ("tm-02", "ab"), ("tm-03", "abc")])
def test_tm_chapter_grades_and_runs(stage_id, first_counterexample):
    """튜링 기계 장: 기본 입력(상태 q0, q1, 전이 없음)은 아무것도 받아들이지 않으므로, 가장 짧은 받아들일 문자열이 반례다.
    반례가 나오면 '문자열 직접 실행해보기'에 그 문자열이 채워지고 실행 결과(멈춤)가 보인다."""
    at = open_chapter("4. 튜링 기계")
    at.sidebar.selectbox[0].set_value(stage_id).run()
    assert not at.exception, at.exception
    button(at, "채점하기").click().run()
    assert not at.exception, at.exception
    texts = messages(at)
    assert any(f"반례: `{first_counterexample}`" in t and "받아들여야" in t for t in texts)
    assert any("거부 (종료 상태가 아닌 곳에서 멈춤)" in m.value for m in at.markdown)


def test_tm_extra_tape_symbol_underscore_is_the_blank():
    """추가 테이프 기호에 _를 적어도 □가 하나 더 생기지 않는다 (_는 빈칸을 키보드로 적는 기호)."""
    at = open_stage("4. 튜링 기계", "tm-01")
    tape_input = next(t for t in at.text_input if t.label.startswith("추가 테이프 기호"))
    tape_input.set_value("x, _").run()
    assert not at.exception, at.exception
    # _가 테이프 기호로 들어가면 검증이 "'_'는 빈칸 …" 오류를 낸다. 걸러졌으면 오류가 없다
    assert not any("빈칸 □을 키보드로 적는 기호" in t for t in messages(at)), messages(at)


def test_tm_rules_highlight_underscore_for_blank():
    """튜링 기계 규칙은 □를 _로 적는 법을 굵은 글씨의 따로 된 줄로 알려준다 (키보드로 □를 적기 어려워서)."""
    at = open_chapter("4. 튜링 기계")
    rules = next(e for e in at.expander if e.label.startswith("튜링 기계 규칙"))
    text = " ".join(m.value for m in rules.markdown)
    assert f"- **빈칸 {api.BLANK}은 키보드의 `_`(밑줄)로 적으면 돼요.**" in text


def test_tm_run_input_is_capped():
    """직접 실행 입력칸은 MAX_TM_WORD_LENGTH글자까지만 받는다. 더 긴 값은 Streamlit이 잘라서, api.run의 ValueError에 닿지 않는다."""
    at = open_stage("4. 튜링 기계", "tm-01")

    def word_input():
        return next(t for t in at.text_input if t.label.startswith("입력 문자열"))

    assert word_input().max_chars == api.MAX_TM_WORD_LENGTH
    word_input().set_value("a" * (api.MAX_TM_WORD_LENGTH + 1)).run()
    assert not at.exception, at.exception
    assert len(word_input().value) == api.MAX_TM_WORD_LENGTH
    assert any("거부 (종료 상태가 아닌 곳에서 멈춤)" in m.value for m in at.markdown)  # 잘린 입력으로 실행됨


CHAPTER_RULES = {"1. DFA": "DFA 규칙", "2. NFA": "NFA 규칙", "3. NPDA": "NPDA 규칙", "4. 튜링 기계": "튜링 기계 규칙",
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
    at.sidebar.radio[0].set_value("4. 튜링 기계").run()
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
