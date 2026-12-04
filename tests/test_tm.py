"""튜링 기계 엔진 (교재 Linz 6판의 표준 튜링 기계)."""

import pytest

from catching_lemma.engine import BLANK, TM
from catching_lemma.engine.tm import TM_CHECK_WORDS, check_length, check_words, find_tm_counterexample

B = BLANK


def machine(transitions, accept=("acc",), states=None, alphabet=("a", "b"), tape=()):
    states = states or sorted({"q0", *accept, *transitions, *(m[0] for row in transitions.values() for m in row.values())})
    return TM.from_dict({"type": "tm", "states": states, "alphabet": list(alphabet), "tape_alphabet": list(tape),
                         "start": "q0", "accept": list(accept), "transitions": transitions})


# a로만 이루어진 문자열 (교재 예제 9.6의 00*와 같은 꼴)
ONLY_A = machine({"q0": {"a": ["q0", "a", "R"], B: ["acc", B, "R"]}})


def test_tape_alphabet_always_contains_input_and_blank():
    assert set(ONLY_A.tape_alphabet) >= {"a", "b", B}


def test_run_accepts_and_halts():
    assert ONLY_A.run("aaa").outcome == "accept"
    assert ONLY_A.run("aab").outcome == "halt"  # δ(q0, b)가 없어서 종료 상태가 아닌 곳에서 멈춤
    assert ONLY_A.accepts("aaa") is True and ONLY_A.accepts("ab") is False


def test_empty_string_is_not_in_the_language():
    """정의 9.3: L(M)은 Σ⁺의 부분집합이다. 시작하자마자 종료 상태에 가는 기계도 빈 문자열은 받아들이지 않는다."""
    assert ONLY_A.run("").outcome == "accept"
    assert ONLY_A.accepts("") is False


def test_instantaneous_descriptions_follow_the_textbook():
    """순간 표현 x1 q x2: 헤드는 상태 바로 뒤 글자 위. 교재 예제 9.4·9.5의 q0aa ⊢ bq0a ⊢ bbq0□ ⊢ bq1b."""
    example = machine({"q0": {"a": ["q0", "b", "R"], "b": ["q0", "b", "R"], B: ["q1", B, "L"]}}, accept=("q1",))
    assert example.run("aa").configurations == ["[q0] aa", "b [q0] a", "bb [q0] □", "b [q1] b"]


def test_writing_blank_and_moving_left_of_input():
    eraser = machine({"q0": {"a": ["q0", B, "L"], B: ["acc", "a", "R"]}})
    run = eraser.run("a")
    # a를 지우고 왼쪽 빈칸으로 → 그 빈칸에 a를 쓰고 오른쪽(지워진 칸)으로 → 종료 상태.
    # 헤드가 빈칸 위에 있으면 교재처럼 그 빈칸을 표시한다.
    assert run.configurations == ["[q0] a", "[q0] □", "a [acc] □"]
    assert run.outcome == "accept"


def test_step_limit_stops_machines_that_never_halt():
    loop = machine({"q0": {"a": ["q0", "a", "R"], B: ["q0", B, "R"]}})  # 빈칸 위를 끝없이 오른쪽으로
    run = loop.run("a", max_steps=50)
    assert run.outcome == "limit" and run.steps == 50 and run.truncated
    assert loop.accepts("a", max_steps=50) is None


def test_shown_configurations_are_capped():
    loop = machine({"q0": {"a": ["q0", "a", "R"], B: ["q0", B, "R"]}})
    run = loop.run("a", max_steps=500, max_shown=20)
    assert len(run.configurations) == 20 and run.truncated


@pytest.mark.parametrize(
    "transitions, expected",
    [
        ({"q0": {"a": ["nowhere", "a", "R"]}}, "없는 상태"),
        ({"q0": {"a": ["q0", "z", "R"]}}, "테이프 기호에 없어요"),
        ({"q0": {"a": ["q0", "a", "S"]}}, "L 또는 R"),
        ({"q0": {"z": ["q0", "a", "R"]}}, "테이프 기호가 아니에요"),
        ({"q0": {"a": ["q0", "a"]}}, "세 가지"),
        ({"ghost": {"a": ["q0", "a", "R"]}}, "없는 상태 'ghost'"),
    ],
)
def test_validate_reports_errors(transitions, expected):
    tm = TM.from_dict({"type": "tm", "states": ["q0", "acc"], "alphabet": ["a", "b"], "start": "q0",
                       "accept": ["acc"], "transitions": transitions})
    messages = [i.message for i in tm.validate() if i.level == "error"]
    assert any(expected in m for m in messages), messages


def test_validate_reports_bad_symbols_and_names():
    tm = TM.from_dict({"type": "tm", "states": ["q,0"], "alphabet": [B], "tape_alphabet": ["xy"], "start": "",
                       "accept": ["acc"], "transitions": {}})
    messages = " ".join(i.message for i in tm.validate())
    for expected in ("쉼표", "빈칸 □은 입력 기호", "한 글자", "시작 상태", "종료 상태 'acc'"):
        assert expected in messages


def test_underscore_is_reserved_for_the_blank():
    """_는 편집기에서 빈칸 □로 바뀌는 기호라서 테이프 기호로 쓸 수 없다."""
    tm = TM.from_dict({"type": "tm", "states": ["q0"], "alphabet": ["a"], "tape_alphabet": ["_"], "start": "q0",
                       "accept": [], "transitions": {}})
    assert any("'_'는 빈칸" in i.message for i in tm.validate())


def test_validate_warns_about_moves_out_of_final_states():
    tm = machine({"q0": {"a": ["acc", "a", "R"]}, "acc": {"a": ["q0", "a", "R"]}})
    warnings = [i.message for i in tm.validate() if i.level == "warning"]
    assert warnings and "쓰이지 않아요" in warnings[0]


def test_round_trip_through_dict():
    assert TM.from_dict(ONLY_A.to_dict()).to_dict() == ONLY_A.to_dict()


def test_check_words_cover_every_string_up_to_check_length():
    for n in (1, 2, 3, 4):
        length = check_length(n)
        words = list(check_words([chr(ord("a") + i) for i in range(n)]))
        assert len(words) == sum(n**k for k in range(1, length + 1)) <= TM_CHECK_WORDS
        assert words == sorted(words, key=lambda w: (len(w), w)) and "" not in words
    assert check_length(2) == 8 and check_length(3) == 6


def test_find_counterexample_returns_shortest_difference_or_none():
    even_a = machine({"q0": {"a": ["q1", "a", "R"], "b": ["q0", "b", "R"], B: ["acc", B, "R"]},
                      "q1": {"a": ["q0", "a", "R"], "b": ["q1", "b", "R"]}})
    assert find_tm_counterexample(even_a, even_a) is None
    assert find_tm_counterexample(ONLY_A, even_a) == ("a", False, True)  # a: ONLY_A는 받아들이지만 짝수 개가 아님
    loop = machine({"q0": {"a": ["q0", "a", "R"], "b": ["q0", "b", "R"], B: ["q0", B, "R"]}})
    assert find_tm_counterexample(loop, even_a) == ("a", False, None)  # 멈추지 않음
