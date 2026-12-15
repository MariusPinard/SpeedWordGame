from speedwordgame.display_logic import DisplayAgent
from speedwordgame.medieval_scene import CASTLE, health_color, scene, text_width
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
        agent.on_reply("Whiteboard", "board-instance", expected, args, token or sent_token, now)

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
        assert texts["header"][0] == "Manche 8    Score : 0    Facile"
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
