from concurrent.futures import ThreadPoolExecutor
import json
from types import SimpleNamespace

import pytest

from speedwordgame.protocol import new_id
from speedwordgame.statistics import GameStatistics, RecordStore
from speedwordgame.typing_logic import TypingAgent


def snapshot(game, round_id, phase, **extra):
    return dict(dict(gameId=game, roundId=round_id, state=phase, difficulty="normal",
                     maxHealth=10, playerHealth=10, botHealth=10, score=0, revision=0), **extra)


def test_official_counts_and_local_accuracy_do_not_double_count():
    stats = GameStatistics()
    game, a, b = new_id(), new_id(), new_id()
    stats.observe(snapshot(game, a, "PREPARATION"))
    stats.attempt((game, a))
    stats.attempt((game, a), 750)
    stats.attempt((game, a), 100)
    result = snapshot(game, a, "ROUND_RESULT", score=1, botHealth=9)
    stats.observe(result)
    stats.observe(result)
    stats.observe(snapshot(game, b, "PREPARATION"))
    stats.attempt((game, a), 999)
    stats.attempt((game, b))
    stats.attempt((game, b), 1250)
    final = snapshot(game, b, "GAME_OVER", score=2, playerHealth=0, botHealth=8)
    report = stats.observe(final)
    assert (report.won, report.lost, report.score) == (2, 10, 2)
    assert (report.correct, report.incorrect, report.average_ms, report.accuracy) == (2, 2, 1000, .5)
    assert stats.observe(final) is None


@pytest.mark.parametrize("reason", ["restart", "disconnect"])
def test_interrupted_game_does_not_make_a_record(reason):
    saved = []
    io = SimpleNamespace(emit=lambda *_: None)
    typing = TypingAgent(io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10},
                         save_record=lambda *args: saved.append(args))
    game, round_id = new_id(), new_id()
    active = snapshot(game, round_id, "PREPARATION", revision=1)
    typing.on_input("etatPartie", active, 0)
    typing.on_input("nouvelleManche", active, 0)
    typing.on_input("affichagePret", active, 1)
    typing.tick(4)
    typing.chat("incorrect", 4.1)
    typing.chat(typing.round["word"], 4.5)
    if reason == "restart":
        typing.chat("/restart", 5)
    else:
        typing.on_peer("exit", "BotAgent", 5)
    typing.on_input("etatPartie", snapshot(game, round_id, "GAME_OVER", revision=2, botHealth=0), 6)
    assert not saved and typing.statistics.report is None

    next_game, next_round = new_id(), new_id()
    typing.on_input("etatPartie", snapshot(next_game, next_round, "PREPARATION", revision=3), 7)
    final = snapshot(next_game, next_round, "GAME_OVER", revision=4, playerHealth=0)
    typing.on_input("etatPartie", final, 8)
    typing.on_input("etatPartie", dict(final, revision=5), 9)
    assert saved == [("normal", 0)]
    report = typing.statistics.report
    assert report.correct == report.incorrect == 0
    assert report.accuracy is None and report.average_ms is None


def test_records_load_persist_recover_and_keep_difficulties_separate(tmp_path):
    path = tmp_path / "profile" / "records.json"
    records = RecordStore(path)
    assert records.load() == {}
    assert records.update("easy", 4) == 4
    assert records.update("easy", 2) == 4
    assert records.update("normal", 0) == 0
    assert records.update("hard", 6) == 6
    assert RecordStore(path).load() == {"easy": 4, "normal": 0, "hard": 6}
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 1
    path.write_bytes(b"\xff")
    assert records.load() == {}
    assert records.update("hard", 3) == 3
    assert records.load() == {"hard": 3}


def test_atomic_replace_failure_preserves_previous_record(tmp_path, monkeypatch):
    records = RecordStore(tmp_path / "records.json")
    records.update("easy", 2)

    def failed_replace(*_):
        raise OSError("test")

    monkeypatch.setattr("speedwordgame.statistics.os.replace", failed_replace)
    assert records.update("easy", 6) is None
    assert records.load() == {"easy": 2}
    assert not list(tmp_path.glob("*.tmp"))


def test_parallel_updates_merge_records(tmp_path):
    path = tmp_path / "records.json"
    left, right = RecordStore(path), RecordStore(path)
    with ThreadPoolExecutor(max_workers=2) as workers:
        easy = workers.submit(left.update, "easy", 8)
        hard = workers.submit(right.update, "hard", 4)
        assert easy.result() == 8 and hard.result() == 4
    assert left.load() == {"easy": 8, "hard": 4}
