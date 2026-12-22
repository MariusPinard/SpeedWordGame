from types import SimpleNamespace

import pytest

from speedwordgame.display_logic import DisplayAgent
from speedwordgame.game_logic import GameManager, PARTICIPANTS
from speedwordgame.medieval_scene import TEXT_BAND, TEXT_INSET, scene, text_width
from speedwordgame.protocol import new_id
from test_display import BoardTransport


@pytest.fixture
def match():
    board = BoardTransport()
    display = DisplayAgent(board, {})
    states = []
    io = SimpleNamespace(peers=dict.fromkeys(PARTICIPANTS),
                         emit=lambda port, msg: states.append(msg) if port == "etatPartie" else None)
    manager = GameManager(io, {"vieMaximale": 10})
    return manager, display, board, states


def deliver(match, now):
    _, display, board, states = match
    for msg in states:
        display.on_input("etatPartie", msg, now)
    states.clear()
    board.settle(display, now)


def play(match, now, action="start"):
    manager, _, _, _ = match
    manager.command(dict(commandId=new_id(), action=action, difficulty="normal",
                         targetGameId=manager.game), now)
    deliver(match, now)


def win_round(match, winner, now):
    manager, _, _, states = match
    msg = dict(gameId=manager.game, roundId=manager.round)
    if winner == "player":
        manager.result("resultatJoueur", dict(msg, status="correct", elapsedMs=200), now)
    else:
        manager.result("resultatAdversaire", dict(msg, completionMs=1200), now)
    result = states[0].copy()
    deliver(match, now)
    return result


def score(display):
    return display.elements["score-count"][1][0]


def outcome(display):
    value, _, _, color = display.elements["round-result"][1]
    return value, color


def test_score_initializes_and_updates_without_rebuilding_the_arena(match):
    _, display, board, _ = match
    play(match, 0)
    assert score(display) == "Joueur 0 - 0 Bot"
    assert "round-result" not in display.elements
    before = {role: display.elements[role][0] for role in ("score-panel", "score-player-accent", "score-count", "word-card")}
    board.calls.clear()
    win_round(match, "player", 1)
    assert score(display) == "Joueur 1 - 0 Bot"
    assert outcome(display) == ("Manche gagnée !", "#205C38")
    win_round(match, "bot", 2)
    assert score(display) == "Joueur 1 - 1 Bot"
    assert outcome(display) == ("Manche perdue !", "#8F2939")
    assert {role: display.elements[role][0] for role in before} == before
    assert not any(service == "clear" for service, _, _ in board.calls)


@pytest.mark.parametrize("second_winner", ["player", "bot"])
def test_latest_result_gets_its_own_two_seconds(match, second_winner):
    _, display, board, _ = match
    play(match, 0)
    old = win_round(match, "player", 1)
    newest = win_round(match, second_winner, 2.5)
    expected = "Manche gagnée !" if second_winner == "player" else "Manche perdue !"
    # Une révision antérieure ne doit ni modifier le rendu ni prolonger le message.
    for delayed in (old, newest):
        display.on_input("etatPartie", delayed, 3.1)
    board.settle(display, 3.1)
    assert outcome(display)[0] == expected
    counts = "Joueur 2 - 0 Bot" if second_winner == "player" else "Joueur 1 - 1 Bot"
    assert score(display) == counts
    board.settle(display, 4.49)
    assert outcome(display)[0] == expected
    board.settle(display, 4.5)
    assert "round-result" not in display.elements and score(display) == counts


def test_repeated_result_snapshot_cannot_extend_banner(match):
    manager, display, board, _ = match
    play(match, 0)
    result = dict(manager.snapshot(), state="ROUND_RESULT", winner="player",
                  score=1, botHealth=9, revision=2)
    display.on_input("etatPartie", result, 1)
    display.on_input("etatPartie", dict(result, revision=3), 2)
    board.settle(display, 2)
    assert outcome(display)[0] == "Manche gagnée !"
    board.settle(display, 3)
    assert "round-result" not in display.elements
    assert score(display) == "Joueur 1 - 0 Bot"


@pytest.mark.parametrize("winner", ["player", "bot"])
def test_final_score_and_result_stay_visible_until_replay(match, winner):
    manager, display, board, _ = match
    play(match, 0)
    other = "bot" if winner == "player" else "player"
    win_round(match, other, 1)
    for now in range(2, 12):
        win_round(match, winner, now)
    final = manager.snapshot()
    assert final["state"] == "GAME_OVER"
    board.settle(display, 30)
    assert score(display) == ("Joueur 10 - 1 Bot" if winner == "player" else "Joueur 1 - 10 Bot")
    expected = "Manche gagnée !" if winner == "player" else "Manche perdue !"
    assert outcome(display)[0] == expected
    play(match, 31, "restart")
    display.on_input("etatPartie", final, 32)
    board.settle(display, 32)
    assert score(display) == "Joueur 0 - 0 Bot" and "round-result" not in display.elements


def test_replacement_whiteboard_rebuilds_score_from_current_manager_state(match):
    manager, display, board, _ = match
    play(match, 0)
    old = win_round(match, "bot", 1)
    old_ids = {element_id for element_id, _ in display.elements.values()}
    display.on_peer("exit", "Whiteboard", 2)
    manager.on_peer("exit", "Whiteboard", 2)
    board.peers = {"Whiteboard": "replacement"}
    display.on_peer("ready", "Whiteboard", 3)
    manager.on_peer("ready", "Whiteboard", 3)
    display.on_input("etatPartie", old, 3)
    deliver(match, 3)
    ids = {element_id for element_id, _ in display.elements.values()}
    assert not (old_ids & ids) and len(ids) == len(display.elements)
    assert score(display) == "Joueur 0 - 0 Bot" and "round-result" not in display.elements
    assert sum(service == "clear" for service, _, _ in board.calls) == 2
    play(match, 4)
    win_round(match, "player", 5)
    assert score(display) == "Joueur 1 - 0 Bot"


@pytest.mark.parametrize(("width", "height"), [(360, 340), (530, 380), (720, 470), (1050, 670)])
def test_score_box_reserves_its_own_area_at_different_sizes(width, height):
    state = dict(state="PLAYING", maxHealth=10, playerHealth=3, botHealth=1, score=9)
    texts, shapes = scene(width, height, state, "chrysanthème", False, 17, "bot")
    _, x, y, w, h, *_ = shapes["score-panel"]
    assert 0 < x < x + w < width
    assert y + h < shapes["word-card"][2] < shapes["player-castle-rempart-ouest"][2]
    value, left, top, _ = texts["score-count"]
    assert x <= left < left + text_width(value) <= x + w and y <= top < y + h
    _, _, verdict_y, _ = texts["round-result"]
    assert y + h < verdict_y - TEXT_INSET
    assert verdict_y + TEXT_BAND - TEXT_INSET < shapes["word-card"][2]
