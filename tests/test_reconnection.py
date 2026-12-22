from types import SimpleNamespace
from uuid import UUID

import pytest

from speedwordgame.bot_logic import BotAgent
from speedwordgame.protocol import encode, new_id
from speedwordgame.runtime import Runtime
from speedwordgame.typing_logic import REQUIRED_PEERS, TypingAgent
from test_display import setup


def test_whiteboard_replacement_during_service_reconstructs_scene():
    display, io = setup()
    display.tick(.2)
    expected, _, _, token, _ = display.pending
    old_state = display.state
    display.on_peer("exit", "Whiteboard", .3)
    assert not display.elements and display.pending is None
    io.peers = {"Whiteboard": "new-board"}
    display.on_peer("ready", "Whiteboard", .4)
    display.tick(.4)
    pending = display.pending
    display.on_reply("Whiteboard", "board-instance", expected, (42,), token, .5)
    assert display.pending == pending
    display.on_input("etatPartie", dict(old_state, revision=3), .5)
    io.peers = {"Whiteboard": "board-instance"}  # adresse utilisée par la doublure
    io.settle(display, .5)
    assert ("titre", "SpeedWordGame") in io.events and "title" not in display.elements
    assert display.elements["word"][1][0] == "Jouer ou /start"
    ids = [i for i, _ in display.elements.values()]
    assert len(set(ids)) == len(ids)
    assert sum(service == "clear" for service, _, _ in io.calls) == 2
    assert not any(port == "affichagePret" for port, _ in io.events)


def test_whiteboard_recovery_is_delayed_and_does_not_accept_old_tokens():
    display, io = setup()
    display.tick(.2)
    io.reply(display, .2)  # vérifie que Whiteboard renvoie effectivement les jetons
    display.tick(.2)
    expected, _, _, old_token, _ = display.pending
    display.tick(3.21)
    count = len(io.calls)
    display.tick(5)
    assert display.failed and len(io.calls) == count
    display.tick(5.5)
    pending = display.pending
    display.on_reply("Whiteboard", "board-instance", expected, (42,), old_token, 5.6)
    assert display.pending == pending
    io.settle(display, 5.6)
    assert not display.failed and display.ready is not None
    assert sum(service == "clear" for service, _, _ in io.calls) == 2


@pytest.mark.parametrize("peer", sorted(REQUIRED_PEERS))
def test_typing_abandons_round_and_rejects_late_state(peer):
    sent = []
    io = SimpleNamespace(peers=dict.fromkeys(REQUIRED_PEERS), emit=lambda *args: sent.append(args))
    typing = TypingAgent(io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10})
    active = dict(gameId=new_id(), roundId=new_id(), difficulty="easy", state="PREPARATION", revision=10)
    typing.on_input("etatPartie", active, 0)
    typing.on_input("nouvelleManche", active, 0)
    del io.peers[peer]
    typing.on_peer("exit", peer, 1)
    assert sent[-1][1]["phase"] == "cancel"
    io.peers[peer] = "replacement"
    typing.on_peer("ready", peer, 2)
    typing.on_input("etatPartie", dict(active, revision=12), 2)
    typing.on_input("nouvelleManche", active, 2)
    typing.on_input("affichagePret", active, 2)
    assert typing.round is None and not typing.pending and not typing.can_play(2)
    typing.on_input("etatPartie", dict(active, state="MENU", gameId=None, roundId=None,
                                     revision=0 if peer == "GameManager" else 13), 3)
    assert typing.can_play(3)


@pytest.mark.parametrize("peer", ["TypingAgent", "GameManager", "Whiteboard", "DisplayAgent"])
def test_bot_cancels_pending_start_on_departure(peer):
    sent = []
    bot = BotAgent(SimpleNamespace(emit=lambda *args: sent.append(args)),
                   {"caracteresParSeconde": 1.8, "variabilite": 0})
    msg = dict(gameId=new_id(), roundId=new_id(), word="château", difficulty="easy")
    bot.on_input("manche", dict(msg, phase="prepare"), 0)
    bot.on_peer("exit", peer, 1)
    bot.on_peer("ready", peer, 2)
    newer = dict(msg, roundId=new_id())
    bot.on_input("manche", dict(newer, phase="prepare"), 2)
    bot.on_input("manche", dict(msg, phase="start"), 2)
    bot.tick(30)
    assert not sent and bot.active is None
    bot.on_input("manche", dict(newer, phase="start"), 31)
    bot.tick(60)
    assert sent[0][1]["roundId"] == newer["roundId"]


def test_runtime_only_delivers_state_for_current_manager_instance():
    events = []
    runtime = Runtime.__new__(Runtime)
    runtime.peers, runtime.known, runtime.manager_snapshots = {}, {}, {}
    runtime.igs = SimpleNamespace(AGENT_KNOWS_US=1, AGENT_EXITED=2)
    runtime.logic = SimpleNamespace(on_input=lambda *args: events.append(args),
                                    on_peer=lambda *args: events.append(args))
    old, new = new_id(), new_id()
    menu = dict(state="MENU", gameId=None, roundId=None, difficulty=None, winner=None,
                playerHealth=10, botHealth=10, maxHealth=10, score=0)

    def send(uuid, revision):
        runtime.dispatch(0, "input", "etatPartie", encode(dict(menu, managerId=uuid, revision=revision)))

    def peer(event, uuid):
        runtime.dispatch(1, "peer", event, UUID(uuid).hex.upper(), "GameManager")

    send(old, 42)
    assert not events
    peer(1, old)
    assert [event[0] for event in events] == ["ready", "etatPartie"]
    send(new, 0)
    peer(1, new)  # doublon tant que l'ancien est présent
    peer(2, old)
    send(old, 99)
    assert [event[0] for event in events] == ["ready", "etatPartie", "exit", "ready", "etatPartie"]
    assert events[-1][1]["revision"] == 0 and UUID(runtime.peers["GameManager"]) == UUID(new)
