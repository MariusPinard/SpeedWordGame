from pathlib import Path
from random import choice
from unicodedata import normalize

WORDS = Path(__file__).resolve().parents[1] / "resources" / "words_fr.txt"


class WordGenerator:
    def __init__(self, minimum=4, maximum=10, language="fr", path=WORDS):
        if language != "fr" or not 1 <= minimum <= maximum:
            raise ValueError("Dictionnaire français ou bornes de longueur invalides")
        words = (normalize("NFC", line.strip()) for line in path.read_text(encoding="utf-8").splitlines())
        self.words = tuple(dict.fromkeys(w for w in words if w.isalpha() and minimum <= len(w) <= maximum))
        if not self.words:
            raise ValueError("Aucun mot du dictionnaire ne correspond aux paramètres")
        self.previous = None
        self.used = set()

    def reset(self):
        self.used.clear()

    def choose(self):
        remaining = [word for word in self.words if word not in self.used]
        if not remaining:
            return None
        candidates = [word for word in remaining if word != self.previous] or remaining
        self.previous = choice(candidates)
        self.used.add(self.previous)
        return self.previous
