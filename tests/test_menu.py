from queue import Queue
from types import SimpleNamespace

import pytest

from speedwordgame.runtime import Runtime
from speedwordgame.typing_logic import REQUIRED_PEERS, TypingAgent


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_play_replay_and_connection_gate(level):
    sent = []
    io = SimpleNamespace(peers=dict.fromkeys(REQUIRED_PEERS), emit=lambda *args: sent.append(args))
    agent = TypingAgent(io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10})
    menu = dict(state="MENU", gameId=None, roundId=None, revision=0)
    agent.play_from_panel(level, 0)
    agent.on_input("etatPartie", menu, 0)
    del io.peers["Whiteboard"]
    agent.play_from_panel(level, 0)
    assert not sent and agent.panel_mode() == "MENU"
    io.peers["Whiteboard"] = "board"
    agent.play_from_panel(level, 1)
    agent.play_from_panel(level, 1.01)
    assert agent.countdown_until == 4 and not sent
    agent.tick(4)
    assert len(sent) == 1
    port, message = sent[0]
    assert (port, message["action"], message["difficulty"], message["targetGameId"]) == (
        "commande", "start", level, None)
    agent.on_input("etatPartie", dict(menu, state="GAME_OVER", gameId="finished",
                                    roundId="final", revision=2, difficulty=level), 5)
    assert agent.panel_mode() == "GAME_OVER"
    assert agent.difficulty == level
    agent.play_from_panel(level, 6)
    assert len(sent) == 2
    assert sent[-1][1]["action"] == "restart" and sent[-1][1]["targetGameId"] == "finished"


def test_queued_replay_is_discarded_after_reconnect_returns_to_menu():
    sent = []
    io = SimpleNamespace(peers=dict.fromkeys(REQUIRED_PEERS), emit=lambda *event: sent.append(event))
    agent = TypingAgent(io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10})
    runtime = Runtime.__new__(Runtime)
    runtime.logic, runtime.events = agent, Queue()
    agent.on_input("etatPartie", dict(state="GAME_OVER", gameId="finished", roundId="final",
                                    revision=1, difficulty="hard"), 0)
    runtime.submit_play("normal", 1)

    del io.peers["Whiteboard"]
    agent.on_peer("exit", "Whiteboard", 1)
    assert agent.panel_mode() == "MENU" and not agent.can_play(1)
    agent.on_input("etatPartie", dict(state="MENU", gameId=None, roundId=None, revision=2), 2)
    io.peers["Whiteboard"] = "replacement"
    agent.on_peer("ready", "Whiteboard", 2)
    runtime.step(0)
    assert agent.can_play(2) and agent.countdown_until is None and not sent
    runtime.submit_play("easy", 3)
    runtime.step(0)
    assert agent.countdown_until == 6 and not sent
