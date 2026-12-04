"""NPDA·튜링 기계 채점(유한 확인)에서 확인할 문자열 만들기.

두 NPDA나 두 튜링 기계가 같은 언어를 받아들이는지는 판정할 수 없는 문제라서, 짧은 문자열을 모두 정답 기계와 비교한다.
확인하는 문자열은 두 기계의 알파벳을 합친 것으로 만든다 (DFA·NFA 채점이 두 알파벳을 합쳐서 비교하는 것과 같은 이유).
제출한 기계에만 있는 글자가 섞인 문자열도 확인해야, 그런 글자를 받아들이는 기계를 정답으로 잘못 처리하지 않는다.

- 스테이지 알파벳만 쓴 문자열: 길이 stage_length까지 모두
- 다른 글자가 하나라도 섞인 문자열: 합친 알파벳의 기호 수로 정한 길이 extra_length까지 모두
두 종류를 길이순(같은 길이는 사전순)으로 섞어서 내놓으므로, 처음 나오는 반례가 가장 짧은 반례다.
"""

from __future__ import annotations

from heapq import merge
from itertools import product
from collections.abc import Callable, Iterator, Sequence


def check_words(stage_alphabet: Sequence[str], other_alphabet: Sequence[str], length_for: Callable[[int], int],
                include_empty: bool) -> Iterator[str]:
    """확인할 문자열을 짧은 순으로 내놓는다.

    length_for(기호 수)는 그 기호 수일 때 확인할 최대 길이다 (문자열 수 상한 안에 전부 드는 길이).
    include_empty가 참이면 빈 문자열부터 시작한다 (NPDA). 튜링 기계는 교재 정의처럼 빈 문자열을 뺀다.
    """
    stage = sorted(set(stage_alphabet))
    union = sorted(set(stage_alphabet) | set(other_alphabet))
    stage_length = length_for(len(stage))
    extra_length = length_for(len(union)) if len(union) > len(stage) else 0
    stage_set = set(stage)
    if include_empty:
        yield ""
    for length in range(1, max(stage_length, extra_length) + 1):
        # 두 종류를 따로 만들어서 사전순으로 합친다. 합친 알파벳으로 긴 문자열까지 모두 훑으면,
        # 글자가 많은 기계에서 확인할 조합이 기하급수적으로 늘어난다
        stage_words = ("".join(w) for w in product(stage, repeat=length)) if length <= stage_length else ()
        other_words = ("".join(w) for w in product(union, repeat=length)
                       if not stage_set.issuperset(w)) if length <= extra_length else ()
        yield from merge(stage_words, other_words)
