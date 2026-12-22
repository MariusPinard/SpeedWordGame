"""Simulation non bloquante, pilotée par la boucle d'événements."""
from collections import deque
from random import uniform

from .difficulty import NORMAL_SPEED, PROFILES, VARIABILITY
from .protocol import AGENTS, identity, key


def completion_ms(word, difficulty, speed=NORMAL_SPEED, variability=VARIABILITY, draw=uniform):
    if not speed > 0 or not 0 <= variability < 1:
        raise ValueError("Vitesse ou variabilité du bot invalide")
    nominal, reaction = PROFILES[difficulty]
    typing_seconds = len(word) / (nominal * speed / NORMAL_SPEED)
    return max(1, round(1000 * (reaction + typing_seconds * draw(1 - variability, 1 + variability))))


class BotAgent:
    def __init__(self, io, params):
        self.io = io
        self.speed = params["caracteresParSeconde"]
        self.variability = params["variabilite"]
        completion_ms("test", "normal", self.speed, self.variability, lambda a, b: 1)
        self.active = None
        self.prepared = None
        self.unavailable = set()
        self.retired = deque(maxlen=256)

    def on_peer(self, event, name, now):
        if name not in AGENTS - {"BotAgent"}:
            return
        if event == "exit":
            self.unavailable.add(name)
            self.cancel()
            if self.prepared is not None:
                self.retired.append(self.prepared)
                self.prepared = None
        elif event == "ready":
            self.unavailable.discard(name)

    def cancel(self):
        if self.active is not None:
            self.retired.append(key(self.active[0]))
            self.active = None

    def on_input(self, port, message, now):
        phase = message["phase"]
        identity_key = key(message)
        if phase == "cancel":
            if self.active is not None and key(self.active[0]) == identity_key:
                self.cancel()
            self.retired.append(identity_key)
            if self.prepared == identity_key:
                self.prepared = None
            return
        if identity_key in self.retired:
            return
        if self.unavailable:
            self.retired.append(identity_key)
            return
        if self.active is not None and identity_key == key(self.active[0]):
            return
        if phase == "prepare":
            if self.prepared is not None and self.prepared != identity_key:
                self.retired.append(self.prepared)
            self.prepared = identity_key
            return
        if phase != "start" or (self.prepared is not None and self.prepared != identity_key):
            return
        self.cancel()
        self.prepared = None
        duration = completion_ms(message["word"], message["difficulty"], self.speed, self.variability)
        self.active = message, duration, now + duration / 1000

    def tick(self, now):
        if self.active is None or now < self.active[2]:
            return
        message, duration, _ = self.active
        self.cancel()
        self.io.emit("resultatAdversaire", {**identity(message), "completionMs": duration})
