"""Préparation, origine monotone et saisie du joueur."""
from unicodedata import normalize

from .difficulty import DEFAULT_LEVEL
from .protocol import ACTIVE_STATES, identity, key, new_id
from .word_generator import WordGenerator

HELP = "/start, /restart, /easy, /normal, /hard, /help. Tapez le mot seul, puis Entrée."
LEVEL = {"facile": "easy", "normal": "normal", "difficile": "hard"}


class TypingAgent:
    def __init__(self, io, params):
        self.io = io
        self.words = WordGenerator(params["longueurMinMot"], params["longueurMaxMot"], params["langue"])
        self.difficulty = DEFAULT_LEVEL
        self.state = None
        self.round = None
        self.started = None
        self.finished = False
        self.pending = {}
        self.word_game = None

    def on_peer(self, event, name, now):
        if event == "exit" and name in {"GameManager", "DisplayAgent", "BotAgent", "Whiteboard"}:
            self.cancel()
            self.pending.clear()
            if name == "GameManager":
                self.state = None

    def cancel(self):
        if self.round is not None:
            self.io.emit("manche", {**self.round, "phase": "cancel"})
        self.round = self.started = None
        self.finished = False

    def on_input(self, port, message, now):
        if port == "etatPartie":
            if self.state is not None and message["revision"] <= self.state["revision"]:
                return
            self.state = message
            active = message["state"] in ACTIVE_STATES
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
                self.finish("timeout", None)
        elif port == "texteChat":
            self.chat(message, now)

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

    def finish(self, status, elapsed):
        self.finished = True
        self.io.emit("resultatJoueur", {**identity(self.round), "status": status, "elapsedMs": elapsed})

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
            self.finish("correct", int((now - self.started) * 1000))
        elif answer not in self.words.used:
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
        self.io.emit("commande", dict(
            commandId=new_id(), action=name[1:], difficulty=self.difficulty,
            targetGameId=self.state["gameId"] if self.state else None,
        ))
