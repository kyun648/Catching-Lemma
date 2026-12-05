"""화면(catching_lemma/app.py)과 엔진 사이의 창구.

화면은 이 모듈만 쓰고, 모든 입력과 출력은 JSON으로 바꿀 수 있는 값(dict, list, str, int, bool, None)이다.
엔진 객체(DFA, NFA, NPDA, 튜링 머신)와 결과 dataclass는 이 모듈 밖으로 나가지 않는다.
그래서 엔진 내부 구조를 바꿔도 여기서 돌려주는 형식만 지키면 화면은 고치지 않아도 된다.

기계(machine)는 엔진 문서에 적힌 오토마타 JSON 형식이다. "type"이 "nfa"면 NFA, "npda"면 NPDA, "tm"이면 튜링 머신,
없거나 "dfa"면 DFA로 본다.
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict
from functools import lru_cache

from .diagram import to_dot
from .engine import (
    BLANK,
    BLANK_ALIAS,
    LAMBDA,
    MAX_DFA_STATES,
    MAX_NPDA_CONFIGS,
    MAX_TM_STEPS,
    NFA,
    NPDA,
    STACK_START,
    TM,
    TooManyStatesError,
    automaton_from_dict,
    minimal_state_count,
)
from .engine.tm import MAX_TM_WORD_LENGTH, TM_CHECK_STEPS
from .engine.npda import MAX_NPDA_WORD_LENGTH, MAX_STACK_EXTRA, NPDA_CHECK_CONFIGS, STACK_PER_SYMBOL, max_stack_height
from .engine.pumping import (
    analyze_splits,
    build_proof,
    computer_smash,
    pump,
    receive_scores,
    split_error,
)
from .engine.pumping_common import (
    MAX_TEMPLATE_LENGTH,
    SMASH_VALUES,
    TemplateError,
    WordTooLongError,
    choose_defense,
    expand_template,
    max_receive_length,
    mistake_rate,
    parse_template,
    pick_receive,
    winning_receives,
)
from .engine.cfl_pumping import (
    analyze_cfl_splits,
    case_key,
    cfl_parts,
    cfl_pump,
    cfl_receive_scores,
    cfl_split_error,
    letter_runs,
    summarize_cases,
)
from .engine.cfl_pumping import cfl_case_report as cfl_case_report_engine
from .engine.cfl_pumping import cfl_computer_smash as cfl_computer_smash_engine
from .stages import MAX_SERVE, PumpingStage, Stage, grade as _grade, load_pumping_stages, load_stages

__all__ = [
    "LAMBDA",
    "BLANK",
    "BLANK_ALIAS",
    "MAX_TM_STEPS",
    "MAX_TM_WORD_LENGTH",
    "TM_CHECK_STEPS",
    "parse_tm_cell",
    "STACK_START",
    "MAX_NPDA_CONFIGS",
    "MAX_STACK_EXTRA",
    "STACK_PER_SYMBOL",
    "NPDA_CHECK_CONFIGS",
    "MAX_NPDA_WORD_LENGTH",
    "npda_stack_limit",
    "parse_npda_row",
    "MAX_DFA_STATES",
    "list_stages",
    "normalize",
    "validate",
    "is_valid",
    "run",
    "grade",
    "to_dfa",
    "diagram",
    "MAX_LOADED_MACHINE_CHARS",
    "MAX_LOADED_STATES",
    "machine_json",
    "load_machine",
    "pumping_game_record",
    "PRACTICE_MAX_SYMBOLS",
    "check_alphabet",
    "practice_report",
    "practice_sample_length",
    "PRACTICE_SAMPLE_LENGTH",
    "PRACTICE_SAMPLE_WORDS",
    "SMASH_VALUES",
    "MAX_SERVE",
    "list_pumping_stages",
    "pumping_receive",
    "pumping_defend",
    "pumping_smash",
    "pumping_analysis",
    "pumping_proof",
    "pumping_mistake_rate",
    "pumping_computer_receive",
    "pumping_computer_smash",
    "pumping_best_receive",
    "pumping_reveal",
    "cfl_defend",
    "cfl_smash",
    "cfl_analysis",
    "cfl_case_report",
    "cfl_computer_receive",
    "cfl_computer_smash",
    "cfl_best_receive",
    "cfl_reveal",
]

# MAX_SERVE: 막는 쪽에서 서브할 수 있는 m의 최대값 (stages.MAX_SERVE). 스테이지마다 max_serve로 더 낮출 수 있다.


def _stage_info(stage: Stage) -> dict:
    return {
        "id": stage.id,
        "chapter": stage.chapter,
        "title": stage.title,
        "description": stage.description,
        "hint": stage.hint,
        "alphabet": list(stage.alphabet),
    }


def _find_stage(stage_id: str) -> Stage:
    for stage in load_stages():
        if stage.id == stage_id:
            return stage
    raise KeyError(f"스테이지 '{stage_id}'를 찾을 수 없어요.")


def list_stages(chapter: str) -> list[dict]:
    """챕터의 스테이지 목록. 정답 기계와 예시 문자열은 화면에 보내지 않는다."""
    return [_stage_info(s) for s in load_stages(chapter)]


def normalize(machine: dict) -> dict:
    """같은 설계면 같은 dict가 되도록 정리한다 (종료 상태와 NFA 도착 상태를 정렬).

    채점 뒤에 설계가 바뀌었는지 비교할 때 쓴다.
    """
    return automaton_from_dict(machine).to_dict()


def validate(machine: dict) -> list[dict]:
    """설계 문제 목록: [{"level": "error" | "warning", "message": str}]"""
    return [{"level": i.level, "message": i.message} for i in automaton_from_dict(machine).validate()]


def is_valid(machine: dict) -> bool:
    """error가 없으면 True. 채점과 실행은 이 값이 True일 때만 한다."""
    return automaton_from_dict(machine).is_valid()


def run(machine: dict, word: str) -> dict:
    """문자열 하나를 실행한다.

    {"type": "dfa", "accepted": bool, "trace": ["q0", "q1", None]}
        DFA: 지나간 상태 목록. 빠진 전이를 만나면 마지막이 None(죽은 상태)이다.
    {"type": "nfa", "accepted": bool, "trace": [["q0"], ["q0", "q1"], []]}
        NFA: 글자를 하나씩 읽을 때마다의 활성 상태 목록 (정렬됨). 빈 목록은 ∅이다.
    {"type": "tm", "accepted": bool, "outcome": "accept" | "halt" | "limit", "steps": int,
     "trace": ["[q0] aabb", "x [q1] abb", ...], "truncated": bool}
        튜링 머신: 순간 표현 목록 (헤드는 [상태] 바로 뒤 글자 위). 앞쪽 200개까지만 담고, 넘으면 truncated가 True다.
        MAX_TM_STEPS번 안에 멈추지 않으면 outcome이 "limit"이다. 빈 문자열은 실행은 하지만 교재 정의처럼 받아들이지 않는다.
        입력이 MAX_TM_WORD_LENGTH글자보다 길면 ValueError를 낸다 (화면이 먼저 확인한다).
    {"type": "npda", "accepted": bool, "outcome": "accept" | "reject" | "limit", "explored": int, "cut": bool,
     "trace": [["q0", "aabb", "z"], ["q0", "abb", "1z"], ...]}
        NPDA: 받아들이면 받아들이는 갈래 하나의 순간 표현 (상태, 남은 입력, 스택: 맨 왼쪽이 맨 위). 아니면 빈 목록이다.
        "limit"은 살펴본 순간 표현이 MAX_NPDA_CONFIGS개에 이르러 판정하지 못했다는 뜻이다.
        "cut"은 스택이 입력 길이 × STACK_PER_SYMBOL + MAX_STACK_EXTRA보다 높아져서 버린 갈래가 있었는지다.
        입력이 MAX_NPDA_WORD_LENGTH글자보다 길면 ValueError를 낸다 (화면이 먼저 확인한다).
    """
    automaton = automaton_from_dict(machine)
    if isinstance(automaton, NPDA):
        if len(word) > MAX_NPDA_WORD_LENGTH:
            raise ValueError(f"NPDA는 {MAX_NPDA_WORD_LENGTH}글자까지만 실행해요 (입력 {len(word)}글자).")
        result = automaton.run(word)
        return {"type": "npda", "accepted": result.accepted, "outcome": result.outcome, "explored": result.explored,
                "cut": result.cut, "trace": [list(conf) for conf in result.path]}
    if isinstance(automaton, TM):
        if len(word) > MAX_TM_WORD_LENGTH:
            raise ValueError(f"튜링 머신은 {MAX_TM_WORD_LENGTH}글자까지만 실행해요 (입력 {len(word)}글자).")
        result = automaton.run(word)
        return {"type": "tm", "accepted": result.accepted and word != "", "outcome": result.outcome,
                "steps": result.steps, "trace": result.configurations, "truncated": result.truncated}
    result = automaton.run(word)
    if isinstance(automaton, NFA):
        return {
            "type": "nfa",
            "accepted": result.accepted,
            "trace": [sorted(states) for states in result.steps],
        }
    return {"type": "dfa", "accepted": result.accepted, "trace": list(result.path)}


def npda_stack_limit(word: str) -> int:
    """NPDA가 이 입력을 판정할 때 살펴보는 스택 높이의 상한 (입력 길이 × STACK_PER_SYMBOL + MAX_STACK_EXTRA).

    이보다 높아지는 갈래는 버린다 (run의 "cut", grade의 "stack_cut"). 화면의 안내 숫자도 이 값을 쓴다.
    """
    return max_stack_height(word)


def grade(stage_id: str, machine: dict) -> dict:
    """정답 기계와 비교한 채점 결과. 호출 전에 is_valid(machine)를 확인할 것.

    {"correct": bool, "counterexample": str | None, "expected": bool | None,
     "used_states": int | None, "optimal_states": int | None, "too_large": bool}

    too_large가 True면 NFA를 DFA로 바꾸다가 상태가 MAX_DFA_STATES개를 넘어서 채점하지 못한 것이다.
    튜링 머신과 NPDA는 "checked_length"(확인한 문자열 길이의 상한)도 담는다. 그 밖에
    튜링 머신은 "not_halting"(반례에서 TM_CHECK_STEPS번 안에 멈추지 않음),
    NPDA는 "search_limit"(반례에서 순간 표현을 NPDA_CHECK_CONFIGS개 살펴봐도 판정이 끝나지 않음)과
    "stack_cut"(받아들여야 할 반례를 거부했는데, 스택 높이 상한으로 버린 갈래가 있었음)을 담는다.
    NPDA·튜링 머신은 오류가 있는 기계를 넘기면 채점하지 않고 ValueError를 낸다 (유한 확인 결과가 틀릴 수 있어서).
    """
    return asdict(_grade(_find_stage(stage_id), automaton_from_dict(machine)))


def parse_tm_cell(text) -> dict:
    """튜링 머신 전이표의 칸 하나 '다음 상태, 쓸 기호, L 또는 R'을 읽는다.

    {"ok": True, "move": [상태, 기호, "L" | "R"] 또는 None(빈칸)} / {"ok": False, "error": str}
    쓸 기호에 빈칸을 쓰려면 □를 적는다. 키보드로 적기 쉽게 _(BLANK_ALIAS)를 적어도 □로 바꾼다. 이동은 소문자로 적어도 된다.
    """
    if not isinstance(text, str) or not text.strip():
        return {"ok": True, "move": None}
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 3 or not all(parts):
        return {"ok": False, "error": f"'{text.strip()}': '다음 상태, 쓸 기호, L 또는 R' 세 가지를 쉼표로 나눠 적어주세요 (예: q1, x, R)."}
    state, write, move = parts[0], parts[1], parts[2].upper()
    if len(write) != 1:
        return {"ok": False, "error": f"'{text.strip()}': 쓸 기호는 한 글자여야 해요 (빈칸은 {BLANK} 또는 {BLANK_ALIAS})."}
    if move not in ("L", "R"):
        return {"ok": False, "error": f"'{text.strip()}': 이동은 L(왼쪽) 또는 R(오른쪽)이어야 해요."}
    return {"ok": True, "move": [state, BLANK if write == BLANK_ALIAS else write, move]}


def parse_npda_row(state, read, top, next_state, push) -> dict:
    """NPDA 전이 목록의 한 줄 (상태, 읽을 기호, 스택 맨 위, 다음 상태, 넣을 문자열)을 읽는다.

    {"ok": True, "rule": [상태, 읽을 기호, 맨 위, 다음 상태, 넣을 문자열] 또는 None(빈 줄)} / {"ok": False, "error": str}
    넣을 문자열은 비우거나 λ를 적으면 빈 문자열(꺼내기만 함)이다. 넣을 문자열 안의 빈칸은 무시한다.
    """

    def text(value) -> str:
        return value.strip() if isinstance(value, str) else ""

    cells = [text(state), text(read), text(top), text(next_state)]
    pushed = "".join(text(push).split())
    if not any(cells) and not pushed:
        return {"ok": True, "rule": None}
    if not all(cells):
        return {"ok": False, "error": "상태, 읽을 기호, 스택 맨 위, 다음 상태를 모두 골라주세요 (넣을 문자열은 비우면 λ)."}
    if pushed == LAMBDA:
        pushed = ""
    elif LAMBDA in pushed:
        return {"ok": False, "error": f"넣을 문자열 '{pushed}': {LAMBDA}는 혼자 적을 때만 '빈 문자열'이라는 뜻이에요."}
    return {"ok": True, "rule": [*cells, pushed]}


def to_dfa(machine: dict) -> dict | None:
    """NFA를 부분집합 구성으로 바꾼 DFA. DFA를 넣으면 그대로 돌려준다.

    바꾼 DFA의 상태가 MAX_DFA_STATES개를 넘으면 None을 돌려준다.
    """
    automaton = automaton_from_dict(machine)
    if isinstance(automaton, NFA):
        try:
            automaton = automaton.to_dfa()
        except TooManyStatesError:
            return None
    return automaton.to_dict()


# ---------- 기계 저장·불러오기 (JSON 파일) ----------

MAX_LOADED_MACHINE_CHARS = 20_000  # 불러오는 JSON 파일 크기의 상한 (글자 수)
MAX_LOADED_STATES = 30  # 불러오는 기계의 상태 수 상한 (전이표 화면 크기)


def machine_json(machine: dict) -> str:
    """편집 중인 기계를 저장용 JSON 문자열로. 같은 설계면 같은 문자열이 되도록 정리한다."""
    return json.dumps(normalize(machine), ensure_ascii=False, indent=2)


def load_machine(text: str, chapter: str, alphabet: list[str] | None = None) -> dict:
    """저장한 JSON을 확인해서 편집기에 넣을 기계로 돌려준다.

    chapter: "dfa"면 DFA만, "nfa"면 NFA와 DFA를 받는다 (DFA는 NFA 형식으로 바꾼다).
    alphabet: 스테이지의 알파벳. 주면 파일의 알파벳이 이것과 같아야 하고, None(자유 연습)이면 check_alphabet으로 확인한다.
    {"ok": True, "machine": dict} 또는 {"ok": False, "error": str}
    설계가 완성되지 않은 기계(시작 상태 없음, 빠진 전이 등)도 불러온다. 그런 문제는 편집기의 안내가 보여준다.
    """

    def fail(message: str) -> dict:
        return {"ok": False, "error": message}

    if chapter not in ("dfa", "nfa"):
        return fail("DFA나 NFA 장에서만 불러올 수 있어요.")
    if not isinstance(text, str):
        return fail("파일을 읽지 못했어요.")
    if len(text) > MAX_LOADED_MACHINE_CHARS:
        return fail(f"파일이 너무 커요 ({MAX_LOADED_MACHINE_CHARS:,}글자까지).")
    try:
        data = json.loads(text)
    except ValueError:
        return fail("JSON 형식이 아니에요. 이 화면에서 저장한 파일인지 확인해주세요.")
    if not isinstance(data, dict):
        return fail("기계 정보(JSON 객체)가 아니에요.")
    kind = data.get("type")
    if kind not in ("dfa", "nfa"):
        return fail('"type"이 "dfa" 또는 "nfa"여야 해요.')
    if chapter == "dfa" and kind != "dfa":
        return fail("DFA 장에는 DFA만 불러올 수 있어요. NFA는 NFA 장에서 불러와주세요.")

    states, symbols = data.get("states"), data.get("alphabet")
    start, accept, transitions = data.get("start", ""), data.get("accept", []), data.get("transitions", {})
    if not isinstance(states, list) or not all(isinstance(q, str) and q.strip() == q and q for q in states):
        return fail('"states"는 상태 이름(앞뒤 빈칸 없는 문자열) 목록이어야 해요.')
    if not states or len(states) > MAX_LOADED_STATES:
        return fail(f"상태는 1~{MAX_LOADED_STATES}개여야 해요.")
    if len(set(states)) != len(states):
        return fail("같은 상태 이름이 두 번 이상 있어요.")
    if any("," in q for q in states):
        return fail("상태 이름에는 쉼표를 쓸 수 없어요.")
    if not isinstance(symbols, list) or not all(isinstance(a, str) for a in symbols):
        return fail('"alphabet"은 기호 목록이어야 해요.')
    if alphabet is not None:
        if sorted(symbols) != sorted(alphabet):
            return fail(f"이 스테이지의 알파벳({', '.join(alphabet)})과 파일의 알파벳({', '.join(symbols)})이 달라요.")
        symbols = list(alphabet)
    else:
        error = check_alphabet(symbols)
        if error:
            return fail(error)
    if not isinstance(start, str) or (start and start not in states):
        return fail('"start"는 상태 목록에 있는 이름이어야 해요.')
    if not isinstance(accept, list) or not all(isinstance(q, str) and q in states for q in accept):
        return fail('"accept"는 상태 목록에 있는 이름들이어야 해요.')
    if not isinstance(transitions, dict):
        return fail('"transitions"는 {상태: {기호: 도착}} 형식이어야 해요.')
    readable = set(symbols) | ({LAMBDA} if kind == "nfa" else set())
    cleaned: dict[str, dict] = {}
    for src, row in transitions.items():
        if src not in states:
            return fail(f"전이표에 상태 목록에 없는 상태 '{src}'가 있어요.")
        if not isinstance(row, dict):
            return fail(f"전이표의 '{src}' 행은 {{기호: 도착}} 형식이어야 해요.")
        for sym, dst in row.items():
            if sym not in readable:
                return fail(f"전이표에 알파벳에 없는 기호 '{sym}'가 있어요.")
            targets = [dst] if kind == "dfa" else dst
            if not isinstance(targets, list) or not all(isinstance(q, str) and q in states for q in targets):
                return fail(f"'{src}'에서 '{sym}'를 읽었을 때 가는 상태가 상태 목록에 없어요.")
            if targets:
                cleaned.setdefault(src, {})[sym] = targets if chapter == "nfa" else targets[0]
    machine = {"type": chapter, "states": states, "alphabet": symbols, "start": start,
               "accept": sorted(set(accept), key=states.index), "transitions": cleaned}
    return {"ok": True, "machine": machine}


# ---------- 경기 기록 내려받기 ----------


def _md_cell(value) -> str:
    """Markdown 표 칸: 세로선과 줄바꿈이 표를 깨지 않게 바꾼다. 빈 문자열은 λ."""
    text = str(value) if value not in (None, "") else LAMBDA
    return text.replace("|", "\\|").replace("\n", " ")


def pumping_game_record(stage_id: str, role: str, score: list, log: list, template: str = "") -> str:
    """끝난 펌핑 게임의 기록을 Markdown 문자열로 만든다. 정답이 들어 있으므로 경기가 끝난 뒤에만 부른다.

    role은 "break"(깨는 쪽) 또는 "defend"(막는 쪽), score는 [나, 상대], log는 화면의 경기 기록 행들이다.
    깨는 쪽으로 이겼으면 증명문(정규)이나 경우별 정리 표(문맥자유)를, 만들 수 없으면 그 이유를 붙인다.
    """
    stage = next((s for s in load_pumping_stages(None) if s.id == stage_id), None)
    if stage is None:
        raise KeyError(f"스테이지 '{stage_id}'를 찾을 수 없어요.")
    regular = stage.chapter == "pumping"
    claim = "정규 언어" if regular else "문맥자유 언어"
    me, opp = (int(score[0]), int(score[1])) if len(score) == 2 else (0, 0)
    opponent = "Lemma" if role == "break" else "컴퓨터"
    won = me > opp
    lines = [
        "# Catching Lemma 경기 기록",
        "",
        f"- 스테이지: {stage.id} · {stage.title}",
        f"- 언어: ${stage.notation}$",
        f"- 게임: {'정규 펌핑 게임 (w = xyz)' if regular else '문맥자유 펌핑 게임 (w = uvxyz)'}",
        f"- 역할: {'깨는 쪽' if role == 'break' else '막는 쪽 (Lemma 편)'}",
        f"- 결과: 나 {me} : {opp} {opponent} ({'이김' if won else '짐'})",
        f"- 정답: 이 언어는 {claim}{'예요' if stage.pumpable else '가 아니에요'}.",
        "",
        "## 포인트 기록",
        "",
    ]
    rows = [r for r in log if isinstance(r, dict)]
    if rows:
        columns = list(rows[0])
        lines.append("| " + " | ".join(_md_cell(c) for c in columns) + " |")
        lines.append("|" + "---|" * len(columns))
        lines += ["| " + " | ".join(_md_cell(r.get(c)) for c in columns) + " |" for r in rows]
    else:
        lines.append("(기록 없음)")

    if role == "break" and won and not stage.pumpable:
        lines += ["", "## 경기 기록지 → " + ("증명문" if regular else "경우별 정리"), ""]
        if regular:
            proof = pumping_proof(stage_id, template)
            lines.append(proof["text"] if proof["available"] else f"자동으로 쓸 수 없어요: {proof['reason']}")
        else:
            report = cfl_case_report(stage_id, template)
            if report["available"]:
                lo, hi = min(report["checked_m"]), max(report["checked_m"])
                lines += [f"w = `{template}` 로 리시브했을 때, 모든 분할이 아래 경우 중 하나에 속해요 (m = {lo}~{hi}에서 확인).",
                          "", "| 경우 | 통하는 i | 예 (u / v / x / y / z) |", "|---|---|---|"]
                for n, r in enumerate(report["rows"]):
                    example = " / ".join(r["example"][p] or LAMBDA for p in ("u", "v", "x", "y", "z"))
                    lines.append(f"| {n + 1}. {_md_cell(r['label'])} | {', '.join(map(str, r['smash']))} | "
                                 f"{_md_cell(example)} (m = {r['example_m']}) |")
            else:
                lines.append(f"만들 수 없어요: {report['reason']}")
    lines += ["", "---", "",
              f"*Catching Lemma에서 내려받은 기록이에요. 컴퓨터는 i = {', '.join(map(str, SMASH_VALUES))}만 시험하므로 "
              "'막았다'는 판정은 이 범위 안의 확인이에요.*", ""]
    return "\n".join(lines)


# ---------- 자유 연습 (스테이지 없이 기계 만들기) ----------

PRACTICE_MAX_SYMBOLS = 6  # 자유 연습에서 정할 수 있는 입력 기호 수의 상한 (짧은 문자열 예시를 찾는 계산량 때문)
PRACTICE_SAMPLE_LENGTH = 6  # 받아들이는·거부하는 문자열 예시를 찾는 최대 길이
PRACTICE_SAMPLE_WORDS = 5000  # 예시를 찾을 때 살펴보는 문자열 수의 상한. 이 안에 전부 드는 길이까지만 살펴본다


def check_alphabet(symbols: list[str]) -> str | None:
    """자유 연습에서 플레이어가 정한 알파벳을 확인한다. 쓸 수 있으면 None, 아니면 이유."""
    if not symbols:
        return "알파벳에 기호를 하나 이상 적어주세요 (예: a, b)."
    if len(symbols) > PRACTICE_MAX_SYMBOLS:
        return f"기호는 {PRACTICE_MAX_SYMBOLS}개까지 정할 수 있어요."
    if len(set(symbols)) != len(symbols):
        return "같은 기호가 두 번 이상 있어요."
    for sym in symbols:
        if not isinstance(sym, str) or len(sym) != 1 or sym.isspace():
            return f"기호 '{sym}'는 한 글자여야 해요 (예: a, b, 0, 1)."
        if sym == LAMBDA:
            return f"{LAMBDA}는 빈 문자열을 나타내는 기호라서 알파벳에 넣을 수 없어요."
    return None


def practice_report(machine: dict) -> dict:
    """자유 연습용 요약. 호출 전에 is_valid(machine)를 확인할 것.

    {"too_large": bool, "minimal_states": int | None,
     "accepted": [str, ...], "rejected": [str, ...], "max_length": int}

    minimal_states는 같은 언어를 받아들이는 완전한 최소 DFA의 상태 수다.
    accepted·rejected는 길이 max_length 이하에서 짧은 순(같은 길이는 사전순)으로 찾은 예시이고, 각각 최대 8개다.
    max_length는 그 길이까지의 문자열 전체가 PRACTICE_SAMPLE_WORDS개 안에 드는 가장 긴 길이(PRACTICE_SAMPLE_LENGTH 이하)라서,
    목록이 비어 있으면 길이 max_length 이하에는 정말로 그런 문자열이 없다 (기호 1~3개는 6, 4·5개는 5, 6개는 4).
    NFA를 DFA로 바꾸다가 상태가 MAX_DFA_STATES개를 넘으면 too_large가 True이고 나머지는 비어 있다.
    """
    automaton = automaton_from_dict(machine)
    try:
        dfa = automaton.to_dfa() if isinstance(automaton, NFA) else automaton
    except TooManyStatesError:
        return {"too_large": True, "minimal_states": None, "accepted": [], "rejected": [],
                "max_length": PRACTICE_SAMPLE_LENGTH}
    limit = 8
    symbols = sorted(dfa.alphabet)
    max_length = practice_sample_length(len(symbols))
    accepted: list[str] = []
    rejected: list[str] = []
    words = [""]
    for length in range(max_length + 1):
        if len(accepted) >= limit and len(rejected) >= limit:
            break
        if length:
            words = [w + sym for w in words for sym in symbols]
        for word in words:
            target = accepted if dfa.accepts(word) else rejected
            if len(target) < limit:
                target.append(word)
    return {"too_large": False, "minimal_states": minimal_state_count(dfa), "accepted": accepted,
            "rejected": rejected, "max_length": max_length}


def practice_sample_length(symbol_count: int) -> int:
    """길이 0부터 이 길이까지의 문자열 전체가 PRACTICE_SAMPLE_WORDS개 안에 드는 가장 긴 길이 (PRACTICE_SAMPLE_LENGTH 이하)."""
    total, length = 1, 0  # 길이 0: 빈 문자열 하나
    while length < PRACTICE_SAMPLE_LENGTH and total + symbol_count ** (length + 1) <= PRACTICE_SAMPLE_WORDS:
        length += 1
        total += symbol_count**length
    return length


def diagram(machine: dict, counterexample: str | None = None, theme: str | None = None) -> str:
    """Graphviz DOT 문자열.

    counterexample을 주면 DFA는 그 문자열을 실행한 경로를, NFA는 끝까지 읽은 뒤 남은 상태를 강조한다.
    강조는 실행할 수 있는(error가 없는) 설계에서만 한다.
    theme은 화면 테마("light" 또는 "dark")로, 글자와 화살표 색을 맞춘다.
    그 밖의 값(None 포함)은 두 테마 모두에서 보이는 회색으로 그린다 (값 확인은 diagram.to_dot이 한다).
    """
    automaton = automaton_from_dict(machine)
    if counterexample is None or not automaton.is_valid() or isinstance(automaton, (TM, NPDA)):
        return to_dot(automaton, theme=theme)  # NPDA와 튜링 머신은 반례 경로를 강조하지 않는다 (실행 과정은 순간 표현으로 보여준다)
    result = automaton.run(counterexample)
    if isinstance(automaton, NFA):
        return to_dot(automaton, highlight_states=result.steps[-1], theme=theme)
    return to_dot(automaton, highlight_path=result.path, theme=theme)


# ---------- 펌핑 게임 ----------
#
# 펌핑 게임은 탁구 4구 랠리로 진행한다. 플레이어는 깨는 쪽(Lemma에 반박)과 막는 쪽(Lemma 편) 중 하나를 고른다.
#
#   깨는 쪽                                           막는 쪽
#   1구 서브: Lemma가 m (스테이지의 m_values 순서)     1구 서브: 플레이어가 m (1 ~ MAX_SERVE)
#   2구 리시브: 플레이어가 w → pumping_receive         2구 리시브: 컴퓨터가 w → pumping_computer_receive
#   3구 수비: Lemma가 분할 → pumping_defend            3구 수비: 플레이어가 분할
#   4구 스매시: 플레이어가 i → pumping_smash           4구 스매시: 컴퓨터가 i → pumping_computer_smash
#
# 컴퓨터는 포인트가 진행될수록 실수를 덜 한다 (pumping_mistake_rate).
# 포인트가 끝나면 pumping_analysis로 모든 수비 코스를, 막는 쪽은 pumping_best_receive로 컴퓨터의 최선 리시브를 보여준다.
# 경기가 끝나면 pumping_reveal로 정규 언어인지 알려주고, 깨는 쪽이 이기면 pumping_proof로 증명문을 만든다.


def _find_pumping_stage(stage_id: str, chapter: str | None = None) -> PumpingStage:
    """펌핑 스테이지를 찾는다. chapter를 주면 그 장의 스테이지만 찾는다 (다른 장의 엔진으로 계산하지 않도록)."""
    for stage in load_pumping_stages(chapter):
        if stage.id == stage_id:
            return stage
    raise KeyError(f"스테이지 '{stage_id}'를 찾을 수 없어요.")


def list_pumping_stages(chapter: str = "pumping") -> list[dict]:
    """펌핑 게임 스테이지 목록 (chapter: "pumping" 정규, "cfl_pumping" 문맥자유).

    언어의 조건식, 정답(정규/문맥자유 언어인지), 예시 문자열, 이기는 w 예시는 보내지 않는다.
    """
    return [
        {
            "id": s.id,
            "chapter": s.chapter,
            "title": s.title,
            "description": s.description,
            "hint": s.hint,
            "hint_defend": s.hint_defend,
            "notation": s.notation,
            "alphabet": s.language.alphabet,
            "m_values": list(s.m_values),
            "max_serve": s.max_serve,
        }
        for s in load_pumping_stages(chapter)
    ]


# ---------- 펌핑 게임: 입력 확인 (두 게임 공용) ----------
#
# 펌핑 api는 받은 값을 스스로 확인하고, 문제가 있으면 예외 대신 {"ok": False, "error": ...}를 돌려준다.
# 화면이 확인을 빠뜨려도 앱이 멈추지 않게 하기 위해서다. (스테이지 id가 없는 경우만 KeyError를 낸다.)

MAX_PUMPING_LENGTH = 20  # api가 받는 m의 상한. 리시브 길이 상한(200 - 4m)이 충분히 남도록 정했다.


def _m_out_of_range(m, high: int) -> bool:
    """m이 1 ~ high의 정수가 아닌지. True·False는 정수로 보지 않는다."""
    return not isinstance(m, int) or isinstance(m, bool) or not 1 <= m <= high


def _m_error(m) -> str | None:
    if _m_out_of_range(m, MAX_PUMPING_LENGTH):
        return f"m은 1부터 {MAX_PUMPING_LENGTH}까지의 정수여야 해요."
    return None


def _smash_i_error(i) -> str | None:
    """스매시의 i는 SMASH_VALUES 안의 정수만 받는다. True(== 1)나 2.0 같은 값이 들어오지 않도록 타입을 먼저 확인한다."""
    if type(i) is not int or i not in SMASH_VALUES:
        return f"i는 {', '.join(map(str, SMASH_VALUES))} 중에서 골라야 해요."
    return None


def _rng(seed: int | None) -> random.Random | None:
    """컴퓨터의 스매시에 넘길 난수 생성기. seed가 없으면 None이고, 엔진은 통하는 i 중 가장 작은 값을 고른다."""
    return random.Random(seed) if seed is not None else None


def _word_error(stage: PumpingStage, word, m: int) -> str | None:
    """리시브로 쓸 수 있는 w인지: m이 올바르고, |w| ≥ m, 길이 상한 이하, L에 속함."""
    if error := _m_error(m):
        return error
    if not isinstance(word, str):
        return "w는 문자열이어야 해요."
    if len(word) < m:
        return f"w의 길이({len(word)})가 m({m})보다 짧아요."
    if len(word) > max_receive_length(m):
        return f"w가 너무 길어요. m = {m}일 때 w는 {max_receive_length(m)}글자 이하여야 해요."
    if any(ch not in stage.language.alphabet for ch in word):
        return "w에 이 언어의 글자가 아닌 것이 있어요."
    if not stage.language.contains(word):
        return "w가 L에 속하지 않아요."
    return None


def _split_check(word: str, m: int, start, end) -> str | None:
    if not isinstance(start, int) or not isinstance(end, int) or isinstance(start, bool) or isinstance(end, bool):
        return "분할 위치는 정수여야 해요."
    return split_error(word, m, start, end)


def _split_dict(word: str, start: int, end: int) -> dict:
    return {"start": start, "end": end, "x": word[:start], "y": word[start:end], "z": word[end:]}


# ---------- 펌핑 게임: 깨는 쪽 (리시브와 실수 확률은 문맥자유 게임도 쓴다) ----------


def pumping_receive(stage_id: str, template: str, m: int) -> dict:
    """리시브(w 템플릿)를 m에 대해 펼치고 규칙을 확인한다.

    {"ok": True, "word": "aaabbb", "error": None, "kind": None}
    {"ok": False, "word": str | None, "error": "화면에 보여줄 이유",
     "kind": "bad_m" | "parse" | "too_long" | "too_short" | "not_in_language"}

    w가 max_receive_length(m)보다 길면 펌핑한 문자열이 판정 상한을 넘을 수 있어서 too_long으로 돌려보낸다.
    길이는 문자열을 만들기 전에 계산한다. 정규·문맥자유 두 장에서 같이 쓴다
    (문맥자유 분할도 |vy| ≤ m이라 펌핑한 문자열의 길이가 같은 범위 안에 있다).
    """
    stage = _find_pumping_stage(stage_id)
    # 문맥자유 스테이지는 수비(cfl_defend)와 같은 m 상한을 쓴다. 리시브만 통과하고 수비에서 거부되는 m이 없게 하기 위해서다.
    error = _cfl_m_error(m, stage) if stage.chapter == "cfl_pumping" else _m_error(m)
    if error:
        return {"ok": False, "word": None, "error": error, "kind": "bad_m"}
    if not isinstance(template, str):
        return {"ok": False, "word": None, "error": "w는 문자열로 적어주세요.", "kind": "parse"}
    try:
        word = expand_template(parse_template(template, stage.language.alphabet), m,
                               max_length=max_receive_length(m))
    except WordTooLongError as e:
        return {"ok": False, "word": None, "error": str(e), "kind": "too_long"}
    except TemplateError as e:
        return {"ok": False, "word": None, "error": str(e), "kind": "parse"}
    if len(word) < m:
        return {"ok": False, "word": word, "kind": "too_short",
                "error": f"w의 길이({len(word)})가 m({m})보다 짧아요. Pumping Lemma는 |w| ≥ m인 w에만 적용돼요."}
    if not stage.language.contains(word):
        return {"ok": False, "word": word, "kind": "not_in_language",
                "error": "w가 L에 속하지 않아요. 리시브는 L 안의 문자열로 해야 해요."}
    return {"ok": True, "word": word, "error": None, "kind": None}


def pumping_mistake_rate(point: int) -> float:
    """컴퓨터의 실수 확률. point는 0부터 센다 (1포인트 0.2 → 2포인트 0.1 → 3포인트부터 0)."""
    return mistake_rate(max(0, point) if isinstance(point, int) else 0)


def pumping_defend(stage_id: str, word: str, m: int, seed: int | None = None, point: int = 0) -> dict:
    """Lemma의 수비(분할).

    {"ok": True, "error": None, "start": int, "end": int, "x": str, "y": str, "z": str, "mode": "tough" | "random"}
    {"ok": False, "error": "이유", "start": None, "end": None, "x": None, "y": None, "z": None, "mode": None}
    mode가 "random"이면 가장 까다로운 코스 대신 아무 코스나 고른 것이다 (확률은 pumping_mistake_rate(point)).
    어떤 i가 통하는지는 보내지 않는다.
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    if error := _word_error(stage, word, m):
        return {"ok": False, "error": error, "start": None, "end": None, "x": None, "y": None, "z": None,
                "mode": None}
    split, mode = choose_defense(
        analyze_splits(stage.language, word, m), random.Random(seed), random_rate=pumping_mistake_rate(point)
    )
    return {"ok": True, "error": None, **_split_dict(word, split.start, split.end), "mode": mode}


def pumping_smash(stage_id: str, word: str, m: int, start: int, end: int, i: int) -> dict:
    """스매시: xyⁱz가 L에 속하는지. in_language가 False면 득점이다.

    {"ok": True, "error": None, "pumped": str, "in_language": bool}
    {"ok": False, "error": "이유", "pumped": None, "in_language": None}
    i는 SMASH_VALUES 안에서만 고를 수 있다.
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    error = _word_error(stage, word, m) or _split_check(word, m, start, end) or _smash_i_error(i)
    if error:
        return {"ok": False, "error": error, "pumped": None, "in_language": None}
    pumped = pump(word, start, end, i)
    return {"ok": True, "error": None, "pumped": pumped, "in_language": stage.language.contains(pumped)}


def pumping_analysis(stage_id: str, word: str, m: int) -> dict:
    """모든 수비 코스와 각 코스에서 통하는 스매시.

    {"ok": True, "error": None, "splits": [{"start", "end", "x", "y", "z", "breaking": [i, ...]}],
     "total": int, "beaten": int}
    {"ok": False, "error": "이유", "splits": [], "total": 0, "beaten": 0}
    beaten은 통하는 i가 하나라도 있는 코스 수다. beaten < total이면 막는 쪽이 막을 수 있는 코스가 있다.
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    if error := _word_error(stage, word, m):
        return {"ok": False, "error": error, "splits": [], "total": 0, "beaten": 0}
    splits = [
        {**_split_dict(word, s.start, s.end), "breaking": list(s.breaking)}
        for s in analyze_splits(stage.language, word, m)
    ]
    return {"ok": True, "error": None, "splits": splits, "total": len(splits),
            "beaten": sum(1 for s in splits if s["breaking"])}


def pumping_proof(stage_id: str, template: str) -> dict:
    """경기 기록(w 템플릿)을 증명문으로 정리한다. 스테이지의 모든 m으로 확인한다.

    {"available": bool, "text": str | None (마크다운, LaTeX 포함), "reason": str | None,
     "smash": int | None, "checked_m": [int] | None}
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    if not isinstance(template, str):
        return {"available": False, "text": None, "reason": "w는 문자열로 적어주세요.", "smash": None,
                "checked_m": None}
    return asdict(build_proof(stage.language, stage.condition_text, template, stage.m_values))


# ---------- 펌핑 게임: 막는 쪽 ----------


def _serve_error(m, stage: PumpingStage) -> str | None:
    """막는 쪽 서브(m) 확인. 스테이지의 max_serve까지 고를 수 있다."""
    if _m_out_of_range(m, stage.max_serve):
        return f"m은 1부터 {stage.max_serve}까지 고를 수 있어요."
    return None


@lru_cache(maxsize=128)
def _receive_scores(stage_id: str, m: int):
    """(스테이지, m)마다 후보 w의 점수를 한 번만 계산한다.

    컴퓨터의 리시브와 포인트 뒤 '최선의 리시브' 안내가 같은 계산을 쓰고, 같은 m을 다시 서브하면 바로 돌려준다.
    결과는 바뀌지 않는 tuple이라 여러 세션이 같이 써도 안전하다. m은 _serve_error로 확인한 뒤에만 넘긴다.
    """
    return receive_scores(_find_pumping_stage(stage_id, "pumping").language, m)


def pumping_computer_receive(stage_id: str, m: int, point: int = 0, seed: int | None = None) -> dict:
    """막는 쪽 게임에서 컴퓨터의 리시브(w).

    {"ok": True, "word": str, "mode": "best" | "mistake", "error": None}
    {"ok": False, "word": None, "mode": None, "error": "화면에 보여줄 이유"}
    mode가 "mistake"면 최선보다 약한 w를 고른 것이다 (확률은 pumping_mistake_rate(point)).
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    if error := _serve_error(m, stage):
        return {"ok": False, "word": None, "mode": None, "error": error}
    choice = pick_receive(_receive_scores(stage_id, m), random.Random(seed), pumping_mistake_rate(point))
    if choice is None:
        return {"ok": False, "word": None, "mode": None, "error": f"m = {m}일 때 고를 수 있는 w가 없어요."}
    return {"ok": True, "word": choice.word, "mode": choice.mode, "error": None}


def pumping_computer_smash(stage_id: str, word: str, m: int, start: int, end: int, seed: int | None = None) -> dict:
    """막는 쪽 게임에서 플레이어의 수비(분할)에 대한 컴퓨터의 스매시.

    {"ok": False, "error": "이유 (분할 규칙 위반 등)", "i": None, "pumped": None, "in_language": None}
    {"ok": True, "error": None, "i": int | None, "pumped": str | None, "in_language": bool}
    i가 None이면 컴퓨터가 SMASH_VALUES의 어떤 i로도 L 밖으로 보내지 못한 것이다 (막는 쪽 득점).
    이때 pumped는 None, in_language는 True다.
    seed를 주면 통하는 i 중 무작위로 고르고, 없으면 가장 작은 i다 (득점은 어느 쪽이든 같다).
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    error = _serve_error(m, stage) or _word_error(stage, word, m) or _split_check(word, m, start, end)
    if error:
        return {"ok": False, "error": error, "i": None, "pumped": None, "in_language": None}
    i = computer_smash(stage.language, word, start, end, _rng(seed))
    if i is None:
        return {"ok": True, "error": None, "i": None, "pumped": None, "in_language": True}
    return {"ok": True, "error": None, "i": i, "pumped": pump(word, start, end, i), "in_language": False}


def pumping_best_receive(stage_id: str, m: int) -> dict:
    """이 m에서 어떤 수비도 뚫는 리시브(w)들. 포인트가 끝난 뒤 막는 쪽에 보여준다.

    {"ok": True, "error": None, "winning_words": [str, ...] (짧은 것부터 최대 3개), "winning_count": int, "total": int}
    {"ok": False, "error": "이유", "winning_words": [], "winning_count": 0, "total": 0}
    winning_count가 0이면 이 m에서는 막는 쪽이 어떤 w도 막을 수 있다.
    """
    stage = _find_pumping_stage(stage_id, "pumping")
    if error := _serve_error(m, stage):
        return {"ok": False, "error": error, "winning_words": [], "winning_count": 0, "total": 0}
    winning, total = winning_receives(_receive_scores(stage_id, m))
    return {"ok": True, "error": None, "winning_words": winning[:3], "winning_count": len(winning), "total": total}


def pumping_reveal(stage_id: str) -> dict:
    """경기가 끝난 뒤에만 부른다: {"regular": bool}"""
    return {"regular": _find_pumping_stage(stage_id, "pumping").regular}


# ---------- 문맥자유 펌핑 게임 ----------
#
# 진행은 정규 펌핑 게임과 같고 분할만 w = uvxyz (|vxy| ≤ m, |vy| ≥ 1)로 바뀐다.
# 분할은 경계 위치 네 개 cuts = [p1, p2, p3, p4]로 주고받는다: u = w[:p1], v = w[p1:p2], x = w[p2:p3], y = w[p3:p4], z = w[p4:]
#
#   깨는 쪽                                         막는 쪽
#   1구 서브: Lemma가 m (m_values)                  1구 서브: 플레이어가 m (1 ~ 스테이지의 max_serve)
#   2구 리시브: 플레이어가 w → pumping_receive       2구 리시브: 컴퓨터가 w → cfl_computer_receive
#   3구 수비: Lemma가 분할 → cfl_defend              3구 수비: 플레이어가 분할
#   4구 스매시: 플레이어가 i → cfl_smash             4구 스매시: 컴퓨터가 i → cfl_computer_smash
#
# m은 1 ~ cfl_max_m(스테이지)만 받는다 (정규 게임의 20보다 작다. 문맥자유 분할 계산은 m³에 비례해서).
# 포인트가 끝나면 cfl_analysis로 모든 수비 코스를 경우(v, y가 어느 글자 블록에 있는가)별로 묶어 보여준다.
# 경기가 끝나면 cfl_reveal로 문맥자유 언어인지 알려주고, 깨는 쪽이 이기면 cfl_case_report로 경우별 정리 표를 만든다.


def _cuts_dict(word: str, cuts) -> dict:
    u, v, x, y, z = cfl_parts(word, tuple(cuts))
    return {"cuts": list(cuts), "u": u, "v": v, "x": x, "y": y, "z": z}


_NO_CUTS = {"cuts": None, "u": None, "v": None, "x": None, "y": None, "z": None}


def cfl_max_m(stage: PumpingStage) -> int:
    """문맥자유 api가 받는 m의 상한: 깨는 쪽에서 Lemma가 서브하는 m(m_values)과 막는 쪽 서브(1 ~ max_serve)를 모두 덮는 값.

    정규 게임은 분할 수가 m²에 비례해서 m = 20(MAX_PUMPING_LENGTH)도 금방 끝나지만, 문맥자유 게임은 |w| × m³에
    비례해서 m = 20이면 수비 계산에 15초가 걸린다. 그래서 화면에서 쓰는 범위까지만 받는다.
    m_values에 든 값만 받으면 안 된다: 막는 쪽에서 1, 2, 8처럼 m_values 밖의 m을 서브해도 포인트 뒤 cfl_analysis가 그 m으로 불린다.
    """
    return max(stage.max_serve, max(stage.m_values))


def _cfl_m_error(m, stage: PumpingStage) -> str | None:
    if _m_out_of_range(m, cfl_max_m(stage)):
        return f"m은 1부터 {cfl_max_m(stage)}까지의 정수여야 해요."
    return None


CFL_SPLIT_CACHE_SIZE = 8  # 분석 결과 하나가 최대 약 3.4MB(168글자 w, m = 8, 분할 약 25,000개)라 상한을 작게 둔다


@lru_cache(maxsize=CFL_SPLIT_CACHE_SIZE)
def _cfl_splits(stage_id: str, word: str, m: int):
    """(스테이지, w, m)의 모든 분할 분석. 입력 확인 뒤에만 부른다.

    같은 포인트 안에서 Lemma의 수비(cfl_defend)와 포인트 뒤 분석(cfl_analysis)이 같은 결과를 쓰려는 용도라
    오래 들고 있을 필요가 없다. 키에 사용자가 입력한 w가 들어가므로 상한을 작게 둬서 메모리가 쌓이지 않게 한다
    (최악 약 27MB). 다른 사람의 요청으로 밀려나도 다시 계산할 뿐 결과는 같다.
    """
    return tuple(analyze_cfl_splits(_find_pumping_stage(stage_id, "cfl_pumping").language, word, m))


def cfl_defend(stage_id: str, word: str, m: int, seed: int | None = None, point: int = 0) -> dict:
    """Lemma의 수비(분할 uvxyz).

    {"ok": True, "error": None, "cuts": [p1, p2, p3, p4], "u", "v", "x", "y", "z": str, "mode": "tough" | "random"}
    {"ok": False, "error": "이유", "cuts": None, ..., "mode": None}
    """
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    if error := _cfl_m_error(m, stage) or _word_error(stage, word, m):
        return {"ok": False, "error": error, **_NO_CUTS, "mode": None}
    split, mode = choose_defense(
        list(_cfl_splits(stage_id, word, m)), random.Random(seed), random_rate=pumping_mistake_rate(point)
    )
    return {"ok": True, "error": None, **_cuts_dict(word, split.cuts), "mode": mode}


def cfl_smash(stage_id: str, word: str, m: int, cuts, i: int) -> dict:
    """스매시: uvⁱxyⁱz가 L에 속하는지. in_language가 False면 득점이다.

    {"ok": True, "error": None, "pumped": str, "in_language": bool}
    {"ok": False, "error": "이유", "pumped": None, "in_language": None}
    """
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    error = _cfl_m_error(m, stage) or _word_error(stage, word, m) or cfl_split_error(word, m, cuts) or _smash_i_error(i)
    if error:
        return {"ok": False, "error": error, "pumped": None, "in_language": None}
    pumped = cfl_pump(word, tuple(cuts), i)
    return {"ok": True, "error": None, "pumped": pumped, "in_language": stage.language.contains(pumped)}


CFL_ANALYSIS_ROWS = 300  # cfl_analysis가 화면에 보내는 분할 수의 상한 (전체는 2만 개가 넘을 수 있다)


def cfl_analysis(stage_id: str, word: str, m: int, played=None) -> dict:
    """수비 코스 분석: 경우별 표, 이번에 플레이한 분할, 분할 목록 일부.

    {"ok": True, "error": None,
     "played": {"cuts", "u", "v", "x", "y", "z", "breaking": [i, ...], "case": 경우 번호} | None,
     "cases": [{"label": str, "total": int, "blockable": int, "common_i": [i, ...], "example": {"cuts", "u", ...}}],
     "splits": [played와 같은 형식, 막히는 분할(breaking이 빈 목록)부터 최대 CFL_ANALYSIS_ROWS개],
     "total": 전체 분할 수, "beaten": 뚫리는 분할 수}
    {"ok": False, "error": "이유", "played": None, "cases": [], "splits": [], "total": 0, "beaten": 0}

    played에 이번 포인트의 분할 경계 [p1, p2, p3, p4]를 주면 그 분할의 결과와 경우 번호를 따로 돌려준다.
    전체 분할(m = 8, |w| = 168이면 약 25,000개, 약 7MB)을 보내면 세션 메모리와 브라우저 전송량이 커지고
    학습 화면으로도 쓸모가 없어서 일부만 보낸다. 전체 개수는 total과 beaten으로 알려준다.
    blockable은 그 경우에서 어떤 i로도 뚫리지 않는(막는 쪽이 이기는) 분할 수, common_i는 그 경우의 모든 분할을 뚫는 i다.
    """
    empty = {"played": None, "cases": [], "splits": [], "total": 0, "beaten": 0}
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    error = _cfl_m_error(m, stage) or _word_error(stage, word, m)
    if error is None and played is not None:
        error = cfl_split_error(word, m, played)
    if error:
        return {"ok": False, "error": error, **empty}

    splits = _cfl_splits(stage_id, word, m)
    cases = summarize_cases(word, list(splits))
    runs = letter_runs(word)
    index = {c.key: n for n, c in enumerate(cases)}

    def row(cuts, breaking) -> dict:
        return {**_cuts_dict(word, cuts), "breaking": list(breaking), "case": index[case_key(runs, tuple(cuts))]}

    played_row = None
    if played is not None:
        cuts = tuple(played)
        breaking = [i for i in SMASH_VALUES if not stage.language.contains(cfl_pump(word, cuts, i))]
        played_row = row(cuts, breaking)
    blocked_first = sorted(splits, key=lambda s: bool(s.breaking))  # 막는 쪽에 좋은 코스를 먼저 (정렬은 안정적이라 그 안의 순서는 유지)
    return {
        "ok": True,
        "error": None,
        "played": played_row,
        "cases": [
            {"label": c.label, "total": c.total, "blockable": c.blockable, "common_i": list(c.common_i),
             "example": _cuts_dict(word, c.example)}
            for c in cases
        ],
        "splits": [row(s.cuts, s.breaking) for s in blocked_first[:CFL_ANALYSIS_ROWS]],
        "total": len(splits),
        "beaten": sum(1 for s in splits if s.breaking),
    }


CFL_CASE_REPORT_CACHE_SIZE = 16


@lru_cache(maxsize=CFL_CASE_REPORT_CACHE_SIZE)
def _cfl_case_report(stage_id: str, template: str):
    """(스테이지, 템플릿)마다 경우별 정리 표를 한 번만 만든다.

    Streamlit은 경기가 끝난 화면을 버튼이나 펼침 영역을 누를 때마다 다시 그리는데, 결과는 스테이지와 템플릿이 같으면
    항상 같다. 템플릿은 100글자 이하(MAX_TEMPLATE_LENGTH)라 키가 작다. 캐시한 엔진 결과는 밖으로 내보내지 않고,
    cfl_case_report가 매번 새 dict로 바꿔서 돌려준다 (세션끼리 같은 객체를 나눠 쓰지 않도록).
    """
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    return cfl_case_report_engine(stage.language, template, stage.m_values)


def cfl_case_report(stage_id: str, template: str) -> dict:
    """깨는 쪽이 이겼을 때 경기 기록(w 템플릿)을 경우별 정리 표로 만든다. 스테이지의 모든 m으로 확인한다.

    {"available": bool, "reason": str | None, "checked_m": [int] | None,
     "rows": [{"label": str, "smash": [i, ...], "example": {"u", "v", "x", "y", "z"}, "example_m": int}]}
    """
    _find_pumping_stage(stage_id, "cfl_pumping")
    if not isinstance(template, str):
        return {"available": False, "reason": "w는 문자열로 적어주세요.", "checked_m": None, "rows": []}
    # 캐시 키에는 앞뒤 공백을 뺀, 길이 상한 이하의 템플릿만 넣는다 (공백을 붙인 긴 입력이 캐시에 그대로 남지 않도록).
    template = template.strip()
    if len(template) > MAX_TEMPLATE_LENGTH:
        return {"available": False, "reason": f"w는 {MAX_TEMPLATE_LENGTH}글자 이내로 적어주세요.",
                "checked_m": None, "rows": []}
    report = _cfl_case_report(stage_id, template)
    return {
        "available": report.available,
        "reason": report.reason,
        "checked_m": None if report.checked_m is None else list(report.checked_m),  # 캐시한 목록을 그대로 내보내지 않는다
        "rows": [
            {"label": r.label, "smash": list(r.smash), "example_m": r.example_m,
             "example": dict(zip(("u", "v", "x", "y", "z"), r.example))}
            for r in report.rows
        ],
    }


@lru_cache(maxsize=128)
def _cfl_receive_scores(stage_id: str, m: int):
    """(스테이지, m)마다 후보 w의 점수를 한 번만 계산한다 (정규 게임의 _receive_scores와 같은 역할).

    키는 스테이지와 확인을 거친 m(1 ~ max_serve)뿐이라 개수가 스테이지 수 × 8개를 넘지 않고, 하나가 0.5MB 이하다.
    """
    return cfl_receive_scores(_find_pumping_stage(stage_id, "cfl_pumping").language, m)


def cfl_computer_receive(stage_id: str, m: int, point: int = 0, seed: int | None = None) -> dict:
    """막는 쪽 게임에서 컴퓨터의 리시브(w). 후보 길이는 m ~ 3m + 3이다.

    {"ok": True, "word": str, "mode": "best" | "mistake", "error": None}
    {"ok": False, "word": None, "mode": None, "error": "화면에 보여줄 이유"}
    """
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    if error := _serve_error(m, stage):
        return {"ok": False, "word": None, "mode": None, "error": error}
    choice = pick_receive(_cfl_receive_scores(stage_id, m), random.Random(seed), pumping_mistake_rate(point))
    if choice is None:
        return {"ok": False, "word": None, "mode": None, "error": f"m = {m}일 때 고를 수 있는 w가 없어요."}
    return {"ok": True, "word": choice.word, "mode": choice.mode, "error": None}


def cfl_computer_smash(stage_id: str, word: str, m: int, cuts, seed: int | None = None) -> dict:
    """막는 쪽 게임에서 플레이어의 수비(분할)에 대한 컴퓨터의 스매시. 실수(헛스윙)는 하지 않는다.

    {"ok": True, "error": None, "i": int | None, "pumped": str | None, "in_language": bool}
    i가 None이면 어떤 i로도 L 밖으로 보내지 못한 것이다 (막는 쪽 득점).
    seed를 주면 통하는 i 중 무작위로 고르고, 없으면 가장 작은 i다.
    """
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    error = _serve_error(m, stage) or _word_error(stage, word, m) or cfl_split_error(word, m, cuts)
    if error:
        return {"ok": False, "error": error, "i": None, "pumped": None, "in_language": None}
    i = cfl_computer_smash_engine(stage.language, word, tuple(cuts), _rng(seed))
    if i is None:
        return {"ok": True, "error": None, "i": None, "pumped": None, "in_language": True}
    return {"ok": True, "error": None, "i": i, "pumped": cfl_pump(word, tuple(cuts), i), "in_language": False}


def cfl_best_receive(stage_id: str, m: int) -> dict:
    """이 m에서 어떤 수비도 뚫는 리시브(w)들. 형식은 pumping_best_receive와 같다."""
    stage = _find_pumping_stage(stage_id, "cfl_pumping")
    if error := _serve_error(m, stage):
        return {"ok": False, "error": error, "winning_words": [], "winning_count": 0, "total": 0}
    winning, total = winning_receives(_cfl_receive_scores(stage_id, m))
    return {"ok": True, "error": None, "winning_words": winning[:3], "winning_count": len(winning), "total": total}


def cfl_reveal(stage_id: str) -> dict:
    """경기가 끝난 뒤에만 부른다: {"context_free": bool}"""
    return {"context_free": _find_pumping_stage(stage_id, "cfl_pumping").context_free}
