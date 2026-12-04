"""비결정적 푸시다운 오토마타 (교재 Linz 6판 정의 7.1, 7.2의 npda).

M = (Q, Σ, Γ, δ, q0, z, F)
- δ: Q × (Σ ∪ {λ}) × Γ → Q × Γ*의 유한 부분집합. 스택 맨 위 기호 하나를 꺼내고 그 자리에 문자열을 넣는다.
  넣는 문자열의 맨 왼쪽 글자가 새 맨 위가 된다 (예: δ(q0, a, z) = {(q1, 0z)}는 z 위에 0을 쌓는다). λ를 넣으면 꺼내기만 한다.
- 스택이 비면 더 움직일 수 없다 (δ는 스택 맨 위 기호가 있어야 정의된다).
- 받아들이는 언어: L(M) = { w ∈ Σ* : (q0, w, z) ⊢* (p, λ, u), p ∈ F }. 입력을 끝까지 읽은 뒤 종료 상태에 있으면 받아들이고,
  스택 내용은 상관없다. 빈 문자열도 받아들일 수 있다.
- 순간 표현 (q, w, u): 상태, 아직 읽지 않은 입력, 스택 내용(맨 왼쪽이 맨 위).

λ 전이로 스택이 끝없이 쌓일 수 있으므로, 비결정 탐색에는 두 가지 상한을 둔다.
- 스택 높이 상한(입력 길이 × STACK_PER_SYMBOL + MAX_STACK_EXTRA): 이보다 높아지는 갈래는 살펴보지 않고 버린다.
  이렇게 버린 갈래로만 받아들일 수 있는 기계는 거부로 잘못 판정되지만, 이 게임의 스테이지에서는 그럴 일이 없다.
- 살펴보는 순간 표현 수 상한(MAX_NPDA_CONFIGS): 넘으면 판정하지 못한 것("limit")으로 본다.

    {
      "type": "npda",
      "states": ["q0", "q1"],
      "alphabet": ["a", "b"],             # 입력 기호 Σ
      "stack_alphabet": ["z", "0"],       # 스택 기호 Γ (스택 시작 기호 z 포함)
      "start": "q0",
      "accept": ["q1"],
      "transitions": [["q0", "a", "z", "q0", "0z"], ["q0", "λ", "z", "q1", "z"]]
    }

transitions의 각 항목은 [상태, 읽을 기호 또는 λ, 스택 맨 위, 다음 상태, 넣을 문자열("" = λ)]이다.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field

from . import finite_check
from .dfa import Issue
from .nfa import LAMBDA

STACK_START = "z"  # 교재처럼 스택 시작 기호는 z
MAX_NPDA_CONFIGS = 20_000  # 화면에서 한 번 판정할 때 살펴보는 순간 표현 수의 상한
MAX_NPDA_WORD_LENGTH = 100  # 화면에서 실행하는 입력의 최대 길이. 받아들이는 갈래의 순간 표현마다 남은 입력을 담는다
NPDA_CHECK_CONFIGS = 5_000  # 채점에서 문자열 하나에 살펴보는 순간 표현 수의 상한 (스테이지 정답 기계는 200개 안쪽)
STACK_PER_SYMBOL = 3  # 스택 높이 상한 = 입력 길이 × 이 값 + MAX_STACK_EXTRA. λ 전이로 끝없이 쌓는 갈래를 끊는다
MAX_STACK_EXTRA = 12
NPDA_CHECK_MAX_LENGTH = 9  # 채점에서 확인하는 문자열 길이의 상한
NPDA_CHECK_WORDS = 1100  # 채점에서 확인하는 문자열 수의 상한 (빈 문자열 포함). 이 안에 전부 드는 길이까지만 확인한다
RESERVED_CHARS = ",{}"

Rule = tuple[str, str, str, str, str]  # (상태, 읽을 기호 또는 λ, 스택 맨 위, 다음 상태, 넣을 문자열)
Config = tuple[str, int, str]  # (상태, 읽은 글자 수, 스택 내용: 맨 왼쪽이 맨 위)


@dataclass
class NPDARunResult:
    """문자열 하나를 판정한 결과.

    outcome: "accept", "reject"(모든 갈래가 막히거나 스택 높이 상한에서 버려짐), "limit"(순간 표현 수 상한에 걸림)
    path: 받아들였으면 받아들이는 갈래 하나의 순간 표현 목록 (q, 남은 입력, 스택)
    explored: 살펴본 순간 표현 수
    cut: 스택 높이 상한을 넘어서 버린 갈래가 있었는지
    """

    outcome: str
    path: list[tuple[str, str, str]]
    explored: int
    cut: bool = False

    @property
    def accepted(self) -> bool:
        return self.outcome == "accept"


@dataclass
class NPDA:
    states: list[str]
    alphabet: list[str]
    stack_alphabet: list[str]
    start: str
    accept: set[str]
    rules: list[Rule] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "NPDA":
        stack = list(data.get("stack_alphabet", []))
        if STACK_START not in stack:
            stack.insert(0, STACK_START)
        rules = []
        for item in data.get("transitions", []):
            if isinstance(item, (list, tuple)) and len(item) == 5:
                state, read, top, nxt, push = (str(x) if x is not None else "" for x in item)
                rules.append((state, read, top, nxt, "" if push == LAMBDA else push))
            else:
                rules.append(tuple(item) if isinstance(item, (list, tuple)) else (item,))
        return cls(
            states=list(data.get("states", [])),
            alphabet=list(data.get("alphabet", [])),
            stack_alphabet=stack,
            start=data.get("start", ""),
            accept=set(data.get("accept", [])),
            rules=rules,
        )

    def to_dict(self) -> dict:
        return {
            "type": "npda",
            "states": list(self.states),
            "alphabet": list(self.alphabet),
            "stack_alphabet": list(self.stack_alphabet),
            "start": self.start,
            "accept": sorted(self.accept),
            "transitions": sorted(list(r) for r in set(self.rules) if len(r) == 5),
        }

    # ---------- 검증 ----------

    def validate(self) -> list[Issue]:
        issues: list[Issue] = []
        state_set = set(self.states)
        stack_set = set(self.stack_alphabet)
        if not self.states:
            issues.append(Issue("error", "상태가 하나도 없어요."))
        if len(state_set) != len(self.states):
            issues.append(Issue("error", "같은 이름의 상태가 두 번 이상 있어요."))
        for s in self.states:
            if any(c in s for c in RESERVED_CHARS):
                issues.append(Issue("error", f"상태 이름 '{s}'에는 쉼표(,)나 중괄호({{ }})를 쓸 수 없어요."))
        for sym in self.stack_alphabet:
            if len(sym) != 1 or sym.isspace() or sym in (",", LAMBDA):
                issues.append(Issue("error", f"스택 기호 '{sym}'는 쉼표·빈칸·{LAMBDA}가 아닌 한 글자여야 해요."))
        # 입력 기호도 같은 검사를 한다. λ가 입력 기호면 '읽지 않고 움직이는 전이'와 구별할 수 없고,
        # 여러 글자나 빈 기호, 중복이 있으면 채점에서 확인하는 문자열이 겹치거나 순서가 깨진다 (finite_check)
        for sym in self.alphabet:
            if not isinstance(sym, str) or len(sym) != 1 or sym.isspace() or sym in (",", LAMBDA):
                issues.append(Issue("error", f"입력 기호 '{sym}'는 쉼표·빈칸·{LAMBDA}가 아닌 한 글자여야 해요."))
        if len(set(self.alphabet)) != len(self.alphabet):
            issues.append(Issue("error", "같은 입력 기호가 두 번 이상 있어요."))
        if self.start not in state_set:
            issues.append(Issue("error", "시작 상태를 정해주세요."))
        for s in sorted(self.accept - state_set):
            issues.append(Issue("error", f"종료 상태 '{s}'가 상태 목록에 없어요."))
        readable = set(self.alphabet) | {LAMBDA}
        for n, rule in enumerate(self.rules, start=1):
            if len(rule) != 5:
                issues.append(Issue("error", f"{n}번째 전이: 다섯 칸(상태, 읽을 기호, 스택 맨 위, 다음 상태, 넣을 문자열)을 채워주세요."))
                continue
            state, read, top, nxt, push = rule
            where = f"δ({state}, {read}, {top})"
            if state not in state_set:
                issues.append(Issue("error", f"{where}: 없는 상태 '{state}'에서 출발해요."))
            if read not in readable:
                issues.append(Issue("error", f"{where}: 읽을 기호는 입력 기호나 {LAMBDA}여야 해요."))
            if top not in stack_set:
                issues.append(Issue("error", f"{where}: 스택 맨 위 '{top}'가 스택 기호가 아니에요."))
            if nxt not in state_set:
                issues.append(Issue("error", f"{where}: 없는 상태 '{nxt}'로 가요."))
            bad = sorted(set(push) - stack_set)
            if bad:
                issues.append(Issue("error", f"{where}: 넣을 문자열에 스택 기호가 아닌 글자({', '.join(bad)})가 있어요."))
        return issues

    def is_valid(self) -> bool:
        return not any(i.level == "error" for i in self.validate())

    # ---------- 실행 ----------

    def run(self, word: str, max_configs: int = MAX_NPDA_CONFIGS) -> NPDARunResult:
        """모든 갈래를 너비 우선으로 살펴본다. 받아들이는 갈래를 찾으면 그 갈래의 순간 표현을 돌려준다.

        같은 순간 표현은 한 번만 살펴본다. 스택이 max_stack_height(word)보다 높아지는 갈래는 버리고 cut에 표시한다.
        살펴본 순간 표현이 max_configs개에 이르면 "limit"이다.
        """
        moves: dict[tuple[str, str, str], list[tuple[str, str]]] = {}
        for state, read, top, nxt, push in self.rules:
            moves.setdefault((state, read, top), []).append((nxt, push))
        max_stack = max_stack_height(word)
        start: Config = (self.start, 0, STACK_START)
        parent: dict[Config, Config | None] = {start: None}
        queue = deque([start])
        cut = False
        while queue:
            config = queue.popleft()
            state, pos, stack = config
            if pos == len(word) and state in self.accept:
                return NPDARunResult("accept", self._path(config, parent, word), len(parent), cut)
            if not stack:
                continue
            top, rest = stack[0], stack[1:]
            options = [(LAMBDA, pos)] + ([(word[pos], pos + 1)] if pos < len(word) else [])
            for read, new_pos in options:
                for nxt, push in moves.get((state, read, top), []):
                    new_stack = push + rest
                    if len(new_stack) > max_stack:
                        cut = True
                        continue
                    child = (nxt, new_pos, new_stack)
                    if child in parent:
                        continue
                    if len(parent) >= max_configs:
                        return NPDARunResult("limit", [], len(parent), cut)
                    parent[child] = config
                    queue.append(child)
        return NPDARunResult("reject", [], len(parent), cut)

    def accepts(self, word: str, max_configs: int = MAX_NPDA_CONFIGS) -> bool | None:
        """받아들이면 True, 거부하면 False, 순간 표현 수 상한에 걸려 판정하지 못하면 None."""
        outcome = self.run(word, max_configs).outcome
        return None if outcome == "limit" else outcome == "accept"

    @staticmethod
    def _path(config: Config, parent: dict, word: str) -> list[tuple[str, str, str]]:
        path = []
        while config is not None:
            state, pos, stack = config
            path.append((state, word[pos:] or LAMBDA, stack or LAMBDA))
            config = parent[config]
        return path[::-1]


def max_stack_height(word: str) -> int:
    """이 문자열을 판정할 때 살펴보는 스택 높이의 상한."""
    return len(word) * STACK_PER_SYMBOL + MAX_STACK_EXTRA


def check_length(symbol_count: int) -> int:
    """길이 0부터 이 길이까지의 문자열 전체가 NPDA_CHECK_WORDS개 안에 드는 가장 긴 길이 (NPDA_CHECK_MAX_LENGTH 이하)."""
    total, length = 1, 0
    while length < NPDA_CHECK_MAX_LENGTH and total + symbol_count ** (length + 1) <= NPDA_CHECK_WORDS:
        length += 1
        total += symbol_count**length
    return length


def check_words(alphabet: Sequence[str], other_alphabet: Sequence[str] = ()):
    """채점에서 확인하는 문자열: 빈 문자열부터 길이 check_length까지 짧은 순(같은 길이는 사전순).

    other_alphabet(제출한 기계의 알파벳)에만 있는 글자가 섞인 문자열도, 두 알파벳을 합친 기호 수로 정한 길이까지 확인한다
    (finite_check.check_words).
    """
    return finite_check.check_words(alphabet, list(other_alphabet), check_length, include_empty=True)


def find_npda_counterexample(candidate: NPDA, reference: NPDA) -> tuple[str, bool, bool | None] | None:
    """두 기계의 판정이 다른 가장 짧은 문자열 (문자열, 정답 기계의 판정, 후보의 판정). 없으면 None.

    두 npda가 같은 언어를 받아들이는지는 판정할 수 없는 문제라서 check_words의 문자열만 확인하는 유한 확인이다.
    확인하는 문자열은 두 기계의 알파벳을 합쳐서 만든다 (후보에만 있는 글자를 받아들이는 기계도 잡아낸다).
    정답 기계의 알파벳 밖의 글자가 섞인 문자열은 스테이지 언어에 들지 않으므로, 정답 기계를 돌리지 않고 거부로 본다
    (튜링 기계 채점과 같은 규칙).
    후보의 판정이 None이면 그 문자열에서 순간 표현 수 상한(NPDA_CHECK_CONFIGS)에 걸렸다는 뜻이다.
    """
    reference_letters = set(reference.alphabet)
    for word in check_words(reference.alphabet, candidate.alphabet):
        expected = reference.accepts(word, NPDA_CHECK_CONFIGS) if reference_letters.issuperset(word) else False
        got = candidate.accepts(word, NPDA_CHECK_CONFIGS)
        if got != expected:
            return word, bool(expected), got
    return None
