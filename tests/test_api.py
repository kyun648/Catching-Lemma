"""화면과 엔진 사이 창구(catching_lemma.api) 테스트.

- 화면(catching_lemma/app.py)이 api만 쓰는지 (경계 규칙)
- api의 입력과 출력이 모두 JSON으로 바꿀 수 있는 값인지
"""

import ast
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from catching_lemma import api

APP = Path(__file__).resolve().parent.parent / "catching_lemma" / "app.py"

DFA_WRONG = {  # dfa-01에 대한 틀린 답: "a로 시작"만 확인한다
    "type": "dfa",
    "states": ["s", "x", "a"],
    "alphabet": ["a", "b"],
    "start": "s",
    "accept": ["a"],
    "transitions": {"s": {"a": "a", "b": "x"}, "x": {"a": "x", "b": "x"}, "a": {"a": "a", "b": "a"}},
}

NFA_SECOND_LAST_A = {
    "type": "nfa",
    "states": ["q1", "q0", "q2"],
    "alphabet": ["a", "b"],
    "start": "q0",
    "accept": ["q2"],
    "transitions": {"q0": {"a": ["q1", "q0"], "b": ["q0"]}, "q1": {"a": ["q2"], "b": ["q2"]}},
}


def nth_from_last_a(n: int) -> dict:
    """끝에서 n번째 글자가 a인 NFA. 상태 n+1개, 바꾼 DFA는 상태 2^n개."""
    transitions = {"q0": {"a": ["q0", "q1"], "b": ["q0"]}}
    for i in range(1, n):
        transitions[f"q{i}"] = {"a": [f"q{i + 1}"], "b": [f"q{i + 1}"]}
    return {"type": "nfa", "states": [f"q{i}" for i in range(n + 1)], "alphabet": ["a", "b"],
            "start": "q0", "accept": [f"q{n}"], "transitions": transitions}


def roundtrips_as_json(value) -> bool:
    return json.loads(json.dumps(value)) == value


# ---------- 경계 규칙 ----------


def test_app_imports_only_api_from_package():
    """화면(catching_lemma/app.py)은 catching_lemma 패키지에서 api 모듈만 가져온다."""
    tree = ast.parse(APP.read_text(encoding="utf-8"))
    used = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            used += [a.name for a in node.names if a.name.split(".")[0] == "catching_lemma"]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "catching_lemma":
            if node.module == "catching_lemma":
                used += [f"catching_lemma.{a.name}" for a in node.names]
            else:
                used.append(node.module)
    assert used, "app.py가 catching_lemma.api를 쓰지 않고 있어요"
    assert set(used) == {"catching_lemma.api"}, f"api 말고 다른 모듈을 쓰고 있어요: {sorted(set(used))}"


def test_root_app_only_calls_package_main():
    """저장소 맨 위의 app.py는 입구일 뿐이다. 화면 코드는 catching_lemma/app.py에만 둔다."""
    tree = ast.parse((APP.parent.parent / "app.py").read_text(encoding="utf-8"))
    imports = [(n.module, [a.name for a in n.names]) for n in tree.body if isinstance(n, ast.ImportFrom)]
    assert imports == [("catching_lemma.app", ["main"])]
    assert [type(n).__name__ for n in tree.body] == ["Expr", "ImportFrom", "If"]  # 문서 문자열, import, main() 부르기
    guard = tree.body[2]
    assert ast.unparse(guard.test) == "__name__ == '__main__'"
    assert [ast.unparse(n) for n in guard.body] == ["main()"], "if 블록 안에는 main() 호출 하나만 둔다"
    assert not guard.orelse


# ---------- 출력 형식 ----------


def test_list_stages_hides_reference():
    stages = api.list_stages("nfa")
    assert len(stages) >= 3
    assert roundtrips_as_json(stages)
    assert set(stages[0]) == {"id", "chapter", "title", "description", "hint", "alphabet"}


def test_validate_returns_dicts():
    issues = api.validate({"type": "dfa", "states": [], "alphabet": ["a"], "start": "", "accept": []})
    assert roundtrips_as_json(issues)
    assert {"level": "error", "message": "상태가 하나도 없어요."} in issues
    assert not api.is_valid({"type": "dfa", "states": [], "alphabet": ["a"], "start": "", "accept": []})


def test_run_dfa_trace_ends_with_none_when_stuck():
    machine = {"type": "dfa", "states": ["q0"], "alphabet": ["a", "b"], "start": "q0",
               "accept": ["q0"], "transitions": {"q0": {"a": "q0"}}}
    result = api.run(machine, "ab")
    assert result == {"type": "dfa", "accepted": False, "trace": ["q0", "q0", None]}
    assert roundtrips_as_json(result)


def test_run_nfa_trace_is_sorted_lists():
    result = api.run(NFA_SECOND_LAST_A, "ab")
    assert result == {"type": "nfa", "accepted": True, "trace": [["q0"], ["q0", "q1"], ["q0", "q2"]]}
    # abb: q2에서 더 갈 곳이 없어 사라지고 q0만 남는다
    assert api.run(NFA_SECOND_LAST_A, "abb")["trace"] == [["q0"], ["q0", "q1"], ["q0", "q2"], ["q0"]]
    assert roundtrips_as_json(result)


def test_grade_correct_and_wrong():
    wrong = api.grade("dfa-01", DFA_WRONG)
    assert roundtrips_as_json(wrong)
    assert wrong["correct"] is False
    assert wrong["counterexample"] == "a"
    assert wrong["expected"] is False

    right = api.grade("nfa-01", NFA_SECOND_LAST_A)
    assert right == {"correct": True, "counterexample": None, "expected": None,
                     "used_states": 3, "optimal_states": 4, "too_large": False,
                     "checked_length": None, "not_halting": False,
                     "search_limit": False, "stack_cut": False}  # 뒤의 네 값은 튜링 머신·NPDA 채점에서만 쓴다


def test_grade_unknown_stage():
    with pytest.raises(KeyError):
        api.grade("없는-스테이지", DFA_WRONG)


def test_to_dfa_and_normalize():
    dfa = api.to_dfa(NFA_SECOND_LAST_A)
    assert dfa["type"] == "dfa"
    assert dfa["start"] == "{q0}"
    assert roundtrips_as_json(dfa)
    assert api.grade("nfa-01", dfa)["correct"]
    # 도착 상태 순서만 다른 같은 설계는 같은 dict가 된다
    reordered = {**NFA_SECOND_LAST_A, "transitions": {"q0": {"a": ["q0", "q1"], "b": ["q0"]},
                                                      "q1": {"a": ["q2"], "b": ["q2"]}}}
    assert api.normalize(reordered) == api.normalize(NFA_SECOND_LAST_A)


def test_large_nfa_is_not_converted_or_graded():
    big = nth_from_last_a(12)  # DFA로 바꾸면 2^12 = 4096개 상태 > 상한
    assert api.MAX_DFA_STATES < 2**12
    assert api.to_dfa(big) is None
    result = api.grade("nfa-01", big)
    assert result["too_large"] is True
    assert result["correct"] is False
    assert result["counterexample"] is None
    assert roundtrips_as_json(result)
    # 화면에 그리는 것(변환 없음)은 그대로 된다
    assert api.diagram(big).startswith("digraph")


def test_diagram_highlights_counterexample():
    plain = api.diagram(DFA_WRONG)
    highlighted = api.diagram(DFA_WRONG, counterexample="a")
    assert "penwidth=2" not in plain
    assert "penwidth=2" in highlighted

    nfa_highlighted = api.diagram(NFA_SECOND_LAST_A, counterexample="ab")
    assert "style=filled" in nfa_highlighted


def test_diagram_skips_highlight_for_invalid_machine():
    broken = {**DFA_WRONG, "start": ""}
    assert "penwidth=2" not in api.diagram(broken, counterexample="a")


def test_diagram_follows_theme():
    """그래프 배경이 투명하므로 글자·화살표 색을 테마에 맞춘다. 모르는 테마는 두 테마 모두에서 보이는 회색."""
    from catching_lemma.diagram import FOREGROUND

    assert FOREGROUND["light"] != FOREGROUND["dark"]
    cases = [
        ("light", FOREGROUND["light"]),
        ("dark", FOREGROUND["dark"]),
        (None, FOREGROUND[None]),
        ("sepia", FOREGROUND[None]),
        (["dark"], FOREGROUND[None]),  # 해시할 수 없는 값도 예외 없이 회색
    ]
    for theme, color in cases:
        dot = api.diagram(DFA_WRONG, theme=theme)
        # 'color="…"'만 찾으면 'fontcolor="…"'에도 걸리므로, 테두리·화살표 색은 앞의 ", "까지 붙여 따로 확인한다
        assert f'fontcolor="{color}"' in dot and f', color="{color}"' in dot, theme
    # 반례 강조색은 테마와 상관없이 그대로
    assert "penwidth=2" in api.diagram(DFA_WRONG, counterexample="a", theme="dark")


# ---------- 펌핑 게임 ----------


def test_list_pumping_stages_hides_answers():
    stages = api.list_pumping_stages()
    assert len(stages) >= 2
    assert roundtrips_as_json(stages)
    assert set(stages[0]) == {"id", "chapter", "title", "description", "hint", "hint_defend", "notation",
                              "alphabet", "m_values", "max_serve"}
    assert all("regular" not in s for s in stages)  # 정규 언어인지는 경기 뒤에만 알려준다


def test_pumping_receive_ok_and_errors():
    ok = api.pumping_receive("pump-01", "a^m b^m", 3)
    assert ok == {"ok": True, "word": "aaabbb", "error": None, "kind": None}
    assert api.pumping_receive("pump-01", "c^m", 3)["kind"] == "parse"
    assert api.pumping_receive("pump-01", "a b", 3)["kind"] == "too_short"
    assert api.pumping_receive("pump-02", "a^m b^m", 3)["kind"] == "not_in_language"
    # 검토에서 찾은 문제: 펌핑하면 판정 상한을 넘는 긴 w는 리시브 단계에서 돌려보낸다
    long_w = api.pumping_receive("pump-01", "a^(14m) b^(14m)", 7)
    assert long_w["ok"] is False and long_w["kind"] == "too_long"
    assert api.pumping_receive("pump-01", "a^(10000000000)", 3)["kind"] == "too_long"
    for result in [ok, api.pumping_receive("pump-01", "c^m", 3)]:
        assert roundtrips_as_json(result)


def test_pumping_defend_follows_split_rules_and_hides_breaking():
    word = "aaaabbbb"
    for seed in range(20):
        d = api.pumping_defend("pump-01", word, 4, seed=seed)
        assert roundtrips_as_json(d)
        assert set(d) == {"ok", "error", "start", "end", "x", "y", "z", "mode"}
        assert d["ok"] is True and d["error"] is None
        assert d["x"] + d["y"] + d["z"] == word
        assert len(d["x"] + d["y"]) <= 4 and len(d["y"]) >= 1
        assert d["mode"] in {"tough", "random"}


def test_pumping_defend_is_reproducible_with_seed():
    assert api.pumping_defend("pump-01", "aaabbb", 3, seed=7) == api.pumping_defend("pump-01", "aaabbb", 3, seed=7)


def test_pumping_smash_and_analysis():
    smash = api.pumping_smash("pump-01", "aaabbb", 3, 0, 1, 0)
    assert smash == {"ok": True, "error": None, "pumped": "aabbb", "in_language": False}
    analysis = api.pumping_analysis("pump-01", "aaabbb", 3)
    assert roundtrips_as_json(analysis)
    assert analysis["ok"] and analysis["total"] == 6 and analysis["beaten"] == 6
    # aⁿbᵏ(k > n)에서 w = b^4는 막을 수 있는 코스가 있다
    weak = api.pumping_analysis("pump-02", "bbbb", 4)
    assert weak["beaten"] < weak["total"]


def test_pumping_proof():
    proof = api.pumping_proof("pump-02", "a^m b^(m+1)")
    assert roundtrips_as_json(proof)
    assert proof["available"] and proof["smash"] == 2
    missing = api.pumping_proof("pump-02", "b^m")
    assert missing["available"] is False and missing["reason"]


def test_pumping_unknown_stage():
    with pytest.raises(KeyError):
        api.pumping_receive("없는-스테이지", "a^m", 3)


# ---------- 펌핑 게임: 막는 쪽 ----------


def test_pumping_mistake_rate():
    assert [api.pumping_mistake_rate(p) for p in range(5)] == [0.2, 0.1, 0.0, 0.0, 0.0]


def test_pumping_computer_receive():
    for seed in range(10):
        r = api.pumping_computer_receive("pump-01", 3, point=0, seed=seed)
        assert roundtrips_as_json(r)
        assert r["ok"] and len(r["word"]) >= 3 and r["mode"] in {"best", "mistake"}
    assert api.pumping_computer_receive("pump-01", 0)["ok"] is False
    assert api.pumping_computer_receive("pump-01", api.MAX_SERVE + 1)["ok"] is False


def test_computer_smash_with_seed_picks_any_breaking_i():
    """seed를 주면 통하는 i 중 무작위 (aⁿbⁿ에서 y가 a 한 글자면 i = 0, 2, 3, ... 모두 통한다). 없으면 가장 작은 i."""
    assert api.pumping_computer_smash("pump-01", "aaabbb", 3, 0, 1)["i"] == 0
    picked = {api.pumping_computer_smash("pump-01", "aaabbb", 3, 0, 1, seed=s)["i"] for s in range(60)}
    assert len(picked) > 1 and 1 not in picked
    picked = {api.cfl_computer_smash("cfl-01", "aaabbbccc", 3, [2, 3, 4, 5], seed=s)["i"] for s in range(60)}
    assert len(picked) > 1


def test_pumping_computer_smash_on_regular_language():
    # (aa)*: y = aa는 막히고, y = a는 i = 0에 뚫린다
    held = api.pumping_computer_smash("pump-03", "aaaa", 3, 0, 2)
    assert held == {"ok": True, "error": None, "i": None, "pumped": None, "in_language": True}
    broken = api.pumping_computer_smash("pump-03", "aaaa", 3, 0, 1)
    assert broken == {"ok": True, "error": None, "i": 0, "pumped": "aaa", "in_language": False}
    invalid = api.pumping_computer_smash("pump-03", "aaaa", 3, 2, 4)  # |xy| = 4 > m
    assert invalid["ok"] is False and invalid["error"]
    assert roundtrips_as_json(invalid)


def test_pumping_best_receive_and_reveal():
    non_regular = api.pumping_best_receive("pump-01", 4)
    assert non_regular["winning_count"] >= 1 and non_regular["winning_words"]
    regular = api.pumping_best_receive("pump-04", 4)
    assert regular["ok"] and regular["winning_count"] == 0 and regular["total"] > 0
    assert roundtrips_as_json(regular)
    assert api.pumping_reveal("pump-01") == {"regular": False}
    assert api.pumping_reveal("pump-03") == {"regular": True}


# ---------- 펌핑 api 입력 확인: 잘못된 입력에도 예외 대신 ok=False ----------

BAD_WORD_CASES = [
    ("aaabb", 3),  # L에 속하지 않음
    ("ab", 3),  # |w| < m
    ("a" * 100 + "b" * 100, 7),  # 길이 상한 초과 (펌핑하면 판정 상한을 넘음)
    ("aacbb", 3),  # 언어의 글자가 아님
    (123, 3),  # 문자열이 아님
    ("aaabbb", 0),  # m이 범위 밖
    ("aaabbb", "3"),  # m이 정수가 아님
]


@pytest.mark.parametrize("word, m", BAD_WORD_CASES)
def test_pumping_api_rejects_bad_word(word, m):
    for result in (
        api.pumping_defend("pump-01", word, m, seed=0),
        api.pumping_analysis("pump-01", word, m),
        api.pumping_smash("pump-01", word, m, 0, 1, 0),
    ):
        assert result["ok"] is False and result["error"]
        assert roundtrips_as_json(result)


@pytest.mark.parametrize(
    "start, end, i",
    [(1, 1, 0), (2, 4, 0), (0, 1, 1), (0, 1, 9), ("0", 1, 0), (0, 1, "2"), (0, 1, None), (0, 1, 2.0), (0, 1, False)],
)
def test_pumping_smash_rejects_bad_split_or_i(start, end, i):
    result = api.pumping_smash("pump-01", "aaabbb", 3, start, end, i)
    assert result["ok"] is False and result["error"]


def test_defender_api_rejects_bad_input():
    assert api.pumping_computer_smash("pump-03", "aaa", 3, 0, 2)["ok"] is False  # aaa는 L 밖
    assert api.pumping_computer_smash("pump-03", "aaaa", api.MAX_SERVE + 1, 0, 2)["ok"] is False
    assert api.pumping_best_receive("pump-01", 0)["ok"] is False
    assert api.pumping_receive("pump-01", "a^m b^m", 0)["kind"] == "bad_m"
    assert api.pumping_receive("pump-01", None, 3)["ok"] is False
    assert api.pumping_proof("pump-01", None)["available"] is False


@pytest.mark.parametrize("template", ["a^{is_prime(10**18)}", "a^{m//0}", "a^{m==3} b^m", "a^{m%2}"])
def test_pumping_receive_rejects_non_arithmetic_exponent(template):
    """지수에 함수, 나눗셈, 비교를 넣으면 오래 계산하거나 예외가 나지 않고 parse 오류로 돌아온다."""
    import time

    start = time.perf_counter()
    result = api.pumping_receive("pump-01", template, 3)
    assert time.perf_counter() - start < 0.5
    assert result["ok"] is False and result["kind"] == "parse"
    assert api.pumping_proof("pump-01", template)["available"] is False


def test_receive_scores_are_computed_once_per_stage_and_m():
    api._receive_scores.cache_clear()
    api.pumping_computer_receive("pump-02", 5, seed=1)
    api.pumping_best_receive("pump-02", 5)
    api.pumping_computer_receive("pump-02", 5, seed=2)
    info = api._receive_scores.cache_info()
    assert info.misses == 1 and info.hits == 2
    # 잘못된 m은 계산 전에 걸러서 캐시에 들어가지 않는다
    assert api.pumping_computer_receive("pump-02", True)["ok"] is False
    assert api._receive_scores.cache_info().misses == 1


# ---------- 문맥자유 펌핑 게임 ----------


def test_list_cfl_stages_hides_answers():
    stages = api.list_pumping_stages("cfl_pumping")
    assert len(stages) >= 4 and roundtrips_as_json(stages)
    assert {s["chapter"] for s in stages} == {"cfl_pumping"}
    assert all("context_free" not in s and "regular" not in s for s in stages)
    assert all(s["max_serve"] >= 1 for s in stages)


def test_cfl_break_flow():
    received = api.pumping_receive("cfl-01", "a^m b^m c^m", 3)
    assert received["ok"] and received["word"] == "aaabbbccc"
    defense = api.cfl_defend("cfl-01", "aaabbbccc", 3, seed=0, point=5)
    assert defense["ok"] and roundtrips_as_json(defense)
    assert "".join(defense[p] for p in "uvxyz") == "aaabbbccc"
    smash = api.cfl_smash("cfl-01", "aaabbbccc", 3, defense["cuts"], 0)
    assert smash["ok"] and smash["in_language"] is False
    analysis = api.cfl_analysis("cfl-01", "aaabbbccc", 3)
    assert analysis["ok"] and roundtrips_as_json(analysis)
    assert analysis["total"] == analysis["beaten"] == len(analysis["splits"])
    assert sum(c["total"] for c in analysis["cases"]) == analysis["total"]
    assert all(0 <= s["case"] < len(analysis["cases"]) for s in analysis["splits"])
    report = api.cfl_case_report("cfl-01", "a^m b^m c^m")
    assert report["available"] and roundtrips_as_json(report)


def test_cfl_defend_flow_on_context_free_language():
    received = api.cfl_computer_receive("cfl-04", 4, seed=0)
    assert received["ok"]
    word = received["word"]
    k = word.index("b")
    smash = api.cfl_computer_smash("cfl-04", word, 4, [k - 1, k, k, k + 1])  # v = 마지막 a, y = 첫 b
    assert smash == {"ok": True, "error": None, "i": None, "pumped": None, "in_language": True}
    best = api.cfl_best_receive("cfl-04", 4)
    assert best["ok"] and best["winning_count"] == 0
    assert api.cfl_reveal("cfl-04") == {"context_free": True}
    assert api.cfl_reveal("cfl-01") == {"context_free": False}


@pytest.mark.parametrize("cuts", [[0, 1, 1], [0, 0, 2, 2], [0, 1, 2, 9], [2, 1, 3, 4], [0, 1, 1, True], "0112", None])
def test_cfl_api_rejects_bad_split(cuts):
    for result in (
        api.cfl_smash("cfl-01", "aaabbbccc", 3, cuts, 0),
        api.cfl_computer_smash("cfl-01", "aaabbbccc", 3, cuts),
    ):
        assert result["ok"] is False and result["error"]


def test_cfl_api_rejects_bad_word_m_and_i():
    assert api.cfl_defend("cfl-01", "aabbc", 3)["ok"] is False
    assert api.cfl_analysis("cfl-01", "aaabbbccc", 0)["ok"] is False
    assert api.cfl_smash("cfl-01", "aaabbbccc", 3, [2, 3, 4, 5], 1)["ok"] is False
    assert api.cfl_smash("cfl-01", "aaabbbccc", 3, [2, 3, 4, 5], True)["ok"] is False
    assert api.cfl_computer_receive("cfl-01", 9)["ok"] is False  # max_serve 초과
    assert api.cfl_best_receive("cfl-01", "3")["ok"] is False
    assert api.cfl_case_report("cfl-01", None)["available"] is False


def test_chapters_do_not_mix_engines():
    with pytest.raises(KeyError):
        api.pumping_defend("cfl-01", "aaabbbccc", 3)
    with pytest.raises(KeyError):
        api.cfl_defend("pump-01", "aaabbb", 3)
    with pytest.raises(KeyError):
        api.cfl_reveal("pump-01")


def test_cfl_split_cache_stays_small():
    """분할 분석 캐시는 키에 사용자 입력 w가 들어가므로 상한이 작아야 하고, 밀려나도 결과가 같아야 한다."""
    assert api._cfl_splits.cache_parameters()["maxsize"] <= 8
    api._cfl_splits.cache_clear()
    first = api.cfl_analysis("cfl-01", "aaabbbccc", 3)
    for n in range(4, 4 + api.CFL_SPLIT_CACHE_SIZE + 1):  # 다른 w로 캐시를 밀어낸다
        api.cfl_analysis("cfl-01", "a" * n + "b" * n + "c" * n, 3)
    assert api._cfl_splits.cache_info().currsize <= api.CFL_SPLIT_CACHE_SIZE
    assert api.cfl_analysis("cfl-01", "aaabbbccc", 3) == first


def test_cfl_api_limits_m_to_screen_range():
    """문맥자유 분할 계산은 |w| × m³에 비례하므로 m을 화면에서 쓰는 범위(1 ~ cfl_max_m)까지만 받는다."""
    import time

    from catching_lemma.stages import load_pumping_stages

    limits = {s.id: api.cfl_max_m(s) for s in load_pumping_stages("cfl_pumping")}
    assert limits["cfl-01"] == 8 and limits["cfl-02"] == 7  # cfl-02는 max_serve 6, m_values 최대 7
    word = "a" * 30 + "b" * 30 + "c" * 30
    for m in (9, 12, 20):
        start = time.perf_counter()
        assert api.cfl_defend("cfl-01", word, m)["ok"] is False
        assert api.cfl_analysis("cfl-01", word, m)["ok"] is False
        assert api.cfl_smash("cfl-01", word, m, [0, 1, 1, 2], 0)["ok"] is False
        assert time.perf_counter() - start < 0.5
    assert api.cfl_analysis("cfl-02", "a" * 8 + "b" * 8 + "c" * 8, 8)["ok"] is False


@pytest.mark.parametrize("m", [1, 2, 8])
def test_cfl_analysis_accepts_serves_outside_m_values(m):
    """막는 쪽에서 m_values(3 ~ 7) 밖의 m을 서브해도 포인트 뒤 분석이 돼야 한다."""
    received = api.cfl_computer_receive("cfl-04", m, seed=0)
    assert received["ok"]
    assert api.cfl_analysis("cfl-04", received["word"], m)["ok"]


# ---------- PR #4 리뷰 반영 ----------


def test_pumping_receive_uses_cfl_m_limit_for_cfl_stages():
    """공용 리시브도 문맥자유 스테이지에는 수비와 같은 m 상한을 쓴다 (리시브만 통과하고 수비에서 거부되지 않도록)."""
    bad = api.pumping_receive("cfl-01", "a^m b^m c^m", 9)
    assert bad["ok"] is False and bad["kind"] == "bad_m"
    assert api.cfl_defend("cfl-01", "aaabbbccc", 9, seed=1)["ok"] is False
    assert api.pumping_receive("cfl-01", "a^m b^m c^m", 8)["ok"] is True
    # 정규 스테이지는 그대로 20까지
    assert api.pumping_receive("pump-01", "a^m b^m", 9)["ok"] is True


def test_cfl_case_report_is_cached_but_returns_fresh_dicts():
    api._cfl_case_report.cache_clear()
    first = api.cfl_case_report("cfl-01", "a^m b^m c^m")
    second = api.cfl_case_report("cfl-01", "a^m b^m c^m")
    assert first == second and first["available"]
    assert first is not second and first["rows"] is not second["rows"]
    first["rows"].clear()  # 한 세션이 결과를 바꿔도 다음 호출에는 영향이 없다
    assert api.cfl_case_report("cfl-01", "a^m b^m c^m")["rows"]
    assert api._cfl_case_report.cache_info().hits >= 2


def test_cfl_case_report_cache_does_not_leak_or_keep_padded_templates():
    """checked_m도 매번 새 목록이고, 앞뒤 공백을 붙인 템플릿은 공백을 뺀 키로 캐시한다."""
    api._cfl_case_report.cache_clear()
    first = api.cfl_case_report("cfl-01", "a^m b^m c^m")
    first["checked_m"].append(99)
    assert 99 not in api.cfl_case_report("cfl-01", "a^m b^m c^m")["checked_m"]

    padded = api.cfl_case_report("cfl-01", "a^m b^m c^m" + " " * 100_000)
    assert padded["available"]
    assert api._cfl_case_report.cache_info().currsize == 1  # 공백을 붙여도 같은 키
    too_long = api.cfl_case_report("cfl-01", "a^m b^m c^m" * 20)
    assert too_long["available"] is False
    assert api._cfl_case_report.cache_info().currsize == 1  # 길이 상한을 넘으면 캐시하지 않는다


def test_cfl_analysis_sends_played_split_and_capped_rows():
    """분할이 2만 개가 넘어도 화면에는 이번 분할과 일부(막히는 분할부터)만 보낸다."""
    import json

    word = "a" * 84 + "b" * 84  # m = 8에서 가장 긴 리시브 길이(168)
    assert api.cfl_defend("cfl-04", word, 8, seed=0)["ok"]
    k = word.index("b")
    analysis = api.cfl_analysis("cfl-04", word, 8, played=[k - 1, k, k, k + 1])
    assert analysis["ok"] and roundtrips_as_json(analysis)
    assert analysis["total"] == 25_410
    assert len(analysis["splits"]) == api.CFL_ANALYSIS_ROWS
    assert len(json.dumps(analysis, ensure_ascii=False)) < 300_000  # 전체를 보내면 약 7MB
    played = analysis["played"]
    assert played["cuts"] == [k - 1, k, k, k + 1] and played["breaking"] == []  # v = a, y = b는 막힌다
    assert analysis["cases"][played["case"]]["label"] == "v: a만 · y: b만"
    blocked = [s for s in analysis["splits"] if not s["breaking"]]
    assert analysis["splits"][: len(blocked)] == blocked  # 막히는 분할이 앞에 온다


def test_cfl_analysis_played_is_optional_and_validated():
    whole = api.cfl_analysis("cfl-01", "aaabbbccc", 3)
    assert whole["ok"] and whole["played"] is None
    assert whole["total"] == len(whole["splits"])  # 작으면 전부 보낸다
    for bad in ([0, 0, 2, 2], [0, 1, 1, 9], [0, 1, 1, True], "0112"):
        result = api.cfl_analysis("cfl-01", "aaabbbccc", 3, played=bad)
        assert result["ok"] is False and result["played"] is None and result["splits"] == []


# ---------- 자유 연습 ----------


def test_check_alphabet():
    assert api.check_alphabet(["a", "b"]) is None
    assert api.check_alphabet(["0", "1"]) is None
    for bad in ([], ["ab"], ["a", "a"], [api.LAMBDA], [" "], list("abcdefg")):
        assert api.check_alphabet(bad), bad


def test_practice_report_lists_short_words_and_minimal_states():
    odd_a = {"type": "dfa", "states": ["q0", "q1"], "alphabet": ["a", "b"], "start": "q0", "accept": ["q1"],
             "transitions": {"q0": {"a": "q1", "b": "q0"}, "q1": {"a": "q0", "b": "q1"}}}
    report = api.practice_report(odd_a)
    assert not report["too_large"]
    assert report["minimal_states"] == 2
    assert report["accepted"][:3] == ["a", "ab", "ba"]  # 짧은 순, 같은 길이는 사전순
    assert report["rejected"][:3] == ["", "b", "aa"]
    assert all(api.run(odd_a, w)["accepted"] for w in report["accepted"])
    assert not any(api.run(odd_a, w)["accepted"] for w in report["rejected"])


def test_practice_report_for_nfa_and_empty_language():
    ends_1 = {"type": "nfa", "states": ["p", "q"], "alphabet": ["0", "1"], "start": "p", "accept": ["q"],
              "transitions": {"p": {"0": ["p"], "1": ["p", "q"]}}}
    report = api.practice_report(ends_1)
    assert report["accepted"][0] == "1" and report["minimal_states"] == 2
    nothing = {"type": "dfa", "states": ["q"], "alphabet": list("abcdef"), "start": "q", "accept": [], "transitions": {}}
    report = api.practice_report(nothing)
    assert report["accepted"] == [] and len(report["rejected"]) == 8 and report["minimal_states"] == 1


def test_practice_report_too_large_nfa():
    """뒤에서 11번째 글자가 a인 NFA는 DFA로 바꾸면 상태가 2048개라 상한(2000)을 넘는다."""
    n = 11
    states = [f"q{i}" for i in range(n + 1)]
    transitions = {"q0": {"a": ["q0", "q1"], "b": ["q0"]}}
    for i in range(1, n):
        transitions[f"q{i}"] = {"a": [f"q{i + 1}"], "b": [f"q{i + 1}"]}
    nfa = {"type": "nfa", "states": states, "alphabet": ["a", "b"], "start": "q0", "accept": [f"q{n}"],
           "transitions": transitions}
    report = api.practice_report(nfa)
    assert report["too_large"] and report["minimal_states"] is None


def test_diagram_escapes_quotes_and_backslashes():
    """자유 연습에서는 알파벳에 큰따옴표나 역슬래시도 들어올 수 있다. 상태 이름과 전이 라벨 모두 DOT 문자열로 이스케이프한다."""
    machine = {"type": "dfa", "states": ["q0", "q\\", 'q"'], "alphabet": ['"', "\\", "a"], "start": "q0",
               "accept": [], "transitions": {"q0": {'"': "q\\", "\\": "q\\", "a": 'q"'}}}
    dot = api.diagram(machine)
    assert '"q\\\\" [shape=circle]' in dot  # q\ → "q\\"
    assert '"q\\"" [shape=circle]' in dot  # q" → "q\""
    assert '[label="\\",\\\\"]' in dot  # 라벨 ",\ → "\",\\"
    if shutil.which("dot"):  # Graphviz가 설치되어 있으면 실제로 그려서 문법 오류가 없는지도 확인
        result = subprocess.run(["dot", "-Tsvg"], input=dot, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_practice_report_looks_only_as_far_as_it_checks_everything():
    """상한(5,000개) 안에 길이 L까지의 문자열이 전부 들어가는 L까지만 살펴보고, 그 L을 max_length로 알려준다."""
    assert [api.practice_sample_length(n) for n in range(1, 7)] == [6, 6, 6, 5, 5, 4]
    for n in range(1, 7):
        length = api.practice_sample_length(n)
        assert sum(n**k for k in range(length + 1)) <= api.PRACTICE_SAMPLE_WORDS
    # 알파벳 a, b, c, d에서 dd로 시작하는 길이 6 문자열만 받는 DFA: 길이 5까지만 보므로 "길이 5 이하에는 없음"이 맞다
    states = ["s0", "s1", "s2", "s3", "s4", "s5", "s6", "dead"]
    t = {s: {c: "dead" for c in "abcd"} for s in states}
    t["s0"]["d"] = "s1"
    t["s1"]["d"] = "s2"
    for i in range(2, 6):
        t[f"s{i}"] = {c: f"s{i + 1}" for c in "abcd"}
    machine = {"type": "dfa", "states": states, "alphabet": list("abcd"), "start": "s0", "accept": ["s6"],
               "transitions": t}
    assert api.run(machine, "dddddd")["accepted"]
    report = api.practice_report(machine)
    assert report["max_length"] == 5 and report["accepted"] == []


# ---------- 기계 저장·불러오기 ----------

EVEN_A_DFA = {"type": "dfa", "states": ["even", "odd"], "alphabet": ["a", "b"], "start": "even", "accept": ["even"],
              "transitions": {"even": {"a": "odd", "b": "even"}, "odd": {"a": "even", "b": "odd"}}}


def test_machine_json_round_trip():
    text = api.machine_json(EVEN_A_DFA)
    loaded = api.load_machine(text, "dfa", ["a", "b"])
    assert loaded["ok"] and api.normalize(loaded["machine"]) == api.normalize(EVEN_A_DFA)
    # NFA 장에서는 DFA도 받아서 NFA 형식으로 바꾼다
    as_nfa = api.load_machine(text, "nfa", ["a", "b"])
    assert as_nfa["ok"] and as_nfa["machine"]["transitions"]["even"]["a"] == ["odd"]
    # 스테이지 알파벳 순서를 따른다
    assert api.load_machine(text, "dfa", ["b", "a"])["machine"]["alphabet"] == ["b", "a"]


def test_load_machine_rejects_bad_files():
    good = json.loads(api.machine_json(EVEN_A_DFA))

    def variant(**changes):
        return json.dumps({**good, **changes})

    nfa = {**good, "type": "nfa", "transitions": {"even": {"a": ["odd"]}}}
    cases = [
        ("{", "dfa", None),  # JSON 아님
        ("[1, 2]", "dfa", None),  # 객체 아님
        (variant(type="pda"), "dfa", None),
        (json.dumps(nfa), "dfa", None),  # DFA 장에 NFA
        (variant(alphabet=["a", "c"]), "dfa", ["a", "b"]),  # 스테이지 알파벳과 다름
        (variant(alphabet=["ab"]), "dfa", None),  # 자유 연습 알파벳 규칙 위반
        (variant(states=[f"q{i}" for i in range(api.MAX_LOADED_STATES + 1)], transitions={}, start="", accept=[]),
         "dfa", None),
        (variant(states=["even", "even"]), "dfa", None),
        (variant(states=["e,ven", "odd"], start="", accept=[], transitions={}), "dfa", None),
        (variant(start="nowhere"), "dfa", None),
        (variant(accept=["nowhere"]), "dfa", None),
        (variant(transitions={"even": {"c": "odd"}}), "dfa", None),
        (variant(transitions={"even": {"a": "nowhere"}}), "dfa", None),
        (variant(transitions={"ghost": {"a": "odd"}}), "dfa", None),
        (variant(transitions={"even": ["odd"]}), "dfa", None),  # 행이 객체가 아님
        (" " * (api.MAX_LOADED_MACHINE_CHARS + 1), "dfa", None),
    ]
    for text, chapter, alphabet in cases:
        result = api.load_machine(text, chapter, alphabet)
        assert not result["ok"] and result["error"], text[:60]


def test_load_machine_error_messages_name_the_problem():
    good = json.loads(api.machine_json(EVEN_A_DFA))
    ghost = api.load_machine(json.dumps({**good, "transitions": {"ghost": {"a": "odd"}}}), "dfa", None)
    not_object = api.load_machine(json.dumps({**good, "transitions": {"even": ["odd"]}}), "dfa", None)
    assert "상태 목록에 없는 상태 'ghost'" in ghost["error"]
    assert "'even' 행" in not_object["error"] and "상태 목록에 없는" not in not_object["error"]


def test_load_machine_keeps_unfinished_designs():
    """시작 상태가 없거나 전이가 빠진 기계도 불러온다 (편집기에서 마저 만들 수 있게)."""
    unfinished = {**EVEN_A_DFA, "start": "", "accept": [], "transitions": {"even": {"a": "odd"}}}
    result = api.load_machine(json.dumps(unfinished), "dfa", ["a", "b"])
    assert result["ok"] and result["machine"]["transitions"] == {"even": {"a": "odd"}}


# ---------- 경기 기록 내려받기 ----------

LOG_ROW = {"포인트": 1, "m": 3, "w": "aaabbb", "x": "", "y": "a", "z": "aabbb", "i": "0", "펌핑 결과": "aabbb", "득점": "나"}


def test_game_record_regular_break_win_has_proof():
    record = api.pumping_game_record("pump-01", "break", [3, 0], [LOG_ROW] * 3, "a^m b^m")
    assert "pump-01" in record and "나 3 : 0 Lemma (이김)" in record
    assert "정규 언어가 아니에요" in record
    assert "| 1 | 3 | aaabbb | λ | a |" in record  # 빈 x는 λ로
    assert "## 경기 기록지 → 증명문" in record and "Pumping Lemma에 모순" in record


def test_game_record_cfl_break_win_has_case_table_and_reason_when_unavailable():
    record = api.pumping_game_record("cfl-01", "break", [3, 1], [], "a^m b^m c^m")
    assert "## 경기 기록지 → 경우별 정리" in record and "| 경우 | 통하는 i |" in record
    record = api.pumping_game_record("cfl-01", "break", [3, 1], [], "a^7 b^7 c^7")
    assert "만들 수 없어요" in record


def test_game_record_defend_and_pumpable_have_no_proof_section():
    record = api.pumping_game_record("pump-03", "defend", [3, 2], [LOG_ROW], "")
    assert "막는 쪽" in record and "정규 언어예요" in record and "경기 기록지" not in record
    record = api.pumping_game_record("pump-01", "break", [1, 3], [LOG_ROW], "a^m")
    assert "(짐)" in record and "경기 기록지" not in record


def test_game_record_escapes_table_cells():
    row = {**LOG_ROW, "w": "a|b", "z": "x\ny"}
    record = api.pumping_game_record("pump-01", "break", [3, 0], [row], "a^m b^m")
    assert "a\\|b" in record and "x y" in record


# ---------- 튜링 머신 ----------


def test_parse_tm_cell():
    assert api.parse_tm_cell("") == {"ok": True, "move": None}
    assert api.parse_tm_cell(None) == {"ok": True, "move": None}
    assert api.parse_tm_cell(" q1, x , r ") == {"ok": True, "move": ["q1", "x", "R"]}
    assert api.parse_tm_cell(f"q1, {api.BLANK}, L")["move"] == ["q1", api.BLANK, "L"]
    # 키보드로 □를 적기 어려워서 _를 적으면 □로 바꾼다
    assert api.parse_tm_cell("q1, _, L")["move"] == ["q1", api.BLANK, "L"]
    for bad in ("q1", "q1, x", "q1, xy, R", "q1, x, S", "q1, , R", "q1, x, R, R"):
        assert not api.parse_tm_cell(bad)["ok"], bad


TM_ONLY_A = {"type": "tm", "states": ["q0", "acc"], "alphabet": ["a", "b"], "tape_alphabet": ["a", "b", api.BLANK],
             "start": "q0", "accept": ["acc"],
             "transitions": {"q0": {"a": ["q0", "a", "R"], api.BLANK: ["acc", api.BLANK, "R"]}}}


def test_run_turing_machine():
    run = api.run(TM_ONLY_A, "aa")
    assert run["type"] == "tm" and run["accepted"] and run["outcome"] == "accept" and run["steps"] == 3
    assert run["trace"][0] == "[q0] aa"
    assert api.run(TM_ONLY_A, "ab")["outcome"] == "halt"
    assert not api.run(TM_ONLY_A, "")["accepted"]  # 빈 문자열은 받아들이지 않는다


def test_run_turing_machine_rejects_long_input():
    """순간 표현이 테이프 전체를 담으므로 긴 입력은 실행하지 않는다. 상한 길이까지는 그대로 실행한다."""
    assert api.run(TM_ONLY_A, "a" * api.MAX_TM_WORD_LENGTH)["outcome"] == "accept"
    with pytest.raises(ValueError, match=f"{api.MAX_TM_WORD_LENGTH}글자까지만"):
        api.run(TM_ONLY_A, "a" * (api.MAX_TM_WORD_LENGTH + 1))


def test_grade_turing_machine_stage():
    result = api.grade("tm-01", TM_ONLY_A)
    assert not result["correct"] and result["counterexample"] == "a" and result["expected"] is False
    assert result["checked_length"] == 8 and not result["not_halting"]
    loop = {**TM_ONLY_A, "transitions": {"q0": {"a": ["q0", "a", "R"], "b": ["q0", "b", "R"],
                                                api.BLANK: ["q0", api.BLANK, "R"]}}}
    assert api.grade("tm-01", loop)["not_halting"]


def test_turing_machine_diagram_labels():
    dot = api.diagram(TM_ONLY_A, counterexample="ab")
    assert '[label="a ; a, R"]' in dot and f'[label="{api.BLANK} ; {api.BLANK}, R"]' in dot
    assert "penwidth" not in dot  # 튜링 머신은 반례 경로를 강조하지 않는다


def test_turing_machine_stage_list_hides_reference():
    stages = api.list_stages("tm")
    assert [s["id"] for s in stages] == ["tm-01", "tm-02", "tm-03"]
    assert all("reference" not in s for s in stages)


# ---------- NPDA ----------

NPDA_ANBN = {"type": "npda", "states": ["q0", "q1", "q2"], "alphabet": ["a", "b"], "stack_alphabet": ["z", "1"],
             "start": "q0", "accept": ["q2"],
             "transitions": [["q0", "a", "z", "q0", "1z"], ["q0", "a", "1", "q0", "11"], ["q0", "b", "1", "q1", ""],
                             ["q1", "b", "1", "q1", ""], ["q0", "λ", "z", "q2", "z"], ["q1", "λ", "z", "q2", "z"]]}


def test_run_npda_returns_accepting_path():
    result = api.run(NPDA_ANBN, "ab")
    assert result["type"] == "npda" and result["accepted"] and result["outcome"] == "accept"
    assert result["trace"] == [["q0", "ab", "z"], ["q0", "b", "1z"], ["q1", "λ", "z"], ["q2", "λ", "z"]]
    assert roundtrips_as_json(result)
    rejected = api.run(NPDA_ANBN, "aab")
    assert rejected["outcome"] == "reject" and rejected["trace"] == [] and not rejected["cut"]


def test_run_npda_rejects_too_long_input():
    with pytest.raises(ValueError):
        api.run(NPDA_ANBN, "a" * (api.MAX_NPDA_WORD_LENGTH + 1))


def test_grade_refuses_invalid_npda_and_tm():
    """유한 확인은 제출한 기계의 알파벳으로도 문자열을 만들어서, 오류가 있는 기계는 채점하지 않고 ValueError를 낸다.
    예: 입력 기호에 λ가 있으면 정답 기계도 문자열 "λ"를 λ 전이로 받아들일 수 있어서 기대 판정이 틀린다."""
    with pytest.raises(ValueError, match="오류가 있어서 채점할 수 없어요"):
        api.grade("npda-01", dict(NPDA_ANBN, alphabet=["a", "b", "λ"]))
    bad_tm = {"type": "tm", "states": ["q0"], "alphabet": ["a", "b", "ab"], "start": "q0", "accept": [], "transitions": {}}
    with pytest.raises(ValueError, match="오류가 있어서 채점할 수 없어요"):
        api.grade("tm-01", bad_tm)


def test_grade_npda():
    right = api.grade("npda-01", NPDA_ANBN)
    assert right["correct"] and right["checked_length"] == 9 and not right["search_limit"]
    assert roundtrips_as_json(right)
    wrong = api.grade("npda-02", NPDA_ANBN)
    assert not wrong["correct"] and wrong["counterexample"] == "ba" and wrong["expected"] is True


@pytest.mark.parametrize("row, expected", [
    (("q0", "a", "z", "q1", "1z"), {"ok": True, "rule": ["q0", "a", "z", "q1", "1z"]}),
    (("q0", "λ", "z", "q1", None), {"ok": True, "rule": ["q0", "λ", "z", "q1", ""]}),
    (("q0", "a", "1", "q1", " λ "), {"ok": True, "rule": ["q0", "a", "1", "q1", ""]}),
    (("q0", "a", "z", "q1", "1 z"), {"ok": True, "rule": ["q0", "a", "z", "q1", "1z"]}),
    ((None, None, None, None, None), {"ok": True, "rule": None}),
    (("", "", "", "", ""), {"ok": True, "rule": None}),
])
def test_parse_npda_row(row, expected):
    assert api.parse_npda_row(*row) == expected


@pytest.mark.parametrize("row, part", [
    (("q0", None, "z", "q1", "1z"), "모두 골라주세요"),
    ((None, None, None, None, "1z"), "모두 골라주세요"),
    (("q0", "a", "z", "q1", "1λ"), "혼자 적을 때만"),
])
def test_parse_npda_row_errors(row, part):
    result = api.parse_npda_row(*row)
    assert not result["ok"] and part in result["error"]


def test_npda_diagram_uses_textbook_labels():
    dot = api.diagram(NPDA_ANBN, counterexample="ab")
    assert '"q0" -> "q1" [label="b, 1, λ"]' in dot
    assert '"q0" -> "q0" [label="a, 1, 11\\na, z, 1z"]' in dot


# ---------- 펌핑 api 입력 확인 문구 (m과 i의 범위) ----------

BAD_M_VALUES = [0, 21, True, "3", 9]


@pytest.mark.parametrize("m", BAD_M_VALUES)
def test_bad_m_messages_per_function(m):
    """함수마다 받는 m의 범위와 문구: 정규 리시브·수비 1~20, 문맥자유 1~cfl_max_m(8), 막는 쪽 서브 1~max_serve(8)."""
    regular = None if m == 9 else "m은 1부터 20까지의 정수여야 해요."
    assert api.pumping_receive("pump-01", "a^m b^m", m)["error"] == regular
    assert api.pumping_receive("cfl-01", "a^m b^m c^m", m)["error"] == "m은 1부터 8까지의 정수여야 해요."
    assert api.cfl_defend("cfl-01", "aaabbbccc", m)["error"] == "m은 1부터 8까지의 정수여야 해요."
    assert api.pumping_computer_receive("pump-01", m)["error"] == "m은 1부터 8까지 고를 수 있어요."
    assert api.cfl_computer_receive("cfl-01", m)["error"] == "m은 1부터 8까지 고를 수 있어요."
    assert api.pumping_best_receive("pump-01", m)["error"] == "m은 1부터 8까지 고를 수 있어요."
    assert api.cfl_best_receive("cfl-01", m)["error"] == "m은 1부터 8까지 고를 수 있어요."
    if m != 9:
        assert api.pumping_defend("pump-01", "aaabbb", m)["error"] == "m은 1부터 20까지의 정수여야 해요."


@pytest.mark.parametrize("i", [1, True, 2.0, 6, "2"])
def test_bad_smash_i_message(i):
    expected = "i는 0, 2, 3, 4, 5 중에서 골라야 해요."
    rejected = {"ok": False, "error": expected, "pumped": None, "in_language": None}
    assert api.pumping_smash("pump-01", "aaabbb", 3, 0, 1, i) == rejected
    assert api.cfl_smash("cfl-01", "aaabbbccc", 3, [0, 1, 1, 2], i) == rejected


def test_computer_smash_seed_picks_like_the_engine():
    """seed를 주면 엔진에 random.Random(seed)를 넘긴 것과 같고, seed가 없으면 통하는 i 중 가장 작은 값이다."""
    import random

    from catching_lemma.engine.cfl_pumping import cfl_computer_smash
    from catching_lemma.engine.pumping import computer_smash
    from catching_lemma.stages import load_pumping_stages

    lang = next(s for s in load_pumping_stages("pumping") if s.id == "pump-01").language
    cfl_lang = next(s for s in load_pumping_stages("cfl_pumping") if s.id == "cfl-01").language
    word, cfl_word, cuts = "aaaabbbb", "aaaabbbbcccc", [0, 1, 1, 2]
    for seed in [None, 0, 1, 7, 12345]:
        rng = None if seed is None else random.Random(seed)
        i = computer_smash(lang, word, 0, 1, rng)
        assert api.pumping_computer_smash("pump-01", word, 4, 0, 1, seed=seed)["i"] == i
        rng = None if seed is None else random.Random(seed)
        i = cfl_computer_smash(cfl_lang, cfl_word, tuple(cuts), rng)
        assert api.cfl_computer_smash("cfl-01", cfl_word, 4, cuts, seed=seed)["i"] == i
    assert api.pumping_computer_smash("pump-01", word, 4, 0, 1)["i"] == 0  # i = 0, 2, 3, 4, 5 모두 통하면 가장 작은 0


# ---------- 막는 쪽 리시브: 정규·문맥자유 게임이 같은 방식으로 고른다 ----------


@pytest.mark.parametrize("stage_id", ["pump-01", "pump-03", "pump-05"])
def test_regular_computer_receive_matches_engine(stage_id):
    """정규 게임의 컴퓨터 리시브와 최선 리시브 목록이 엔진 계산(점수 → 선택, 후보마다 바로 확인)과 같다."""
    import random

    from catching_lemma.engine.pumping import best_receives, receive_scores
    from catching_lemma.engine.pumping_common import mistake_rate, pick_receive
    from catching_lemma.stages import load_pumping_stages

    lang = next(s for s in load_pumping_stages("pumping") if s.id == stage_id).language
    for m in (2, 4):
        for point in (0, 1, 2):
            for seed in (0, 3, 99):
                choice = pick_receive(receive_scores(lang, m), random.Random(seed), mistake_rate(point))
                got = api.pumping_computer_receive(stage_id, m, point=point, seed=seed)
                assert (got["word"], got["mode"]) == (choice.word, choice.mode)
        winning, total = best_receives(lang, m)  # 점수 없이 후보마다 확인하는 길
        best = api.pumping_best_receive(stage_id, m)
        assert (best["winning_words"], best["winning_count"], best["total"]) == (winning[:3], len(winning), total)


def test_diagram_engine_handles_any_theme_value():
    """api.diagram이 받는 테마 값은 그대로 그림 엔진까지 가도 같은 색이 된다 (테마 값은 한 곳에서 확인한다)."""
    from catching_lemma.diagram import FOREGROUND
    from catching_lemma.engine import automaton_from_dict

    for theme in ["light", "dark", None, "sepia", ""]:
        assert api.diagram(DFA_WRONG, theme=theme) == api.diagram(DFA_WRONG, theme=theme if theme in ("light", "dark") else None)
    dot = api.diagram(DFA_WRONG, theme=None)
    assert f'fontcolor="{FOREGROUND[None]}"' in dot
    assert automaton_from_dict(DFA_WRONG).is_valid()


def test_to_dot_checks_theme_value_itself():
    """테마 값은 그림 엔진(to_dot)이 확인한다: 화면이나 api를 거치지 않고 불러도 모르는 값은 회색이다."""
    from catching_lemma.diagram import FOREGROUND, to_dot
    from catching_lemma.engine import automaton_from_dict

    machine = automaton_from_dict(DFA_WRONG)
    for theme, color in [("light", FOREGROUND["light"]), ("dark", FOREGROUND["dark"]), (None, FOREGROUND[None]),
                         ("sepia", FOREGROUND[None]), (["dark"], FOREGROUND[None])]:
        assert f'fontcolor="{color}"' in to_dot(machine, theme=theme), theme
