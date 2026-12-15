"""Exécuter le test Tk avec SWG_TEST_GUI=1 sur un bureau de test."""
import os
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.gui


def test_return_clears_and_preserves_focus():
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 sur un bureau pour exercer le widget Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame.input_panel import InputPanel

    class Input:
        round = None
        values = []

        def open_round(self):
            return self.round

        def submit_local(self, text, now, shown_round):
            self.values.append((text, now, shown_round))

    ui = Input()
    root = tk.Tk()
    try:
        panel = InputPanel(SimpleNamespace(logic=ui, submit_local=ui.submit_local), root, attach=False)
        root.update()
        panel.entry.focus_force()
        root.update()
        panel.entry.insert(0, "/start")
        panel.entry.event_generate("<Return>")
        assert ui.values[-1][0] == "/start"
        assert panel.entry.get() == "" and root.focus_get() == panel.entry

        ui.round = ("game", "round1")
        panel.sync_round()
        panel.entry.insert(0, "cha")
        ui.round = ("game", "round2")
        panel.sync_round()
        assert panel.entry.get() == ""
        assert root.focus_get() == panel.entry
        panel.entry.insert(0, "château")
        panel.entry.event_generate("<Return>")
        assert ui.values[-1][0::2] == ("château", ("game", "round2"))
        assert panel.entry.get() == "" and root.focus_get() == panel.entry
    finally:
        root.destroy()


def test_replay_button_visibility_duplicate_clicks_and_focus():
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 pour tester le bouton Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame.input_panel import InputPanel

    requests = []
    logic = SimpleNamespace(state={"state": "PLAYING", "gameId": "first"})
    runtime = SimpleNamespace(logic=logic, submit_replay=lambda game, now: requests.append(game))
    root = tk.Tk()
    try:
        panel = InputPanel(runtime, root, attach=False)
        panel.sync_replay()
        assert not panel.replay_button.winfo_manager()

        logic.state["state"] = "GAME_OVER"
        panel.sync_replay()
        root.update()
        assert panel.replay_button.winfo_ismapped()
        panel.entry.insert(0, "ancienne saisie")
        panel.replay_button.focus_force()
        root.update()
        panel.replay_button.invoke()
        panel.replay_button.invoke()
        root.update()
        assert requests == ["first"]
        assert panel.replay_button.instate(["disabled"])
        assert panel.entry.get() == "" and root.focus_get() == panel.entry

        logic.state = {"state": "PREPARATION", "gameId": "second"}
        panel.sync_replay()
        assert not panel.replay_button.winfo_manager()
        logic.state["state"] = "GAME_OVER"
        panel.sync_replay()
        assert not panel.replay_button.instate(["disabled"])
    finally:
        root.destroy()


@pytest.mark.skipif(sys.platform != "win32", reason="Ancrage Win32")
def test_windows_anchor_creates_native_handle():
    if os.getenv("SWG_TEST_GUI") != "1":
        pytest.skip("Définir SWG_TEST_GUI=1 pour créer la fenêtre Tk")
    tk = pytest.importorskip("tkinter")
    from speedwordgame.windows_anchor import WhiteboardAnchor

    root = tk.Tk()
    try:
        anchor = WhiteboardAnchor(root)
        assert anchor.panel
        assert not root.winfo_ismapped()
    finally:
        root.destroy()
