"""Machine à états et arbitrage, indépendants du transport."""
from .protocol import ACTIVE_STATES, key, new_id

PARTICIPANTS = {"Whiteboard", "TypingAgent", "BotAgent", "DisplayAgent"}


class GameManager:
    def __init__(self, io, params):
        self.io = io
        self.health = params["vieMaximale"]
        self.delay = params["delaiEntreManchesMs"] / 1000
        if self.health <= 0 or self.delay < 0:
            raise ValueError("Paramètres GameManager invalides")
        self.revision = -1
        self.commands = set()
        self.reset()

    def reset(self):
        self.state = "MENU"
        self.game = self.round = self.difficulty = self.winner = None
        self.player_health = self.bot_health = self.health
        self.score = 0
        self.deadline = None
        self.results = {}

    def snapshot(self):
        return dict(
            revision=self.revision, state=self.state, gameId=self.game, roundId=self.round,
            difficulty=self.difficulty, maxHealth=self.health, playerHealth=self.player_health,
            botHealth=self.bot_health, score=self.score, winner=self.winner,
        )

    def publish(self):
        self.revision += 1
        self.io.emit("etatPartie", self.snapshot())

    def on_peer(self, event, name, now):
        if name not in PARTICIPANTS:
            return
        if event == "exit" and self.game is not None:
            self.reset()
            self.publish()
        elif event == "ready":
            self.io.emit("etatPartie", self.snapshot())

    def start_round(self, now):
        self.round = new_id()
        self.results = {}
        self.winner = None
        self.state = "PREPARATION"
        self.deadline = now + 30
        self.publish()
        self.io.emit("nouvelleManche", dict(gameId=self.game, roundId=self.round, difficulty=self.difficulty))

    def on_input(self, port, message, now):
        if port == "commande":
            self.command(message, now)
        elif port in {"resultatJoueur", "resultatAdversaire"}:
            self.result(port, message, now)

    def command(self, message, now):
        command_id = message["commandId"]
        if not PARTICIPANTS <= self.io.peers.keys() or message["targetGameId"] != self.game:
            return
        if command_id in self.commands:
            return
        if message["action"] == "start" and self.state not in {"MENU", "GAME_OVER"}:
            return
        self.commands.add(command_id)
        self.reset()
        self.game = new_id()
        self.difficulty = message["difficulty"]
        self.start_round(now)

    def result(self, port, message, now):
        if self.state not in ACTIVE_STATES or key(message) != (self.game, self.round):
            return
        if now >= self.deadline:
            self.tick(now)
            return
        if port in self.results:
            return
        self.results[port] = message
        if len(self.results) == 1:
            self.state = "PLAYING"
            self.publish()
            return
        player = self.results["resultatJoueur"]
        bot_ms = self.results["resultatAdversaire"]["completionMs"]
        if player["status"] == "correct" and player["elapsedMs"] < bot_ms:
            self.winner = "player"
            self.bot_health -= 1
            self.score += 1
        else:
            self.winner = "bot"
            self.player_health -= 1
        self.state = "ROUND_RESULT" if self.player_health and self.bot_health else "GAME_OVER"
        self.deadline = now + self.delay if self.state == "ROUND_RESULT" else None
        self.publish()

    def tick(self, now):
        if self.deadline is None or now < self.deadline:
            return
        if self.state == "ROUND_RESULT":
            self.start_round(now)
        else:
            self.reset()
            self.publish()
