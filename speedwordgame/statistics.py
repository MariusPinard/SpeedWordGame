"""Statistiques de fin de partie et records du profil utilisateur."""
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .protocol import ACTIVE_STATES, DIFFICULTIES, key, number


@dataclass(frozen=True)
class Summary:
    difficulty: str
    won: int
    lost: int
    score: int
    incorrect: int
    correct: int
    total_ms: int

    @property
    def average_ms(self):
        return self.total_ms / self.correct if self.correct else None

    @property
    def accuracy(self):
        attempts = self.correct + self.incorrect
        return self.correct / attempts if attempts else None


class GameStatistics:
    def __init__(self):
        self.abandon()

    def abandon(self):
        self.game = self.current = self.report = None
        self.elapsed = None
        self.attempt_errors = self.incorrect = self.correct = self.total_ms = 0
        self.settled = set()

    def attempt(self, round_key, elapsed=None):
        if self.current != round_key or self.elapsed is not None:
            return
        if elapsed is None:
            self.attempt_errors += 1
        else:
            self.elapsed = elapsed

    def observe(self, state):
        game, _ = round_key = key(state)
        phase = state["state"]
        if game != self.game:
            self.abandon()
        if phase in ACTIVE_STATES:
            if self.report is None and round_key not in self.settled and round_key != self.current:
                self.game, self.current = game, round_key
                self.elapsed, self.attempt_errors = None, 0
            return None
        if self.game is None or self.report is not None or phase not in {"ROUND_RESULT", "GAME_OVER"}:
            return None
        if round_key == self.current:
            self.incorrect += self.attempt_errors
            if self.elapsed is not None:
                self.correct += 1
                self.total_ms += self.elapsed
            self.current = None
        self.settled.add(round_key)
        if phase == "GAME_OVER":
            maximum = state["maxHealth"]
            self.report = Summary(state["difficulty"], maximum - state["botHealth"],
                                  maximum - state["playerHealth"], state["score"],
                                  self.incorrect, self.correct, self.total_ms)
        return self.report


def records_path():
    if sys.platform == "win32":
        default = Path.home() / "AppData" / "Local"
        base = Path(os.environ.get("LOCALAPPDATA", default))
        return (base if base.is_absolute() else default) / "SpeedWordGame" / "records.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "SpeedWordGame" / "records.json"
    default = Path.home() / ".local" / "share"
    base = Path(os.environ.get("XDG_DATA_HOME", default))
    return (base if base.is_absolute() else default) / "speedwordgame" / "records.json"


class RecordStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else records_path()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
                raise ValueError("version ou structure invalide")
            scores = data["scores"]
            if not isinstance(scores, dict) or any(
                level not in DIFFICULTIES or not number(score) for level, score in scores.items()
            ):
                raise ValueError("scores invalides")
            return scores
        except FileNotFoundError:
            return {}
        except (ValueError, KeyError, RecursionError):
            logging.warning("Fichier de records illisible : %s", self.path)
            return {}

    def update(self, difficulty, score):
        if difficulty not in DIFFICULTIES or not number(score):
            raise ValueError("Record invalide")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Un fichier de verrou stable protège la lecture/modification/écriture
            # même quand un autre processus remplace le JSON.
            with self.path.with_suffix(".lock").open("a+b") as lock:
                lock.seek(0)
                if sys.platform == "win32":
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
                scores = self.load()
                if difficulty not in scores or score > scores[difficulty]:
                    scores[difficulty] = score
                    self.write(scores)
                return scores[difficulty]
        except OSError:
            logging.exception("Impossible d’enregistrer le record dans %s", self.path)
            return None

    def write(self, scores):
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                    prefix=".records-", suffix=".tmp", delete=False) as output:
                temporary = Path(output.name)
                json.dump({"version": 1, "scores": scores}, output, sort_keys=True)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
