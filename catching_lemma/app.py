"""Catching Lemma Streamlit 앱.

실행: 저장소에서는 streamlit run app.py (맨 위의 app.py가 이 파일의 main()을 부른다),
pip으로 설치했다면 catching-lemma 명령 (catching_lemma/cli.py).

화면은 catching_lemma.api만 쓰고, 엔진과는 오토마타 JSON(dict) 형식으로만 주고받는다.
"""

from __future__ import annotations

import random

import pandas as pd
import streamlit as st

from catching_lemma import api
from catching_lemma.api import LAMBDA

SMASH_TEXT = ", ".join(map(str, api.SMASH_VALUES))  # 컴퓨터가 시험하는 i. 안내 문장은 모두 이 값으로 만든다

CHAPTERS = {  # 교재(Linz)의 순서: 유한 오토마타 → 푸시다운 오토마타 → 튜링 머신, 그다음 펌핑 게임
    "1. DFA": "dfa",
    "2. NFA": "nfa",
    "3. NPDA": "npda",
    "4. 튜링 머신": "tm",
    "5. Pumping Rally": "pumping_game",
}


# ---------- 표시 도우미 ----------


def theme_type() -> str | None:
    """화면 테마("light" 또는 "dark", 모르면 None). 다른 값이 와도 그래프는 두 테마 모두에서 보이는 회색으로 그린다
    (테마 값은 그림을 만드는 diagram.to_dot이 확인한다).

    Streamlit은 테마를 바꾼 직후나 처음 열 때 이전 값을 줄 수 있어서, 다음 화면 갱신 때 맞춰진다.
    """
    return st.context.theme.type


MARKDOWN_SPECIAL = set("\\`*_{}[]<>()#+-.!|~$")


def md_escape(text: str) -> str:
    """사용자가 정한 이름·기호가 들어간 문장을 Markdown으로 보여줄 때, 서식 기호로 읽히지 않게 한다.

    예: 알파벳 기호 \\가 든 "'\\'를 읽을 때"는 그대로 보내면 \\'가 이스케이프로 읽혀 역슬래시가 사라진다.
    """
    return "".join("\\" + ch if ch in MARKDOWN_SPECIAL else ch for ch in text)


def show_word(word: str) -> str:
    if word == "":
        return f"{LAMBDA} (빈 문자열)"
    # 문자열에 백틱이 있으면 코드 표시가 깨지므로 이스케이프한 일반 글자로 보여준다 (자유 연습에서는 알파벳에 들어올 수 있다)
    return md_escape(word) if "`" in word else f"`{word}`"


def word_list(words: list[str]) -> str:
    return ", ".join(show_word(w) for w in words) if words else "(없음)"


def show_path(path: list) -> str:
    """DFA 실행 경로: q0 → q1 → (전이 없음). 캡션·표에 Markdown으로 보이므로 상태 이름은 이스케이프한다."""
    return " → ".join("(전이 없음)" if s is None else md_escape(str(s)) for s in path)


def show_sets(steps: list) -> str:
    """NFA 실행 경로: {q0} → {q0,q1} → ∅. 상태 이름은 show_path처럼 이스케이프한다."""
    return " → ".join("{" + ",".join(md_escape(q) for q in sorted(s)) + "}" if s else "∅" for s in steps)


def parse_names(text: str) -> list[str]:
    """쉼표로 구분한 이름 목록. 빈칸과 중복은 제거한다."""
    seen, names = set(), []
    for name in (part.strip() for part in str(text).split(",")):
        if name and name not in seen:
            seen.add(name)
            names.append(name)
    return names


# ---------- 입력 화면: 위젯 값 → 오토마타 JSON 형식 ----------


def apply_pending_load(key: str, alphabet_key: str | None = None) -> None:
    """불러오기로 받아둔 기계를 편집기 입력칸의 초기값으로 넣는다. 입력칸을 그리기 전에 불러야 한다.

    불러올 때마다 번호(load-n)를 올려서 시작 상태·종료 상태·전이표 위젯을 새로 만들고, 불러온 값을 기본값으로 쓴다.
    """
    machine = st.session_state.pop(f"{key}-pending", None)
    if machine is None:
        return
    st.session_state[f"{key}-states"] = ", ".join(machine["states"])
    if alphabet_key:
        st.session_state[alphabet_key] = ", ".join(machine["alphabet"])
    st.session_state[f"{key}-loaded"] = machine
    st.session_state[f"{key}-cells"] = {
        (src, sym): dst if isinstance(dst, str) else ", ".join(dst)
        for src, row in machine["transitions"].items() for sym, dst in row.items()
    }
    st.session_state[f"{key}-load-n"] = st.session_state.get(f"{key}-load-n", 0) + 1


def state_inputs(key: str) -> tuple[list[str], str, list[str]]:
    if f"{key}-states" not in st.session_state:
        # 다른 스테이지·장에 다녀오면 Streamlit이 입력칸 값을 지워서 기본값으로 돌아간다.
        # 이때 예전에 불러온 기계와 기억해 둔 전이표 칸도 지운다. 남겨두면 상태 이름이 같아지는 순간 예전 시작·종료 상태와 전이가 되살아난다.
        for suffix in ("loaded", "cells", "table-seed", "table-editor"):
            st.session_state.pop(f"{key}-{suffix}", None)
        st.session_state[f"{key}-states"] = "q0, q1"
    states = parse_names(st.text_input("상태 이름 (쉼표로 구분)", key=f"{key}-states"))
    loaded = st.session_state.get(f"{key}-loaded") or {}
    n = st.session_state.get(f"{key}-load-n", 0)
    c1, c2 = st.columns(2)
    if loaded and not loaded.get("start"):
        start_index = None  # 불러온 파일에 시작 상태가 없으면 비워 둔다 (첫 상태를 대신 고르면 저장할 때 파일에 없던 시작 상태가 들어감)
    else:
        start_index = states.index(loaded["start"]) if loaded.get("start") in states else 0
    start = (
        c1.selectbox("시작 상태", states, index=start_index, key=f"{key}-start-{len(states)}-{n}", filter_mode=None)
        if states else ""
    )
    accept = c2.multiselect("종료 상태", states, default=[q for q in loaded.get("accept", []) if q in states],
                            key=f"{key}-accept-{','.join(states)}-{n}", placeholder="종료 상태를 고르세요")
    return states, start or "", accept


def remembered_table(key: str, editor_key: str, states: list[str], columns: list[str], keep) -> pd.DataFrame:
    """전이표의 초기값. 입력한 칸을 '{key}-cells'에 (상태, 기호)별로 기억해 두었다가, 표를 새로 만들 때 채운다.

    전이표 위젯 키에 상태·기호 목록이 들어 있어서, 상태를 하나 더하거나 기호를 바꾸면 Streamlit이 표를 새로 만든다
    (그대로 두면 입력한 칸이 모두 사라진다). 그래서 지금도 있는 상태·기호의 칸은 기억해 둔 값으로 다시 채운다.
    keep(값)은 새 표에 넣을 값을 돌려준다 (없어진 상태를 가리키는 값은 빼는 등). 불러온 기계도 같은 기억으로 들어간다.
    표가 그대로인 동안에는 처음 채운 값('{key}-table-seed')을 바꾸지 않는다. 바꾸면 Streamlit이 편집 중인 표를 다시 만든다.
    """
    if st.session_state.get(f"{key}-table-editor") != editor_key:
        st.session_state[f"{key}-table-editor"] = editor_key
        table = pd.DataFrame("", index=states, columns=columns)
        for (src, sym), value in st.session_state.get(f"{key}-cells", {}).items():
            if src in states and sym in columns:
                table.at[src, sym] = keep(value)
        st.session_state[f"{key}-table-seed"] = table
    return st.session_state[f"{key}-table-seed"]


def remember_cells(key: str, edited: pd.DataFrame, states: list[str], columns: list[str]) -> None:
    """지금 전이표에서 채워진 칸을 기억한다 (지운 칸은 NaN/None으로 올 수 있어서 문자열일 때만)."""
    st.session_state[f"{key}-cells"] = {
        (src, sym): value for src in states for sym in columns
        if isinstance(value := edited.at[src, sym], str) and value.strip()
    }


def machine_file_controls(machine: dict, key: str, chapter: str, alphabet: list[str] | None) -> None:
    """지금 기계를 JSON 파일로 저장하고, 저장한 파일을 불러온다. alphabet은 스테이지 알파벳(자유 연습은 None)."""
    with st.expander("기계 저장·불러오기 (JSON 파일)"):
        st.download_button("지금 기계 저장", data=api.machine_json(machine), file_name=f"{key}.json",
                           mime="application/json", key=f"{key}-save")
        uploaded = st.file_uploader("저장한 기계 불러오기", type=["json"], key=f"{key}-upload")
        error_key = f"{key}-upload-error"
        # 업로드한 파일은 화면이 다시 그려져도 남아 있으므로, 새 파일일 때만 한 번 불러온다 (안 그러면 편집한 내용이 계속 덮어써진다)
        if uploaded is not None and st.session_state.get(f"{key}-upload-id") != uploaded.file_id:
            st.session_state[f"{key}-upload-id"] = uploaded.file_id
            if uploaded.size > api.MAX_LOADED_MACHINE_CHARS * 4:  # UTF-8 한 글자는 최대 4바이트
                st.session_state[error_key] = f"파일이 너무 커요 ({api.MAX_LOADED_MACHINE_CHARS:,}글자까지)."
            else:
                result = api.load_machine(uploaded.getvalue().decode("utf-8", errors="replace"), chapter, alphabet)
                if result["ok"]:
                    st.session_state.pop(error_key, None)
                    st.session_state[f"{key}-pending"] = result["machine"]
                    st.rerun()
                st.session_state[error_key] = result["error"]
        if st.session_state.get(error_key):
            st.error(f"불러오지 못했어요. {st.session_state[error_key]}")


def build_dfa(stage: dict, key: str) -> dict:
    apply_pending_load(key)
    states, start, accept = state_inputs(key)
    alphabet = stage["alphabet"]
    st.caption("전이표: 각 칸에서 '그 상태에서 그 기호를 읽으면 갈 상태'를 골라요. 비워두면 거부로 처리해요.")
    editor_key = f"{key}-table-{','.join(states)}-{','.join(alphabet)}-{st.session_state.get(f'{key}-load-n', 0)}"
    table = remembered_table(key, editor_key, states, list(alphabet), lambda dst: dst if dst in states else "")
    edited = st.data_editor(
        table,
        key=editor_key,
        width="stretch",
        column_config={
            sym: st.column_config.SelectboxColumn(sym, options=states) for sym in alphabet
        },
    )
    remember_cells(key, edited, states, list(alphabet))
    transitions: dict[str, dict[str, str]] = {}
    for src in states:
        for sym in alphabet:
            dst = edited.at[src, sym]
            if isinstance(dst, str) and dst:
                transitions.setdefault(src, {})[sym] = dst
    return {"type": "dfa", "states": states, "alphabet": list(alphabet), "start": start,
            "accept": accept, "transitions": transitions}


def build_nfa(stage: dict, key: str) -> dict:
    apply_pending_load(key)
    states, start, accept = state_inputs(key)
    alphabet = stage["alphabet"]
    st.caption(
        "전이표: 각 칸에 갈 수 있는 상태를 쉼표로 모두 적어요 (예: `q0, q1`). "
        f"비워두면 그 경로는 사라져요. **{LAMBDA}** 칸은 글자를 읽지 않고 넘어가는 전이예요."
    )
    columns = list(alphabet) + [LAMBDA]
    editor_key = f"{key}-table-{','.join(states)}-{','.join(alphabet)}-{st.session_state.get(f'{key}-load-n', 0)}"
    table = remembered_table(key, editor_key, states, columns,
                             lambda text: ", ".join(q for q in parse_names(text) if q in states))
    edited = st.data_editor(
        table,
        key=editor_key,
        width="stretch",
        column_config={sym: st.column_config.TextColumn(sym) for sym in columns},
    )
    remember_cells(key, edited, states, columns)
    transitions: dict[str, dict[str, list[str]]] = {}
    for src in states:
        for sym in columns:
            # 지운 칸은 ""가 아니라 NaN/None으로 올 수 있어서 문자열일 때만 읽는다.
            cell = edited.at[src, sym]
            dsts = parse_names(cell) if isinstance(cell, str) else []
            if dsts:
                transitions.setdefault(src, {})[sym] = dsts
    return {"type": "nfa", "states": states, "alphabet": list(alphabet), "start": start,
            "accept": accept, "transitions": transitions}


# ---------- 결과 화면 ----------


def show_issues(machine: dict) -> None:
    for issue in api.validate(machine):
        (st.error if issue["level"] == "error" else st.warning)(md_escape(issue["message"]))


def trace_text(machine: dict, word: str) -> tuple[bool, str]:
    run = api.run(machine, word)
    if run["type"] == "nfa":
        return run["accepted"], f"활성 상태: {show_sets(run['trace'])}"
    return run["accepted"], f"지나간 상태: {show_path(run['trace'])}"


def too_large_message() -> str:
    return (
        f"NFA가 너무 커서 DFA로 바꿀 수 없어요. 바꾼 DFA의 상태가 {api.MAX_DFA_STATES:,}개를 넘어요. "
        "상태 수를 줄여보세요."
    )


def show_result(result: dict, machine: dict) -> None:
    if result["too_large"]:
        st.warning(too_large_message())
        return
    if result["correct"]:
        if machine["type"] == "nfa":
            st.success(f"정답이에요. NFA 상태 {result['used_states']}개")
            st.caption(
                f"같은 언어의 최소 DFA는 상태 {result['optimal_states']}개예요. "
                "다이어그램 아래 'DFA로 바꾸면'을 펼쳐서 비교해보세요."
            )
        else:
            st.success(f"정답이에요. 상태 {result['used_states']}개 (최소 {result['optimal_states']}개)")
            if result["used_states"] == result["optimal_states"]:
                st.caption("최소 상태 수로 풀었어요.")
            else:
                st.caption("같은 역할을 하는 상태를 합치면 더 줄일 수 있어요.")
        return
    cex = result["counterexample"]
    should = "받아들여야" if result["expected"] else "거부해야"
    did = "거부했어요" if result["expected"] else "받아들였어요"
    st.error(f"반례: {show_word(cex)} — {should} 하는데 {did}.")
    st.caption(trace_text(machine, cex)[1])


# ---------- 설계 장 공통 화면 (스테이지 머리말은 Pumping Rally도 쓴다) ----------


def stage_header(stage: dict, hint: str, notation: str | None = None) -> None:
    """위쪽 규칙과 구분선으로 나누고, 스테이지 제목, (언어 표기), 설명, 힌트를 보여준다."""
    st.divider()
    st.subheader(stage["title"])
    if notation:
        st.markdown(f"$${notation}$$")
    st.write(stage["description"])
    if hint:
        with st.expander("힌트"):
            st.write(hint)


def show_editor_errors(errors: list[str]) -> None:
    """전이표·전이 목록 칸을 읽다가 생긴 오류. 칸에 적은 글자가 마크다운으로 바뀌지 않게 이스케이프한다."""
    for message in errors:
        st.error(md_escape(message))


def grade_button(key: str, machine: dict, can_grade: bool) -> dict | None:
    """채점 버튼. 결과는 채점한 설계와 함께 '{key}-result'에 기억해 두고, 설계가 그대로일 때만 돌려준다.

    채점 뒤에 설계를 고쳤다면 이전 결과는 보여주지 않는다 (같은 설계로 되돌리면 다시 보인다).
    """
    result_key = f"{key}-result"
    if st.button("채점하기", type="primary", key=f"{key}-grade"):
        if can_grade:
            st.session_state[result_key] = (api.normalize(machine), api.grade(key, machine))
        else:
            st.session_state.pop(result_key, None)
            st.error("위의 오류를 먼저 고쳐주세요.")
    saved = st.session_state.get(result_key)
    return saved[1] if saved and saved[0] == api.normalize(machine) else None


def show_finite_check_result(result: dict, machine_subject: str, min_length: int, limited: bool, limit_text: str,
                             note: str | None = None) -> None:
    """튜링 머신·NPDA 채점 결과. 두 기계가 같은 언어인지는 판정할 수 없어서 짧은 문자열만 비교했다는 범위도 알린다.

    machine_subject: 기계 이름에 받침에 맞는 조사를 붙인 주어 ("튜링 머신이", "NPDA가").
    limited: 반례에서 만든 기계가 상한(이동 횟수, 순간 표현 수) 안에 판정을 끝내지 못했는지. 그때는 limit_text로 알린다.
    note: 반례 아래에 덧붙이는 안내 (NPDA의 스택 높이 상한).
    """
    if result["correct"]:
        st.success(f"정답이에요. 상태 {result['used_states']}개")
    else:
        got = limit_text if limited else ("거부해요" if result["expected"] else "받아들여요")
        st.error(f"반례: {show_word(result['counterexample'])} — 이 문자열은 {'받아들여야' if result['expected'] else '거부해야'} "
                 f"하는데, 만든 기계는 {got}.")
        if note:
            st.caption(note)
    st.caption(f"길이 {min_length}~{result['checked_length']}인 모든 문자열을 정답 기계와 비교했어요. 두 {machine_subject} "
               "같은 언어를 받아들이는지는 일반적으로 판정할 수 없는 문제라서, 채점은 이 범위 안에서의 확인이에요.")


def run_box(key: str, result: dict | None, label: str, max_chars: int, can_grade: bool, show_run) -> None:
    """튜링 머신·NPDA의 '문자열 직접 실행해보기'. 반례가 나오면 펼쳐 두고 입력칸에 반례를 넣어 둔다.

    반례가 바뀌면 입력칸도 새로 만들어지도록 위젯 키에 반례를 넣는다. show_run(word)이 실행 결과를 그린다.
    """
    wrong = result is not None and not result["correct"]
    with st.expander("문자열 직접 실행해보기", expanded=wrong):
        default = result["counterexample"] if wrong else ""
        word = st.text_input(label, value=default, key=f"{key}-try-{default}", max_chars=max_chars)
        if can_grade:
            show_run(word)
        else:
            st.caption("위의 오류를 고치면 실행할 수 있어요.")


def warn_unknown_letters(word: str, alphabet: list[str]) -> bool:
    """입력 기호가 아닌 글자가 있으면 경고하고 True를 돌려준다."""
    unknown = sorted(set(word) - set(alphabet))
    if unknown:
        st.warning(f"입력 기호({', '.join(alphabet)})가 아닌 글자가 있어요: {', '.join(md_escape(c) for c in unknown)}")
    return bool(unknown)


# ---------- 챕터 ----------


PRACTICE_MODES = ["스테이지", "자유 연습"]
STAGE_PLACEHOLDER = "스테이지를 고르세요"
PICK_STAGE_MESSAGE = "왼쪽 사이드바에서 스테이지를 고르면 문제가 나와요."


def practice_rules(name: str) -> str:
    """DFA·NFA 규칙 끝의 연습 방식 안내. 두 장이 같고 기계 이름만 다르다."""
    return f"""
**연습 방식** (사이드바)
- 스테이지: 주어진 언어의 {name}를 만들어요.
- 자유 연습: 알파벳과 기계를 직접 정해서 문자열을 실행해봐요.
- 만든 기계는 JSON 파일로 저장하고 다시 불러올 수 있어요.
"""


DFA_RULES = """
교재(Linz)의 결정적 유한 오토마타(DFA)예요.

$M = (Q, \\Sigma, \\delta, q_0, F)$, $\\delta: Q \\times \\Sigma \\to Q$

- 상태 이름을 쉼표로 적고, 시작 상태 하나와 종료 상태(여러 개 가능)를 골라요.
- 전이표의 칸마다 '그 상태에서 그 기호를 읽으면 갈 상태'를 **하나** 골라요.
- 교재의 DFA는 모든 칸이 채워져 있어야 해요. 여기서는 비워 둔 칸을 '보이지 않는 함정 상태로 가서 거부'로 처리해서,
  덜 만든 설계도 채점할 수 있어요.
- 입력을 끝까지 읽었을 때 종료 상태에 있으면 받아들여요.

**채점**
- 만든 기계와 정답 기계가 받아들이는 언어가 **정확히 같은지** 확인해요. DFA끼리는 같은 언어인지 판정할 수 있어서, 모든 문자열을 확인한 것과 같아요.
- 다르면 **가장 짧은 반례**와 그 반례를 실행한 경로를 보여줘요.
- 맞으면 같은 언어의 최소 DFA와 상태 수를 비교해줘요. 비워 둔 칸이 있으면 함정 상태도 한 개로 세요.
""" + practice_rules("DFA")

NFA_RULES = f"""
교재(Linz)의 비결정적 유한 오토마타(NFA)예요.

$M = (Q, \\Sigma, \\delta, q_0, F)$, $\\delta: Q \\times (\\Sigma \\cup \\{{\\lambda\\}}) \\to 2^Q$

- 전이표의 칸마다 갈 수 있는 상태를 쉼표로 **모두** 적어요 (예: `q0, q1`). 비워 두면 그 경로는 사라져요.
- **{LAMBDA}** 칸은 글자를 읽지 않고 넘어가는 전이예요.
- 갈 수 있는 경로가 여러 개면 모두 동시에 따라가요. 입력을 끝까지 읽었을 때 **종료 상태에 있는 경로가 하나라도 있으면** 받아들여요.

**채점**
- NFA를 부분집합 구성으로 DFA로 바꾼 뒤, 정답 기계와 언어가 **정확히 같은지** 확인해요.
- 다르면 **가장 짧은 반례**를 보여주고, 다이어그램에 반례를 끝까지 읽은 뒤 남아 있는 상태를 칠해줘요.
- 다이어그램 아래 'DFA로 바꾸면'에서 부분집합 구성 결과를 볼 수 있어요.
""" + practice_rules("NFA")

CHAPTER_INFO = {
    "dfa": ("DFA", "결정적 유한 오토마타를 전이표로 만들고 채점받아요", DFA_RULES),
    "nfa": ("NFA", "비결정적 유한 오토마타를 전이표로 만들고 채점받아요", NFA_RULES),
}


def pick_stage(stages: list[dict], key: str) -> dict | None:
    """사이드바의 스테이지 선택. 처음에는 아무것도 고르지 않은 상태라서, 고르기 전에는 장의 규칙만 보인다.

    선택 상자 값은 다른 장에 다녀오면 Streamlit이 지우므로, 고른 스테이지 id를 '{key}-saved'에 따로 기억했다가 되살린다.
    선택지는 스테이지 id이고, 화면에는 'id · 제목'으로 보인다.
    """
    by_id = {s["id"]: s for s in stages}
    saved = st.session_state.get(f"{key}-saved")
    if key not in st.session_state and saved in by_id:
        st.session_state[key] = saved
    choice = st.sidebar.selectbox(
        "스테이지", list(by_id), index=None, placeholder=STAGE_PLACEHOLDER, key=key,
        format_func=lambda sid: f"{sid} · {by_id[sid]['title']}", filter_mode=None,
    )
    st.session_state[f"{key}-saved"] = choice
    return by_id.get(choice)


def chapter_intro(title: str, caption: str, rules: str, expanded: bool, rules_name: str | None = None) -> None:
    """장의 제목과 규칙. 스테이지를 고르기 전에는 규칙을 펼쳐 두고, 고른 뒤에는 접어 둔다.

    규칙 펼침 상자의 이름은 '{rules_name} 규칙 (처음이라면 먼저 읽어보세요)'이다. rules_name을 주지 않으면 장의 제목을 쓴다.
    """
    st.header(title)
    st.caption(caption)
    with st.expander(f"{rules_name or title} 규칙 (처음이라면 먼저 읽어보세요)", expanded=expanded):
        st.markdown(rules)


def stage_chapter(chapter: str) -> None:
    """DFA·NFA 장. 사이드바에서 연습 방식 → 스테이지를 고르고, 본문 위쪽에 장의 규칙을 둔다."""
    practice = st.sidebar.radio("연습 방식", PRACTICE_MODES, key=f"{chapter}-mode") == "자유 연습"
    stage = None if practice else pick_stage(api.list_stages(chapter), f"{chapter}-stage")
    name, caption, rules = CHAPTER_INFO[chapter]
    chapter_intro(name, caption, rules, expanded=not practice and stage is None)
    if practice:
        practice_chapter(chapter)
        return
    if stage is None:
        st.info(PICK_STAGE_MESSAGE)
        return
    key = stage["id"]
    stage_header(stage, stage["hint"])

    left, right = st.columns([1, 1])

    with left:
        machine = build_nfa(stage, key) if chapter == "nfa" else build_dfa(stage, key)
        show_issues(machine)
        machine_file_controls(machine, key, chapter, stage["alphabet"])
        can_grade = api.is_valid(machine)
        result = grade_button(key, machine, can_grade)
        if result is not None:
            show_result(result, machine)

        with st.expander("문자열 직접 실행해보기"):
            word = st.text_input("입력 문자열", key=f"{key}-try")
            if not can_grade:
                st.caption("위의 오류를 고치면 실행할 수 있어요.")
            elif not warn_unknown_letters(word, stage["alphabet"]):
                accepted, trace = trace_text(machine, word)
                st.write(f"{show_word(word)}: **{'받아들임' if accepted else '거부'}**")
                st.caption(trace)

    with right:
        if machine["states"]:
            cex = result["counterexample"] if result is not None else None
            st.graphviz_chart(api.diagram(machine, cex, theme_type()))
            if chapter == "nfa":
                st.caption("겹원은 종료 상태, 칠해진 상태는 반례를 끝까지 읽은 뒤 남아 있는 상태예요.")
            else:
                st.caption("겹원은 종료 상태, 주황색 화살표는 반례를 실행한 경로예요.")

        if chapter == "nfa" and can_grade:
            show_subset_construction(machine)


def show_subset_construction(machine: dict) -> None:
    """NFA를 부분집합 구성으로 바꾼 DFA를 펼침 상자에 그린다."""
    with st.expander("DFA로 바꾸면 (부분집합 구성)"):
        dfa = api.to_dfa(machine)
        if dfa is None:
            st.warning(too_large_message())
            return
        st.caption(
            f"NFA 상태들의 집합 하나하나가 DFA의 상태가 돼요. 도달 가능한 집합만 만들었더니 {len(dfa['states'])}개예요. "
            "빈 집합(∅)으로 가는 전이는 그리지 않았어요."
        )
        st.graphviz_chart(api.diagram(dfa, theme=theme_type()))


# ---------- 튜링 머신 ----------

TM_RULES = f"""
교재(Linz)의 표준 튜링 머신이에요.

$M = (Q, \\Sigma, \\Gamma, \\delta, q_0, {api.BLANK}, F)$, $\\delta: Q \\times \\Gamma \\to Q \\times \\Gamma \\times \\{{L, R\\}}$

- 테이프는 양쪽으로 끝이 없고, 쓰지 않은 칸은 모두 빈칸 {api.BLANK}이에요.
- 입력을 테이프에 쓰고, **시작 상태에서 입력의 맨 왼쪽 글자 위**에 헤드를 두고 시작해요.
- 전이표의 칸에는 `다음 상태, 쓸 기호, L 또는 R`을 적어요 (예: `q1, x, R`).
- **빈칸 {api.BLANK}은 키보드의 `{api.BLANK_ALIAS}`(밑줄)로 적으면 돼요.** 예: `q2, {api.BLANK_ALIAS}, L`은 `q2, {api.BLANK}, L`로 읽어요.
  그래서 `{api.BLANK_ALIAS}`는 테이프 기호로 쓸 수 없어요.
- 비워 둔 칸은 전이가 없다는 뜻이고, 그 상황이 되면 기계가 멈춰요.
- **종료 상태에 들어가면 받아들이고 멈춰요.** 종료 상태가 아닌 곳에서 멈추면 거부예요.
- 교재의 정의처럼 빈 문자열은 따지지 않아요.

**채점 기준**
- 확인하는 문자열마다 **{api.TM_CHECK_STEPS:,}번 이동 안에 멈춰야** 해요. 거부도 멈춰서 해야 해요.
- 교재의 정의로는 멈추지 않는 문자열도 받아들이지 않은 것이지만, 채점은 끝까지 기다릴 수 없어서
  {api.TM_CHECK_STEPS:,}번 안에 멈추지 않으면 오답으로 봐요.
- 두 튜링 머신이 같은 언어를 받아들이는지는 일반적으로 판정할 수 없어서, 짧은 문자열을 모두 정답 기계와 비교해요.
"""


def build_tm(stage: dict, key: str) -> tuple[dict, list[str]]:
    """튜링 머신 편집기. (기계, 전이표 칸을 읽다가 생긴 오류 목록)을 돌려준다."""
    states, start, accept = state_inputs(key)
    alphabet = list(stage["alphabet"])
    extra = parse_names(st.text_input(
        f"추가 테이프 기호 (입력 기호 {', '.join(alphabet)}와 빈칸 {api.BLANK} 말고 더 쓸 기호, 쉼표로 구분)",
        key=f"{key}-tape", placeholder="예: x, y"))
    # 빈칸은 언제나 들어 있으므로, 추가 기호에 □나 _(빈칸을 키보드로 적는 기호)를 적어도 따로 넣지 않는다
    tape = alphabet + [s for s in extra if s not in alphabet and s not in (api.BLANK, api.BLANK_ALIAS)] + [api.BLANK]
    st.caption(f"전이표: 칸마다 `다음 상태, 쓸 기호, L 또는 R`을 적어요 (예: `q1, x, R`). 빈칸 {api.BLANK}은 "
               f"`{api.BLANK_ALIAS}`로 적어도 돼요 (예: `q2, {api.BLANK_ALIAS}, L`). 비워두면 그 상황에서 멈춰요.")
    # 칸은 '다음 상태, 쓸 기호, 방향'을 함께 적은 글이라 그대로 되살린다 (없어진 상태를 가리키면 설계 검사가 알려준다)
    editor_key = f"{key}-table-{','.join(states)}-{','.join(tape)}"
    table = remembered_table(key, editor_key, states, tape, lambda text: text)
    edited = st.data_editor(
        table,
        key=editor_key,
        width="stretch",
        column_config={sym: st.column_config.TextColumn(sym) for sym in tape},
    )
    remember_cells(key, edited, states, tape)
    transitions: dict[str, dict[str, list[str]]] = {}
    errors: list[str] = []
    for src in states:
        for sym in tape:
            parsed = api.parse_tm_cell(edited.at[src, sym])
            if not parsed["ok"]:
                errors.append(f"δ({src}, {sym}) — {parsed['error']}")
            elif parsed["move"]:
                transitions.setdefault(src, {})[sym] = parsed["move"]
    machine = {"type": "tm", "states": states, "alphabet": alphabet, "tape_alphabet": tape, "start": start,
               "accept": accept, "transitions": transitions}
    return machine, errors


TM_OUTCOME = {"accept": "받아들임 (종료 상태에 들어감)", "halt": "거부 (종료 상태가 아닌 곳에서 멈춤)",
              "limit": f"멈추지 않음 ({api.MAX_TM_STEPS:,}번 이동할 때까지 끝나지 않았어요)"}


def show_tm_run(machine: dict, word: str, alphabet: list[str]) -> None:
    """문자열 하나를 실행해서 결과와 순간 표현을 보여준다."""
    if warn_unknown_letters(word, alphabet):
        return
    if word == "":
        st.caption("빈 문자열은 따지지 않아요. 문자열을 적어주세요.")
        return
    run = api.run(machine, word)  # 입력칸의 max_chars가 길이를 MAX_TM_WORD_LENGTH 이하로 자른다
    st.write(f"{show_word(word)}: **{TM_OUTCOME[run['outcome']]}**, {run['steps']}번 이동")
    lines = "\n".join(("   " if n == 0 else "⊢  ") + conf for n, conf in enumerate(run["trace"]))
    st.code(lines, language=None)
    st.caption("순간 표현: [상태] 바로 뒤의 글자가 헤드가 있는 칸이에요."
               + (" 앞쪽 200단계까지만 보여줘요." if run["truncated"] else "")
               + f" 직접 실행은 {api.MAX_TM_STEPS:,}번까지 기다리지만, 채점은 문자열마다 {api.TM_CHECK_STEPS:,}번 안에 멈춰야 해요.")


def tm_chapter() -> None:
    """튜링 머신 장. 사이드바에서 스테이지를 고르고, 본문 위쪽에 튜링 머신 규칙을 둔다."""
    stage = pick_stage(api.list_stages("tm"), "tm-stage")
    chapter_intro("튜링 머신", "표준 튜링 머신을 전이표로 만들고 채점받아요", TM_RULES, expanded=stage is None)
    if stage is None:
        st.info(PICK_STAGE_MESSAGE)
        return
    key = stage["id"]
    stage_header(stage, stage["hint"])

    left, right = st.columns([1, 1])
    with left:
        machine, cell_errors = build_tm(stage, key)
        show_editor_errors(cell_errors)
        show_issues(machine)
        can_grade = not cell_errors and api.is_valid(machine)
        result = grade_button(key, machine, can_grade)
        if result is not None:
            show_finite_check_result(result, "튜링 머신이", 1, result["not_halting"],
                                     f"{api.TM_CHECK_STEPS:,}번 이동해도 멈추지 않아요")
        # 순간 표현 하나가 테이프 전체를 담아서 긴 입력은 화면을 느리게 하므로 길이를 제한한다
        run_box(key, result, f"입력 문자열 ({api.MAX_TM_WORD_LENGTH}글자까지)", api.MAX_TM_WORD_LENGTH, can_grade,
                lambda word: show_tm_run(machine, word, stage["alphabet"]))

    with right:
        if machine["states"]:
            st.graphviz_chart(api.diagram(machine, theme=theme_type()))
            st.caption("겹원은 종료 상태예요. 화살표의 `a ; x, R`은 'a를 읽으면 x를 쓰고 오른쪽으로'라는 뜻이에요.")


# ---------- NPDA ----------

NPDA_RULES = f"""
교재(Linz)의 비결정적 푸시다운 오토마타(npda)예요.

$M = (Q, \\Sigma, \\Gamma, \\delta, q_0, z, F)$, $\\delta: Q \\times (\\Sigma \\cup \\{{\\lambda\\}}) \\times \\Gamma \\to$ $Q \\times \\Gamma^*$의 유한 부분집합

- 스택은 시작 기호 **{api.STACK_START}** 하나만 든 채로 시작해요.
- 전이 한 줄은 `상태, 읽을 기호, 스택 맨 위 → 다음 상태, 넣을 문자열`이에요. 맨 위 기호를 **꺼내고** 그 자리에 넣을 문자열을 넣어요.
  넣을 문자열의 **맨 왼쪽 글자가 새 맨 위**가 돼요. 예: 맨 위가 {api.STACK_START}일 때 `1{api.STACK_START}`를 넣으면 {api.STACK_START} 위에 1이 쌓여요.
- 넣을 문자열을 비우거나 {LAMBDA}를 적으면 꺼내기만 해요. 맨 위를 그대로 두려면 꺼낸 기호를 다시 넣어요 (예: 맨 위 {api.STACK_START} → `{api.STACK_START}`).
- 읽을 기호를 {LAMBDA}로 고르면 입력을 읽지 않고 움직여요. 스택이 비면 더 움직일 수 없어요.
- 같은 상황에서 갈 수 있는 전이가 여러 개여도 돼요(비결정적). **입력을 끝까지 읽은 뒤 종료 상태에 있는 갈래가 하나라도 있으면** 받아들여요.
  이때 스택에 무엇이 남았는지는 상관없어요. 빈 문자열도 받아들일 수 있어요.

**채점 기준**
- 빈 문자열부터 짧은 문자열을 모두 정답 기계와 비교해요. 두 NPDA가 같은 언어를 받아들이는지는 일반적으로 판정할 수 없기 때문이에요.
- 끝없이 이어지는 갈래가 있을 수 있어서, 스택이 (입력 길이 × {api.STACK_PER_SYMBOL} + {api.MAX_STACK_EXTRA})보다 높아지는 갈래는 살펴보지 않아요.
- 채점에서는 문자열마다 순간 표현을 {api.NPDA_CHECK_CONFIGS:,}개까지만 살펴보고, 넘으면 오답으로 봐요.
"""

NPDA_COLUMNS = ["상태", "읽을 기호", "스택 맨 위", "다음 상태", "넣을 문자열"]
NPDA_BLANK_ROWS = 6  # 처음에 보여주는 빈 줄 수. 줄은 표 아래에서 더 늘릴 수 있다


def build_npda(stage: dict, key: str) -> tuple[dict, list[str]]:
    """NPDA 편집기. (기계, 전이 목록을 읽다가 생긴 오류 목록)을 돌려준다.

    전이 목록 표는 상태·스택 기호가 바뀌면 선택지가 달라져서 Streamlit이 새로 만든다 (입력한 줄이 사라진다).
    그래서 입력한 줄을 '{key}-rows'에 기억해 두고, 표를 새로 만들 때 그 줄로 채운다.
    표가 그대로인 동안에는 처음 채운 값('{key}-seed')을 바꾸지 않는다. 바꾸면 Streamlit이 편집 중인 표를 다시 만든다.
    """
    if f"{key}-states" not in st.session_state:
        # 다른 스테이지·장에 다녀와서 입력칸이 기본값으로 돌아갔으면 기억해 둔 줄도 지운다 (state_inputs의 불러온 기계와 같은 이유)
        for suffix in ("rows", "seed", "editor"):
            st.session_state.pop(f"{key}-{suffix}", None)
    states, start, accept = state_inputs(key)
    alphabet = list(stage["alphabet"])
    extra = parse_names(st.text_input(
        f"추가 스택 기호 (시작 기호 {api.STACK_START} 말고 더 쓸 기호, 한 글자씩 쉼표로 구분)",
        key=f"{key}-stack", placeholder="예: 0, 1"))
    stack = [api.STACK_START] + [s for s in extra if s != api.STACK_START]
    st.caption(f"전이 목록: 한 줄이 전이 하나예요. 넣을 문자열은 맨 왼쪽이 새 맨 위이고, 비워두면 {LAMBDA}(꺼내기만)예요. "
               "줄은 표 아래의 + 로 늘릴 수 있어요.")
    editor_key = f"{key}-rules-{','.join(states)}-{','.join(stack)}"
    if st.session_state.get(f"{key}-editor") != editor_key:
        st.session_state[f"{key}-editor"] = editor_key
        st.session_state[f"{key}-seed"] = st.session_state.get(f"{key}-rows") or [[""] * len(NPDA_COLUMNS)] * NPDA_BLANK_ROWS
    table = pd.DataFrame(st.session_state[f"{key}-seed"], columns=NPDA_COLUMNS)
    edited = st.data_editor(
        table,
        key=editor_key,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "상태": st.column_config.SelectboxColumn("상태", options=states, width=60),
            "읽을 기호": st.column_config.SelectboxColumn("읽을 기호", options=alphabet + [LAMBDA], width=85),
            "스택 맨 위": st.column_config.SelectboxColumn("스택 맨 위", options=stack, width=95),
            "다음 상태": st.column_config.SelectboxColumn("다음 상태", options=states, width=85),
            "넣을 문자열": st.column_config.TextColumn("넣을 문자열", width=100),
        },
    )
    rows = [["" if pd.isna(v) else str(v) for v in row] for row in edited.itertuples(index=False)]
    st.session_state[f"{key}-rows"] = rows
    rules: list[list[str]] = []
    errors: list[str] = []
    for n, row in enumerate(rows, start=1):
        parsed = api.parse_npda_row(*row)
        if not parsed["ok"]:
            errors.append(f"{n}번째 줄 — {parsed['error']}")
        elif parsed["rule"]:
            rules.append(parsed["rule"])
    machine = {"type": "npda", "states": states, "alphabet": alphabet, "stack_alphabet": stack, "start": start,
               "accept": accept, "transitions": rules}
    return machine, errors


def npda_configuration(conf: list[str]) -> str:
    """교재의 순간 표현 (상태, 남은 입력, 스택)."""
    return f"({conf[0]}, {conf[1]}, {conf[2]})"


def show_npda_run(machine: dict, word: str, alphabet: list[str]) -> None:
    """문자열 하나를 판정해서 결과와 받아들이는 갈래의 순간 표현을 보여준다."""
    if warn_unknown_letters(word, alphabet):
        return
    run = api.run(machine, word)  # 입력칸의 max_chars가 길이를 MAX_NPDA_WORD_LENGTH 이하로 자른다
    if run["outcome"] == "accept":
        st.write(f"{show_word(word)}: **받아들임**")
        st.code("\n⊢ ".join(npda_configuration(c) for c in run["trace"]), language=None)
        st.caption("받아들이는 갈래 하나의 순간 표현이에요 (상태, 남은 입력, 스택). 스택은 맨 왼쪽이 맨 위예요.")
    elif run["outcome"] == "reject":
        st.write(f"{show_word(word)}: **거부** — 입력을 끝까지 읽고 종료 상태에 닿는 갈래가 없어요 "
                 f"(순간 표현 {run['explored']:,}개를 살펴봤어요).")
    else:
        st.write(f"{show_word(word)}: **판정하지 못함** — 순간 표현을 {api.MAX_NPDA_CONFIGS:,}개 살펴봐도 끝나지 않았어요.")
    if run["cut"] and run["outcome"] != "accept":
        st.caption(f"스택이 {api.npda_stack_limit(word)}보다 높아지는 갈래는 살펴보지 않았어요. "
                   f"{LAMBDA} 전이로 스택을 끝없이 쌓는 곳이 있는지 확인해보세요.")


def npda_chapter() -> None:
    """NPDA 장. 사이드바에서 스테이지를 고르고, 본문 위쪽에 NPDA 규칙을 둔다."""
    stage = pick_stage(api.list_stages("npda"), "npda-stage")
    chapter_intro("NPDA", "비결정적 푸시다운 오토마타를 전이 목록으로 만들고 채점받아요", NPDA_RULES, expanded=stage is None)
    if stage is None:
        st.info(PICK_STAGE_MESSAGE)
        return
    key = stage["id"]
    stage_header(stage, stage["hint"])

    left, right = st.columns([1, 1])
    with left:
        machine, row_errors = build_npda(stage, key)
        show_editor_errors(row_errors)
        show_issues(machine)
        can_grade = not row_errors and api.is_valid(machine)
        result = grade_button(key, machine, can_grade)
        if result is not None:
            note = None
            if result["stack_cut"]:
                note = (f"이 문자열에서 스택이 {api.npda_stack_limit(result['counterexample'])}"
                        f"(입력 길이 × {api.STACK_PER_SYMBOL} + {api.MAX_STACK_EXTRA})보다 높아지는 갈래는 살펴보지 않았어요. "
                        "스택을 그보다 높이 쌓아야만 받아들이는 설계라면 덜 쌓도록 바꿔보세요.")
            show_finite_check_result(result, "NPDA가", 0, result["search_limit"],
                                     f"순간 표현을 {api.NPDA_CHECK_CONFIGS:,}개 살펴봐도 판정이 끝나지 않아요", note)
        # 순간 표현마다 남은 입력을 담아서 긴 입력은 화면을 느리게 하므로 길이를 제한한다
        run_box(key, result, f"입력 문자열 (비워두면 빈 문자열, {api.MAX_NPDA_WORD_LENGTH}글자까지)",
                api.MAX_NPDA_WORD_LENGTH, can_grade, lambda word: show_npda_run(machine, word, stage["alphabet"]))

    with right:
        if machine["states"]:
            st.graphviz_chart(api.diagram(machine, theme=theme_type()))
            st.caption(f"겹원은 종료 상태예요. 화살표의 `a, 0, 10`은 'a를 읽고 맨 위 0을 꺼낸 뒤 10을 넣는다'는 뜻이에요 "
                       f"(새 맨 위는 1). {LAMBDA}는 빈 문자열이에요.")


# ---------- 자유 연습 (DFA·NFA 장의 연습 방식) ----------

PRACTICE_MAX_WORDS = 20  # 자유 연습에서 한 번에 실행하는 문자열 수
PRACTICE_MAX_WORD_LENGTH = 50  # 자유 연습에서 실행하는 문자열 하나의 최대 길이


def practice_words(text: str) -> tuple[list[str], bool]:
    """한 줄에 하나씩 적은 문자열 목록. λ 한 글자만 적은 줄은 빈 문자열이다. 빈 줄은 건너뛴다.

    (문자열 목록, 개수 상한을 넘어서 잘랐는지)를 돌려준다.
    """
    lines = [line.strip() for line in str(text).splitlines() if line.strip()]
    words = ["" if line == LAMBDA else line for line in lines]
    return words[:PRACTICE_MAX_WORDS], len(words) > PRACTICE_MAX_WORDS


def practice_chapter(chapter: str) -> None:
    """자유 연습: 스테이지 없이 알파벳과 기계를 직접 정하고, 문자열을 실행하거나 언어의 모양을 살펴본다."""
    key = f"{chapter}-free"
    name = "NFA" if chapter == "nfa" else "DFA"
    st.subheader(f"자유 연습 ({name})")
    st.write(
        "스테이지 없이 원하는 기계를 만들고, 문자열을 넣어서 어떻게 움직이는지 확인해요. 알파벳도 직접 정할 수 있어요."
    )
    apply_pending_load(key, alphabet_key=f"{key}-alphabet")
    st.session_state.setdefault(f"{key}-alphabet", "a, b")
    alphabet = parse_names(st.text_input("알파벳 (쉼표로 구분, 한 글자씩)", key=f"{key}-alphabet"))
    error = api.check_alphabet(alphabet)
    if error:
        st.error(error)
        return

    left, right = st.columns([1, 1])
    with left:
        stage = {"alphabet": alphabet}
        machine = build_nfa(stage, key) if chapter == "nfa" else build_dfa(stage, key)
        show_issues(machine)
        machine_file_controls(machine, key, chapter, None)
        valid = api.is_valid(machine)

        text = st.text_area(
            f"실행할 문자열 (한 줄에 하나, 빈 문자열은 {LAMBDA})",
            value=f"{LAMBDA}\nab\nba",
            key=f"{key}-words",
        )
        words, cut = practice_words(text)
        if valid and words:
            rows = []
            for word in words:
                unknown = sorted(set(word) - set(alphabet))
                if len(word) > PRACTICE_MAX_WORD_LENGTH:
                    rows.append({"문자열": md_escape(word[:20]) + "…", "결과": "실행 안 함", "과정": f"{PRACTICE_MAX_WORD_LENGTH}글자까지만 실행해요."})
                elif unknown:
                    shown = ", ".join("(빈칸)" if ch.isspace() else md_escape(ch) for ch in unknown)
                    rows.append({"문자열": md_escape(word), "결과": "실행 안 함", "과정": f"알파벳에 없는 글자: {shown}"})
                else:
                    accepted, trace = trace_text(machine, word)
                    rows.append({"문자열": md_escape(word) or LAMBDA, "결과": "받아들임" if accepted else "거부", "과정": trace})
            # st.dataframe은 칸보다 긴 글자를 잘라서 보여주므로, 긴 실행 과정도 끝까지 보이도록 줄바꿈되는 st.table을 쓴다.
            # st.table은 칸을 Markdown으로 그리므로 사용자가 정한 글자는 이스케이프한다 (실행 과정은 show_path·show_sets가 한다)
            st.table(pd.DataFrame(rows).set_index("문자열"))
            if cut:
                st.caption(f"앞의 {PRACTICE_MAX_WORDS}개만 실행했어요.")

    with right:
        if machine["states"]:
            st.graphviz_chart(api.diagram(machine, theme=theme_type()))
            st.caption("겹원은 종료 상태예요.")
        if not valid:
            return
        report = api.practice_report(machine)
        if report["too_large"]:
            st.warning(too_large_message())
            return
        st.markdown("**이 기계가 받아들이는 언어**")
        st.markdown(f"- 받아들이는 문자열: {word_list(report['accepted'])}")
        st.markdown(f"- 거부하는 문자열: {word_list(report['rejected'])}")
        st.caption(
            f"길이 {report['max_length']} 이하의 문자열을 모두 살펴보고 짧은 순으로 골랐어요 (기호가 많으면 살펴보는 길이가 짧아져요). "
            f"같은 언어를 받아들이는 최소 DFA는 상태 {report['minimal_states']}개예요 (빠진 전이를 채운 완전한 DFA 기준)."
        )
        if chapter == "nfa":
            show_subset_construction(machine)


# ---------- 펌핑 게임 (탁구 4구 랠리) ----------
#
# 정규 펌핑 게임(kind = "pumping", w = xyz)과 문맥자유 펌핑 게임(kind = "cfl_pumping", w = uvxyz)이
# 같은 화면을 쓴다. 분할 모양과 부르는 api만 다르다.

WIN_POINTS = 3  # 먼저 3포인트를 따면 이긴다

ROLES = {"깨는 쪽 (Lemma에 반박)": "break", "막는 쪽 (Lemma 편)": "defend"}

CLAIM = {"pumping": "정규 언어", "cfl_pumping": "문맥자유 언어"}
PARTS = {"pumping": ("x", "y", "z"), "cfl_pumping": ("u", "v", "x", "y", "z")}
PUMPED_PARTS = {"pumping": ("y",), "cfl_pumping": ("v", "y")}

# Pumping Rally 장(펌핑 게임): 사이드바에서 정규·문맥자유 게임을 고르고, 본문에는 공통 규칙 아래에 고른 게임의 규칙을 보여준다.
KINDS = {"정규 펌핑 게임 (w = xyz)": "pumping", "문맥자유 펌핑 게임 (w = uvxyz)": "cfl_pumping"}


def fill_placeholders(text: str, values: dict[str, str]) -> str:
    """규칙 문장의 자리 표시(대문자 이름)를 값으로 바꾼다. LaTeX 중괄호가 많은 문장이라 f-string 대신 쓴다."""
    for name, value in values.items():
        text = text.replace(name, value)
    return text


# 숫자는 승리 점수(WIN_POINTS), 컴퓨터가 시험하는 i, api의 실수 확률에서 가져온다
COMMON_RULES = fill_placeholders("""
Pumping Lemma를 **탁구 4구 랠리**로 진행해요.

**깨는 쪽**은 Lemma의 주장에 반박하고, **막는 쪽**은 Lemma 편에서 주장을 지켜요.

Lemma가 무엇을 주장하는지는 아래 게임별 규칙에 있어요.

| 순서 | 하는 일 | 증명 문장 | 깨는 쪽일 때 | 막는 쪽일 때 |
|---|---|---|---|---|
| 1구 서브 | 펌핑 길이 $m$을 정해요 | 모든 $m$에 대해 | Lemma | 나 |
| 2구 리시브 | $w \\in L$, $\\lvert w \\rvert \\ge m$인 $w$를 골라요 | 어떤 $w$가 존재해서 | 나 | 컴퓨터 |
| 3구 수비 | $w$를 조각으로 나눠요 (나누는 규칙은 게임마다 달라요) | 모든 분할에 대해 | Lemma | 나 |
| 4구 스매시 | 펌핑한 문자열이 $L$ 밖으로 나가는 $i$를 골라요 | 어떤 $i$가 존재해서 | 나 | 컴퓨터 |

**점수**
- 스매시가 들어가면(펌핑한 문자열 $\\notin L$) 깨는 쪽, 막히면 막는 쪽이 득점해요.
- **먼저 WIN_POINTS포인트**를 따면 이겨요.

**컴퓨터**
- 컴퓨터는 최선의 수를 두지만, 처음 두 포인트에서는 가끔 실수해요 (1포인트 MISTAKE_1, 2포인트 MISTAKE_2).
- 3포인트부터는 실수하지 않아요. 그래서 컴퓨터의 실수만으로는 이길 수 없어요.
- 막는 쪽에서 컴퓨터는 $i = SMASH_LIST$를 시험해요. 모두 $L$ 안이면 막은 거예요.

**입력과 정답**
- 깨는 쪽의 $w$는 블록 형태로 적어요: `a^m b^m`, `a^(2m) b^m`, `a^(m*m)`.
- 지수에는 $m$과 정수, `+ - *`, 괄호를 쓸 수 있어요.
- 깨는 쪽에서 진짜로 이기는 리시브는 **Lemma가 어떤 코스로 수비해도** 스매시가 들어가는 리시브예요.
- 이 언어가 정규(문맥자유) 언어인지는 경기가 끝나면 알려줘요.
""", {
    "SMASH_LIST": SMASH_TEXT,
    "WIN_POINTS": str(WIN_POINTS),
    "MISTAKE_1": f"{api.pumping_mistake_rate(0):.0%}",
    "MISTAKE_2": f"{api.pumping_mistake_rate(1):.0%}",
})

KIND_RULES = {
    "pumping": """
**정규 펌핑 게임**: Lemma는 "L은 정규 언어"라고 주장해요.
- 3구 수비: $|xy| \\le m$, $|y| \\ge 1$인 분할 $w = xyz$. $y$는 $w$의 **앞쪽 $m$글자 안**에서만 골라요.
- 4구 스매시: $xy^iz \\notin L$이 되는 $i$를 골라요.
- 깨는 쪽으로 이기면 경기 기록으로 **증명문**을 정리해줘요.
""",
    "cfl_pumping": """
**문맥자유 펌핑 게임**: Lemma는 "L은 문맥자유 언어"라고 주장해요.
- 3구 수비: $|vxy| \\le m$, $|vy| \\ge 1$인 분할 $w = uvxyz$. $vxy$는 $w$의 앞쪽이 아니라 **어디에나** 올 수 있어요.
- 4구 스매시: $uv^ixy^iz \\notin L$이 되는 $i$를 골라요. $v$와 $y$를 **같은 횟수만큼 함께** 펌핑해요.
- 포인트가 끝나면 수비 코스를 **경우**($v$와 $y$가 각각 어느 글자 블록에 있는가)별로 묶은 표를 보여줘요.
- 교재의 경우 나누기 증명과 같은 방식이에요.
""",
}


def new_game(role: str, kind: str) -> dict:
    return {
        "kind": kind,
        "role": role,
        "score": [0, 0],  # [나, 상대]
        "point": 0,
        "phase": "receive" if role == "break" else "serve",
        "m": None,
        "template": "",
        "word": None,
        "split": None,  # 정규: {"start", "end", "x", "y", "z"}, 문맥자유: {"cuts", "u", "v", "x", "y", "z"}
        "smash": None,  # {"i", "pumped", "landed"}: landed는 스매시가 들어갔는지 (펌핑한 문자열 ∉ L)
        "computer_mode": None,  # 컴퓨터의 이번 수: "tough"/"random" (수비) 또는 "best"/"mistake" (리시브)
        "analysis": None,
        "best": None,
        "log": [],
    }


def mono(text: str) -> str:
    return f"`{text}`" if text else f"{LAMBDA}"


def opponent_name(role: str) -> str:
    return "Lemma" if role == "break" else "컴퓨터"


def pumped_name(kind: str, i) -> str:
    return f"xy^{{{i}}}z" if kind == "pumping" else f"uv^{{{i}}}xy^{{{i}}}z"


def split_key(split: dict, kind: str) -> tuple:
    return (split["start"], split["end"]) if kind == "pumping" else tuple(split["cuts"])


def scoreboard_html(game: dict, stage_title: str) -> str:
    me, opp = game["score"]
    m = game["m"] if game["m"] is not None else "?"
    return f"""
<div style="display:flex; justify-content:space-between; align-items:center; padding:6px 12px;
            border:1px solid rgba(128,128,128,0.3); border-radius:8px; font-size:14px;">
  <span>{stage_title}</span>
  <span style="font-size:22px; font-weight:600; font-family:monospace;">나 {me} : {opp} {opponent_name(game["role"])}</span>
  <span>포인트 {game["point"] + 1} · m = {m}</span>
</div>
"""


def shots_done(game: dict) -> int:
    """탁구대에 그릴 공의 수. 포인트가 끝났는데 스매시가 막혔으면 막는 쪽이 받아넘기는 5번째 공까지 그린다."""
    if game["phase"] in ("result", "done"):
        return 4 if game["smash"]["landed"] else 5
    return {"serve": 0, "receive": 1, "guard": 2, "smash": 3}[game["phase"]]


# 탁구대 위 공의 경로 (위에서 내려다본 그림). 왼쪽 끝 x = 22, 오른쪽 끝 x = 658이 치는 자리이고, 탁구대는 x = 40 ~ 640.
# 각 공은 (치는 자리, 튀는 자리들, 끝나는 자리). 다음 공은 앞 공이 끝난 자리에서 시작한다.
# 1구 서브는 내 코트와 상대 코트에 한 번씩, 2구부터는 상대 코트에만 한 번 튄다.
# 4구 스매시가 들어가면 상대 코트에 튄 뒤 탁구대 밖으로 나가고, 막히면 받아낸 뒤 5번째 공으로 넘긴다.
SHOT_ROUTES = [
    ((22, 160), [(190, 160), (470, 110)], (658, 100)),  # 1구 서브: 왼쪽 → 오른쪽
    ((658, 100), [(200, 135)], (22, 128)),  # 2구 리시브: 오른쪽 → 왼쪽
    ((22, 128), [(490, 150)], (658, 152)),  # 3구 수비: 왼쪽 → 오른쪽
    ((658, 152), [(170, 95)], (22, 90)),  # 4구 스매시 (막힘): 오른쪽 → 왼쪽, 받아냄
    ((22, 90), [(480, 80)], (658, 72)),  # 5번째 공: 받아넘김
]
SMASH_OUT_END = (2, 78)  # 4구 스매시가 들어가면 왼쪽 탁구대 밖으로 나간다
SHOT_COLORS = ["#888780", "#7F77DD", "#888780", "#D85A30", "#7F77DD"]
SHOT_SECONDS = [1.1, 0.8, 0.8, 0.6, 0.8]  # 공마다 날아가는 시간 (서브는 두 번 튀어서 조금 길다)


def shot_route(n: int, landed: bool) -> tuple[tuple, list, tuple]:
    start, bounces, end = SHOT_ROUTES[n]
    if n == 3 and landed:
        end = SMASH_OUT_END
    return start, bounces, end


def shot_path(start: tuple, bounces: list, end: tuple, flat: bool = False) -> str:
    """치는 자리 → 튀는 자리들 → 끝나는 자리를 포물선(2차 베지어)으로 잇는다. 위로 볼록할수록 높이 뜬 공이다.

    flat이면 낮고 빠른 공(스매시)으로 그린다.
    """
    points = [start, *bounces, end]
    d = f"M{start[0]} {start[1]}"
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        lift = 45 if abs(x1 - x0) > 250 else 22  # 네트를 넘는 구간은 높게, 짧은 구간은 낮게
        if flat:
            lift //= 3
        d += f" Q{(x0 + x1) / 2:.0f} {min(y0, y1) - lift} {x1} {y1}"
    return d


def table_svg(game: dict, animate_from: int = 0, render_id: int = 0) -> str:
    """탁구대 SVG. 왼쪽이 Lemma 쪽(깨는 쪽 역할) 또는 나(막는 쪽 역할), 오른쪽이 반박하는 쪽이다.

    지금까지 친 공을 번호와 경로, 튄 자리로 표시한다. animate_from번째 공부터는 차례대로 날아가는 애니메이션으로 보여준다.
    플레이어의 공과 컴퓨터의 응답이 한 번에 처리되어도(예: 리시브 → Lemma의 수비) 두 공이 순서대로 보이게 하려는 것이다.
    이미 보여준 공은 다시 날리지 않는다 (화면이 다시 그려질 때마다 애니메이션이 반복되지 않게).

    render_id는 그림마다 다르게 넣는 번호다. 그림은 data URI로 전달되는데, 내용이 같은 그림(예: 다음 포인트의 같은 단계)을 다시 보내면
    브라우저가 이미 애니메이션이 끝난 지난 그림을 그대로 재사용해서 공이 날아가지 않는다.

    st.html은 SVG를 걸러내므로 st.image로 보여준다. 이미지 안에서는 화면 테마 색을 쓸 수 없어서
    글자는 밝은 테마와 어두운 테마 모두에서 보이는 회색으로 칠한다. 애니메이션은 SVG 기본 기능(SMIL)이라 스크립트가 필요 없다.
    """
    role, shots = game["role"], shots_done(game)
    finished = game["phase"] in ("result", "done")
    landed = finished and game["smash"]["landed"]
    animate_from = max(0, min(animate_from, shots))

    parts = []
    begin = 0.0
    for n in range(shots):
        start, bounces, end = shot_route(n, landed)
        color = SHOT_COLORS[n]
        animated = n >= animate_from
        last = n == shots - 1
        dash = "" if last else ' stroke-dasharray="3 3"'
        # 애니메이션하는 공은 자기 차례가 되면 경로·번호·튄 자리가 나타난다
        hidden = ' opacity="0"' if animated else ""
        reveal = f'<set attributeName="opacity" to="1" begin="{begin:.2f}s" fill="freeze"/>' if animated else ""
        parts.append(f'<path id="shot{n}" d="{shot_path(start, bounces, end, flat=n == 3)}" fill="none" stroke="{color}" '
                     f'stroke-width="1.5"{dash}{hidden}>{reveal}</path>')
        marks = "".join(f'<circle cx="{x}" cy="{y}" r="3.5" fill="none" stroke="{color}" stroke-width="1.5"/>'
                        for x, y in bounces)
        x, y = start
        marks += (f'<circle cx="{x}" cy="{y}" r="11" fill="{color}" opacity="0.9"/>'
                  f'<text x="{x}" y="{y + 4}" text-anchor="middle" font-family="sans-serif" font-size="12" '
                  f'fill="white">{n + 1}</text>')
        parts.append(f"<g{hidden}>{reveal}{marks}</g>")
        if animated:
            seconds = SHOT_SECONDS[n]
            hide = "" if last else f'<set attributeName="visibility" to="hidden" begin="{begin + seconds:.2f}s"/>'
            parts.append(f'<circle r="6" fill="#D85A30" visibility="hidden">'
                         f'<set attributeName="visibility" to="visible" begin="{begin:.2f}s"/>{hide}'
                         f'<animateMotion dur="{seconds}s" begin="{begin:.2f}s" fill="freeze">'
                         f'<mpath href="#shot{n}"/></animateMotion></circle>')
            begin += seconds
    if shots and animate_from >= shots:
        # 새로 친 공이 없으면 마지막 공을 끝난 자리에 멈춰 둔다
        x, y = shot_route(shots - 1, landed)[2]
        parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#D85A30"/>')

    caption = ""
    if finished:
        if role == "break":
            caption = "스매시가 수비를 뚫었어요 — 득점" if landed else "Lemma가 받아냈어요 — 실점"
        else:
            caption = "컴퓨터의 스매시가 뚫었어요 — 실점" if landed else "수비 성공 — 득점"

    claim = CLAIM[game["kind"]]
    left, right = (f"Lemma ({claim}라고 주장)", "나 (반박)") if role == "break" else ("나 (Lemma 편)", "컴퓨터 (반박)")
    label = 'font-family="sans-serif" font-size="13" fill="#888780"'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 30 680 182" width="680" height="182" data-render="{render_id}">
  <rect x="40" y="65" width="600" height="110" rx="4" fill="#E1F5EE" stroke="#0F6E56"/>
  <line x1="340" y1="55" x2="340" y2="185" stroke="#5F5E5A" stroke-width="3"/>
  <line x1="40" y1="120" x2="640" y2="120" stroke="#0F6E56" stroke-width="0.5" stroke-dasharray="4 4"/>
  <text x="50" y="50" {label}>{left}</text>
  <text x="630" y="50" {label} text-anchor="end">{right}</text>
  {"".join(parts)}
  <text x="340" y="203" {label} text-anchor="middle">{caption}</text>
</svg>"""


def split_html(split: dict, kind: str = "pumping") -> str:
    """분할 조각을 색으로 나눠 보여준다. 펌핑되는 조각(정규: y, 문맥자유: v와 y)은 강조한다."""
    def box(text: str, label: str, accent: bool) -> str:
        bg = "#FAECE7" if accent else "rgba(128,128,128,0.12)"
        fg = "#993C1D" if accent else "inherit"
        shown = text if text else LAMBDA
        return (f'<span style="display:inline-block; text-align:center; margin-right:4px;">'
                f'<span style="display:block; padding:4px 8px; border-radius:6px; background:{bg}; color:{fg}; '
                f'font-family:monospace; font-size:18px; letter-spacing:2px;">{shown}</span>'
                f'<span style="font-size:12px; opacity:0.7;">{label}</span></span>')

    pumped = PUMPED_PARTS[kind]
    boxes = [box(split[p], f"{p} (펌핑 구간)" if p in pumped else p, p in pumped) for p in PARTS[kind]]
    return '<div style="margin:6px 0 2px;">' + "".join(boxes) + "</div>"


def split_text(split: dict, kind: str) -> str:
    return " · ".join(f"{p}={mono(split[p])}" for p in PARTS[kind])


def shot_cards(game: dict) -> None:
    role, phase, kind = game["role"], game["phase"], game["kind"]
    sp, sm = game["split"], game["smash"]
    owners = ["Lemma", "나", "Lemma", "나"] if role == "break" else ["나", "컴퓨터", "나", "컴퓨터"]
    serve = f"$m = {game['m']}$" if game["m"] is not None else "?"
    if game["word"] is None:
        receive = "?"
    elif role == "break":
        receive = f"{mono(game['template'])} → {mono(game['word'])}"
    else:
        receive = mono(game["word"])
    defense = split_text(sp, kind) if sp and phase != "guard" else "?"
    if sm is None:
        smash = "?"
    elif sm["i"] is None:
        smash = "어떤 i도 안 통함"
    else:
        smash = f"$i = {sm['i']}$ → {mono(sm['pumped'])}"
    cards = [("1구 서브", serve, "∀m"), ("2구 리시브", receive, "∃w"),
             ("3구 수비", defense, "∀xyz" if kind == "pumping" else "∀uvxyz"), ("4구 스매시", smash, "∃i")]
    for col, owner, (label, body, quantifier) in zip(st.columns(4), owners, cards):
        with col.container(border=True):
            st.caption(f"{label} · {owner} · {quantifier}")
            st.markdown(body)


def finish_point(game: dict, sid: str, landed: bool, i: int | None, pumped: str | None) -> None:
    """스매시 결과로 점수와 기록을 갱신하고 다음 단계로 넘긴다."""
    kind = game["kind"]
    me_scored = landed if game["role"] == "break" else not landed
    game["score"][0 if me_scored else 1] += 1
    game["smash"] = {"i": i, "pumped": pumped, "landed": landed}
    if kind == "pumping":
        game["analysis"] = api.pumping_analysis(sid, game["word"], game["m"])
        best = api.pumping_best_receive
    else:
        game["analysis"] = api.cfl_analysis(sid, game["word"], game["m"], played=game["split"]["cuts"])
        best = api.cfl_best_receive
    game["best"] = best(sid, game["m"]) if game["role"] == "defend" else None
    sp = game["split"]
    row = {"포인트": game["point"] + 1, "m": game["m"], "w": game["word"]}
    row.update({p: sp[p] for p in PARTS[kind]})
    row.update({"i": "-" if i is None else str(i), "펌핑 결과": pumped or "-",
                "득점": "나" if me_scored else opponent_name(game["role"])})
    game["log"].append(row)
    game["phase"] = "done" if max(game["score"]) >= WIN_POINTS else "result"


LEMMA_SERVE_WINDOW = 3  # Lemma가 서브할 m 후보 수: 포인트마다 스테이지의 m_values에서 한 칸씩 올라가는 창


def lemma_serve(m_values: list[int], point: int) -> int:
    """깨는 쪽 게임에서 Lemma가 서브하는 m. 포인트가 진행될수록 커지는 흐름은 두되, 창 안에서 무작위로 골라
    경기마다 같은 m 순서가 반복되지 않게 한다. 예: m_values = [3, 4, 5, 6, 7]이면 1포인트 3~5, 2포인트 4~6, 3포인트 5~7.
    m_values 밖의 m은 쓰지 않는다 (증명문·스테이지 테스트가 m_values로 확인한다).
    """
    values = sorted(m_values)
    low = min(point, len(values) - 1)
    return random.choice(values[low:low + LEMMA_SERVE_WINDOW])


def next_point(game: dict, stage: dict) -> None:
    game.update(point=game["point"] + 1, word=None, split=None, smash=None, computer_mode=None,
                analysis=None, best=None)
    if game["role"] == "break":
        game.update(phase="receive", m=lemma_serve(stage["m_values"], game["point"]))
    else:
        game.update(phase="serve")


def play_break(game: dict, stage: dict, key: str) -> None:
    sid, m, kind = stage["id"], game["m"], game["kind"]
    if game["phase"] == "receive":
        with st.form(f"{key}-receive"):
            example = "a^m b^m" if kind == "pumping" else "a^m b^m c^m"
            template = st.text_input("2구 리시브: w를 고르세요", value=game["template"], placeholder=f"예: {example}")
            submitted = st.form_submit_button("리시브", type="primary")
        if submitted:
            received = api.pumping_receive(sid, template, m)
            if not received["ok"]:
                st.error(f"오류 — {received['error']}")
            else:
                seed = random.randrange(2**31)
                if kind == "pumping":
                    defense = api.pumping_defend(sid, received["word"], m, seed=seed, point=game["point"])
                    fields = ("start", "end", "x", "y", "z")
                else:
                    defense = api.cfl_defend(sid, received["word"], m, seed=seed, point=game["point"])
                    fields = ("cuts", "u", "v", "x", "y", "z")
                if not defense["ok"]:
                    st.error(defense["error"])
                else:
                    split = {k: defense[k] for k in fields}
                    game.update(template=template, word=received["word"], computer_mode=defense["mode"],
                                split=split, phase="smash")
                    st.rerun()

    elif game["phase"] == "smash":
        sp = game["split"]
        st.markdown("**3구 수비** — Lemma가 이렇게 나눴어요.")
        st.html(split_html(sp, kind))
        if kind == "pumping":
            st.caption(f"|xy| = {len(sp['x'] + sp['y'])} ≤ m = {m},  |y| = {len(sp['y'])} ≥ 1")
        else:
            st.caption(f"|vxy| = {len(sp['v'] + sp['x'] + sp['y'])} ≤ m = {m},  |vy| = {len(sp['v'] + sp['y'])} ≥ 1")
        with st.form(f"{key}-smash"):
            i = st.radio("4구 스매시: i를 고르세요 (i = 1은 w 그대로라 뺐어요)", api.SMASH_VALUES, horizontal=True)
            submitted = st.form_submit_button("스매시", type="primary")
        if submitted:
            if kind == "pumping":
                result = api.pumping_smash(sid, game["word"], m, sp["start"], sp["end"], i)
            else:
                result = api.cfl_smash(sid, game["word"], m, sp["cuts"], i)
            if not result["ok"]:
                st.error(result["error"])
            else:
                finish_point(game, sid, landed=not result["in_language"], i=i, pumped=result["pumped"])
                st.rerun()


def guard_regular(word: str, m: int, key: str) -> dict:
    limit = min(m, len(word))
    start, end = st.slider(
        "3구 수비: y 구간을 고르세요 (두 손잡이 사이가 y, 0은 w의 맨 앞)",
        min_value=0, max_value=limit, value=(0, 1), step=1, key=key,
    )
    preview = {"start": start, "end": end, "x": word[:start], "y": word[start:end], "z": word[end:]}
    st.html(split_html(preview))
    st.caption(f"|xy| = {end} ≤ m = {m},  |y| = {end - start} ≥ 1")
    return preview


def guard_cfl(word: str, m: int, key: str) -> dict | None:
    """문맥자유 수비 입력: 슬라이더 ①로 vxy 구간, 슬라이더 ②로 그 안의 x 구간을 고른다.
    vxy에서 x의 왼쪽이 v, 오른쪽이 y가 된다 (x가 vxy의 왼쪽 끝에 붙으면 v가 빈 문자열)."""
    n = len(word)
    p1, p4 = st.slider(
        f"3구 수비 ①: vxy 구간을 고르세요 (길이 m = {m} 이하, 0은 w의 맨 앞)",
        min_value=0, max_value=n, value=(0, min(m, n)), step=1, key=f"{key}-vxy",
    )
    if p4 - p1 < 1:
        st.info("vxy 구간이 비어 있어요. 한 글자 이상 고르세요.")
        return None
    mid = p1 + (p4 - p1) // 2
    p2, p3 = st.slider(
        "3구 수비 ②: 그 안에서 x 구간을 고르세요 (x의 왼쪽 나머지가 v, 오른쪽 나머지가 y)",
        min_value=p1, max_value=p4, value=(mid, mid), step=1, key=f"{key}-x-{p1}-{p4}",
    )
    preview = {"cuts": [p1, p2, p3, p4], "u": word[:p1], "v": word[p1:p2], "x": word[p2:p3],
               "y": word[p3:p4], "z": word[p4:]}
    st.html(split_html(preview, "cfl_pumping"))
    vxy_ok = "≤" if p4 - p1 <= m else "> (너무 길어요)"
    st.caption(f"|vxy| = {p4 - p1} {vxy_ok} m = {m},  |vy| = {(p2 - p1) + (p4 - p3)} ≥ 1")
    return preview


def play_defend(game: dict, stage: dict, key: str) -> None:
    sid, kind = stage["id"], game["kind"]
    max_serve = stage["max_serve"]
    if game["phase"] == "serve":
        with st.form(f"{key}-serve"):
            m = st.number_input(f"1구 서브: 펌핑 길이 m을 고르세요 (1 ~ {max_serve})", min_value=1,
                                max_value=max_serve, value=min(game["m"] or 3, max_serve), step=1)
            submitted = st.form_submit_button("서브", type="primary")
        if submitted:
            receive = api.pumping_computer_receive if kind == "pumping" else api.cfl_computer_receive
            with st.spinner("컴퓨터가 리시브를 고르는 중이에요…"):
                received = receive(sid, int(m), point=game["point"], seed=random.randrange(2**31))
            if not received["ok"]:
                st.error(received["error"])
            else:
                game.update(m=int(m), word=received["word"], computer_mode=received["mode"], phase="guard")
                st.rerun()

    elif game["phase"] == "guard":
        word, m = game["word"], game["m"]
        target = "y를" if kind == "pumping" else "v와 y를"
        st.markdown(f"**2구 리시브** — 컴퓨터가 $w$ = {mono(word)} 를 보냈어요. 이제 {target} 골라 막으세요.")
        slider_key = f"{key}-guard-{game['point']}"
        preview = guard_regular(word, m, slider_key) if kind == "pumping" else guard_cfl(word, m, slider_key)
        if st.button("수비", type="primary", key=f"{key}-guard-btn", disabled=preview is None):
            if kind == "pumping":
                result = api.pumping_computer_smash(sid, word, m, preview["start"], preview["end"],
                                                    seed=random.randrange(2**31))
            else:
                result = api.cfl_computer_smash(sid, word, m, preview["cuts"], seed=random.randrange(2**31))
            if not result["ok"]:
                st.error(result["error"])
            else:
                game["split"] = preview
                finish_point(game, sid, landed=result["i"] is not None, i=result["i"], pumped=result["pumped"])
                st.rerun()


def pumping_chapter() -> None:
    """Pumping Rally 장(펌핑 게임). 사이드바에서 챕터 → 게임 종류(정규·문맥자유) → 스테이지 → 역할을 고르고,
    본문 위쪽에 공통 규칙, 그 아래에 고른 게임의 규칙을 둔다. 스테이지를 고르기 전에는 규칙만 보인다."""
    kind = KINDS[st.sidebar.radio("게임 종류", list(KINDS), key="pumping-kind")]
    stage = pick_stage(api.list_pumping_stages(kind), f"pumping-{kind}-stage")
    role = ROLES[st.sidebar.radio("역할", list(ROLES), key="pumping-role")]
    chapter_intro("Pumping Rally", "Pumping Lemma(펌핑 보조정리)를 탁구 랠리로 겨루는 게임", COMMON_RULES, expanded=stage is None,
                  rules_name="공통")
    with st.container(border=True):
        st.markdown(KIND_RULES[kind])
    if stage is None:
        st.info(PICK_STAGE_MESSAGE)
        return

    sid = stage["id"]
    key = f"{sid}-{role}-game"
    if key not in st.session_state:
        game = new_game(role, kind)
        if role == "break":
            game["m"] = lemma_serve(stage["m_values"], 0)
        st.session_state[key] = game
    game = st.session_state[key]

    stage_header(stage, stage["hint"] if role == "break" else stage["hint_defend"], notation=stage["notation"])

    st.html(scoreboard_html(game, stage["title"]))
    # 지난번 화면 뒤로 새로 친 공만 날아가게 한다. 새 포인트가 시작되어 공 수가 줄면 처음부터 다시 센다.
    shots = shots_done(game)
    shown = game.get("shown_shots", 0)
    render_id = st.session_state.get("rally-render", 0) + 1
    st.session_state["rally-render"] = render_id
    st.image(table_svg(game, animate_from=shown if shown <= shots else 0, render_id=render_id), width="stretch")
    game["shown_shots"] = shots
    shot_cards(game)

    if game["phase"] in ("result", "done"):
        show_point_result(game)
        if game["phase"] == "result":
            if st.button("다음 포인트", type="primary"):
                next_point(game, stage)
                st.rerun()
        else:
            show_game_end(game, sid)
            if st.button("다시 하기"):
                del st.session_state[key]
                st.rerun()
    elif role == "break":
        play_break(game, stage, key)
    else:
        play_defend(game, stage, key)


def show_point_result(game: dict) -> None:
    role, m, kind = game["role"], game["m"], game["kind"]
    sp, sm, analysis = game["split"], game["smash"], game["analysis"]
    if not analysis["ok"]:
        st.error(f"수비 코스를 분석하지 못했어요. {analysis['error']}")
        return
    if kind == "pumping":
        this_split = next(s for s in analysis["splits"] if split_key(s, kind) == split_key(sp, kind))
    else:  # 문맥자유: 분할이 수만 개라 api가 이번 분할을 따로 돌려준다
        this_split = analysis["played"]
    blockable = analysis["total"] - analysis["beaten"]
    target = "y" if kind == "pumping" else "v, y"

    if role == "break":
        if sm["landed"]:
            st.success(f"스매시 성공 — ${pumped_name(kind, sm['i'])}$ = {mono(sm['pumped'])} 는 L에 속하지 않아요. 득점!")
            if blockable:
                st.warning(f"행운의 득점이에요. Lemma가 최선이 아닌 코스로 수비했는데, 받아낼 수 있는 코스가 "
                           f"{blockable:,}개 있었어요. 아래 분석을 보고 리시브를 바꿔보세요.")
        else:
            st.error(f"Lemma가 받아냈어요 — ${pumped_name(kind, sm['i'])}$ = {mono(sm['pumped'])} 는 여전히 L 안이에요.")
            if this_split["breaking"]:
                st.caption(f"이 코스는 i = {', '.join(map(str, this_split['breaking']))}로 스매시했다면 뚫을 수 있었어요.")
            else:
                st.caption("이 코스는 어떤 i로도 뚫을 수 없어요. Lemma가 받아낼 코스가 있는 리시브라는 뜻이에요.")
    else:
        best = game["best"]
        if not sm["landed"]:
            st.success(f"수비 성공 — 컴퓨터가 i = {SMASH_TEXT} 중 어떤 i로 쳐도 ${pumped_name(kind, 'i')}$가 L 안이에요. 득점!")
        else:
            st.error(f"컴퓨터의 스매시 — $i = {sm['i']}$일 때 ${pumped_name(kind, sm['i'])}$ = {mono(sm['pumped'])} 는 L 밖이에요. 실점.")
            if blockable:
                st.caption(f"{target}를 다르게 잡았다면 막을 수 있었어요. 막히는 코스가 {blockable:,}개 있어요 (아래 분석).")
            else:
                st.caption(f"이 w는 어떤 {target}로도 막을 수 없는 리시브였어요.")
        if game["computer_mode"] == "mistake":
            st.caption("이번에 컴퓨터는 최선이 아닌 w를 골랐어요.")
        if best["ok"] and best["winning_count"]:
            examples = ", ".join(mono(w) for w in best["winning_words"])
            st.caption(f"m = {m}에서 컴퓨터의 최선 리시브: {examples} 같은 w는 어떤 수비도 뚫어요.")
        elif best["ok"]:
            st.caption(f"m = {m}에서는 컴퓨터가 어떤 w를 보내도 막을 코스가 있어요.")

    if kind == "cfl_pumping":
        show_case_table(analysis, this_split["case"], role)

    good = "막힘 (막는 쪽에 좋은 코스)" if role == "defend" else "없음 (막힘)"
    expanded = bool(blockable) and role == "break" and kind == "pumping"
    with st.expander(f"수비 코스 분석 (m = {m}): {analysis['total']:,}개 중 뚫리는 코스 {analysis['beaten']:,}개",
                     expanded=expanded):
        rows = [{**{p: s[p] or LAMBDA for p in PARTS[kind]},
                 "통하는 i": ", ".join(map(str, s["breaking"])) or good} for s in analysis["splits"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if len(rows) < analysis["total"]:
            st.caption(f"총 {analysis['total']:,}개 중 처음 {len(rows)}개만 보여줘요 (막히는 코스부터). "
                       "전체는 위의 경우별 정리 표에서 경우마다 묶어서 볼 수 있어요.")
        st.caption("통하는 i가 없는 코스가 하나라도 있으면, 그 w로는 막는 쪽이 막을 수 있어요.")


def table_height(rows: int) -> int:
    """경우별 표가 스크롤 없이 모두 보이는 높이 (행 높이 35px + 머리글)."""
    return 35 * (rows + 1) + 3


def show_case_table(analysis: dict, current: int, role: str) -> None:
    """문맥자유 게임: 수비 코스를 경우(v, y가 어느 글자 블록에 있는가)별로 묶은 표. 이번 수비의 경우를 표시한다."""
    cases = analysis["cases"]
    open_cases = sum(1 for c in cases if c["blockable"])
    with st.expander(f"경우별 정리: {len(cases)}가지 경우 중 막히는 분할이 있는 경우 {open_cases}가지", expanded=True):
        rows = []
        for n, c in enumerate(cases):
            ex = c["example"]
            rows.append({
                "이번 수비": "◀" if n == current else "",
                "경우": f"{n + 1}. {c['label']}",
                "분할 수": c["total"],
                "막히는 분할": c["blockable"],
                "모든 분할에 통하는 i": ", ".join(map(str, c["common_i"])) or "-",
                "예 (u|v|x|y|z)": "|".join(ex[p] or LAMBDA for p in PARTS["cfl_pumping"]),
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=table_height(len(rows)))
        if role == "break":
            st.caption("'막히는 분할'이 0인 경우만 남으면 Lemma가 어디에 수비해도 뚫을 수 있는 리시브예요. "
                       "'모든 분할에 통하는 i'가 '-'인 경우는 분할에 따라 다른 i가 필요해요.")
        else:
            st.caption("'막히는 분할'이 1 이상인 경우를 고르면 막을 수 있었어요. 예 칸은 그 경우의 대표 분할이에요 "
                       "(막히는 분할이 있으면 그중 하나).")


def show_case_report(sid: str, template: str, verdict: str) -> None:
    """깨는 쪽이 이긴 문맥자유 경기: 정답 안내 한 줄 + 경우별 정리 표.

    표를 만들 수 있는지 먼저 확인하고 안내 문구를 고른다 (만들 수 없으면 정답만 알리고 이유는 아래 상자에 맡긴다).
    """
    report = api.cfl_case_report(sid, template)
    if report["available"]:
        st.info(f"이 언어는 {verdict} 아래는 이번 경기 기록(리시브)으로 정리한 경우별 정리 표예요.")
    else:
        st.info(f"이 언어는 {verdict}")
    with st.container(border=True):
        st.markdown("**경기 기록지 → 경우별 정리**")
        if not report["available"]:
            st.info(f"이번 리시브로는 경우별 정리를 만들 수 없어요. {report['reason']}")
            return
        lo, hi = min(report["checked_m"]), max(report["checked_m"])
        st.markdown(f"$w$ = {mono(template)} 로 리시브하면, $|vxy| \\le m$, $|vy| \\ge 1$인 모든 분할이 "
                    f"아래 {len(report['rows'])}가지 경우 중 하나에 속해요. **이 경우 목록은 모든 m에서 같아요** "
                    "(블록이 모두 m글자 이상이라 vxy는 이웃한 두 블록까지만 걸쳐요).")
        rows = [{"경우": f"{n + 1}. {r['label']}",
                 "통하는 i": ", ".join(map(str, r["smash"])),
                 f"예 (m = {r['example_m']}, u|v|x|y|z)": "|".join(r["example"][p] or LAMBDA for p in PARTS["cfl_pumping"])}
                for n, r in enumerate(report["rows"])]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=table_height(len(rows)))
        # 경우 목록은 모든 m에서 성립하지만(엔진이 식으로 확인), w ∈ L과 각 경우의 i는 m = lo~hi에서만 확인한 결과다.
        # 그래서 확인 범위를 먼저 밝히고, 교재 형식의 증명으로 옮길 때 학생이 직접 보여야 할 두 가지를 적는다.
        first = report["rows"][0]
        st.markdown(
            f"**m = {lo}~{hi}에서는** 모든 경우에 L 밖으로 보내는 $i$가 있었어요. "
            "이 표를 교재 형식의 증명으로 옮기려면 두 가지를 모든 m에 대해 직접 보여야 해요.\n\n"
            f"1. **$w \\in L$**: 모든 m에서 {mono(template)} 가 L에 속한다는 것\n"
            f"2. **각 경우의 $i$로 펌핑한 문자열이 L 밖이다**: 예를 들어 1번 경우({first['label']})에서 "
            f"$i = {first['smash'][0]}$로 펌핑한 문자열이 L의 조건을 만족하지 않는다는 것\n\n"
            "이 둘을 보이면 Pumping Lemma에 모순이므로 L은 문맥자유 언어가 아니라는 증명이 돼요."
        )


def show_game_end(game: dict, sid: str) -> None:
    role, kind = game["role"], game["kind"]
    me, opp = game["score"]
    if kind == "pumping":
        pumpable = api.pumping_reveal(sid)["regular"]
    else:
        pumpable = api.cfl_reveal(sid)["context_free"]
    claim = CLAIM[kind]
    won = me >= WIN_POINTS
    verdict = f"**{claim}예요.**" if pumpable else f"**{claim}가 아니에요.**"

    if role == "break":
        if won:
            st.success(f"스테이지 클리어 ({me} : {opp}) — Lemma의 주장을 반박했어요.")
        else:
            st.error(f"Lemma가 이겼어요 ({me} : {opp}).")
        if pumpable:
            st.info(f"이 언어는 {verdict} m이 충분히 크면 Lemma는 언제나 막을 코스를 찾을 수 있어서, "
                    "Pumping Lemma로는 반박할 수 없어요. 막는 쪽으로도 해보세요.")
        elif won and kind == "pumping":
            # 증명문을 만들 수 있는지 먼저 확인하고 안내 문구를 고른다 (만들 수 없으면 이유는 아래 상자에 맡긴다)
            proof = api.pumping_proof(sid, game["template"])
            if proof["available"]:
                st.info(f"이 언어는 {verdict} 아래는 이번 경기 기록(리시브)으로 정리한 증명문이에요.")
            else:
                st.info(f"이 언어는 {verdict}")
            with st.container(border=True):
                st.markdown("**경기 기록지 → 증명문**")
                if proof["available"]:
                    st.markdown(proof["text"])
                else:
                    st.info(f"이번 리시브로는 증명문을 자동으로 쓸 수 없어요. {proof['reason']}")
        elif won:
            show_case_report(sid, game["template"], verdict)
        else:
            st.info(f"이 언어는 {verdict} 어떤 수비도 뚫는 리시브가 있으니, 리시브(w)를 바꿔서 다시 도전해보세요.")
    else:
        if won:
            st.success(f"Lemma를 지켰어요 ({me} : {opp}).")
        else:
            st.error(f"컴퓨터가 이겼어요 ({me} : {opp}).")
        if pumpable:
            st.info(f"이 언어는 {verdict} m을 충분히 크게 잡고 분할을 잘 고르면 언제나 막을 수 있어요. "
                    f"이게 Pumping Lemma가 {claim}에 대해 말하는 성질이에요. "
                    f"다만 반대로, Pumping Lemma를 만족한다고 해서 {claim}라는 증명이 되지는 않아요.")
        else:
            st.info(f"이 언어는 {verdict} 컴퓨터가 최선으로 리시브하면 어떤 수비로도 막을 수 없어요. "
                    f"이게 Pumping Lemma로 {claim}가 아님을 보이는 원리예요. 깨는 쪽으로 이기면 "
                    + ("증명문을" if kind == "pumping" else "경우별 정리 표를") + " 볼 수 있어요.")
        st.caption(f"컴퓨터는 i = {SMASH_TEXT}만 시험해요. '막았다'는 판정은 이 범위 안에서의 확인이에요.")
    with st.expander("경기 기록"):
        st.dataframe(pd.DataFrame(game["log"]), hide_index=True, width="stretch")
    st.download_button(
        "경기 기록 내려받기 (Markdown)",
        data=api.pumping_game_record(sid, role, game["score"], game["log"], game["template"]),
        file_name=f"{sid}-{role}-record.md",
        mime="text/markdown",
        help="스테이지, 점수, 포인트별 기록, 정답과 (깨는 쪽으로 이겼다면) 증명문이나 경우별 정리 표를 담은 파일이에요.",
    )


def main() -> None:
    st.set_page_config(page_title="Catching Lemma", layout="wide")
    st.sidebar.title("Catching Lemma")
    st.sidebar.caption("만들고, 틀리고, 증명하는 오토마타 퍼즐")
    chapter = CHAPTERS[st.sidebar.radio("챕터", list(CHAPTERS))]

    if chapter in ("dfa", "nfa"):
        stage_chapter(chapter)
    else:
        {"npda": npda_chapter, "tm": tm_chapter, "pumping_game": pumping_chapter}[chapter]()


if __name__ == "__main__":
    main()
