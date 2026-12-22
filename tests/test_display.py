import pytest

from speedwordgame.display_logic import DisplayAgent
from speedwordgame.medieval_scene import CASTLE, TEXT_BAND, TEXT_INSET, health_color, scene, text_width
from speedwordgame.protocol import new_id
from speedwordgame.typing_logic import TypingAgent


class BoardTransport:
    peers = {"Whiteboard": "board-instance"}

    def __init__(self):
        self.calls = []
        self.events = []
        self.element_id = 42

    def call(self, service, args, token):
        self.calls.append((service, args, token))
        return True

    def emit(self, port, message):
        self.events.append((port, message))

    def reply(self, agent, now, args=None, token=None):
        expected, _, _, sent_token, _ = agent.pending
        if args is None:
            if expected == "elementCreated":
                args = (self.element_id,)
                self.element_id += 7
            elif expected == "getWhiteboardSizeResult":
                args = (720, 470)
            else:
                args = (True,)
        agent.on_reply("Whiteboard", self.peers["Whiteboard"], expected, args, token or sent_token, now)

    def settle(self, agent, now, before=None):
        for _ in range(250):
            agent.tick(now)
            if agent.pending is None or agent.pending[1] == before and before is not None:
                return
            self.reply(agent, now)
        raise AssertionError("La scène ne converge pas")


def snapshot(round_message=None, revision=0, player=10, bot=10, **extra):
    return dict(round_message or {}, state="PREPARATION", revision=revision, playerHealth=player,
                botHealth=bot, maxHealth=10, **extra)


def setup():
    io = BoardTransport()
    agent = DisplayAgent(io, {})
    m = dict(gameId=new_id(), roundId=new_id(), phase="prepare", word="château", difficulty="easy")
    agent.on_input("manche", m, 0)
    agent.on_input("etatPartie", snapshot(m), .1)
    agent.tick(.1)
    assert [call[0] for call in io.calls] == ["clear", "getWhiteboardSize"]
    io.reply(agent, .2)
    return agent, io


def test_render_ack_needs_a_whiteboard_reply():
    agent, io = setup()
    io.settle(agent, .2, before="word")
    assert io.calls[-1][0] == "addText" and io.calls[-1][1][0] == "château"
    io.reply(agent, .3, (999,), "mauvais-jeton")
    agent.tick(.3)
    assert not io.events
    io.reply(agent, .4, (999,))
    io.settle(agent, .5)
    assert io.events[0][0] == "affichagePret"
    assert agent.elements["word"][0] == 999


def test_missing_reply_fails_closed():
    agent, io = setup()
    agent.tick(.2)
    agent.tick(10)
    assert agent.failed and not io.events


def test_rejected_text_update_is_recreated_before_acknowledgement():
    agent, io = setup()
    io.settle(agent, .2)
    word_id = agent.elements["word"][0]
    m = dict(gameId=agent.state["gameId"], roundId=new_id(), phase="prepare", word="étoiles", difficulty="easy")
    agent.on_input("manche", m, .21)
    agent.on_input("etatPartie", snapshot(m, 1), .22)
    io.settle(agent, .23, before="word")
    assert io.calls[-1][1][0] == word_id
    io.reply(agent, .25, (False,))
    agent.tick(.26)
    assert io.calls[-1][:2] == ("remove", (word_id,))
    assert len(io.events) == 1
    io.reply(agent, .27)
    io.settle(agent, .28)
    assert agent.elements["word"][0] != word_id
    assert io.events[-1] == ("affichagePret", {"gameId": m["gameId"], "roundId": m["roundId"]})


def test_damage_removes_one_piece_and_updates_bar_in_place_then_rebuilds():
    agent, io = setup()
    io.settle(agent, .2)
    previous = dict(agent.elements)
    m = agent.state
    for health in range(9, -1, -1):
        io.calls.clear()
        removed = CASTLE[9 - health][0]
        agent.on_input("etatPartie", {**m, "playerHealth": health, "revision": 10 - health}, 1)
        io.settle(agent, 1)
        removals = [args[0] for service, args, _ in io.calls if service == "remove"]
        assert removals == [previous[f"player-castle-{removed}"][0]]
        bar_id, bar = agent.elements["player-bar-fill"]
        assert bar_id == previous["player-bar-fill"][0]
        assert bar[3] == max(1, previous["player-bar-fill"][1][3] * health / 10)
        assert bar[5] == (health_color(health, 10) if health else previous["player-bar-track"][1][5])
        assert all(service != "clear" for service, _, _ in io.calls)
    assert all(agent.elements[role] == previous[role] for role in previous if role.startswith("bot-"))
    assert not any(role.startswith("player-castle-") for role in agent.elements)
    io.calls.clear()
    fresh = dict(m, gameId=new_id(), roundId=new_id(), playerHealth=10, revision=11)
    agent.on_input("etatPartie", fresh, 2)
    io.settle(agent, 2)
    assert sum("-castle-" in role for role in agent.elements) == 20
    assert len({element_id for element_id, _ in agent.elements.values()}) == len(agent.elements)
    assert sum(service == "addShape" for service, _, _ in io.calls) == 10
    assert not any(service == "clear" for service, _, _ in io.calls)


def test_resize_word_layout_and_end_screens():
    for width, height in ((530, 380), (720, 470), (1050, 670)):
        state = dict(state="PLAYING", maxHealth=10, playerHealth=10, botHealth=10, difficulty="easy")
        texts, shapes = scene(width, height, state, "chrysanthème", False, 8, None)
        value, x, y, color = texts["word"]
        _, card_x, card_y, card_w, card_h, fill, *_ = shapes["word-card"]
        assert value == "chrysanthème" and color != fill
        assert card_x <= x and x + text_width(value) <= card_x + card_w
        assert card_y <= y < card_y + card_h
        if "header" in texts:
            assert texts["header"][0] == "M. 8 · Facile"
        assert texts["score-count"][0] == "Joueur 0 - 0 Bot"
        assert all(s[1] >= 0 and s[2] >= 0 and s[1] + s[3] <= width + 1e-8 for s in shapes.values())
    state.update(state="GAME_OVER", winner="player", botHealth=0)
    texts, shapes = scene(720, 470, state, None, False, 10, "player")
    assert texts["word"][0] == "Victoire !" and not any("bot-castle-" in name for name in shapes)
    state.update(winner="bot", playerHealth=0, botHealth=5)
    texts, shapes = scene(720, 470, state, None, False, 10, "bot")
    assert texts["word"][0] == "Défaite" and not any("player-castle-" in name for name in shapes)


def test_resize_uses_existing_ids_and_active_clock_does_not_wait_again():
    agent, io = setup()
    io.settle(agent, .2)
    typing_io = BoardTransport()
    typing = TypingAgent(typing_io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10})
    typing.on_input("etatPartie", agent.state, .3)
    typing.on_input("nouvelleManche", agent.state, .3)
    typing.on_input("affichagePret", io.events[0][1], .5)
    ids = {role: entry[0] for role, entry in agent.elements.items()}
    assert len(io.events) == 1
    agent.on_input("largeurTableau", 900, 1)
    agent.on_input("hauteurTableau", 470, 1)
    agent.tick(1.3)
    assert agent.pending is not None
    assert len(io.events) == 1
    typing.chat(typing.round["word"], 1.5)
    assert typing_io.events[-1][1]["elapsedMs"] == 1000
    io.reply(agent, 1.4)
    io.settle(agent, 1.5)
    assert {role: entry[0] for role, entry in agent.elements.items()} == ids
    assert len(io.events) == 1


def test_new_word_ack_has_priority_over_score_and_castle_updates():
    agent, io = setup()
    io.settle(agent, .2)
    next_round = dict(agent.state, roundId=new_id(), word="étoiles", revision=1, botHealth=9, score=1)
    agent.on_input("etatPartie", next_round, 1)
    agent.on_input("manche", next_round, 1)
    for _ in range(20):
        agent.tick(1)
        if len(io.events) == 2:
            break
        assert agent.pending[1] == "word"
        io.reply(agent, 1)
    assert len(io.events) == 2 and io.events[-1][1]["roundId"] == next_round["roundId"]
    assert agent.pending is not None and agent.pending[1] == "score-count"
    io.reply(agent, 1)
    io.settle(agent, 1)
    assert agent.elements["bot-pv"][1][0] == "9/10"
    assert agent.elements["score-count"][1][0] == "Joueur 1 - 0 Bot"


@pytest.mark.parametrize(("width", "height"), [(240, 240), (320, 260), (360, 340), (530, 380),
                                               (680, 460), (1050, 670), (1280, 310)])
def test_layout_reserves_separate_bands_for_score_word_pv_and_castles(width, height):
    state = dict(state="PLAYING", maxHealth=10, playerHealth=7, botHealth=9, score=1, difficulty="hard")
    word = "forteresse" if width <= 240 else "chrysanthème"
    words, shapes = scene(width, height, state, word, True, 12, "player")
    for role, (_, x, y, w, h, *_) in shapes.items():
        assert 0 <= x < x + w <= width + 1e-8, role
        assert 0 <= y < y + h <= height + 1e-8, role
    for value, x, y, _ in words.values():
        assert 0 <= x < x + text_width(value) <= width
        assert 0 <= y <= height
    assert not any(value == "SpeedWordGame" for value, *_ in words.values())

    _, x, y, w, h, *_ = shapes["score-panel"]
    assert h == TEXT_BAND + 12
    value, left, top, _ = words["score-count"]
    assert x < left - 12 < left + text_width(value) + 12 < x + w
    assert y < top < top + TEXT_BAND <= y + h

    _, card_x, card_y, card_w, card_h, *_ = shapes["word-card"]
    if "round-result" in words:
        _, _, verdict_y, _ = words["round-result"]
        assert y + h + 8 <= verdict_y - TEXT_INSET
        assert verdict_y + TEXT_BAND - TEXT_INSET < card_y
    if "header" in words:
        assert words["header"][0] == "M. 12 · Difficile"
        assert words["header"][2] + TEXT_BAND - TEXT_INSET < y
    value, left, top, _ = words["word"]
    assert card_x < left - 12 < left + text_width(value) + 12 < card_x + card_w
    assert card_y <= top < top + TEXT_BAND - TEXT_INSET <= card_y + card_h
    if "status" in words:
        assert card_y + card_h < words["status"][2]
    for side in ("player", "bot"):
        value, label_x, label_y, _ = words[f"{side}-pv"]
        _, bar_x, bar_y, _, bar_height, *_ = shapes[f"{side}-bar-track"]
        indicator_top = max(label_y + TEXT_BAND - TEXT_INSET, bar_y + bar_height)
        assert label_x + text_width(value) + 12 < bar_x or label_y + TEXT_BAND < bar_y
        assert indicator_top <= height
        pieces = [shape for role, shape in shapes.items() if role.startswith(f"{side}-castle-")]
        if pieces:
            assert indicator_top < min(shape[2] for shape in pieces)
            assert height * .8 < shapes[f"{side}-socle"][2] < height
    player, x, _, _ = words["player-pv"]
    assert x + text_width(player) < words["bot-pv"][1]


def test_small_canvas_reduces_decoration_but_keeps_score_verdict_and_word():
    state = dict(state="PLAYING", maxHealth=10, playerHealth=9, botHealth=10, score=0)
    texts, shapes = scene(320, 260, state, "château", False, 2, "bot")
    assert texts["word"][0] == "château" and texts["round-result"][0] == "Manche perdue !"
    assert shapes["score-player-accent"][5] == "#3A649D"
    assert shapes["score-bot-accent"][5] == "#9E414E"
    assert not any(role.startswith(("cloud-", "hill-")) for role in shapes)
    assert texts["player-pv"][0] == "9/10" and texts["bot-pv"][0] == "10/10"


def test_native_title_is_the_only_title_across_resizes_and_reconnection():
    io = BoardTransport()
    display = DisplayAgent(io, {})
    display.on_peer("ready", "Whiteboard", 0)
    io.settle(display, 0)
    stable = {role: display.elements[role][0] for role in ("word", "word-card", "score-panel", "score-count")}
    for now, size in enumerate(((310, 260), (920, 580), (240, 240), (720, 470)), start=1):
        display.on_input("largeurTableau", size[0], now)
        display.on_input("hauteurTableau", size[1], now)
        io.settle(display, now + .2)
        assert {role: display.elements[role][0] for role in stable} == stable
        assert len({i for i, _ in display.elements.values()}) == len(display.elements)
    assert [value for port, value in io.events if port == "titre"] == ["SpeedWordGame"]
    assert sum(service == "clear" for service, _, _ in io.calls) == 1
    display.on_peer("exit", "Whiteboard", 6)
    io.peers = {"Whiteboard": "new-instance"}
    display.on_peer("ready", "Whiteboard", 7)
    io.settle(display, 7)
    assert [value for port, value in io.events if port == "titre"] == ["SpeedWordGame", "SpeedWordGame"]
    assert sum(service == "clear" for service, _, _ in io.calls) == 2
    assert not any(service == "addText" and args[0].casefold() == "speedwordgame"
                   for service, args, _ in io.calls)


def test_new_word_during_resize_waits_only_for_its_frame_and_text():
    agent, io = setup()
    io.settle(agent, .2)
    ids = {role: entry[0] for role, entry in agent.elements.items()}
    agent.on_input("largeurTableau", 900, 1)
    agent.on_input("hauteurTableau", 530, 1)
    next_round = dict(agent.state, roundId=new_id(), word="étoiles", revision=1, score=1, botHealth=9)
    agent.on_input("etatPartie", next_round, 1.2)
    agent.on_input("manche", next_round, 1.2)
    for _ in range(25):
        agent.tick(1.2)
        if len(io.events) == 2:
            break
        assert agent.pending[1] in {"word-rim", "word-card", "word-gold", "word"}
        io.reply(agent, 1.2)
    assert agent.size == (900, 530)
    assert io.events[-1] == ("affichagePret", {"gameId": next_round["gameId"], "roundId": next_round["roundId"]})
    assert agent.elements["score-count"][1][0] == "Joueur 0 - 0 Bot"
    assert agent.elements["word"][0] == ids["word"]
