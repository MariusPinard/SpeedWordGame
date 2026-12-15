"""Adaptateur Ingescape 4.7.1. Les callbacks déposent les événements dans une file."""
import argparse
from contextlib import contextmanager
import json
import logging
import os
from pathlib import Path
from queue import Empty, Queue
import signal
import time

from .difficulty import NORMAL_SPEED, VARIABILITY
from .protocol import decode, encode

ROOT = Path(__file__).resolve().parents[1]
AGENTS = {"GameManager", "TypingAgent", "BotAgent", "DisplayAgent", "Whiteboard"}
PARAMETERS = {
    "vieMaximale": 10, "delaiEntreManchesMs": 750, "langue": "fr",
    "longueurMinMot": 4, "longueurMaxMot": 10,
    "caracteresParSeconde": NORMAL_SPEED, "variabilite": VARIABILITY,
}
SUFFIX = {"INTEGER": "int", "DOUBLE": "double", "STRING": "string", "BOOL": "bool"}
RAW_INPUTS = {"texteChat", "largeurTableau", "hauteurTableau"}


def network_options(parser):
    parser.add_argument("--device", default=os.environ.get("IGS_DEVICE"), help="interface Ingescape (ou IGS_DEVICE)")
    parser.add_argument("--port", type=int, default=os.environ.get("IGS_PORT", "5670"),
                        help="port Ingescape (IGS_PORT ou 5670)")
    parser.add_argument("--list-devices", action="store_true", help="lister les interfaces Ingescape et quitter")


def network_device(igs, parser, options):
    devices = sorted(set(igs.net_devices_list() or ()))
    if options.list_devices:
        if not devices:
            parser.exit(1, "Ingescape ne voit aucune interface réseau.\n")
        print("\n".join(devices))
        return None
    if not 1 <= options.port <= 65535:
        parser.error("Le port doit être compris entre 1 et 65535.")
    if not devices:
        parser.error("Ingescape ne voit aucune interface réseau.")
    if options.device is None and len(devices) == 1:
        return devices[0]
    if options.device not in devices:
        available = "\n  ".join(devices)
        parser.error(f"Choisissez avec --device le nom exact utilisé dans Circle et Whiteboard :\n  {available}")
    return options.device


@contextmanager
def stop_request(stop_file):
    requested = False

    def request_stop(signum, frame):
        nonlocal requested
        requested = True

    previous_handlers = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield lambda: requested or (stop_file is not None and stop_file.exists())
    finally:
        for sig, previous in previous_handlers.items():
            signal.signal(sig, previous)


def check(igs, result, operation):
    # Certaines fonctions du binding retournent None après succès.
    if result is not None and result != igs.SUCCESS:
        raise RuntimeError(f"Ingescape : {operation}, statut {result}")


class Runtime:
    def __init__(self, igs, name, definition, factory):
        self.igs = igs
        self.name = name
        self.peers = {}
        self.known = {}
        self.events = Queue()
        self.outputs = {port["name"]: port["type"] for port in definition["outputs"]}
        self.check(igs.definition_load_str(json.dumps({"definition": {"name": name, **definition}})), "définition")
        self.check(igs.agent_set_name(name), "nom")
        self.check(igs.definition_set_class(name), "classe")
        params = {}
        for attr in definition.get("attributes", []):
            parameter = attr["name"]
            value = attr.get("value", PARAMETERS[parameter])
            self.check(getattr(igs, f"attribute_set_{SUFFIX[attr['type']]}")(parameter, value), parameter)
            params[parameter] = value
        self.logic = factory(self, params)
        path = ROOT / "agents" / "mappings" / f"{name}.json"
        self.check(igs.mapping_load_str(path.read_text(encoding="utf-8")), "mappings")
        self.check(igs.mapping_set_outputs_request(False), "mappings sans valeurs préchargées")
        for port in definition["inputs"]:
            self.check(igs.observe_input(port["name"], self.receive, None), port["name"])
        for service in definition.get("services", []):
            self.check(igs.service_init(service["name"], self.reply, None), service["name"])
        self.check(igs.observe_agent_events(self.peer_event, None), "découverte")

    def check(self, result, operation):
        check(self.igs, result, operation)

    def receive(self, io_type, name, value_type, value, user_data):
        self.events.put((time.monotonic(), "input", name, value))

    def submit_local(self, text, now, shown_round):
        self.events.put((now, "local", text, shown_round))

    def submit_replay(self, game_id, now):
        self.events.put((now, "replay", game_id))

    def peer_event(self, event, uuid, name, data, user_data):
        if name in AGENTS and event in {self.igs.AGENT_KNOWS_US, self.igs.AGENT_EXITED}:
            self.events.put((time.monotonic(), "peer", event, uuid, name))

    def reply(self, name, uuid, service, args, token, user_data):
        self.events.put((time.monotonic(), "reply", name, uuid, service, args, token))

    def emit(self, port, value):
        if isinstance(value, dict):
            value = encode(value)
        setter = getattr(self.igs, f"output_set_{SUFFIX[self.outputs[port]]}")
        self.check(setter(port, value), port)

    def call(self, service, args, token):
        uuid = self.peers.get("Whiteboard")
        return uuid is not None and self.igs.service_call(uuid, service, args, token) == self.igs.SUCCESS

    def tell(self, text):
        if not self.call("chatAs", ("SpeedWordGame", text), ""):
            logging.info(text)

    def dispatch(self, now, category, *data):
        if category == "input":
            port, raw = data
            value = raw if port in RAW_INPUTS else decode(port, raw)
            if value is not None:
                self.logic.on_input(port, value, now)
        elif category == "reply":
            self.logic.on_reply(*data, now)
        elif category == "local":
            text, shown_round = data
            self.logic.submit_local(text, now, shown_round)
        elif category == "replay":
            game_id, = data
            self.logic.replay(game_id, now)
        else:
            event, uuid, name = data
            if event == self.igs.AGENT_KNOWS_US:
                available = self.known.setdefault(name, {})
                available[uuid] = None
                if name in self.peers:
                    return
                self.peers[name] = uuid
                self.logic.on_peer("ready", name, now)
                logging.info("Agent connecté : %s", name)
            else:
                available = self.known.get(name, {})
                available.pop(uuid, None)
                if self.peers.get(name) == uuid:
                    del self.peers[name]
                    self.logic.on_peer("exit", name, now)
                    logging.info("Agent déconnecté : %s", name)
                    if available:
                        self.peers[name] = next(iter(available))
                        self.logic.on_peer("ready", name, now)

    def step(self, timeout):
        tick = getattr(self.logic, "tick", None)
        try:
            event = self.events.get(timeout=timeout)
        except Empty:
            if tick is not None:
                tick(time.monotonic())
            return False
        self.dispatch(*event)
        if tick is not None:
            tick(event[0])
        return True

    def run(self, should_stop):
        while not should_stop():
            self.step(0.02)


def main(name, definition, factory):
    parser = argparse.ArgumentParser(description=name)
    network_options(parser)
    if name == "TypingAgent":
        parser.add_argument("--input-panel", action="store_true", help="ouvrir le panneau de saisie local")
    parser.add_argument("--stop-file", type=Path, help=argparse.SUPPRESS)
    options = parser.parse_args()
    import ingescape as igs

    device = network_device(igs, parser, options)
    if device is None:
        return
    logging.basicConfig(level=logging.INFO, format=f"%(asctime)s [{name}] %(message)s")
    with stop_request(options.stop_file) as should_stop:
        runtime = Runtime(igs, name, definition, factory)
        if should_stop():
            return
        runtime.check(igs.start_with_device(device, options.port), "démarrage réseau")
        try:
            logging.info("Démarré sur %s, port %s", device, options.port)
            if not getattr(options, "input_panel", False):
                runtime.run(should_stop)
            elif not should_stop():
                try:
                    from .input_panel import run_input_panel
                except ImportError as error:
                    raise RuntimeError("Tkinter est requis pour la saisie. Installez Tk ou utilisez --headless.") from error
                run_input_panel(runtime, should_stop)
        finally:
            igs.stop()
            logging.info("Arrêt")
