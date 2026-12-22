"""Exécuter le test Tk avec SWG_TEST_GUI=1 sur un bureau de test."""
from concurrent.futures import Future
import os
import sys
from types import SimpleNamespace

import pytest

from speedwordgame.statistics import Summary
from speedwordgame.typing_logic import REQUIRED_PEERS, TypingAgent

pytestmark = pytest.mark.gui


def panel_logic():
    io = SimpleNamespace(peers=dict.fromkeys(REQUIRED_PEERS), emit=lambda *_: None)
    return TypingAgent(io, {"langue": "fr", "longueurMinMot": 4, "longueurMaxMot": 10})


def open_tk(tk):
    try:
        return tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Session graphique Tk indisponible : {error}")


def test_return_clears_and_preserves_focus():
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 sur un bureau pour exercer le widget Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame.input_panel import InputPanel

    ui = panel_logic()
    values = []
    root = open_tk(tk)
    try:
        runtime = SimpleNamespace(logic=ui, submit_local=lambda *args: values.append(args))
        panel = InputPanel(runtime, root, attach=False)
        root.update()
        panel.entry.focus_force()
        root.update()
        panel.entry.insert(0, "/start")
        panel.entry.event_generate("<Return>")
        assert values[-1][0] == "/start"
        assert panel.entry.get() == "" and root.focus_get() == panel.entry

        ui.started = 0
        ui.round = {"gameId": "game", "roundId": "round1", "word": "château"}
        panel.sync_round()
        panel.entry.insert(0, "cha")
        ui.round = dict(ui.round, roundId="round2")
        panel.sync_round()
        assert panel.entry.get() == ""
        assert root.focus_get() == panel.entry
        panel.entry.insert(0, "château")
        panel.entry.event_generate("<Return>")
        assert values[-1][0::2] == ("château", ("game", "round2"))
        assert panel.entry.get() == "" and root.focus_get() == panel.entry
    finally:
        root.destroy()


@pytest.mark.parametrize("selection", ["normal", "hard"])
def test_replay_selection_preserves_the_summary_and_ignores_duplicate_clicks(selection):
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 pour tester le bouton Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame.input_panel import InputPanel

    requests = []
    logic = panel_logic()
    logic.state = {"state": "PLAYING", "gameId": "first", "score": 5, "winner": "bot", "difficulty": "normal"}
    runtime = SimpleNamespace(logic=logic, submit_play=lambda level, now: requests.append(level))
    root = open_tk(tk)
    try:
        panel = InputPanel(runtime, root, attach=False)
        panel.sync()
        assert not panel.end.winfo_manager()

        logic.state["state"] = "GAME_OVER"
        logic.statistics.report = Summary("normal", 5, 10, 5, 3, 5, 6000)
        logic.record = Future()
        logic.record.set_result(7)
        panel.sync()
        root.update()
        assert panel.replay_button.winfo_ismapped()
        assert panel.replay_difficulty.get() == "normal" and panel.difficulty.get() == "easy"
        options = next(widget for widget in panel.end.winfo_children() if widget.winfo_class() == "TFrame")
        buttons = {widget["value"]: widget for widget in options.winfo_children()}
        assert [widget["text"] for widget in buttons.values()] == ["Facile", "Normal", "Difficile"]
        scoreboard = panel.outcome["text"], panel.statistics["text"]
        assert "Score 5" in scoreboard[0] and "Record Normal · 7" in scoreboard[1]
        buttons[selection].invoke()
        panel.sync()
        assert panel.replay_difficulty.get() == selection and requests == []
        assert (panel.outcome["text"], panel.statistics["text"]) == scoreboard
        panel.entry.insert(0, "ancienne saisie")
        panel.replay_button.focus_force()
        root.update()
        panel.replay_button.invoke()
        panel.replay_button.invoke()
        root.update()
        assert requests == [selection]
        assert panel.replay_button.instate(["disabled"])
        assert panel.entry.get() == ""

        logic.state = {"state": "PREPARATION", "gameId": "second"}
        panel.sync()
        assert not panel.end.winfo_manager()
        logic.state["state"] = "GAME_OVER"
        logic.state.update(score=5, winner="bot", difficulty="easy")
        panel.sync()
        assert not panel.replay_button.instate(["disabled"])
        assert panel.replay_difficulty.get() == "easy"
    finally:
        root.destroy()


def test_menu_countdown_keeps_tk_responsive_and_entry_has_no_live_help(monkeypatch):
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 pour tester le panneau Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame import input_panel

    logic = panel_logic()
    logic.state = {"state": "MENU", "gameId": None}
    now = [10.]
    monkeypatch.setattr(input_panel, "time", SimpleNamespace(monotonic=lambda: now[0]))
    submitted = []
    root = open_tk(tk)
    try:
        runtime = SimpleNamespace(logic=logic, submit_play=logic.play_from_panel,
                                  submit_local=lambda *args: submitted.append(args),
                                  step=lambda _: logic.tick(now[0]))
        panel = input_panel.InputPanel(runtime, root, attach=False)
        panel.difficulty.set("hard")
        panel.select_difficulty()
        panel.play_button.invoke()
        panel.play_button.invoke()
        assert logic.countdown_until == 13
        panel.sync()
        assert panel.hint["text"] == "3"
        assert [widget.winfo_class() for widget in panel.game.winfo_children()] == ["TLabel"]
        panel.entry.insert(0, "château")
        panel.submit()
        assert not submitted

        def update_clock():
            now[0] = 11

        root.after(0, update_clock)
        polls = iter(range(3))
        panel.run(lambda: panel.hint["text"] == "2" or next(polls, None) is None)
        assert now[0] == 11 and panel.hint["text"] == "2"
        assert logic.countdown_until == 13 and not submitted
        logic.countdown_until = None
        logic.round = {"gameId": "game", "roundId": "first", "word": "château"}
        logic.started = 14
        panel.sync()
        hint = panel.hint["text"]
        panel.entry.insert(0, "cx")
        panel.entry.delete(1)
        assert panel.entry.get() == "c" and panel.hint["text"] == hint and not submitted
        logic.round = dict(logic.round, roundId="second")
        panel.sync()
        assert not panel.entry.get()
    finally:
        root.destroy()


@pytest.mark.skipif(sys.platform != "win32", reason="Ancrage Win32")
def test_windows_anchor_creates_native_handle():
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 pour créer la fenêtre Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame.windows_anchor import WhiteboardAnchor

    root = open_tk(tk)
    try:
        anchor = WhiteboardAnchor(root)
        assert anchor.panel
        assert root.winfo_ismapped()
    finally:
        root.destroy()
