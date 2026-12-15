"""Réconcilie la scène avec les réponses asynchrones de Whiteboard."""
from collections import OrderedDict
import logging

from . import medieval_scene
from .protocol import ACTIVE_STATES, identity, key, new_id


class DisplayAgent:
    def __init__(self, io, params):
        self.io = io
        self.state = None
        self.rounds = OrderedDict()
        self.feedback = None
        self.width = self.height = 0
        self.size_at = 0
        self.size = (0, 0)
        self.elements = {}
        self.pending = None
        self.ready = None
        self.failed = False
        self.needs_clear = True
        self.replace_text = False
        self.round_number = 0
        self.last_winner = None

    def on_peer(self, event, name, now):
        if event == "exit" and name == "GameManager":
            self.state = self.feedback = self.ready = None
            self.rounds.clear()
            self.round_number = 0
            self.last_winner = None
        if event == "ready" and name == "Whiteboard":
            self.elements.clear()
            self.pending = self.ready = None
            self.failed = False
            self.needs_clear = True
            self.replace_text = False
            self.width = self.height = self.size_at = 0
            self.size = (0, 0)
            self.io.emit("titre", "SpeedWordGame")
            self.io.emit("couleurFond", medieval_scene.SKY)
            self.io.emit("etiquettesVisibles", False)
        if event == "exit" and name == "Whiteboard":
            self.pending = None

    def on_input(self, port, message, now):
        if port == "etatPartie":
            if self.state is not None and message["revision"] <= self.state["revision"]:
                return
            if self.state is None or message["gameId"] != self.state["gameId"]:
                self.round_number = 0
                self.last_winner = None
            if message["state"] in ACTIVE_STATES and (
                self.state is None or key(message) != key(self.state)
            ):
                self.round_number += 1
            if message["state"] == "ROUND_RESULT":
                self.last_winner = message["winner"]
            self.state = message
        elif port == "manche":
            if message["phase"] in {"prepare", "show"}:
                self.rounds[key(message)] = message
                if len(self.rounds) > 8:
                    self.rounds.popitem(last=False)
            elif message["phase"] == "cancel":
                self.rounds.pop(key(message), None)
        elif port == "retourSaisie":
            self.feedback = message
        elif port in {"largeurTableau", "hauteurTableau"} and message > 0:
            if port == "largeurTableau":
                self.width = message
            else:
                self.height = message
            self.size_at = now + .18

    def current_round(self):
        if self.state and self.state["state"] in ACTIVE_STATES:
            return self.rounds.get(key(self.state))
        return None

    def scene(self):
        current = self.current_round()
        incorrect = current and self.feedback and key(self.feedback) == key(current)
        return medieval_scene.scene(
            *self.size, self.state or {}, current["word"] if current else None,
            incorrect, self.round_number, self.last_winner,
        )

    def fail(self, reason):
        logging.error("Scène Whiteboard suspendue : %s. Relancer DisplayAgent dans une scène dédiée.", reason)
        self.failed = True
        self.pending = None

    def send(self, service, args, reply, role, value, now):
        token = new_id()
        if self.io.call(service, args, token):
            self.pending = (reply, role, value, token, now + 3)
        else:
            self.fail(f"appel {service} non transmis")

    def change(self, role, value, now):
        element_id, previous = self.elements[role]
        is_text = len(value) == 4
        if is_text and self.replace_text:
            self.send("remove", (element_id,), "actionResult", role, None, now)
            return
        if previous[1:3] != value[1:3]:
            self.send("moveTo", (element_id, *value[1:3]), "actionResult", role,
                      (previous[0], *value[1:3], *previous[3:]), now)
            return
        properties = ((0, "text"), (3, "color")) if is_text else (
            (3, "width"), (4, "height"), (5, "fill"), (6, "stroke"), (7, "strokewidth"),
        )
        for index, name in properties:
            if previous[index] != value[index]:
                desired = value[index]
                service = "setStringProperty" if isinstance(desired, str) else "setDoubleProperty"
                applied = (*previous[:index], desired, *previous[index + 1:])
                self.send(service, (element_id, name, desired), "actionResult", role, applied, now)
                return

    def tick(self, now):
        if "Whiteboard" not in self.io.peers or self.failed:
            return
        if self.pending is not None:
            if now < self.pending[-1]:
                return
            if self.pending[0] != "getWhiteboardSizeResult":
                self.fail(f"réponse {self.pending[0]} absente")
                return
            self.pending = None
        if self.needs_clear:
            if not self.io.call("clear", (), new_id()):
                self.fail("appel clear non transmis")
                return
            self.needs_clear = False
            if not (self.width and self.height):
                token = new_id()
                if self.io.call("getWhiteboardSize", (), token):
                    self.pending = ("getWhiteboardSizeResult", None, None, token, now + .7)
                    return
        if now >= self.size_at:
            self.size = self.width, self.height
        text, shapes = self.scene()
        desired = {**shapes, **text}
        for role, (element_id, _) in self.elements.items():
            if role not in desired:
                self.send("remove", (element_id,), "actionResult", role, None, now)
                return
        for role, value in desired.items():
            existing = self.elements.get(role)
            if existing is None:
                service = "addText" if role in text else "addShape"
                self.send(service, value, "elementCreated", role, value, now)
                return
            if existing[1] != value:
                self.change(role, value, now)
                return
        current = self.current_round()
        if current and self.ready != key(current):
            self.ready = key(current)
            self.io.emit("affichagePret", identity(current))

    def on_reply(self, name, uuid, service, args, token, now):
        if name != "Whiteboard" or uuid != self.io.peers.get(name) or self.pending is None:
            return
        expected, role, value, sent_token, deadline = self.pending
        if service != expected or (token and token != sent_token):
            return
        if service == "getWhiteboardSizeResult":
            self.pending = None
            if now < deadline and len(args) == 2 and all(type(n) is int and n > 0 for n in args):
                self.width = self.width or args[0]
                self.height = self.height or args[1]
            return
        if now >= deadline:
            self.fail(f"réponse tardive à {expected}")
            return
        self.pending = None
        if service == "elementCreated":
            if (len(args) != 1 or type(args[0]) is not int or args[0] < 0
                    or any(args[0] == element_id for element_id, _ in self.elements.values())):
                self.fail("identifiant graphique invalide ou dupliqué")
                return
            self.elements[role] = args[0], value
        elif args == (False,) and value is not None and len(value) == 4:
            logging.warning("Modification rejetée pour %s. Le texte sera recréé.", role)
            self.replace_text = True
        elif args != (True,):
            self.fail(f"opération rejetée pour {role} (réponse {args!r})")
        elif value is None:
            del self.elements[role]
        else:
            self.elements[role] = self.elements[role][0], value
