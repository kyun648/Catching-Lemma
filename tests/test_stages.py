import pytest

from catching_lemma.engine import BLANK, DFA, LAMBDA, NFA, NPDA, TM
from catching_lemma.engine import npda as npda_engine
from catching_lemma.engine.tm import TM_CHECK_STEPS, check_words
from catching_lemma.stages import grade, load_stages

STAGES = load_stages()
DFA_STAGES = [s for s in STAGES if s.chapter == "dfa"]
NFA_STAGES = [s for s in STAGES if s.chapter == "nfa"]
TM_STAGES = [s for s in STAGES if s.chapter == "tm"]
NPDA_STAGES = [s for s in STAGES if s.chapter == "npda"]


def test_stages_exist():
    assert len(DFA_STAGES) >= 3
    assert len(NFA_STAGES) >= 3


def test_stage_ids_unique():
    ids = [s.id for s in STAGES]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("stage", STAGES, ids=lambda s: s.id)
def test_reference_is_valid(stage):
    errors = [i.message for i in stage.reference.validate() if i.level == "error"]
    assert errors == []
    assert stage.reference.alphabet == stage.alphabet


@pytest.mark.parametrize("stage", DFA_STAGES, ids=lambda s: s.id)
def test_dfa_reference_is_complete(stage):
    assert isinstance(stage.reference, DFA)
    assert stage.reference.validate() == []


@pytest.mark.parametrize("stage", NFA_STAGES, ids=lambda s: s.id)
def test_nfa_reference_is_nfa(stage):
    assert isinstance(stage.reference, NFA)


@pytest.mark.parametrize("stage", STAGES, ids=lambda s: s.id)
def test_description_examples_match_reference(stage):
    """설명에 적은 예시 문자열이 정답 기계의 판정과 맞는지 확인한다."""
    assert stage.examples_accept or stage.examples_reject
    for word in stage.examples_accept:
        assert stage.reference.accepts(word), f"{word!r}는 받아들여야 함"
    for word in stage.examples_reject:
        assert not stage.reference.accepts(word), f"{word!r}는 거부해야 함"


@pytest.mark.parametrize("stage", STAGES, ids=lambda s: s.id)
def test_reference_grades_itself_correct(stage):
    result = grade(stage, stage.reference)
    assert result.correct


def test_wrong_dfa_answer_gives_counterexample():
    stage = next(s for s in STAGES if s.id == "dfa-01")
    # "a로 시작"만 확인하고 끝 글자를 무시하는 틀린 설계
    wrong = DFA.from_dict(
        {
            "states": ["s", "ok"],
            "alphabet": ["a", "b"],
            "start": "s",
            "accept": ["ok"],
            "transitions": {"s": {"a": "ok"}, "ok": {"a": "ok", "b": "ok"}},
        }
    )
    result = grade(stage, wrong)
    assert not result.correct
    assert result.counterexample == "a"  # a로 시작하지만 b로 끝나지 않음 → 거부해야 함
    assert result.expected is False


def test_wrong_nfa_answer_gives_counterexample():
    stage = next(s for s in STAGES if s.id == "nfa-01")
    # "마지막 글자가 a"로 잘못 이해한 설계
    wrong = NFA.from_dict(
        {
            "type": "nfa",
            "states": ["q0", "q1"],
            "alphabet": ["a", "b"],
            "start": "q0",
            "accept": ["q1"],
            "transitions": {"q0": {"a": ["q0", "q1"], "b": ["q0"]}},
        }
    )
    result = grade(stage, wrong)
    assert not result.correct
    assert result.counterexample == "a"  # 마지막 글자는 a지만 끝에서 두 번째 글자가 없음
    assert result.expected is False


def test_dfa_answer_accepted_in_nfa_stage():
    """NFA 스테이지에 DFA로 답해도 같은 언어면 정답이다 (DFA는 NFA의 특수한 경우)."""
    stage = next(s for s in STAGES if s.id == "nfa-01")
    assert grade(stage, stage.reference_dfa).correct


def test_too_large_nfa_is_not_graded():
    stage = next(s for s in STAGES if s.id == "nfa-01")
    n = 12  # 끝에서 12번째 글자가 a: 바꾼 DFA는 상태 2^12개
    transitions = {"q0": {"a": ["q0", "q1"], "b": ["q0"]}}
    for i in range(1, n):
        transitions[f"q{i}"] = {"a": [f"q{i + 1}"], "b": [f"q{i + 1}"]}
    big = NFA(states=[f"q{i}" for i in range(n + 1)], alphabet=["a", "b"], start="q0",
              accept={f"q{n}"}, transitions=transitions)
    result = grade(stage, big)
    assert result.too_large
    assert not result.correct
    assert result.counterexample is None


# ---------- 튜링 머신 스테이지 ----------


@pytest.mark.parametrize("stage", TM_STAGES, ids=lambda s: s.id)
def test_tm_reference_halts_on_every_checked_word(stage):
    """채점은 정답 기계의 판정을 기준으로 하므로, 확인하는 모든 문자열에서 정답 기계가 단계 상한 안에 멈춰야 한다."""
    for word in check_words(stage.alphabet):
        assert stage.reference.accepts(word, TM_CHECK_STEPS) is not None, word


def test_tm_stages_exist():
    """기본 스테이지 세 개가 있는지만 확인한다. 새 스테이지(tm-04 등)는 JSON 파일만 넣으면 되고 이 목록을 고칠 필요가 없다."""
    ids = [s.id for s in TM_STAGES]
    assert {"tm-01", "tm-02", "tm-03"} <= set(ids)
    assert len(ids) == len(set(ids))


def test_wrong_tm_answer_gives_counterexample():
    """aⁿbⁿ에 'a 다음 b'만 확인하는 틀린 기계 (개수를 세지 않음)."""
    stage = next(s for s in TM_STAGES if s.id == "tm-02")
    wrong = TM.from_dict({"type": "tm", "states": ["q0", "q1", "acc"], "alphabet": ["a", "b"], "start": "q0",
                          "accept": ["acc"],
                          "transitions": {"q0": {"a": ["q0", "a", "R"], "b": ["q1", "b", "R"]},
                                          "q1": {"b": ["q1", "b", "R"], BLANK: ["acc", BLANK, "R"]}}})
    result = grade(stage, wrong)
    # 가장 짧은 반례는 b: a가 0개여도 받아들인다 (n ≥ 1이어야 함)
    assert not result.correct and result.counterexample == "b" and result.expected is False


# ---------- NPDA 스테이지 ----------

# 정답 기계와 따로 적은 언어의 정의. 정답 기계가 확인하는 모든 문자열에서 이 정의와 맞아야 한다
NPDA_LANGUAGES = {
    "npda-01": lambda w: w == "a" * (len(w) // 2) + "b" * (len(w) // 2),  # aⁿbⁿ (n ≥ 0)
    "npda-02": lambda w: w.count("a") == w.count("b"),
    "npda-03": lambda w: len(w) > 0 and len(w) % 2 == 0 and w == w[::-1],  # wwᴿ (w ≠ λ)
}


def test_npda_stages_exist():
    assert [s.id for s in NPDA_STAGES] == list(NPDA_LANGUAGES)


@pytest.mark.parametrize("stage", NPDA_STAGES, ids=lambda s: s.id)
def test_npda_reference_matches_language_definition(stage):
    assert isinstance(stage.reference, NPDA)
    for word in npda_engine.check_words(stage.alphabet):
        assert stage.reference.accepts(word, npda_engine.NPDA_CHECK_CONFIGS) is NPDA_LANGUAGES[stage.id](word), word


def test_wrong_npda_answer_gives_counterexample():
    """aⁿbⁿ에 b를 읽은 뒤에도 a를 읽을 수 있는 틀린 기계: 가장 짧은 반례는 abab."""
    stage = next(s for s in NPDA_STAGES if s.id == "npda-01")
    wrong = NPDA.from_dict({"type": "npda", "states": ["q0", "q2"], "alphabet": ["a", "b"], "stack_alphabet": ["1"],
                            "start": "q0", "accept": ["q2"],
                            "transitions": [["q0", "a", "z", "q0", "1z"], ["q0", "a", "1", "q0", "11"],
                                            ["q0", "b", "1", "q0", ""], ["q0", LAMBDA, "z", "q2", "z"]]})
    result = grade(stage, wrong)
    assert not result.correct and result.counterexample == "abab" and result.expected is False
    assert result.checked_length == 9 and not result.search_limit


def test_npda_answer_with_exploding_lambda_loop_hits_search_limit():
    """정답에 λ로 a, b를 비결정적으로 쌓는 갈래를 붙이면 순간 표현이 너무 많아져서 채점 상한에 걸린다."""
    stage = next(s for s in NPDA_STAGES if s.id == "npda-01")
    data = stage.reference.to_dict()
    data["states"].append("q9")
    data["stack_alphabet"] += ["a", "b"]
    data["transitions"] += [["q0", LAMBDA, "z", "q9", "az"]] + [
        ["q9", LAMBDA, top, "q9", sym + top] for top in ("a", "b") for sym in ("a", "b")]
    result = grade(stage, NPDA.from_dict(data))
    assert not result.correct and result.search_limit


def test_npda_counterexample_reports_stack_height_cut():
    """빈 문자열을 받아들이려면 스택을 13칸 쌓아야 하는 기계: 상한(0 × 3 + 12)에 걸려 거부되고, 채점이 그 사실을 알려준다."""
    stage = next(s for s in NPDA_STAGES if s.id == "npda-01")
    tall = NPDA.from_dict({"type": "npda", "states": ["q0", "qf"], "alphabet": ["a", "b"], "stack_alphabet": ["x"],
                           "start": "q0", "accept": ["qf"],
                           "transitions": [["q0", LAMBDA, "z", "qf", "x" * 13 + "z"]]})
    result = grade(stage, tall)
    assert result.counterexample == "" and result.expected is True and result.stack_cut
    # 상한과 상관없이 틀린 기계는 stack_cut이 아니다
    assert not grade(stage, NPDA.from_dict({"type": "npda", "states": ["q0"], "alphabet": ["a", "b"], "start": "q0",
                                            "accept": [], "transitions": []})).stack_cut


def test_finite_check_catches_letters_outside_the_stage_alphabet():
    """정답 기계에 알파벳 c와 'c를 읽으면 종료 상태로' 전이를 더한 기계는 c를 받아들이므로 정답이 아니다.
    채점 문자열을 두 기계의 알파벳을 합쳐서 만들기 때문에 잡아낸다 (DFA·NFA 채점과 같은 방식)."""
    npda_stage = next(s for s in NPDA_STAGES if s.id == "npda-01")
    data = npda_stage.reference.to_dict()
    data["alphabet"] = data["alphabet"] + ["c"]
    data["transitions"].append(["q0", "c", "z", "q2", "z"])
    extra = NPDA.from_dict(data)
    assert extra.validate() == [] and extra.accepts("c")
    result = grade(npda_stage, extra)
    assert not result.correct and result.counterexample == "c" and result.expected is False

    tm_stage = next(s for s in TM_STAGES if s.id == "tm-01")
    data = tm_stage.reference.to_dict()
    data["alphabet"] = data["alphabet"] + ["c"]
    data["tape_alphabet"] = data["tape_alphabet"] + ["c"]
    accept = sorted(data["accept"])[0]
    data["transitions"].setdefault(data["start"], {})["c"] = [accept, "c", "R"]
    extra = TM.from_dict(data)
    assert not any(i.level == "error" for i in extra.validate()) and extra.accepts("c")
    result = grade(tm_stage, extra)
    assert not result.correct and result.counterexample == "c" and result.expected is False


def test_finite_check_words_keep_stage_coverage_and_stay_small():
    """스테이지 알파벳만 쓴 문자열은 전과 똑같이 확인하고, 다른 글자가 섞인 문자열은 합친 기호 수로 정한 길이까지만 더한다.
    글자가 아주 많은 기계도 확인할 문자열이 상한 근처에서 멈춘다."""
    plain = list(npda_engine.check_words(["a", "b"]))
    mixed = list(npda_engine.check_words(["a", "b"], ["a", "b", "c"]))
    assert [w for w in mixed if "c" not in w] == plain  # 스테이지 문자열은 그대로 (길이 9까지)
    with_c = [w for w in mixed if "c" in w]
    assert with_c[0] == "c" and max(map(len, with_c)) == npda_engine.check_length(3)  # 길이 6까지
    assert mixed == sorted(mixed, key=lambda w: (len(w), w))  # 짧은 순, 같은 길이는 사전순
    many = list(npda_engine.check_words(["a", "b"], [chr(c) for c in range(ord("c"), ord("c") + 40)]))
    assert len(many) < 2 * npda_engine.NPDA_CHECK_WORDS


def test_finite_check_rejects_words_with_letters_outside_the_reference_alphabet():
    """정답 기계의 작업용 표식(테이프 기호 y)이 후보의 입력 기호여도, y가 섞인 문자열의 기대 판정은 거부다.
    tm-02의 정답 기계는 문자열 "y"를 받아들이지만 "y"는 스테이지 언어에 들지 않는다."""
    stage = next(s for s in TM_STAGES if s.id == "tm-02")
    assert "y" in stage.reference.tape_alphabet and "y" not in stage.alphabet
    assert stage.reference.accepts("y", TM_CHECK_STEPS)
    data = stage.reference.to_dict()
    data["alphabet"] = data["alphabet"] + ["y"]
    with_y = TM.from_dict(data)
    assert with_y.is_valid() and with_y.accepts("y", TM_CHECK_STEPS)  # 정답 기계와 같은 전이라서 "y"를 받아들인다
    result = grade(stage, with_y)
    assert not result.correct and result.counterexample == "y" and result.expected is False
