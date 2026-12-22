"""Réconcilie la scène avec les réponses asynchrones de Whiteboard."""
from collections import OrderedDict, deque
import logging

from . import medieval_scene
from .protocol import ACTIVE_STATES, AGENTS, identity, key, new_id

PHASE_ORDER = {"prepare": 0, "show": 1, "start": 2}
RESULT_SECONDS = 2
WORD_FRAME = ("word-rim", "word-card", "word-gold")


class DisplayAgent:
    def __init__(self, io, params):
        self.io = io
        self.state = None
        self.rounds = OrderedDict()
        self.retired = deque(maxlen=256)
        self.abandoned = deque(maxlen=32)
        self.feedback = None
        self.width = self.height = 0
        self.size_at = 0
        self.size = (0, 0)
        self.elements = {}
        self.pending = None
        self.ready = None
        self.failed = False
        self.correlated = False
        self.retry_at = None
        self.retry_used = False
        self.needs_clear = True
        self.replace_text = False
        self.round_number = 0
        self.last_result = None

    def reset_board(self):
        self.elements.clear()
        self.pending = self.ready = None
        self.needs_clear = True
        self.replace_text = False
        self.width = self.height = self.size_at = 0
        self.size = (0, 0)

    def on_peer(self, event, name, now):
        if event == "exit" and name in AGENTS - {"DisplayAgent"}:
            if self.state and self.state["gameId"] is not None:
                self.abandoned.append(self.state["gameId"])
            if name == "GameManager":
                self.state = None
            self.feedback = self.ready = None
            self.rounds.clear()
            self.round_number = 0
            self.last_result = None
            if name == "Whiteboard":
                self.reset_board()
                self.retry_at = None
        if event == "ready" and name == "Whiteboard":
            self.reset_board()
            self.failed = self.correlated = self.retry_used = False
            self.retry_at = None
            logging.info("Reconstruction de la scène Whiteboard")
            self.io.emit("titre", "SpeedWordGame")
            self.io.emit("couleurFond", medieval_scene.SKY)
            self.io.emit("etiquettesVisibles", False)

    def on_input(self, port, message, now):
        if port == "etatPartie":
            if message["gameId"] in self.abandoned:
                return
            if self.state is not None and message["revision"] <= self.state["revision"]:
                return
            if self.state is None or message["gameId"] != self.state["gameId"]:
                self.round_number = 0
                self.last_result = None
            if message["state"] in ACTIVE_STATES and (
                self.state is None or key(message) != key(self.state)
            ):
                self.round_number += 1
            if message["state"] == "ROUND_RESULT" and message["winner"]:
                round_key = key(message)
                if self.last_result is None or self.last_result[0] != round_key:
                    self.last_result = round_key, message["winner"], now + RESULT_SECONDS
            self.state = message
        elif port == "manche":
            if message["gameId"] in self.abandoned or key(message) in self.retired:
                return
            round_key = key(message)
            phase = message["phase"]
            if phase in PHASE_ORDER:
                previous = self.rounds.get(round_key)
                if previous and PHASE_ORDER[previous["phase"]] >= PHASE_ORDER[phase]:
                    return
                self.rounds[round_key] = message
                if len(self.rounds) > 8:
                    self.rounds.popitem(last=False)
            elif phase == "cancel":
                self.retired.append(round_key)
                self.rounds.pop(round_key, None)
        elif port == "retourSaisie":
            self.feedback = message
        elif port in {"largeurTableau", "hauteurTableau"} and message > 0:
            if port == "largeurTableau":
                self.width = message
            else:
                self.height = message
            self.size_at = now + .18

    def current_round(self):
        if self.state and self.state["gameId"] not in self.abandoned and self.state["state"] in ACTIVE_STATES:
            return self.rounds.get(key(self.state))
        return None

    def scene(self, now=0):
        current = self.current_round()
        incorrect = current and self.feedback and key(self.feedback) == key(current)
        state = self.state if self.state and self.state["gameId"] not in self.abandoned else {}
        winner = None
        if self.last_result is not None:
            _, last_winner, expires = self.last_result
            if now < expires:
                winner = last_winner
        return medieval_scene.scene(
            *self.size, state, current["word"] if current else None,
            incorrect, self.round_number, winner,
        )

    def fail(self, reason, now):
        if self.correlated and not self.retry_used:
            self.retry_at = now + 2
            logging.warning("Scène Whiteboard suspendue : %s. Reconstruction dans 2 s.", reason)
        else:
            logging.error("Scène Whiteboard suspendue : %s. Attente d'une reconnexion.", reason)
        self.failed = True
        self.pending = None

    def send(self, service, args, reply, role, value, now):
        token = new_id()
        if self.io.call(service, args, token):
            self.pending = (reply, role, value, token, now + 3)
        else:
            self.fail(f"appel {service} non transmis", now)

    def change(self, role, value, now):
        element_id, previous = self.elements[role]
        is_text = len(value) == 4
        if is_text and (self.replace_text or (role == "round-result" and previous[3] != value[3])):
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

    def sync_element(self, role, value, is_text, now):
        existing = self.elements.get(role)
        if existing is None:
            service = "addText" if is_text else "addShape"
            self.send(service, value, "elementCreated", role, value, now)
        elif existing[1] != value:
            self.change(role, value, now)
        else:
            return False
        return True

    def tick(self, now):
        if "Whiteboard" not in self.io.peers:
            return
        if self.failed:
            if self.retry_at is None or now < self.retry_at:
                return
            self.retry_used = True
            self.failed = False
            self.retry_at = None
            self.elements.clear()
            self.needs_clear = True
        if self.pending is not None:
            if now < self.pending[-1]:
                return
            if self.pending[0] != "getWhiteboardSizeResult":
                self.fail(f"réponse {self.pending[0]} absente", now)
                return
            self.pending = None
        if self.needs_clear:
            if not self.io.call("clear", (), new_id()):
                self.fail("appel clear non transmis", now)
                return
            self.needs_clear = False
            if not (self.width and self.height):
                token = new_id()
                if self.io.call("getWhiteboardSize", (), token):
                    self.pending = ("getWhiteboardSizeResult", None, None, token, now + .7)
                    return
        if now >= self.size_at:
            self.size = self.width, self.height
        text, shapes = self.scene(now)
        desired = {**shapes, **text}
        current = self.current_round()
        if current and self.ready != key(current) and all(role in self.elements for role in WORD_FRAME):
            for role in WORD_FRAME:
                if self.sync_element(role, shapes[role], False, now):
                    return
            if self.sync_element("word", text["word"], True, now):
                return
            self.ready = key(current)
            self.io.emit("affichagePret", identity(current))
        panel = self.elements.get("score-panel")
        if panel and panel[1] == shapes["score-panel"]:
            for role in ("score-count", "round-result"):
                if role in text and self.sync_element(role, text[role], True, now):
                    return
        for role, (element_id, _) in self.elements.items():
            if role not in desired:
                self.send("remove", (element_id,), "actionResult", role, None, now)
                return
        for role, value in desired.items():
            if self.sync_element(role, value, role in text, now):
                return
        if current and self.ready != key(current):
            self.ready = key(current)
            self.io.emit("affichagePret", identity(current))

    def on_reply(self, name, uuid, service, args, token, now):
        if name != "Whiteboard" or uuid != self.io.peers.get(name) or self.pending is None:
            return
        expected, role, value, sent_token, deadline = self.pending
        if service != expected or ((token or self.retry_used) and token != sent_token):
            return
        if service == "getWhiteboardSizeResult":
            self.pending = None
            if now < deadline and len(args) == 2 and all(type(n) is int and n > 0 for n in args):
                self.width = self.width or args[0]
                self.height = self.height or args[1]
            return
        if now >= deadline:
            self.fail(f"réponse tardive à {expected}", now)
            return
        self.correlated = self.correlated or token == sent_token
        self.pending = None
        if service == "elementCreated":
            if (len(args) != 1 or type(args[0]) is not int or args[0] < 0
                    or any(args[0] == element_id for element_id, _ in self.elements.values())):
                self.fail("identifiant graphique invalide ou dupliqué", now)
                return
            self.elements[role] = args[0], value
        elif args == (False,) and value is not None and len(value) == 4:
            logging.warning("Modification rejetée pour %s. Le texte sera recréé.", role)
            self.replace_text = True
        elif args != (True,):
            self.fail(f"opération rejetée pour {role} (réponse {args!r})", now)
        elif value is None:
            del self.elements[role]
        else:
            self.elements[role] = self.elements[role][0], value
