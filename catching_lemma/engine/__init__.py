from __future__ import annotations

from .dfa import DFA, Issue, RunResult, find_counterexample, minimal_state_count
from .nfa import LAMBDA, MAX_DFA_STATES, NFA, NFARunResult, TooManyStatesError
from .tm import BLANK, MAX_TM_STEPS, TM, TMRunResult, find_tm_counterexample


def automaton_from_dict(data: dict) -> DFA | NFA | TM:
    """JSON의 "type" 값에 따라 DFA, NFA 또는 튜링 기계를 만든다. type이 없으면 DFA로 본다."""
    if data.get("type") == "nfa":
        return NFA.from_dict(data)
    if data.get("type") == "tm":
        return TM.from_dict(data)
    return DFA.from_dict(data)


__all__ = [
    "DFA",
    "NFA",
    "LAMBDA",
    "MAX_DFA_STATES",
    "TooManyStatesError",
    "Issue",
    "RunResult",
    "NFARunResult",
    "TM",
    "TMRunResult",
    "BLANK",
    "MAX_TM_STEPS",
    "find_tm_counterexample",
    "automaton_from_dict",
    "find_counterexample",
    "minimal_state_count",
]
