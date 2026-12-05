"""DFA·NFA·NPDA·튜링 머신을 Graphviz DOT 문자열로 바꾼다. Streamlit의 st.graphviz_chart가 브라우저에서 그려준다."""

from __future__ import annotations

from .engine import DFA, LAMBDA, NFA, NPDA, TM

HIGHLIGHT = "#D85A30"
# 글자·테두리·화살표 색. 배경은 투명하므로 화면 테마에 맞춘다.
# 테마를 모를 때(None)는 밝은 테마와 어두운 테마 모두에서 보이는 회색을 쓴다 (탁구대 그림과 같은 색).
FOREGROUND = {"light": "#31333F", "dark": "#E6E6E6", None: "#888780"}
THEMES = ("light", "dark")


def _quote(text: str) -> str:
    """DOT의 큰따옴표 문자열. 역슬래시를 먼저, 큰따옴표를 그다음에 이스케이프한다.

    순서가 바뀌면 큰따옴표 앞에 붙인 역슬래시까지 다시 이스케이프되어 문자열이 깨진다.
    상태 이름과 전이 라벨 모두에 쓴다 (자유 연습에서는 알파벳에 어떤 한 글자 기호든 넣을 수 있다).
    """
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _edges(automaton: DFA | NFA | NPDA | TM):
    """(출발, 라벨, 도착) 목록. DFA는 도착이 하나, NFA는 목록이다.

    튜링 머신은 교재처럼 '읽은 기호 ; 쓸 기호, 이동'을 라벨로 쓴다 (예: a ; x, R).
    NPDA는 교재처럼 '읽을 기호, 스택 맨 위, 넣을 문자열'을 라벨로 쓴다 (예: a, 0, 10). 넣을 문자열이 비면 λ로 적는다.
    """
    if isinstance(automaton, NPDA):
        for rule in automaton.rules:
            if len(rule) == 5:
                src, read, top, dst, push = rule
                yield src, f"{read}, {top}, {push or LAMBDA}", dst
        return
    if isinstance(automaton, TM):
        for src, row in automaton.transitions.items():
            for sym, move in row.items():
                if isinstance(move, tuple) and len(move) == 3:
                    yield src, f"{sym} ; {move[1]}, {move[2]}", move[0]
        return
    for src, row in automaton.transitions.items():
        for sym, dst in row.items():
            for d in dst if isinstance(dst, list) else [dst]:
                yield src, sym, d


def to_dot(
    automaton: DFA | NFA | NPDA | TM,
    highlight_path: list | None = None,
    highlight_states: set | frozenset | None = None,
    theme: str | None = None,
) -> str:
    """같은 두 상태 사이의 전이는 라벨을 합쳐서(a,b) 화살표 하나로 그린다.

    highlight_path: DFA 반례를 실행했을 때 지나간 상태 목록. 해당 전이를 강조한다.
    highlight_states: NFA 반례를 끝까지 읽은 뒤 활성화된 상태들. 해당 상태를 칠한다.
    theme: 화면 테마("light" 또는 "dark"). 그 밖의 값이나 None이면 두 테마 모두에서 보이는 회색으로 그린다.
    테마 값은 여기서만 확인한다 (화면과 api는 받은 값을 그대로 넘긴다). 목록처럼 해시할 수 없는 값도 회색이 된다.
    """
    fg = FOREGROUND[theme if theme in THEMES else None]
    highlighted_edges = set()
    if highlight_path:
        for src, dst in zip(highlight_path, highlight_path[1:]):
            if src is not None and dst is not None:
                highlighted_edges.add((src, dst))
    highlight_states = highlight_states or set()

    lines = [
        "digraph automaton {",
        "  rankdir=LR;",
        '  bgcolor="transparent";',
        f'  node [fontname="Helvetica", shape=circle, color="{fg}", fontcolor="{fg}"];',
        f'  edge [fontname="Helvetica", color="{fg}", fontcolor="{fg}"];',
        "  __start [shape=point, width=0];",
    ]
    for s in automaton.states:
        shape = "doublecircle" if s in automaton.accept else "circle"
        style = f', style=filled, fillcolor="{HIGHLIGHT}", fontcolor=white' if s in highlight_states else ""
        lines.append(f"  {_quote(s)} [shape={shape}{style}];")
    if automaton.start in automaton.states:
        lines.append(f"  __start -> {_quote(automaton.start)};")

    merged: dict[tuple[str, str], list[str]] = {}
    for src, sym, dst in _edges(automaton):
        if src in automaton.states and dst in automaton.states:
            merged.setdefault((src, dst), []).append(sym)

    for (src, dst), syms in merged.items():
        # λ는 맨 뒤에 표시. NPDA와 튜링 머신의 라벨은 길어서 한 줄에 하나씩 쓴다
        separator = "\n" if isinstance(automaton, (TM, NPDA)) else ","
        label = separator.join(sorted(syms, key=lambda s: (s == LAMBDA, s)))
        style = f', color="{HIGHLIGHT}", penwidth=2' if (src, dst) in highlighted_edges else ""
        # 줄바꿈은 DOT의 줄바꿈 표기(역슬래시 n)로 바꾼다. 사용자 기호의 역슬래시는 _quote가 먼저 이스케이프했다
        quoted = _quote(label).replace("\n", "\\n")
        lines.append(f"  {_quote(src)} -> {_quote(dst)} [label={quoted}{style}];")

    lines.append("}")
    return "\n".join(lines)
