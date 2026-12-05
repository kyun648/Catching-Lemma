"""스테이지 정의(JSON) 불러오기와 채점."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .engine import (
    DFA,
    NFA,
    NPDA,
    TM,
    TooManyStatesError,
    automaton_from_dict,
    find_counterexample,
    minimal_state_count,
)
from .engine.pumping_common import BlockLanguage
# 두 엔진에 같은 이름의 함수(check_length 등)가 있어서 모듈 이름을 붙여 부른다
from .engine import npda as npda_engine
from .engine import tm as tm_engine

STAGE_DIR = Path(__file__).parent / "stage_data"


@dataclass
class Stage:
    id: str
    chapter: str  # "dfa", "nfa", "npda" 또는 "tm"
    title: str
    description: str
    alphabet: list[str]
    reference: DFA | NFA | NPDA | TM  # 정답 기계. 같은 언어이기만 하면 어떤 모양이든 정답으로 인정한다.
    hint: str = ""
    # 설명에 쓴 예시 문자열. 테스트에서 정답 기계와 맞는지 확인한다.
    examples_accept: list[str] = field(default_factory=list)
    examples_reject: list[str] = field(default_factory=list)

    @property
    def reference_dfa(self) -> DFA:
        return to_dfa(self.reference)


@dataclass
class GradeResult:
    correct: bool
    counterexample: str | None = None
    expected: bool | None = None  # 반례를 정답 기계가 받아들이는지
    used_states: int | None = None  # 플레이어 설계의 상태 수 (DFA는 완전한 DFA 기준)
    optimal_states: int | None = None  # 같은 언어의 최소 DFA 상태 수 (완전한 DFA 기준)
    too_large: bool = False  # NFA를 DFA로 바꾸다가 상태 수 상한을 넘어서 채점하지 못함
    # NPDA·튜링 머신: 같은 언어인지 판정할 수 없어서 길이 checked_length 이하의 문자열만 확인한다 (유한 확인)
    checked_length: int | None = None
    not_halting: bool = False  # 반례에서 플레이어의 튜링 머신이 단계 상한 안에 멈추지 않았음
    search_limit: bool = False  # 반례에서 플레이어의 NPDA를 탐색 상한 안에 끝까지 살펴보지 못했음
    stack_cut: bool = False  # 반례에서 플레이어의 NPDA가 거부했는데, 스택 높이 상한으로 버린 갈래가 있었음


def to_dfa(automaton: DFA | NFA) -> DFA:
    return automaton.to_dfa() if isinstance(automaton, NFA) else automaton


def load_stages(chapter: str | None = None) -> list[Stage]:
    """오토마타 설계 스테이지(DFA, NFA, NPDA, 튜링 머신). 펌핑 게임 스테이지는 load_pumping_stages()로 불러온다."""
    stages = []
    for path in sorted(STAGE_DIR.glob("*/*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["chapter"] in PUMPING_CHAPTERS:
            continue
        if chapter and data["chapter"] != chapter:
            continue
        examples = data.get("examples", {})
        stages.append(
            Stage(
                id=data["id"],
                chapter=data["chapter"],
                title=data["title"],
                description=data["description"],
                alphabet=data["alphabet"],
                reference=automaton_from_dict(data["reference"]),
                hint=data.get("hint", ""),
                examples_accept=examples.get("accept", []),
                examples_reject=examples.get("reject", []),
            )
        )
    return stages


def grade(stage: Stage, candidate: DFA | NFA | NPDA | TM) -> GradeResult:
    """플레이어 설계를 정답 기계와 비교한다. 호출 전에 candidate.is_valid()를 확인할 것.

    NFA는 부분집합 구성으로 DFA로 바꾼 뒤 비교한다. 상태 수 비교는 DFA 챕터에서만 의미가 있다.
    바꾼 DFA가 상태 수 상한을 넘으면 채점하지 않고 too_large=True를 돌려준다.
    NPDA와 튜링 머신은 grade_npda, grade_tm으로 유한 확인을 한다.
    """
    if isinstance(stage.reference, TM):
        return grade_tm(stage, candidate)
    if isinstance(stage.reference, NPDA):
        return grade_npda(stage, candidate)
    reference = stage.reference_dfa
    optimal = minimal_state_count(reference)
    try:
        candidate_dfa = to_dfa(candidate)
    except TooManyStatesError:
        return GradeResult(correct=False, too_large=True, optimal_states=optimal)
    cex = find_counterexample(candidate_dfa, reference)
    if cex is None:
        if isinstance(candidate, NFA):
            used = len(candidate.states)
        else:
            used = candidate.completed_state_count()
        return GradeResult(correct=True, used_states=used, optimal_states=optimal)
    return GradeResult(
        correct=False,
        counterexample=cex,
        expected=reference.accepts(cex),
        optimal_states=optimal,
    )


def _require_valid(candidate: NPDA | TM) -> None:
    """유한 확인은 후보의 알파벳으로도 확인할 문자열을 만들어서, 오류가 있는 기계(예: λ나 여러 글자가 입력 기호)는
    채점 결과가 틀릴 수 있다. 화면은 오류를 먼저 고치게 하지만, api.grade를 직접 부르는 경우를 위해 여기서도 막는다."""
    errors = [i.message for i in candidate.validate() if i.level == "error"]
    if errors:
        raise ValueError("기계에 오류가 있어서 채점할 수 없어요: " + " / ".join(errors))


def grade_tm(stage: Stage, candidate: TM) -> GradeResult:
    """튜링 머신 채점. 두 튜링 머신이 같은 언어인지는 판정할 수 없는 문제라서,
    길이 1 ~ checked_length의 모든 문자열에서 정답 기계와 판정이 같은지만 확인한다 (빈 문자열은 교재 정의처럼 뺀다).
    제출한 기계의 알파벳에 스테이지에 없는 글자가 있으면, 그 글자가 섞인 문자열도 더 짧은 길이까지 확인한다 (engine/finite_check.py).
    """
    if not isinstance(candidate, TM):
        raise TypeError("튜링 머신 스테이지에는 튜링 머신으로 답해야 해요.")
    _require_valid(candidate)
    length = tm_engine.check_length(len(stage.alphabet))
    found = tm_engine.find_tm_counterexample(candidate, stage.reference)
    if found is None:
        return GradeResult(correct=True, used_states=len(candidate.states), checked_length=length)
    word, expected, got = found
    return GradeResult(correct=False, counterexample=word, expected=expected, checked_length=length,
                       not_halting=got is None)


def grade_npda(stage: Stage, candidate: NPDA) -> GradeResult:
    """NPDA 채점. 두 npda가 같은 언어인지는 판정할 수 없는 문제라서,
    길이 0 ~ checked_length의 모든 문자열(빈 문자열 포함)에서 정답 기계와 판정이 같은지만 확인한다.
    제출한 기계의 알파벳에 스테이지에 없는 글자가 있으면, 그 글자가 섞인 문자열도 더 짧은 길이까지 확인한다 (engine/finite_check.py).
    """
    if not isinstance(candidate, NPDA):
        raise TypeError("NPDA 스테이지에는 NPDA로 답해야 해요.")
    _require_valid(candidate)
    length = npda_engine.check_length(len(stage.alphabet))
    found = npda_engine.find_npda_counterexample(candidate, stage.reference)
    if found is None:
        return GradeResult(correct=True, used_states=len(candidate.states), checked_length=length)
    word, expected, got = found
    # 받아들여야 하는데 거부했다면, 스택 높이 상한(npda.max_stack_height)으로 버린 갈래 때문일 수 있어서 알려준다
    stack_cut = expected and got is False and candidate.run(word, npda_engine.NPDA_CHECK_CONFIGS).cut
    return GradeResult(correct=False, counterexample=word, expected=expected, checked_length=length,
                       search_limit=got is None, stack_cut=stack_cut)


# ---------- 펌핑 게임 스테이지 ----------

# 펌핑 게임 장과, 그 장의 JSON에서 "막는 쪽이 이길 수 있는 언어인지"를 적는 키
PUMPING_CHAPTERS = {
    "pumping": "regular",  # 정규 펌핑 게임 (w = xyz)
    "cfl_pumping": "context_free",  # 문맥자유 펌핑 게임 (w = uvxyz)
}
MAX_SERVE = 8  # 막는 쪽에서 서브할 수 있는 m의 최대값. 스테이지 JSON의 max_serve로 더 낮출 수 있다.


@dataclass
class PumpingStage:
    id: str
    chapter: str  # "pumping" 또는 "cfl_pumping"
    title: str
    description: str
    notation: str  # 언어 표기 (LaTeX)
    condition_text: str  # 증명문에 쓰는 조건 설명. 예: "a의 개수와 b의 개수가 같다"
    language: BlockLanguage
    m_values: list[int]  # 깨는 쪽 게임에서 포인트마다 Lemma가 서브하는 m
    # 막는 쪽이 이길 수 있는 언어인지: 정규 펌핑 장은 정규 언어인지, 문맥자유 펌핑 장은 문맥자유 언어인지.
    # 화면에는 경기가 끝난 뒤에만 알려준다.
    pumpable: bool
    max_serve: int = MAX_SERVE  # 막는 쪽에서 서브할 수 있는 m의 최대값 (컴퓨터의 리시브 계산 시간 때문에 언어마다 다르게 둘 수 있다)
    hint: str = ""  # 깨는 쪽 힌트
    hint_defend: str = ""  # 막는 쪽 힌트
    examples_accept: list[str] = field(default_factory=list)
    examples_reject: list[str] = field(default_factory=list)
    sample_receive: str = ""  # 막을 수 없는 언어에서 이기는 w 템플릿 예시. 테스트에서만 쓰고 화면에는 보내지 않는다.
    # sample_receive로 증명문(정규) 또는 경우별 정리 표(문맥자유)를 자동으로 만들 수 있는지. 테스트에서만 쓴다.
    # 첫 블록이 m보다 짧은 w처럼 자동으로 정리할 수 없는 언어는 JSON에 false로 적는다.
    auto_proof: bool = True

    @property
    def regular(self) -> bool | None:
        """정규 언어인지. 정규 펌핑 장에서만 알 수 있다 (문맥자유 펌핑 장에서는 None)."""
        return self.pumpable if self.chapter == "pumping" else None

    @property
    def context_free(self) -> bool | None:
        """문맥자유 언어인지. 문맥자유 펌핑 장에서만 알 수 있다 (정규 펌핑 장에서는 None)."""
        return self.pumpable if self.chapter == "cfl_pumping" else None


def load_pumping_stages(chapter: str | None = "pumping") -> list[PumpingStage]:
    """펌핑 게임 스테이지. chapter가 None이면 두 장 모두 불러온다."""
    stages = []
    for path in sorted(STAGE_DIR.glob("*/*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["chapter"] not in PUMPING_CHAPTERS:
            continue
        if chapter and data["chapter"] != chapter:
            continue
        lang = data["language"]
        examples = data.get("examples", {})
        stages.append(
            PumpingStage(
                id=data["id"],
                chapter=data["chapter"],
                title=data["title"],
                description=data["description"],
                notation=lang["notation"],
                condition_text=lang["condition_text"],
                language=BlockLanguage(blocks=list(lang["blocks"]), constraint=lang["constraint"]),
                m_values=list(data["m_values"]),
                pumpable=bool(data[PUMPING_CHAPTERS[data["chapter"]]]),
                max_serve=int(data.get("max_serve", MAX_SERVE)),
                hint=data.get("hint", ""),
                hint_defend=data.get("hint_defend", ""),
                examples_accept=examples.get("accept", []),
                examples_reject=examples.get("reject", []),
                sample_receive=data.get("sample_receive", ""),
                auto_proof=bool(data.get("auto_proof", True)),
            )
        )
    return stages
