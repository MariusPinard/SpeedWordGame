from types import SimpleNamespace

from speedwordgame.protocol import identity, new_id
from speedwordgame.typing_logic import TypingAgent
from speedwordgame.word_generator import WordGenerator


def test_french_words():
    generator = WordGenerator(5, 6)
    first, second = generator.choose(), generator.choose()
    assert first != second
    assert all(5 <= len(w) <= 6 and w.isalpha() for w in (first, second))


def build():
    events = []
    agent = TypingAgent(SimpleNamespace(emit=lambda port, m: events.append((port, m)), tell=lambda _: None),
                        {"longueurMinMot": 4, "longueurMaxMot": 10, "langue": "fr"})
    message = dict(gameId=new_id(), roundId=new_id(), difficulty="normal")
    agent.on_input("nouvelleManche", message, 0)
    assert not events
    agent.on_input("etatPartie", dict(message, state="PREPARATION", revision=1), 0.1)
    assert events[-1][1]["phase"] == "prepare"
    return agent, message, events


def test_no_early_answer_then_wrong_and_correct():
    agent, message, events = build()
    assert agent.difficulty == "easy"
    word = agent.round["word"]
    agent.chat(word, 9)
    assert len(events) == 1
    agent.on_input("affichagePret", identity(message), 10)
    assert events[-1][1]["phase"] == "start"
    assert "code" not in events[-1][1]
    agent.submit_local(word, 10.1, ("autre-partie", "ancienne-manche"))
    assert len(events) == 2
    agent.chat("incorrect", 10.2)
    assert events[-1][0] == "retourSaisie"
    agent.submit_local(word, 10.5, agent.open_round())
    assert events[-1][0] == "resultatJoueur" and events[-1][1]["elapsedMs"] == 500
    agent.chat(word, 14)
    assert len(events) == 4


def test_bot_ends_window_and_retires_round():
    agent, message, events = build()
    agent.on_input("affichagePret", message, 1)
    agent.on_input("resultatAdversaire", dict(message, completionMs=1000), 5)
    assert agent.open_round() is None
    agent.chat(agent.round["word"], 5.1)
    assert len(events) == 2
    agent.on_input("etatPartie", dict(message, state="ROUND_RESULT", revision=2), 6)
    assert events[-1][1]["phase"] == "cancel"


def test_unique_words_old_entry_and_restart():
    agent, first, events = build()
    previous_word = first_word = agent.round["word"]
    for revision in range(2, 20):
        next_round = dict(first, roundId=new_id())
        agent.on_input("etatPartie", dict(next_round, state="PREPARATION", revision=revision), revision)
        agent.on_input("nouvelleManche", next_round, revision)
        agent.on_input("affichagePret", next_round, revision + 0.1)
        assert agent.round["word"] != previous_word
        count = len(events)
        agent.chat(previous_word, revision + 0.2)
        assert len(events) == count
        previous_word = agent.round["word"]
    assert len(agent.words.used) == 19 and first_word in agent.words.used

    agent.submit_local("/easy", 21, None)
    agent.submit_local("/restart", 22, None)
    assert events[-2][1]["action"] == "restart" and events[-2][1]["difficulty"] == "easy"
    assert events[-1][1]["phase"] == "cancel"
    restarted = dict(first, gameId=new_id(), roundId=new_id())
    agent.on_input("etatPartie", dict(restarted, state="PREPARATION", revision=20), 23)
    agent.on_input("nouvelleManche", restarted, 23)
    assert len(agent.words.used) == 1 and agent.started is None


def test_dictionnaire_epuise_ne_rejoue_pas_un_mot(tmp_path):
    source = tmp_path / "mots.txt"
    source.write_text("arbre", encoding="utf-8")
    generator = WordGenerator(path=source)
    assert generator.choose() == "arbre"
    assert generator.choose() is None
    generator.reset()
    assert generator.choose() == "arbre"


def test_complete_submission_normalizes_pasted_accent_and_trims_spaces():
    agent, message, events = build()
    agent.round["word"] = "château"
    agent.on_input("affichagePret", message, 1)
    agent.submit_local("château", 2, ("stale", "round"))
    assert len(events) == 2
    agent.submit_local(" cha\u0302teau ", 2, agent.open_round())
    assert events[-1] == ("resultatJoueur", {**identity(message), "status": "correct", "elapsedMs": 1000})
