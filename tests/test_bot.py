from random import Random
from types import SimpleNamespace

from speedwordgame.bot_logic import BotAgent, completion_ms
from speedwordgame.protocol import new_id


def test_difficulty():
    durations = [completion_ms("château", x, variability=0, draw=Random(17).uniform)
                 for x in ("easy", "normal", "hard")]
    assert durations == [8364, 5089, 2833]
    assert durations[0] > durations[1] > durations[2]


def test_reaction_is_fixed_and_variation_only_affects_typing():
    for level, reaction, speed in (("easy", 2, 1.1), ("normal", 1.2, 1.8), ("hard", .5, 3)):
        factor = Random(23).uniform(.9, 1.1)
        actual = completion_ms("tour", level, draw=Random(23).uniform)
        assert actual == round((reaction + 4 / speed * factor) * 1000)
        assert actual > reaction * 1000
    assert completion_ms("tour", "normal", speed=3.6, variability=0) == 2311


def test_simulation_waits_and_can_be_cancelled():
    events = []
    bot = BotAgent(SimpleNamespace(emit=lambda port, m: events.append(m)),
                   {"caracteresParSeconde": 1.8, "variabilite": 0})
    m = dict(gameId=new_id(), roundId=new_id(), phase="prepare", word="test", difficulty="normal")
    bot.on_input("manche", m, 1)
    bot.tick(10)
    assert not events
    bot.on_input("manche", dict(m, phase="start"), 10)
    bot.tick(10.99)
    assert not events
    bot.on_input("manche", dict(m, phase="cancel"), 10.99)
    bot.tick(12)
    assert not events
    m = dict(m, phase="start", roundId=new_id())
    bot.on_input("manche", m, 12)
    bot.tick(15.421)
    assert not events
    bot.tick(15.422)
    bot.on_input("manche", m, 14)
    bot.tick(20)
    assert [r["completionMs"] for r in events] == [3422]
