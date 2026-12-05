"""NPDA 엔진 (교재 Linz 6판 정의 7.1, 7.2의 비결정적 푸시다운 오토마타)."""

import pytest

from catching_lemma.engine import LAMBDA, NPDA, STACK_START
from catching_lemma.engine.npda import (
    NPDA_CHECK_WORDS,
    check_length,
    check_words,
    find_npda_counterexample,
    max_stack_height,
)

L = LAMBDA
Z = STACK_START


def machine(rules, accept=("qf",), stack=(), alphabet=("a", "b"), states=None):
    states = states or sorted({"q0", *accept, *(r[0] for r in rules), *(r[3] for r in rules)})
    return NPDA.from_dict({"type": "npda", "states": states, "alphabet": list(alphabet), "stack_alphabet": list(stack),
                           "start": "q0", "accept": list(accept), "transitions": [list(r) for r in rules]})


# 교재 예제 7.2의 aⁿbⁿ (n ≥ 0) ∪ {a}. 교재의 스택 시작 기호 0 대신 z, 계수 기호는 1
EXAMPLE_7_2 = machine([
    ("q0", "a", Z, "q1", "1" + Z), ("q0", "a", Z, "q3", ""), ("q0", L, Z, "q3", ""),
    ("q1", "a", "1", "q1", "11"), ("q1", "b", "1", "q2", ""), ("q2", "b", "1", "q2", ""), ("q2", L, Z, "q3", ""),
], accept=("q3",), stack=("1",))

# 교재 예제 7.5의 wwᴿ (w ∈ {a, b}⁺): 가운데를 λ 전이로 짐작한다
EXAMPLE_7_5 = machine([
    ("q0", "a", "a", "q0", "aa"), ("q0", "b", "a", "q0", "ba"), ("q0", "a", "b", "q0", "ab"),
    ("q0", "b", "b", "q0", "bb"), ("q0", "a", Z, "q0", "a" + Z), ("q0", "b", Z, "q0", "b" + Z),
    ("q0", L, "a", "q1", "a"), ("q0", L, "b", "q1", "b"),
    ("q1", "a", "a", "q1", ""), ("q1", "b", "b", "q1", ""), ("q1", L, Z, "q2", Z),
], accept=("q2",), stack=("a", "b"))


def test_stack_alphabet_always_contains_start_symbol():
    assert EXAMPLE_7_2.stack_alphabet[0] == Z
    assert EXAMPLE_7_2.validate() == [] and EXAMPLE_7_5.validate() == []


@pytest.mark.parametrize("word, accepted", [
    ("", True), ("a", True), ("ab", True), ("aabb", True), ("aaabbb", True),
    ("aa", False), ("b", False), ("aab", False), ("abb", False), ("ba", False),
])
def test_example_7_2(word, accepted):
    """빈 문자열은 δ(q0, λ, z)로 받아들인다 (npda는 빈 문자열도 받아들일 수 있다)."""
    assert EXAMPLE_7_2.accepts(word) is accepted


def test_example_7_5_accepts_even_palindromes_only():
    for word in check_words(["a", "b"]):
        assert EXAMPLE_7_5.accepts(word) is (len(word) > 0 and len(word) % 2 == 0 and word == word[::-1]), word


def test_accepting_path_uses_textbook_instantaneous_descriptions():
    """순간 표현 (q, 남은 입력, 스택): 스택은 맨 왼쪽이 맨 위. 교재 예제 7.5의 abba 계산과 같다."""
    result = EXAMPLE_7_5.run("abba")
    assert result.outcome == "accept"
    assert result.path == [("q0", "abba", "z"), ("q0", "bba", "az"), ("q0", "ba", "baz"), ("q1", "ba", "baz"),
                           ("q1", "a", "az"), ("q1", L, "z"), ("q2", L, "z")]


def test_acceptance_ignores_stack_contents():
    """정의 7.2: 입력을 다 읽고 종료 상태에 있으면 스택에 무엇이 남았든 받아들인다."""
    push_all = machine([("q0", "a", Z, "q0", "1" + Z), ("q0", "a", "1", "q0", "11"), ("q0", L, "1", "qf", "1")],
                       stack=("1",))
    assert push_all.accepts("aaa") is True
    assert push_all.run("aaa").path[-1] == ("qf", L, "111z")


def test_must_read_whole_input():
    """종료 상태에 들렀더라도 입력이 남아 있으면 받아들이지 않는다."""
    early = machine([("q0", "a", Z, "qf", Z)])
    assert early.accepts("a") is True
    assert early.accepts("aa") is False


def test_no_move_on_empty_stack():
    """맨 위를 꺼내서 스택이 비면 더 움직일 수 없다 (λ 전이도 안 됨)."""
    pop = machine([("q0", "a", Z, "q1", ""), ("q1", L, Z, "qf", Z), ("q1", "a", Z, "qf", Z)], states=["q0", "q1", "qf"])
    assert pop.accepts("a") is False and pop.accepts("aa") is False


def test_push_string_leftmost_symbol_becomes_top():
    """δ(q0, a, z) = {(q0, 01z)}: 0이 새 맨 위, 그 아래 1, 맨 아래 z."""
    m = machine([("q0", "a", Z, "q0", "01" + Z), ("q0", "b", "0", "qf", "0")], stack=("0", "1"))
    assert m.accepts("ab") is True
    assert m.run("ab").path[1] == ("q0", "b", "01z")


def test_lambda_loop_that_grows_stack_is_cut_and_rejects():
    """λ 전이로 스택을 끝없이 쌓는 갈래는 스택 높이 상한에서 버리고, 나머지 갈래로 판정한다."""
    grow = machine([("q0", "a", Z, "qf", Z), ("q0", L, Z, "q1", "x" + Z), ("q1", L, "x", "q1", "xx")], stack=("x",))
    result = grow.run("b")
    assert result.outcome == "reject" and result.cut
    assert grow.accepts("b") is False and grow.accepts("a") is True
    assert max_stack_height("b") == 15


def test_too_many_configurations_is_limit():
    """λ 전이로 a와 b를 비결정적으로 쌓으면 순간 표현이 기하급수적으로 늘어서 상한에 걸린다."""
    rules = [("q0", L, top, "q0", sym + top) for top in (Z, "a", "b") for sym in ("a", "b")]
    blow = machine(rules, accept=(), stack=("a", "b"), states=["q0"])
    assert blow.run("aaaa", max_configs=2000).outcome == "limit"
    assert blow.accepts("aaaa", max_configs=2000) is None


def test_validate_reports_bad_rules():
    bad = NPDA.from_dict({"type": "npda", "states": ["q0", "q0"], "alphabet": ["a"], "stack_alphabet": ["11", L],
                          "start": "q9", "accept": ["qx"],
                          "transitions": [["q0", "c", "y", "q5", "0z"], ["q0", "a"]]})
    messages = " ".join(i.message for i in bad.validate())
    for part in ["같은 이름", "스택 기호 '11'", f"스택 기호 '{L}'", "시작 상태", "종료 상태 'qx'", "읽을 기호는",
                 "스택 맨 위 'y'", "없는 상태 'q5'", "스택 기호가 아닌 글자(0)", "2번째 전이"]:
        assert part in messages, part


def test_lambda_push_string_means_empty():
    m = NPDA.from_dict({"type": "npda", "states": ["q0", "qf"], "alphabet": ["a"], "start": "q0", "accept": ["qf"],
                        "transitions": [["q0", "a", Z, "qf", L]]})
    assert m.rules == [("q0", "a", Z, "qf", "")]
    assert m.validate() == []


def test_to_dict_roundtrip_is_order_independent():
    a = EXAMPLE_7_2.to_dict()
    shuffled = dict(a, transitions=list(reversed(a["transitions"])))
    assert NPDA.from_dict(shuffled).to_dict() == a


def test_check_words_include_empty_string_and_fit_the_budget():
    words = list(check_words(["a", "b"]))
    assert words[:3] == ["", "a", "b"]
    assert len(words) <= NPDA_CHECK_WORDS
    assert check_length(2) == 9 and check_length(3) == 6
    assert max(map(len, words)) == 9


def test_counterexample_is_shortest_disagreement():
    """예제 7.2와 7.5는 빈 문자열에서 처음 갈린다."""
    assert find_npda_counterexample(EXAMPLE_7_5, EXAMPLE_7_2) == ("", True, False)
    assert find_npda_counterexample(EXAMPLE_7_2, EXAMPLE_7_2) is None


@pytest.mark.parametrize("alphabet, part", [
    (["a", L], f"입력 기호 '{L}'"),
    (["a", ""], "입력 기호 ''"),
    (["a", "ab"], "입력 기호 'ab'"),
    (["a", ","], "입력 기호 ','"),
    (["a", " "], "입력 기호 ' '"),
    (["a", "a"], "같은 입력 기호"),
])
def test_validate_checks_input_symbols(alphabet, part):
    """입력 기호도 스택 기호처럼 한 글자이고 쉼표·빈칸·λ가 아니어야 하며, 중복이 없어야 한다.
    λ가 입력 기호면 '읽지 않고 움직이는 전이'와 구별할 수 없고, 여러 글자·빈 기호·중복은 채점 문자열을 겹치게 한다."""
    m = NPDA.from_dict({"type": "npda", "states": ["q0"], "alphabet": alphabet, "start": "q0", "accept": [],
                        "transitions": []})
    assert any(part in i.message and i.level == "error" for i in m.validate())


def test_validate_messages_and_order():
    """설계 문제는 정해진 순서와 문구로 나온다 (상태 → 스택·입력 기호 → 시작·종료 상태 → 전이 목록)."""
    bad = NPDA.from_dict({"type": "npda", "states": ["q0", "q0", "q{1"], "alphabet": ["a", L, "a", "bb"],
                          "stack_alphabet": ["11", L], "start": "q9", "accept": ["qx"],
                          "transitions": [["q0", "c", "y", "q5", "0z"], ["q0", "a"], ["q7", "a", Z, "q0", Z]]})
    assert [(i.level, i.message) for i in bad.validate()] == [
        ("error", "같은 이름의 상태가 두 번 이상 있어요."),
        ("error", "상태 이름 'q{1'에는 쉼표(,)나 중괄호({ })를 쓸 수 없어요."),
        ("error", "스택 기호 '11'는 쉼표·빈칸·λ가 아닌 한 글자여야 해요."),
        ("error", "스택 기호 'λ'는 쉼표·빈칸·λ가 아닌 한 글자여야 해요."),
        ("error", "입력 기호 'λ'는 쉼표·빈칸·λ가 아닌 한 글자여야 해요."),
        ("error", "입력 기호 'bb'는 쉼표·빈칸·λ가 아닌 한 글자여야 해요."),
        ("error", "같은 입력 기호가 두 번 이상 있어요."),
        ("error", "시작 상태를 정해주세요."),
        ("error", "종료 상태 'qx'가 상태 목록에 없어요."),
        ("error", "δ(q0, c, y): 읽을 기호는 입력 기호나 λ여야 해요."),
        ("error", "δ(q0, c, y): 스택 맨 위 'y'가 스택 기호가 아니에요."),
        ("error", "δ(q0, c, y): 없는 상태 'q5'로 가요."),
        ("error", "δ(q0, c, y): 넣을 문자열에 스택 기호가 아닌 글자(0)가 있어요."),
        ("error", "2번째 전이: 다섯 칸(상태, 읽을 기호, 스택 맨 위, 다음 상태, 넣을 문자열)을 채워주세요."),
        ("error", "δ(q7, a, z): 없는 상태 'q7'에서 출발해요."),
    ]
    empty = NPDA.from_dict({"type": "npda", "states": [], "alphabet": ["a"], "start": "", "accept": [], "transitions": []})
    assert [i.message for i in empty.validate()] == ["상태가 하나도 없어요.", "시작 상태를 정해주세요."]
