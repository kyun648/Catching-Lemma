"""네 기계(DFA, NFA, NPDA, 튜링 머신)가 같이 쓰는 설계 검사.

각 기계의 validate는 상태 → 기호 → 시작·종료 상태 → 전이 순서로 문제를 찾는다.
상태와 시작·종료 상태 검사는 네 기계가 같아서 여기에 두고, 기호와 전이 검사는 기계마다 따로 한다.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

# 상태 이름에 쓸 수 없는 글자. NFA의 부분집합 이름 "{q0,q1}"에 쓰는 글자라서, 상태 이름에 들어 있으면
# 서로 다른 집합이 같은 이름이 될 수 있다. NPDA와 튜링 머신도 같은 규칙을 쓴다.
RESERVED_CHARS = ",{}"


@dataclass
class Issue:
    """설계에서 발견한 문제. level은 "error"(채점 불가) 또는 "warning"(채점은 가능)."""

    level: str
    message: str


def state_issues(states: list[str], check_reserved: bool = True) -> list[Issue]:
    """상태 목록 검사: 비어 있음, 같은 이름, (check_reserved면) 이름에 쓸 수 없는 글자."""
    issues: list[Issue] = []
    if not states:
        issues.append(Issue("error", "상태가 하나도 없어요."))
    if len(set(states)) != len(states):
        issues.append(Issue("error", "같은 이름의 상태가 두 번 이상 있어요."))
    if check_reserved:
        for s in states:
            if any(c in s for c in RESERVED_CHARS):
                issues.append(Issue("error", f"상태 이름 '{s}'에는 쉼표(,)나 중괄호({{ }})를 쓸 수 없어요."))
    return issues


def start_accept_issues(states: list[str], start: str, accept: Iterable[str]) -> list[Issue]:
    """시작 상태가 상태 목록에 있는지, 종료 상태가 모두 상태 목록에 있는지 (없는 종료 상태는 이름순으로)."""
    state_set = set(states)
    issues: list[Issue] = []
    if start not in state_set:
        issues.append(Issue("error", "시작 상태를 정해주세요."))
    for s in sorted(set(accept) - state_set):
        issues.append(Issue("error", f"종료 상태 '{s}'가 상태 목록에 없어요."))
    return issues
