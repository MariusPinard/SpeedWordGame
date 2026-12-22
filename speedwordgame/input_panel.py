"""Petit panneau de saisie local appartenant au processus TypingAgent."""
import sys
import time
import tkinter as tk
from tkinter import ttk

from .difficulty import LABELS


class InputPanel:
    def __init__(self, runtime, root, attach=True):
        self.runtime = runtime
        self.root = root
        self.round = None
        self.mode = None
        self.replay_game = None
        self.root.title("SpeedWordGame")
        self.root.resizable(False, False)
        content = ttk.Frame(root, padding=10)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="SpeedWordGame", font=("TkDefaultFont", 18, "bold")).pack(anchor="w")
        self.connection = ttk.Label(content, wraplength=320)
        self.connection.pack(anchor="w", pady=(2, 8))
        self.menu = ttk.Frame(content)
        self.difficulty = tk.StringVar(root, runtime.logic.difficulty)
        self.difficulty_options(self.menu, self.difficulty, self.select_difficulty)
        self.play_button = ttk.Button(self.menu, text="Jouer", command=lambda: self.play(self.difficulty.get()))
        self.play_button.pack(fill="x", pady=(6, 0))
        self.game = ttk.Frame(content)
        self.hint = ttk.Label(self.game, text="Préparation de la manche…")
        self.hint.pack(anchor="w")
        self.end = ttk.Frame(content)
        self.outcome = ttk.Label(self.end)
        self.outcome.pack(anchor="w")
        self.statistics = ttk.Label(self.end, justify="left", wraplength=320)
        self.statistics.pack(anchor="w", pady=(4, 0))
        ttk.Label(self.end, text="Difficulté de la prochaine partie").pack(anchor="w", pady=(8, 0))
        self.replay_difficulty = tk.StringVar(root)
        self.difficulty_options(self.end, self.replay_difficulty)
        self.replay_button = ttk.Button(self.end, text="Rejouer",
                                        command=lambda: self.play(self.replay_difficulty.get()))
        self.replay_button.pack(fill="x", pady=(6, 0))
        self.entry = ttk.Entry(content, width=34, font=("TkDefaultFont", 13))
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", self.submit)
        self.entry.bind("<KP_Enter>", self.submit)
        self.instructions = ttk.Label(content, wraplength=320)
        self.instructions.pack(anchor="w", pady=(4, 0))
        self.anchor = None
        if attach and sys.platform == "win32":
            from .windows_anchor import WhiteboardAnchor
            self.anchor = WhiteboardAnchor(root)
        self.entry.focus_set()
        self.sync()

    def submit(self, event=None):
        now = time.monotonic()
        text = self.entry.get()
        self.entry.delete(0, tk.END)
        if self.round is not None or text.lstrip().startswith("/"):
            self.runtime.submit_local(text, now, self.round)
        return "break"

    def difficulty_options(self, parent, selected, command=None):
        options = ttk.Frame(parent)
        options.pack(anchor="w")
        for value, label in LABELS.items():
            ttk.Radiobutton(options, text=label, value=value, variable=selected,
                            command=command).pack(side="left")

    def play(self, difficulty):
        now = time.monotonic()
        if not self.runtime.logic.can_play(now):
            return
        for button in (self.play_button, self.replay_button):
            button.state(["disabled"])
        self.entry.delete(0, tk.END)
        self.runtime.submit_play(difficulty, now)

    def select_difficulty(self):
        self.runtime.logic.difficulty = self.difficulty.get()

    def sync(self):
        logic = self.runtime.logic
        now = time.monotonic()
        if self.difficulty.get() != logic.difficulty:
            self.difficulty.set(logic.difficulty)
        mode = logic.panel_mode()
        if mode != self.mode:
            for frame in (self.menu, self.game, self.end):
                frame.pack_forget()
            {"MENU": self.menu, "GAME": self.game, "GAME_OVER": self.end}[mode].pack(
                before=self.entry, fill="x", pady=(0, 8))
            self.mode = mode
        missing = logic.missing_peers()
        if missing:
            status = "En attente de connexion · " + ", ".join(sorted(missing))
        elif logic.state is None or (mode == "MENU" and logic.state["state"] != "MENU"):
            status = "Synchronisation avec GameManager…"
        else:
            status = "Tous les agents sont connectés"
        self.connection.configure(text=status)
        button_state = "!disabled" if logic.can_play(now) else "disabled"
        for button in (self.play_button, self.replay_button):
            button.state([button_state])
        instructions = "Commandes disponibles · /help"
        if mode == "MENU":
            instructions = logic.interruption or "Choisissez une difficulté, puis validez chaque mot avec Entrée."
        self.instructions.configure(text=instructions)
        if mode == "GAME_OVER":
            state = logic.state
            if self.replay_game != state["gameId"]:
                self.replay_game = state["gameId"]
                self.replay_difficulty.set(state["difficulty"])
            result = "Victoire !" if state["winner"] == "player" else "Défaite"
            self.outcome.configure(text=f"{result} · Score {state['score']}")
            self.sync_statistics()
        self.sync_round()
        self.hint.configure(text=logic.round_status(now))

    def sync_statistics(self):
        logic = self.runtime.logic
        report = logic.statistics.report
        if report is None:
            self.statistics.configure(text="")
            return
        precision = f"{report.accuracy:.1%}" if report.accuracy is not None else "—"
        average = f"{report.average_ms / 1000:.2f} s" if report.average_ms is not None else "—"
        lines = [
            f"Manches gagnées {report.won} · perdues {report.lost}",
            f"Tentatives erronées {report.incorrect}",
            f"Temps moyen des réponses correctes {average}",
            f"Précision des réponses {precision}",
        ]
        if logic.record is not None:
            if logic.record.done():
                score = logic.record.result()
                lines.append(f"Record {LABELS[report.difficulty]} · {score}"
                             if score is not None else "Record indisponible")
            else:
                lines.append("Enregistrement du record…")
        self.statistics.configure(text="\n".join(lines))

    def sync_round(self):
        open_round = self.runtime.logic.open_round()
        if open_round == self.round:
            return
        self.round = open_round
        # Une commande en cours de saisie reste utilisable pendant l'intermanche.
        if not self.entry.get().lstrip().startswith("/"):
            self.entry.delete(0, tk.END)
        if open_round is not None:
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
                self.sync()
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
