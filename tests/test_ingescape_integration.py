"""Exercice réseau opt-in avec quatre agents et une doublure Whiteboard."""
import json
from multiprocessing import get_context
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


def serve_board(device, port, commands, observations):
    import ingescape as igs

    definitions, links = read_model()
    definition = {"name": "Whiteboard", **definitions["Whiteboard"]}
    check(igs, igs.definition_load_str(json.dumps({"definition": definition})), "Whiteboard")
    check(igs, igs.agent_set_name("Whiteboard"), "nom")
    check(igs, igs.mapping_load_str(json.dumps({"mappings": links["Whiteboard"]})), "mappings Whiteboard")
    events = Queue()
    for name in ("title", "backgroundColor", "labelsVisible"):
        igs.observe_input(name, lambda t, n, k, v, d: observations.put(("input", n, v)), None)
    for service in ("clear", "addText", "addShape", "setStringProperty", "setDoubleProperty",
                    "moveTo", "getWhiteboardSize", "remove", "chatAs"):
        check(igs, igs.service_init(service, lambda *args: events.put(args), None), service)

    def peer_event(event, uuid, name, data, user):
        if event == igs.AGENT_KNOWS_US:
            observations.put(("peer", name))

    igs.observe_agent_events(peer_event, None)
    check(igs, igs.start_with_device(device, port), "démarrage Whiteboard de test")
    observations.put(("board", igs.agent_uuid()))
    elements = set()
    next_id = 100
    try:
        while True:
            try:
                command = commands.get_nowait()
            except Empty:
                pass
            else:
                if command is None:
                    return
                igs.output_set_string("lastChatMessage", command)
            try:
                _, caller, service, args, token, _ = events.get(timeout=.01)
            except Empty:
                continue
            observations.put(("call", service))
            if service == "clear":
                elements.clear()
                continue
            if service == "chatAs":
                continue
            if service == "getWhiteboardSize":
                reply, response = "getWhiteboardSizeResult", (680, 460)
            elif service in {"addText", "addShape"}:
                next_id += 7
                elements.add(next_id)
                if service == "addText":
                    observations.put(("text", args[0]))
                reply, response = "elementCreated", (next_id,)
            else:
                assert args[0] in elements
                if service == "remove":
                    elements.remove(args[0])
                if service == "setStringProperty" and args[1] == "text":
                    observations.put(("text", args[2]))
                reply, response = "actionResult", (True,)
            check(igs, igs.service_call(caller, reply, response, token or ""), reply)
    finally:
        igs.stop()


@pytest.mark.network
def test_native_ingescape_round(tmp_path):
    device = os.environ.get("SWG_TEST_DEVICE")
    if not device:
        pytest.skip("Définir SWG_TEST_DEVICE pour lancer le test Ingescape")
    pytest.importorskip("ingescape")
    port = int(os.environ.get("SWG_TEST_PORT", "15670"))
    context = get_context("spawn")
    dictionary = set(WordGenerator().words)
    peer_names = {"GameManager", "TypingAgent", "BotAgent", "DisplayAgent"}
    stop_file = tmp_path / "stop"
    process = subprocess.Popen(
        [sys.executable, "-u", str(ROOT / "scripts/start_all.py"), "--device", device,
         "--port", str(port), "--stop-file", str(stop_file), "--headless"],
        cwd=ROOT, stdin=subprocess.DEVNULL,
    )
    board = None

    def start_board():
        nonlocal board, commands, observations, board_uuid
        commands, observations = context.Queue(), context.Queue()
        board_uuid = None
        peers.clear()
        inputs.clear()
        statuses.clear()
        calls.clear()
        words.clear()
        board = context.Process(target=serve_board, args=(device, port, commands, observations))
        board.start()

    def stop_board():
        commands.put(None)
        board.join(timeout=10)
        if board.is_alive():
            board.terminate()
            board.join(timeout=4)
        commands.close()
        observations.close()
        assert board.exitcode == 0

    def await_condition(predicate, timeout=10):
        nonlocal board_uuid
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            assert process.poll() is None, "Le lanceur s'est arrêté prématurément"
            assert board.is_alive(), "La doublure Whiteboard s'est arrêtée"
            try:
                kind, value, *extra = observations.get(timeout=.025)
            except Empty:
                continue
            if kind == "board":
                board_uuid = value
            elif kind == "peer":
                peers.add(value)
            elif kind == "input":
                inputs[value] = extra[0]
            elif kind == "call":
                calls.add(value)
            else:
                statuses.append(value)
                if value in dictionary:
                    words.append(value)
        assert predicate(), (peers, inputs, statuses, calls)

    commands = observations = board_uuid = None
    peers, calls = set(), set()
    inputs = {}
    words, statuses = [], []
    try:
        start_board()
        await_condition(lambda: board_uuid and peer_names <= peers)
        await_condition(lambda: inputs.get("title") == "SpeedWordGame" and
                        inputs.get("backgroundColor") == SKY and inputs.get("labelsVisible") is False)
        commands.put("/help")
        await_condition(lambda: "chatAs" in calls)
        commands.put("/jouer facile")
        await_condition(lambda: bool(words) and "Joueur 0 - 0 Bot" in statuses)
        word = words[-1]
        await_condition(lambda: "Entrée" in statuses)
        commands.put("incorrect")
        await_condition(lambda: "Incorrect" in statuses)
        commands.put(word)
        await_condition(lambda: "9/10" in statuses
                        and "Joueur 1 - 0 Bot" in statuses and "Manche gagnée !" in statuses)
        await_condition(lambda: "remove" in calls)
        await_condition(lambda: len(words) >= 2)
        assert words[-1] != word
        commands.put(word)
        await_condition(lambda: "Joueur 1 - 1 Bot" in statuses
                        and "Manche perdue !" in statuses, timeout=16)
        assert "Joueur 2 - 0 Bot" not in statuses
        await_condition(lambda: len(words) >= 3)
        old_uuid = board_uuid
        stop_board()
        start_board()
        await_condition(lambda: board_uuid and peer_names <= peers and
                        "clear" in calls and inputs.get("title") == "SpeedWordGame"
                        and "Jouer ou /start" in statuses and "Joueur 0 - 0 Bot" in statuses)
        assert "SpeedWordGame" not in statuses
        assert board_uuid != old_uuid and not words
        commands.put("/start")
        await_condition(lambda: bool(words))
    finally:
        try:
            if process.poll() is None:
                stop_file.touch()
                try:
                    assert process.wait(timeout=20) == 0
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=4)
        finally:
            if board is not None and board.is_alive():
                stop_board()
