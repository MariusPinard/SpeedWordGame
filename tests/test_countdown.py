from types import SimpleNamespace

import pytest

from speedwordgame.bot_logic import BotAgent
from speedwordgame.display_logic import DisplayAgent
from speedwordgame.game_logic import GameManager
from speedwordgame.protocol import new_id
from speedwordgame.typing_logic import REQUIRED_PEERS, TypingAgent
from test_display import BoardTransport


def build_agents():
    sent = []
    io = SimpleNamespace(emit=lambda *event: sent.append(event), tell=lambda _: None,
                         peers=dict.fromkeys(REQUIRED_PEERS | {"TypingAgent"}))
    game = GameManager(io, {"vieMaximale": 10, "delaiEntreManchesMs": 750})
    typing = TypingAgent(io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10})
    bot = BotAgent(io, {"caracteresParSeconde": 1.8, "variabilite": 0})
    game.publish()
    _, menu = sent.pop()
    typing.on_input("etatPartie", menu, 0)
    return game, typing, bot, sent


def test_initial_countdown_withholds_word_and_then_each_ack_starts_immediately():
    game, typing, bot, sent = build_agents()
    board = BoardTransport()
    display = DisplayAgent(board, {})
    display.on_input("etatPartie", game.snapshot(), 0)
    board.settle(display, 0)
    typing.play_from_panel("normal", 10)
    for now, expected in ((10, "3"), (11, "2"), (12, "1"), (12.99, "1")):
        typing.tick(now)
        bot.tick(now)
        typing.submit_local("château", now, None)
        assert typing.round_status(now) == expected
        assert typing.round is None and typing.started is None and bot.active is None
        assert game.deadline is None and not sent
        assert "title" not in display.scene()[0]
        assert display.elements["word"][1][0] == "Jouer ou /start"
    typing.tick(13)
    assert typing.round_status(13) == "GO !" and typing.open_round() is None
    _, command = sent.pop()
    game.command(command, 13)

    def reveal_and_start(now):
        state, new_round = sent[:]
        sent.clear()
        typing.on_input(*state, now)
        display.on_input(*state, now)
        typing.on_input(*new_round, now)
        port, prepare = sent.pop()
        bot.on_input(port, prepare, now)
        display.on_input(port, prepare, now)
        assert typing.started is None and bot.active is None
        board.settle(display, now)
        assert display.elements["word"][1][0] == prepare["word"]
        ack = board.events.pop()
        typing.on_input(*ack, now)
        typing.on_input(*ack, now)
        assert len(sent) == 1
        port, start = sent.pop()
        assert start["phase"] == "start" and typing.started == now
        bot.on_input(port, start, now)
        return start

    first = reveal_and_start(13.125)
    old_bot_deadline = bot.active[2]
    answer_at = 13.625
    typing.submit_local(first["word"], answer_at, typing.open_round())
    port, result = sent.pop()
    assert result["elapsedMs"] == 500
    game.on_input(port, result, answer_at)
    settled = sent.pop(0)
    typing.on_input(*settled, answer_at)
    display.on_input(*settled, answer_at)
    port, cancel = sent.pop()
    assert cancel["phase"] == "cancel"
    bot.on_input(port, cancel, answer_at)
    display.on_input(port, cancel, answer_at)
    assert bot.active is None
    second = reveal_and_start(answer_at)
    assert second["roundId"] != first["roundId"] and typing.countdown_until is None
    assert typing.round_status(answer_at) == "Mot seul, puis Entrée"
    assert typing.statistics.correct == 1 and typing.statistics.total_ms == 500
    assert answer_at < old_bot_deadline


@pytest.mark.parametrize("reason", ["restart", "disconnect"])
def test_interrupted_initial_countdown_drops_pending_play_and_stale_events(reason):
    game, typing, bot, sent = build_agents()
    typing.play_from_panel("easy", 1)
    if reason == "restart":
        typing.chat("/restart", 2)
    else:
        del typing.io.peers["Whiteboard"]
        typing.on_peer("exit", "Whiteboard", 2)
        typing.io.peers["Whiteboard"] = "new-board"
        typing.on_peer("ready", "Whiteboard", 2.5)
    old = dict(gameId=new_id(), roundId=new_id(), difficulty="easy")
    typing.on_input("nouvelleManche", old, 3)
    typing.on_input("affichagePret", old, 3.5)
    typing.tick(4)
    bot.tick(4)
    assert typing.countdown_until is None and typing.round is None and bot.active is None
    assert [(port, msg["action"]) for port, msg in sent] == (
        [("commande", "restart")] if reason == "restart" else [])
