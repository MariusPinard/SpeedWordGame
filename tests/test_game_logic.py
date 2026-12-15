from types import SimpleNamespace
import pytest

from speedwordgame.game_logic import GameManager
from speedwordgame.protocol import new_id
from speedwordgame.display_logic import DisplayAgent
from speedwordgame.typing_logic import TypingAgent


@pytest.fixture
def game():
    io = SimpleNamespace(
        peers=dict.fromkeys(("TypingAgent", "DisplayAgent", "BotAgent", "Whiteboard")),
        emit=lambda port, message: None,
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


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("elapsed,winner", [(999, "player"), (1000, "bot"), (1001, "bot")])
def test_winner_hp_score_and_no_double_damage(game, reverse, elapsed, winner):
    start(game)
    events = result(game, elapsed, 1000, reverse=reverse)
    assert game.state == "ROUND_RESULT" and game.winner == winner
    assert (game.player_health, game.bot_health, game.score) == (
        (10, 9, 1) if winner == "player" else (9, 10, 0)
    )
    before = game.snapshot()
    for port, message in events:
        game.result(port, message, 1.1)
    assert game.snapshot() == before


def test_game_over_and_restart(game):
    start(game)
    game_id = game.game
    for n in range(10):
        result(game, 300, 1000, now=n * 2 + 1)
        game.tick(n * 2 + 2)
    assert game.state == "GAME_OVER" and game.bot_health == 0 and game.score == 10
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
    assert not game.results and game.player_health == game.bot_health == 10 and game.score == 0


def test_obsolete_results_and_timeout(game):
    start(game)
    previous = dict(gameId=game.game, roundId=game.round, completionMs=1000)
    start(game, 1, "restart")
    game.result("resultatAdversaire", previous, 2)
    assert not game.results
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


def test_bot_first_and_player_timeout(game):
    start(game)
    base = dict(gameId=game.game, roundId=game.round)
    game.result("resultatAdversaire", dict(base, completionMs=1000), 1)
    assert game.state == "PLAYING"
    game.result("resultatJoueur", dict(base, status="timeout", elapsedMs=None), 1.05)
    assert game.winner == "bot" and game.player_health == 9
