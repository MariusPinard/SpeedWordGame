"""Vitesses nominales, en caractères/s, et réactions, en secondes."""

PROFILES = {"easy": (1.1, 2.0), "normal": (1.8, 1.2), "hard": (3.0, 0.5)}
LABELS = {"easy": "Facile", "normal": "Normal", "hard": "Difficile"}
DEFAULT_LEVEL = "easy"
NORMAL_SPEED = PROFILES["normal"][0]
VARIABILITY = 0.10
