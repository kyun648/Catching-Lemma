"""튜링 기계 (교재 Linz 6판 정의 9.1~9.3의 표준 튜링 기계).

M = (Q, Σ, Γ, δ, q0, □, F)
- 테이프는 양쪽으로 무한하고, 쓰지 않은 칸은 모두 빈칸(□)이다.
- δ: Q × Γ → Q × Γ × {L, R}는 부분 함수이고 결정적이다 (상태와 읽은 기호마다 전이가 많아야 하나).
- 입력 w를 테이프에 쓰고, 시작 상태에서 w의 맨 왼쪽 글자 위에 헤드를 두고 시작한다.
- 전이가 정의되지 않은 상황이 되면 멈춘다(halt).
- 받아들이는 언어는 L(M) = { w ∈ Σ⁺ : q0 w ⊢* x1 qf x2, qf ∈ F } 이다. 종료 상태에 들어가는 순간 받아들인다고 보고 실행을 끝낸다.
  빈 문자열은 교재의 정의처럼 언어에서 뺀다.

멈추지 않는 기계가 있으므로 실행은 언제나 단계 수 상한(max_steps) 안에서만 한다.

    {
      "type": "tm",
      "states": ["q0", "q1"],
      "alphabet": ["a", "b"],            # 입력 기호 Σ
      "tape_alphabet": ["a", "b", "x", "□"],  # 테이프 기호 Γ (Σ와 빈칸을 포함)
      "start": "q0",
      "accept": ["q1"],
      "transitions": {"q0": {"a": ["q0", "x", "R"], "□": ["q1", "□", "L"]}}
    }
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from . import finite_check
from .dfa import Issue

BLANK = "□"
BLANK_ALIAS = "_"  # 키보드로 □를 적기 어려워서, 편집기에서 _를 적으면 □로 바꾼다. 그래서 _는 테이프 기호로 쓰지 않는다
MOVES = ("L", "R")
MAX_TM_STEPS = 2000  # 화면에서 한 번 실행할 때 허용하는 이동 수. 넘으면 "멈추지 않음(상한)"으로 본다
MAX_TM_WORD_LENGTH = 100  # 화면에서 실행하는 입력의 최대 길이. 순간 표현 하나가 테이프 전체를 담아서, 길이 × 200개만큼 글자를 만든다
TM_CHECK_STEPS = 1000  # 채점에서 문자열 하나에 허용하는 이동 수 (스테이지 정답 기계는 확인 범위에서 100번 안쪽으로 끝난다)
TM_CHECK_MAX_LENGTH = 8  # 채점에서 확인하는 문자열 길이의 상한
TM_CHECK_WORDS = 1100  # 채점에서 확인하는 문자열 수의 상한. 이 안에 전부 드는 길이까지만 확인한다
RESERVED_CHARS = ",{}"


@dataclass
class TMRunResult:
    """문자열 하나를 실행한 결과.

    outcome: "accept"(종료 상태에 들어감), "halt"(종료 상태가 아닌 곳에서 멈춤), "limit"(단계 상한까지 멈추지 않음)
    configurations: 순간 표현 목록 (처음 상태 포함). 화면 표시용이라 앞쪽 max_shown개까지만 담는다.
    """

    outcome: str
    steps: int
    configurations: list[str]
    truncated: bool = False

    @property
    def accepted(self) -> bool:
        return self.outcome == "accept"


@dataclass
class TM:
    states: list[str]
    alphabet: list[str]
    tape_alphabet: list[str]
    start: str
    accept: set[str]
    transitions: dict[str, dict[str, tuple[str, str, str]]] = field(default_factory=dict)

    # ---------- 변환 ----------

    @classmethod
    def from_dict(cls, data: dict) -> "TM":
        alphabet = list(data.get("alphabet", []))
        tape = list(data.get("tape_alphabet", []))
        for sym in alphabet + [BLANK]:  # Γ는 언제나 Σ와 빈칸을 포함한다
            if sym not in tape:
                tape.append(sym)
        transitions: dict[str, dict[str, tuple[str, str, str]]] = {}
        for src, row in data.get("transitions", {}).items():
            transitions[src] = {}
            for sym, move in row.items():
                transitions[src][sym] = tuple(move) if isinstance(move, (list, tuple)) else move
        return cls(
            states=list(data.get("states", [])),
            alphabet=alphabet,
            tape_alphabet=tape,
            start=data.get("start", ""),
            accept=set(data.get("accept", [])),
            transitions=transitions,
        )

    def to_dict(self) -> dict:
        return {
            "type": "tm",
            "states": list(self.states),
            "alphabet": list(self.alphabet),
            "tape_alphabet": list(self.tape_alphabet),
            "start": self.start,
            "accept": sorted(self.accept),
            "transitions": {s: {sym: list(m) for sym, m in row.items()} for s, row in self.transitions.items()},
        }

    # ---------- 검증 ----------

    def validate(self) -> list[Issue]:
        """설계 문제를 모두 찾는다. error가 하나라도 있으면 실행·채점하지 않는다."""
        issues: list[Issue] = []
        state_set = set(self.states)
        tape_set = set(self.tape_alphabet)

        if not self.states:
            issues.append(Issue("error", "상태가 하나도 없어요."))
        if len(state_set) != len(self.states):
            issues.append(Issue("error", "같은 이름의 상태가 두 번 이상 있어요."))
        for s in self.states:
            if any(c in s for c in RESERVED_CHARS):
                issues.append(Issue("error", f"상태 이름 '{s}'에는 쉼표(,)나 중괄호({{ }})를 쓸 수 없어요."))
        for sym in self.tape_alphabet:
            if len(sym) != 1 or sym.isspace() or sym == ",":
                issues.append(Issue("error", f"테이프 기호 '{sym}'는 쉼표와 빈칸이 아닌 한 글자여야 해요."))
            elif sym == BLANK_ALIAS:
                issues.append(Issue("error", f"'{BLANK_ALIAS}'는 빈칸 {BLANK}을 키보드로 적는 기호라서 테이프 기호로 쓸 수 없어요."))
        if BLANK in self.alphabet:
            issues.append(Issue("error", f"빈칸 {BLANK}은 입력 기호가 될 수 없어요."))
        if self.start not in state_set:
            issues.append(Issue("error", "시작 상태를 정해주세요."))
        for s in sorted(self.accept - state_set):
            issues.append(Issue("error", f"종료 상태 '{s}'가 상태 목록에 없어요."))

        for src, row in self.transitions.items():
            if src not in state_set:
                issues.append(Issue("error", f"전이표에 없는 상태 '{src}'가 있어요."))
                continue
            for sym, move in row.items():
                where = f"δ({src}, {sym})"
                if sym not in tape_set:
                    issues.append(Issue("error", f"{where}: '{sym}'는 테이프 기호가 아니에요."))
                if not (isinstance(move, tuple) and len(move) == 3):
                    issues.append(Issue("error", f"{where}: '상태, 쓸 기호, L 또는 R' 세 가지를 적어주세요."))
                    continue
                dst, write, direction = move
                if dst not in state_set:
                    issues.append(Issue("error", f"{where}: 없는 상태 '{dst}'로 가요."))
                if write not in tape_set:
                    issues.append(Issue("error", f"{where}: 쓸 기호 '{write}'가 테이프 기호에 없어요."))
                if direction not in MOVES:
                    issues.append(Issue("error", f"{where}: 이동은 L 또는 R이어야 해요."))

        if not any(i.level == "error" for i in issues):
            for src in sorted(self.accept):
                if self.transitions.get(src):
                    issues.append(Issue("warning", f"종료 상태 {src}에 들어가면 바로 받아들이고 멈춰서, "
                                                   f"{src}에서 나가는 전이는 쓰이지 않아요."))
        return issues

    def is_valid(self) -> bool:
        return not any(i.level == "error" for i in self.validate())

    # ---------- 실행 ----------

    def run(self, word: str, max_steps: int = MAX_TM_STEPS, max_shown: int = 200) -> TMRunResult:
        """w를 실행한다. 호출 전에 is_valid()를 확인할 것."""
        tape = {i: ch for i, ch in enumerate(word)}
        head, state, steps = 0, self.start, 0
        shown = [self._configuration(tape, head, state)]
        truncated = False

        def record() -> None:
            nonlocal truncated
            if len(shown) < max_shown:
                shown.append(self._configuration(tape, head, state))
            else:
                truncated = True

        while True:
            if state in self.accept:
                return TMRunResult("accept", steps, shown, truncated)
            move = self.transitions.get(state, {}).get(tape.get(head, BLANK))
            if move is None:
                return TMRunResult("halt", steps, shown, truncated)
            if steps >= max_steps:
                return TMRunResult("limit", steps, shown, True)
            state, write, direction = move
            if write == BLANK:
                tape.pop(head, None)
            else:
                tape[head] = write
            head += 1 if direction == "R" else -1
            steps += 1
            record()

    def accepts(self, word: str, max_steps: int = MAX_TM_STEPS) -> bool | None:
        """받아들이면 True, 멈추거나 거부하면 False, 단계 상한까지 멈추지 않으면 None. 빈 문자열은 언제나 False."""
        if word == "":
            return False
        outcome = self.run(word, max_steps=max_steps, max_shown=1).outcome
        return None if outcome == "limit" else outcome == "accept"

    @staticmethod
    def _configuration(tape: dict[int, str], head: int, state: str) -> str:
        """교재의 순간 표현 x1 q x2: 헤드는 q 바로 뒤 글자 위에 있다. 양쪽 끝의 빈칸은 헤드 근처가 아니면 생략한다."""
        cells = [i for i, ch in tape.items() if ch != BLANK]
        lo = min(cells + [head])
        hi = max(cells + [head])
        left = "".join(tape.get(i, BLANK) for i in range(lo, head))
        right = "".join(tape.get(i, BLANK) for i in range(head, hi + 1))
        return f"{left} [{state}] {right}".strip()


def check_length(symbol_count: int) -> int:
    """길이 1부터 이 길이까지의 문자열 전체가 TM_CHECK_WORDS개 안에 드는 가장 긴 길이 (TM_CHECK_MAX_LENGTH 이하)."""
    total, length = 0, 0
    while length < TM_CHECK_MAX_LENGTH and total + symbol_count ** (length + 1) <= TM_CHECK_WORDS:
        length += 1
        total += symbol_count**length
    return length


def check_words(alphabet: Sequence[str], other_alphabet: Sequence[str] = ()):
    """채점에서 확인하는 문자열: 길이 1 ~ check_length인 모든 문자열을 짧은 순(같은 길이는 사전순)으로.

    other_alphabet(제출한 기계의 알파벳)에만 있는 글자가 섞인 문자열도, 두 알파벳을 합친 기호 수로 정한 길이까지 확인한다
    (finite_check.check_words).
    """
    return finite_check.check_words(alphabet, list(other_alphabet), check_length, include_empty=False)


def find_tm_counterexample(candidate: TM, reference: TM) -> tuple[str, bool, bool | None] | None:
    """두 기계의 판정이 다른 가장 짧은 문자열 (문자열, 정답 기계의 판정, 후보의 판정)을 찾는다. 없으면 None.

    두 튜링 기계가 같은 언어를 받아들이는지는 판정할 수 없는 문제라서, check_words의 문자열만 확인하는 유한 확인이다.
    확인하는 문자열은 두 기계의 알파벳을 합쳐서 만든다 (후보에만 있는 글자를 받아들이는 기계도 잡아낸다).
    정답 기계의 알파벳 밖의 글자가 섞인 문자열은 스테이지 언어에 들지 않으므로, 정답 기계를 돌리지 않고 거부로 본다
    (정답 기계는 작업용 표식 x, y 같은 테이프 기호를 읽으면 받아들일 수도 있어서).
    후보의 판정이 None이면 그 문자열에서 TM_CHECK_STEPS번 안에 멈추지 않았다는 뜻이다.
    """
    reference_letters = set(reference.alphabet)
    for word in check_words(reference.alphabet, candidate.alphabet):
        expected = reference.accepts(word, TM_CHECK_STEPS) if reference_letters.issuperset(word) else False
        got = candidate.accepts(word, TM_CHECK_STEPS)
        if got != expected:
            return word, bool(expected), got
    return None
