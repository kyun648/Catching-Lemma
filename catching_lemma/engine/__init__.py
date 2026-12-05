from __future__ import annotations

from .dfa import DFA, RunResult, find_counterexample, minimal_state_count
from .nfa import LAMBDA, MAX_DFA_STATES, NFA, NFARunResult, TooManyStatesError
from .npda import MAX_NPDA_CONFIGS, NPDA, STACK_START, NPDARunResult, find_npda_counterexample
from .tm import BLANK, BLANK_ALIAS, MAX_TM_STEPS, TM, TMRunResult, find_tm_counterexample
from .validation import Issue


def automaton_from_dict(data: dict) -> DFA | NFA | NPDA | TM:
    """JSON의 "type" 값에 따라 DFA, NFA, NPDA 또는 튜링 머신을 만든다. type이 없으면 DFA로 본다."""
    if data.get("type") == "nfa":
        return NFA.from_dict(data)
    if data.get("type") == "npda":
        return NPDA.from_dict(data)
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
    "NPDA",
    "NPDARunResult",
    "STACK_START",
    "MAX_NPDA_CONFIGS",
    "find_npda_counterexample",
    "TM",
    "TMRunResult",
    "BLANK",
    "BLANK_ALIAS",
    "MAX_TM_STEPS",
    "find_tm_counterexample",
    "automaton_from_dict",
    "find_counterexample",
    "minimal_state_count",
]
