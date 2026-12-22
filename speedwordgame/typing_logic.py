"""Préparation, origine monotone et saisie du joueur."""
from collections import deque
import logging
from unicodedata import normalize

from .countdown import COUNTDOWN_SECONDS, GO_SECONDS, remaining_label
from .difficulty import DEFAULT_LEVEL
from .protocol import ACTIVE_STATES, AGENTS, identity, key, new_id
from .statistics import GameStatistics
from .word_generator import WordGenerator

HELP = "/start, /restart, /easy, /normal, /hard, /help. Tapez le mot seul, puis Entrée."
LEVEL = {"facile": "easy", "normal": "normal", "difficile": "hard"}
REQUIRED_PEERS = AGENTS - {"TypingAgent"}


class TypingAgent:
    def __init__(self, io, params, save_record=None):
        self.io = io
        self.words = WordGenerator(params["longueurMinMot"], params["longueurMaxMot"], params["langue"])
        self.difficulty = DEFAULT_LEVEL
        self.state = None
        self.round = None
        self.started = None
        self.countdown_until = None
        self.go_until = None
        self.finished = False
        self.pending = {}
        self.word_game = None
        self.menu_pending_until = None
        self.abandoned = deque(maxlen=32)
        self.interruption = None
        self.statistics = GameStatistics()
        self.save_record = save_record
        self.record = None

    def missing_peers(self):
        return REQUIRED_PEERS - self.io.peers.keys()

    def panel_mode(self):
        if self.missing_peers() or self.state is None or self.state["gameId"] in self.abandoned:
            return "MENU"
        if self.state["state"] == "MENU" and self.countdown_until is None and self.go_until is None:
            return "MENU"
        return "GAME_OVER" if self.state["state"] == "GAME_OVER" else "GAME"

    def can_play(self, now):
        return (not self.missing_peers() and self.state is not None
                and self.state["gameId"] not in self.abandoned
                and self.panel_mode() != "GAME"
                and (self.menu_pending_until is None or now >= self.menu_pending_until))

    def play_from_panel(self, difficulty, now):
        if difficulty not in LEVEL.values() or not self.can_play(now):
            return
        self.difficulty = difficulty
        if self.panel_mode() == "GAME_OVER":
            self.menu_pending_until = now + 3
            self.replay(self.state["gameId"], now)
        else:
            self.countdown_until = now + COUNTDOWN_SECONDS

    def on_peer(self, event, name, now):
        if event == "exit" and name in REQUIRED_PEERS:
            self.menu_pending_until = None
            self.countdown_until = self.go_until = None
            if self.state and self.state["gameId"] is not None and self.state["gameId"] not in self.abandoned:
                self.abandoned.append(self.state["gameId"])
                self.interruption = f"Partie interrompue · {name} s’est déconnecté"
                logging.info("Partie interrompue : %s est indisponible", name)
            self.cancel()
            self.pending.clear()
            self.statistics.abandon()
            self.record = None
            if name == "GameManager":
                self.state = None

    def cancel(self):
        if self.round is not None:
            self.io.emit("manche", {**self.round, "phase": "cancel"})
        self.round = self.started = self.go_until = None
        self.finished = False

    def on_input(self, port, message, now):
        if port in {"etatPartie", "nouvelleManche"} and message["gameId"] in self.abandoned:
            return
        if port == "etatPartie":
            if self.state is not None and message["revision"] <= self.state["revision"]:
                return
            if self.state is None or message["gameId"] != self.state["gameId"]:
                self.record = None
            if self.state is None or key(message) != key(self.state) or message["state"] != self.state["state"]:
                self.menu_pending_until = None
            self.state = message
            if message["state"] != "MENU":
                self.countdown_until = None
            report = self.statistics.observe(message)
            if report is not None and self.save_record is not None:
                self.record = self.save_record(report.difficulty, report.score)
            active = message["state"] in ACTIVE_STATES
            if active:
                self.interruption = None
            if self.round is not None and (not active or key(message) != key(self.round)):
                self.cancel()
            waiting = self.pending.pop(key(message), None)
            if active and waiting is not None:
                self.prepare(waiting)
        elif port == "nouvelleManche":
            if self.state and self.state["state"] in ACTIVE_STATES and key(message) == key(self.state):
                self.prepare(message)
            else:
                self.pending[key(message)] = message
                if len(self.pending) > 8:
                    self.pending.pop(next(iter(self.pending)))
        elif port == "affichagePret":
            if self.matches(message) and self.started is None:
                self.started = now
                self.io.emit("manche", {**self.round, "phase": "start"})
        elif port == "resultatAdversaire":
            if self.matches(message) and self.started is not None and not self.finished:
                self.finished = True
        elif port == "texteChat":
            self.chat(message, now)

    def tick(self, now):
        if self.go_until is not None and now >= self.go_until:
            self.go_until = None
        if self.countdown_until is not None and now >= self.countdown_until:
            self.countdown_until = None
            if self.state and self.state["state"] == "MENU" and not self.missing_peers():
                self.chat("/start", now)
                self.go_until = now + GO_SECONDS
                self.menu_pending_until = now + 3

    def round_status(self, now):
        if self.countdown_until is not None:
            return remaining_label(self.countdown_until, now)
        if self.finished:
            return "Résultat en attente…"
        if self.go_until is not None:
            return "GO !"
        if self.started is not None:
            return "Mot seul, puis Entrée"
        return "Préparation de la manche…"

    def prepare(self, message):
        if self.round is not None and key(message) == key(self.round):
            return
        if message["gameId"] != self.word_game:
            self.word_game = message["gameId"]
            self.words.reset()
        word = self.words.choose()
        if word is None:
            self.io.tell("Dictionnaire épuisé. Utilisez /restart pour recommencer.")
            return
        self.round = {**identity(message), "difficulty": message["difficulty"],
                      "word": word, "phase": "prepare"}
        self.io.emit("manche", self.round)

    def matches(self, message):
        return self.round is not None and key(message) == key(self.round)

    def open_round(self):
        if self.started is not None and not self.finished:
            return key(self.round)
        return None

    def submit_local(self, text, now, shown_round):
        if text.lstrip().startswith("/") or shown_round == self.open_round():
            self.chat(text, now)

    def replay(self, game_id, now):
        if self.state and self.state["state"] == "GAME_OVER" and self.state["gameId"] == game_id:
            self.chat("/restart", now)

    def chat(self, text, now):
        answer = normalize("NFC", text.strip())
        if not answer:
            return
        if answer.startswith("/"):
            self.command(answer.split())
            return
        if self.started is None or now < self.started or self.finished:
            return
        if answer == self.round["word"]:
            elapsed = int((now - self.started) * 1000)
            self.statistics.attempt(key(self.round), elapsed)
            self.finished = True
            self.io.emit("resultatJoueur", {**identity(self.round), "status": "correct", "elapsedMs": elapsed})
        elif answer not in self.words.used:
            self.statistics.attempt(key(self.round))
            self.io.emit("retourSaisie", {**identity(self.round), "code": "incorrect"})

    def command(self, parts):
        name = parts[0].lower()
        if name in {"/easy", "/normal", "/hard"} and len(parts) == 1:
            self.difficulty = name[1:]
            self.io.tell(f"Difficulté pour la prochaine partie : {self.difficulty}.")
            return
        if name == "/help" and len(parts) == 1:
            self.io.tell(HELP)
            return
        if name in {"/jouer", "/recommencer"} and len(parts) == 2 and parts[1] in LEVEL:
            self.difficulty = LEVEL[parts[1]]
            name = "/start" if name == "/jouer" else "/restart"
        elif len(parts) != 1 or name not in {"/start", "/restart"}:
            return
        self.countdown_until = self.go_until = None
        self.io.emit("commande", dict(
            commandId=new_id(), action=name[1:], difficulty=self.difficulty,
            targetGameId=self.state["gameId"] if self.state else None,
        ))
        if name == "/restart" and self.state and self.state["state"] in ACTIVE_STATES | {"ROUND_RESULT"}:
            self.abandoned.append(self.state["gameId"])
            self.statistics.abandon()
            self.pending.clear()
            self.cancel()
