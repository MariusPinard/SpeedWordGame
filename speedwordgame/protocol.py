"""Messages JSON v1 échangés entre les agents."""
import json
from uuid import UUID, uuid4

DIFFICULTIES = {"easy", "normal", "hard"}
AGENTS = {"GameManager", "TypingAgent", "BotAgent", "DisplayAgent", "Whiteboard"}
ACTIVE_STATES = {"PREPARATION", "PLAYING"}
STATES = ACTIVE_STATES | {"MENU", "ROUND_RESULT", "GAME_OVER"}


def new_id():
    return str(uuid4())


def is_id(value):
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def encode(message):
    return json.dumps({"v": 1, **message}, ensure_ascii=False, separators=(",", ":"))


def key(message):
    return message["gameId"], message["roundId"]


def identity(message):
    game, round_id = key(message)
    return {"gameId": game, "roundId": round_id}


def number(value, lower=0):
    return type(value) is int and value >= lower


def one_of(value, options):
    return isinstance(value, str) and value in options


def valid(port, m):
    if port == "commande":
        return (
            is_id(m["commandId"]) and one_of(m["action"], {"start", "restart"})
            and one_of(m["difficulty"], DIFFICULTIES)
            and (m["targetGameId"] is None or is_id(m["targetGameId"]))
        )
    if port == "etatPartie":
        state = m["state"]
        game, round_id = key(m)
        difficulty, winner = m["difficulty"], m["winner"]
        return (
            number(m["revision"]) and one_of(state, STATES)
            and ("managerId" not in m or is_id(m["managerId"]))
            and (game is None if state == "MENU" else is_id(game))
            and (round_id is None if state == "MENU" else is_id(round_id))
            and (difficulty is None if state == "MENU" else one_of(difficulty, DIFFICULTIES))
            and number(m["maxHealth"], 1) and number(m["score"])
            and all(number(m[p]) and m[p] <= m["maxHealth"] for p in ("playerHealth", "botHealth"))
            and (winner is None or one_of(winner, {"player", "bot"}))
        )
    if not all(map(is_id, key(m))):
        return False
    if port == "nouvelleManche":
        return one_of(m["difficulty"], DIFFICULTIES)
    if port == "manche":
        return (
            one_of(m["difficulty"], DIFFICULTIES)
            and one_of(m["phase"], {"prepare", "show", "start", "cancel"})
            and ("countdownMs" not in m or (m["phase"] == "show"
                 and number(m["countdownMs"], 1) and m["countdownMs"] <= 3000))
            and isinstance(m["word"], str) and bool(m["word"]) and m["word"].isalpha()
        )
    if port == "resultatAdversaire":
        return number(m["completionMs"], 1)
    if port == "resultatJoueur":
        status, elapsed = m["status"], m["elapsedMs"]
        return (status == "correct" and number(elapsed)) or (status == "timeout" and elapsed is None)
    if port == "retourSaisie":
        return m["code"] == "incorrect"
    return port == "affichagePret"


def decode(port, raw):
    try:
        m = json.loads(raw)
        if isinstance(m, dict) and type(m.get("v")) is int and m["v"] == 1 and valid(port, m):
            return m
    except (ValueError, KeyError, TypeError, RecursionError):
        pass
    return None
