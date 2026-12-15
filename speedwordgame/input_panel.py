"""Petit panneau de saisie local appartenant au processus TypingAgent."""
import sys
import time
import tkinter as tk
from tkinter import ttk


class InputPanel:
    def __init__(self, runtime, root, attach=True):
        self.runtime = runtime
        self.root = root
        self.round = None
        self.replay_pending_until = None
        self.root.title("SpeedWordGame – Saisie")
        self.root.resizable(False, False)
        content = ttk.Frame(root, padding=10)
        content.pack(fill="both", expand=True)
        self.hint = ttk.Label(content, text="Tapez /start, puis Entrée")
        self.hint.pack(anchor="w", pady=(0, 5))
        self.entry = ttk.Entry(content, width=29, font=("TkDefaultFont", 13))
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", self.submit)
        self.entry.bind("<KP_Enter>", self.submit)
        ttk.Style(root).configure("Replay.TButton", padding=(12, 8))
        self.replay_button = ttk.Button(content, text="Rejouer", command=self.replay, style="Replay.TButton")
        self.anchor = None
        if attach and sys.platform == "win32":
            from .windows_anchor import WhiteboardAnchor
            self.anchor = WhiteboardAnchor(root)
        self.entry.focus_set()

    def submit(self, event=None):
        now = time.monotonic()
        text = self.entry.get()
        self.entry.delete(0, tk.END)
        self.runtime.submit_local(text, now, self.round)
        return "break"

    def replay(self):
        state = self.runtime.logic.state
        if not state or state["state"] != "GAME_OVER" or self.replay_pending_until is not None:
            return
        now = time.monotonic()
        self.replay_pending_until = now + 3
        self.replay_button.state(["disabled"])
        self.entry.delete(0, tk.END)
        self.entry.focus_set()
        self.runtime.submit_replay(state["gameId"], now)

    def sync_replay(self):
        state = self.runtime.logic.state
        if not state or state["state"] != "GAME_OVER":
            self.replay_pending_until = None
            if self.replay_button.winfo_manager():
                self.replay_button.pack_forget()
            return
        if not self.replay_button.winfo_manager():
            self.replay_button.pack(fill="x", pady=(8, 0))
        if self.replay_pending_until is not None and time.monotonic() >= self.replay_pending_until:
            self.replay_pending_until = None
        if self.replay_pending_until is None and self.replay_button.instate(["disabled"]):
            self.replay_button.state(["!disabled"])

    def sync_round(self):
        new_round = self.runtime.logic.open_round()
        if new_round == self.round:
            return
        self.round = new_round
        # Une commande en cours de saisie reste utilisable pendant l'intermanche.
        if not self.entry.get().lstrip().startswith("/"):
            self.entry.delete(0, tk.END)
        if new_round is None:
            self.hint.configure(text="Attente · /restart pour recommencer")
        else:
            self.hint.configure(text="Mot seul, puis Entrée")
            self.entry.focus_set()

    def run(self, should_stop):
        failure = None
        next_anchor = 0

        def poll():
            nonlocal failure, next_anchor
            try:
                if should_stop():
                    self.root.quit()
                    return
                for _ in range(128):
                    if not self.runtime.step(0):
                        break
                self.sync_round()
                self.sync_replay()
                now = time.monotonic()
                if self.anchor is not None and now >= next_anchor:
                    if self.anchor.update():
                        self.entry.focus_force()
                    next_anchor = now + 0.1
                self.root.after(12, poll)
            except Exception as error:
                failure = error
                self.root.quit()

        self.root.protocol("WM_DELETE_WINDOW", self.root.quit)
        self.root.after(0, poll)
        self.root.mainloop()
        if failure is not None:
            raise failure


def run_input_panel(runtime, should_stop):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise RuntimeError("Impossible d'ouvrir la saisie Tk. Vérifiez le bureau ou utilisez --headless.") from error
    try:
        InputPanel(runtime, root).run(should_stop)
    finally:
        root.destroy()
