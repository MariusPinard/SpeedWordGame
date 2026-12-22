from types import SimpleNamespace
import pytest

from speedwordgame.game_logic import GameManager
from speedwordgame.protocol import new_id
from speedwordgame.display_logic import DisplayAgent
from speedwordgame.statistics import RecordStore
from speedwordgame.typing_logic import REQUIRED_PEERS, TypingAgent


@pytest.fixture
def game():
    events = []
    io = SimpleNamespace(
        peers=dict.fromkeys(("TypingAgent", "DisplayAgent", "BotAgent", "Whiteboard")),
        emit=lambda port, message: events.append((port, message)), events=events,
    )
    return GameManager(io, {"vieMaximale": 10, "delaiEntreManchesMs": 750})


def start(game, now=0, action="start"):
    game.command(dict(commandId=new_id(), action=action, difficulty="normal", targetGameId=game.game), now)


def result(game, player_ms, bot_ms, now=1, reverse=False):
    base = dict(gameId=game.game, roundId=game.round)
    events = [
        ("resultatJoueur", dict(base, status="correct", elapsedMs=player_ms)),
        ("resultatAdversaire", dict(base, completionMs=bot_ms)),
    ]
    for port, message in reversed(events) if reverse else events:
        game.result(port, message, now)
    return events


def test_initial_and_start(game):
    assert game.state == "MENU"
    start(game)
    assert game.state == "PREPARATION"
    assert game.game and game.round and game.player_health == game.bot_health == 10


@pytest.mark.parametrize("winner", ["player", "bot"])
@pytest.mark.parametrize("elapsed", [5999, 6000, 6001])
def test_first_result_damages_and_starts_next_round_without_waiting(game, winner, elapsed):
    start(game)
    old_round = game.round
    msg = dict(gameId=game.game, roundId=old_round)
    player = ("resultatJoueur", dict(msg, status="correct", elapsedMs=elapsed))
    bot = ("resultatAdversaire", dict(msg, completionMs=6000))
    first, late = (player, bot) if winner == "player" else (bot, player)
    game.result(*first, 1)
    settled, next_state, next_round = game.io.events[-3:]
    assert settled[0] == "etatPartie" and settled[1]["state"] == "ROUND_RESULT"
    assert settled[1]["roundId"] == old_round and settled[1]["winner"] == winner
    assert next_state[1]["state"] == "PREPARATION" and next_round[0] == "nouvelleManche"
    assert game.round == next_round[1]["roundId"] != old_round and game.deadline == 31
    assert (game.player_health, game.bot_health, game.score) == (
        (10, 9, 1) if winner == "player" else (9, 10, 0)
    )
    before = game.snapshot()
    count = len(game.io.events)
    for event in (late, first, late):
        game.result(*event, 1.1)
    assert game.snapshot() == before
    assert len(game.io.events) == count


@pytest.mark.parametrize("winner", ["player", "bot"])
def test_game_over_and_restart(game, winner):
    start(game)
    game_id = game.game
    for n in range(10):
        result(game, 300, 1000, now=n * 2 + 1, reverse=winner == "bot")
    assert game.state == "GAME_OVER" and game.winner == winner and game.deadline is None
    assert min(game.player_health, game.bot_health) == 0
    assert game.score == (10 if winner == "player" else 0)
    assert game.io.events[-1][1]["state"] == "GAME_OVER"
    assert sum(port == "nouvelleManche" for port, _ in game.io.events) == 10
    start(game, 22, "restart")
    assert game.game != game_id and game.bot_health == game.player_health == 10 and game.score == 0


def test_replay_uses_restart_path_and_rejects_old_rounds(game):
    sent = []
    typing = TypingAgent(
        SimpleNamespace(emit=lambda port, message: sent.append((port, message)), tell=lambda _: None),
        {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10},
    )
    typing.chat("/jouer difficile", 0)
    _, command = sent.pop()
    game.command(command, 0)
    for n in range(10):
        start_time = n * 2
        typing.on_input("etatPartie", game.snapshot(), start_time)
        typing.on_input("nouvelleManche", dict(gameId=game.game, roundId=game.round,
                                             difficulty=game.difficulty), start_time)
        last_word = typing.round["word"]
        previous_results = result(game, 300, 1000, now=start_time + 1)
        game.tick(start_time + 2)

    previous_game, previous_round = game.game, game.round
    typing.on_input("etatPartie", game.snapshot(), 20)
    assert typing.round is None and game.score == 10
    sent.clear()
    typing.replay(previous_game, 21)
    typing.replay(previous_game, 21)
    for port, message in sent:
        game.on_input(port, message, 21)
    assert game.game != previous_game and game.round != previous_round
    assert game.bot_health == game.player_health == 10 and game.score == 0
    assert game.difficulty == "hard"
    assert game.revision == typing.state["revision"] + 1

    typing.on_input("etatPartie", game.snapshot(), 21)
    sent.clear()
    typing.replay(previous_game, 21)
    assert not sent
    typing.on_input("nouvelleManche", dict(gameId=game.game, roundId=game.round, difficulty=game.difficulty), 21)
    assert typing.round["word"] != last_word
    display = DisplayAgent(None, {})
    display.on_input("etatPartie", game.snapshot(), 21)
    _, shapes = display.scene()
    assert sum("-castle-" in name for name in shapes) == 20
    for port, message in previous_results:
        game.result(port, message, 22)
    assert game.player_health == game.bot_health == 10 and game.score == 0


@pytest.mark.parametrize("selected", ["normal", "hard"])
def test_panel_replay_resets_game_and_local_statistics_but_preserves_records(game, selected, tmp_path):
    records = RecordStore(tmp_path / "records.json")
    for level, score in (("easy", 6), ("normal", 8), ("hard", 3)):
        records.update(level, score)
    sent = []
    typing = TypingAgent(
        SimpleNamespace(peers=dict.fromkeys(REQUIRED_PEERS), emit=lambda *event: sent.append(event)),
        {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10},
        save_record=records.update,
    )
    start(game)
    for n in range(10):
        state = game.snapshot()
        typing.on_input("etatPartie", state, n)
        typing.statistics.attempt((game.game, game.round))
        typing.statistics.attempt((game.game, game.round), 300)
        game.result("resultatJoueur", dict(gameId=game.game, roundId=game.round, status="correct", elapsedMs=300), n)
        result_state = game.io.events[-1] if n == 9 else game.io.events[-3]
        typing.on_input(*result_state, n)
    previous_game, previous_round = game.game, game.round
    report = typing.statistics.report
    assert report.difficulty == "normal" and report.correct == report.incorrect == 10
    expected_records = {"easy": 6, "normal": 10, "hard": 3}
    assert records.load() == expected_records

    typing.play_from_panel(selected, 11)
    typing.play_from_panel("easy", 11.01)
    assert typing.statistics.report is report and typing.countdown_until is None
    assert len(sent) == 1
    port, command = sent[0]
    assert (command["action"], command["difficulty"], command["targetGameId"]) == ("restart", selected, previous_game)
    game.on_input(port, command, 11)
    typing.on_input("etatPartie", game.snapshot(), 11)
    assert game.game != previous_game and game.round != previous_round
    assert game.difficulty == selected and game.score == 0 and game.player_health == game.bot_health == 10
    assert typing.statistics.report is None
    assert typing.statistics.correct == typing.statistics.incorrect == 0
    assert records.load() == expected_records


def test_obsolete_results_and_timeout(game):
    start(game)
    previous = dict(gameId=game.game, roundId=game.round, completionMs=1000)
    start(game, 1, "restart")
    before = game.snapshot()
    game.result("resultatAdversaire", previous, 2)
    assert game.snapshot() == before
    game.tick(31)
    assert game.state == "MENU" and game.bot_health == game.player_health == 10


def test_missing_agent_and_disconnect(game):
    del game.io.peers["Whiteboard"]
    start(game)
    assert game.state == "MENU"
    game.io.peers["Whiteboard"] = None
    start(game)
    game.on_peer("exit", "Whiteboard", 1)
    assert game.state == "MENU"


def test_legacy_player_timeout_does_not_finish_the_round(game):
    start(game)
    base = dict(gameId=game.game, roundId=game.round)
    game.result("resultatJoueur", dict(base, status="timeout", elapsedMs=None), 1.05)
    assert game.round == base["roundId"] and game.player_health == 10
    game.result("resultatAdversaire", dict(base, completionMs=1000), 1.06)
    assert game.round != base["roundId"] and game.player_health == 9
