"""Exercice réseau opt-in avec quatre processus et une doublure Whiteboard."""
import json
import os
from queue import Empty, Queue
import subprocess
import sys
import time

import pytest

from scripts.generate_agents import ROOT, read_model
from speedwordgame.medieval_scene import SKY
from speedwordgame.runtime import check
from speedwordgame.word_generator import WordGenerator


@pytest.mark.network
def test_native_ingescape_round(tmp_path):
    device = os.environ.get("SWG_TEST_DEVICE")
    if not device:
        pytest.skip("Définir SWG_TEST_DEVICE pour lancer le test Ingescape")
    igs = pytest.importorskip("ingescape")
    port = int(os.environ.get("SWG_TEST_PORT", "15670"))
    definitions, links = read_model()
    board = definitions["Whiteboard"]
    check(igs, igs.definition_load_str(json.dumps({"definition": {"name": "Whiteboard", **board}})), "Whiteboard")
    check(igs, igs.agent_set_name("Whiteboard"), "nom")
    check(igs, igs.mapping_load_str(json.dumps({"mappings": links["Whiteboard"]})), "mappings Whiteboard")

    events = Queue()
    peers = set()
    for name in ("title", "backgroundColor", "labelsVisible"):
        igs.observe_input(name, lambda t, n, k, v, d: events.put(("input", n, v)), None)
    for service in ("clear", "addText", "addShape", "setStringProperty", "setDoubleProperty",
                    "moveTo", "getWhiteboardSize", "remove", "chatAs"):
        check(igs, igs.service_init(service, lambda *args: events.put(("call", *args)), None), service)
    igs.observe_agent_events(lambda event, uuid, name, data, user: events.put(("peer", event, name)), None)

    elements = {}
    next_id = 100
    inputs = {}
    words = []
    statuses = []
    calls = set()
    dictionary = set(WordGenerator().words)

    def pump():
        nonlocal next_id
        try:
            category, *data = events.get(timeout=0.025)
        except Empty:
            return
        if category == "peer":
            event, name = data
            if event == igs.AGENT_KNOWS_US:
                peers.add(name)
        elif category == "input":
            name, value = data
            inputs[name] = value
        else:
            name, caller, service, args, token, _ = data
            calls.add(service)
            if service == "clear":
                elements.clear()
                return
            if service == "chatAs":
                return
            if service == "getWhiteboardSize":
                check(igs, igs.service_call(caller, "getWhiteboardSizeResult", (680, 460), token or ""), service)
                return
            if service in {"addText", "addShape"}:
                next_id += 7
                elements[next_id] = (service, args[0])
                value = args[0]
                reply, response = "elementCreated", (next_id,)
            elif service == "setStringProperty":
                element, prop, value = args
                assert prop in {"text", "color", "fill", "stroke"} and element in elements
                if prop == "text":
                    elements[element] = ("addText", value)
                reply, response = "actionResult", (True,)
            elif service in {"moveTo", "setDoubleProperty"}:
                assert args[0] in elements
                reply, response = "actionResult", (True,)
            else:
                element, = args
                assert element in elements
                del elements[element]
                value = ""
                reply, response = "actionResult", (True,)
            if service in {"addText", "setStringProperty"}:
                statuses.append(value)
                if value in dictionary:
                    words.append(value)
            check(igs, igs.service_call(caller, reply, response, token or ""), reply)

    def await_condition(predicate, timeout=10):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            pump()
            assert process.poll() is None, "Le lanceur s'est arrêté prématurément"
        assert predicate(), (peers, inputs, statuses, calls)

    check(igs, igs.start_with_device(device, port), "démarrage Whiteboard de test")
    try:
        stop_file = tmp_path / "stop"
        process = subprocess.Popen(
            [sys.executable, "-u", str(ROOT / "scripts/start_all.py"), "--device", device,
             "--port", str(port), "--stop-file", str(stop_file), "--headless"],
            cwd=ROOT, stdin=subprocess.DEVNULL,
        )
        try:
            await_condition(lambda: {"GameManager", "TypingAgent", "BotAgent", "DisplayAgent"} <= peers)
            await_condition(lambda: inputs.get("title") == "SpeedWordGame" and
                            inputs.get("backgroundColor") == SKY and inputs.get("labelsVisible") is False)
            igs.output_set_int("whiteboardWidth", 680)
            igs.output_set_int("whiteboardHeight", 460)
            igs.output_set_string("lastChatMessage", "/help")
            await_condition(lambda: "chatAs" in calls)
            igs.output_set_string("lastChatMessage", "/jouer facile")
            await_condition(lambda: bool(words))
            word = words[-1]
            await_condition(lambda: "Tapez le mot, puis Entrée" in statuses)
            # L'accusé de service et le chat empruntent des flux distincts.
            time.sleep(0.12)
            igs.output_set_string("lastChatMessage", "incorrect")
            await_condition(lambda: any("Mot incorrect" in s for s in statuses))
            igs.output_set_string("lastChatMessage", word)
            await_condition(lambda: "Bot · 9/10 PV" in statuses
                            and any("Score : 1" in s for s in statuses))
            await_condition(lambda: "remove" in calls)
            await_condition(lambda: len(words) >= 2)
            assert words[-1] != word
            igs.output_set_string("lastChatMessage", word)
            await_condition(lambda: "Joueur · 9/10 PV" in statuses, timeout=16)
            assert not any("Score : 2" in s for s in statuses)
        finally:
            if process.poll() is None:
                stop_file.touch()
                try:
                    assert process.wait(timeout=20) == 0
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=4)
    finally:
        igs.stop()
