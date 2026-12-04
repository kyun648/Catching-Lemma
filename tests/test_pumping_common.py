"""공통 펌핑 엔진(pumping_common.py) 검사: 두 게임이 같이 쓰는 부품과 모듈 사이의 의존 방향."""

import ast
import random
from pathlib import Path

from catching_lemma.engine.cfl_pumping import CFLSplit, cfl_receive_scores
from catching_lemma.engine.pumping import Split, analyze_splits, receive_scores
from catching_lemma.engine.pumping_common import (
    BlockLanguage,
    ReceiveScore,
    choose_defense,
    mistake_rate,
    pick_receive,
    pick_smash,
    winning_receives,
)

ENGINE = Path(__file__).resolve().parent.parent / "catching_lemma" / "engine"
ANBN = BlockLanguage(["a", "b"], "n0 == n1")


def imported_names(source: str) -> set[str]:
    """소스가 import하는 모듈 이름(마지막 부분)과 from-import로 가져오는 이름.

    상대·절대 경로를 같은 이름으로 본다: from .pumping, from catching_lemma.engine.pumping → "pumping".
    from . import pumping, from catching_lemma.engine import pumping처럼 모듈을 이름으로 가져오는 경우도 잡도록
    from-import의 이름도 넣는다. 함수 안의 import도 찾는다(ast.walk).
    """
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            if node.module:
                found.add(node.module.rsplit(".", 1)[-1])
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.Import):
            found.update(a.name.rsplit(".", 1)[-1] for a in node.names)
    return found


def imported_modules(name: str) -> set[str]:
    return imported_names((ENGINE / name).read_text(encoding="utf-8"))


def test_imported_names_catches_every_import_form():
    """의존 방향 검사가 import 형태에 따라 빠지지 않는지 (이 검사 자체의 테스트)."""
    forms = [
        "from .pumping import pump",
        "from catching_lemma.engine.pumping import pump",
        "from . import pumping",
        "from catching_lemma.engine import pumping",
        "import catching_lemma.engine.pumping",
        "def f():\n    from .pumping import pump",
    ]
    for source in forms:
        assert "pumping" in imported_names(source), source
    assert "pumping" not in imported_names("from .pumping_common import evaluate")


def test_dependency_direction():
    """공통 엔진은 두 게임을 모르고, 두 게임은 서로를 모른다 (둘 다 공통 엔진만 쓴다)."""
    assert not {"pumping", "cfl_pumping"} & imported_modules("pumping_common.py")
    assert "cfl_pumping" not in imported_modules("pumping.py")
    assert "pumping" not in imported_modules("cfl_pumping.py")
    assert "pumping_common" in imported_modules("pumping.py")
    assert "pumping_common" in imported_modules("cfl_pumping.py")


def test_choose_defense_works_for_both_split_shapes():
    rng = random.Random(0)
    regular = [Split(0, 1, [0, 2]), Split(1, 2, [])]
    assert choose_defense(regular, rng, random_rate=0.0) == (regular[1], "tough")
    cfl = [CFLSplit((0, 1, 1, 2), (0,)), CFLSplit((1, 2, 2, 3), (0, 2)), CFLSplit((0, 2, 2, 3), (0, 2, 3))]
    picked = {choose_defense(cfl, random.Random(seed), random_rate=0.0) for seed in range(50)}
    # 막을 수 있는 분할이 없으면 통하는 i가 가장 적은 수(1)와 하나 많은 수(2)까지 고르고, 3개인 분할은 고르지 않는다
    assert picked == {(cfl[0], "tough"), (cfl[1], "tough")}


def test_choose_defense_always_takes_an_unbreakable_split():
    """어떤 i도 통하지 않는 분할이 있으면 언제나 그중에서 고른다 (여유 TOUGH_MARGIN은 이때 쓰지 않는다)."""
    splits = [Split(0, 1, [0]), Split(1, 2, []), Split(2, 3, [])]
    for seed in range(50):
        split, mode = choose_defense(splits, random.Random(seed), random_rate=0.0)
        assert mode == "tough" and split.breaking == []


def test_pick_smash():
    assert pick_smash([], random.Random(0)) is None
    assert pick_smash([2, 0, 3]) == 0  # rng가 없으면 가장 작은 i
    assert {pick_smash([0, 2, 3], random.Random(seed)) for seed in range(50)} == {0, 2, 3}


def test_pick_receive_and_winning_receives_use_only_scores():
    scores = (ReceiveScore("aabb", 3, 3), ReceiveScore("aaabbb", 3, 3), ReceiveScore("ab", 1, 2))
    best = pick_receive(scores, random.Random(0), rate=0.0)
    assert best.word in ("aabb", "aaabbb") and best.mode == "best" and best.winning
    # 비율이 같은 최선의 w는 길이와 상관없이 모두 나온다 (같은 m이어도 매번 같은 리시브가 나오지 않게)
    assert {pick_receive(scores, random.Random(seed), rate=0.0).word for seed in range(50)} == {"aabb", "aaabbb"}
    mistake = pick_receive(scores, random.Random(0), rate=1.0)
    assert mistake.word == "ab" and mistake.mode == "mistake" and not mistake.winning
    assert winning_receives(scores) == (["aabb", "aaabbb"], 3)
    assert pick_receive((), random.Random(0), rate=0.0) is None


def test_both_games_feed_the_same_receive_picker():
    for scores in (receive_scores(ANBN, 3), cfl_receive_scores(ANBN, 3)):
        assert all(isinstance(s, ReceiveScore) for s in scores)
        assert pick_receive(scores, random.Random(1), rate=0.0) is not None


def test_no_mistakes_from_third_point():
    """3포인트째(point = 2)부터는 실수 확률이 0이라, 수비는 언제나 가장 까다로운 코스, 리시브는 언제나 최선의 w다."""
    splits = analyze_splits(ANBN, "aaabbb", 3)
    scores = receive_scores(ANBN, 3)
    for point in (2, 3, 4):
        rate = mistake_rate(point)
        assert rate == 0
        for seed in range(200):
            assert choose_defense(splits, random.Random(seed), random_rate=rate)[1] == "tough"
            assert pick_receive(scores, random.Random(seed), rate).mode == "best"
    # 1·2포인트에서는 실수가 실제로 나온다 (확률이 0보다 크다는 것만 확인)
    modes = {choose_defense(splits, random.Random(seed), random_rate=mistake_rate(0))[1] for seed in range(200)}
    assert modes == {"tough", "random"}
