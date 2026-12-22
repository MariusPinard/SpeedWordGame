"""Décompte local avant l'envoi de la commande Jouer."""
from math import ceil

COUNTDOWN_SECONDS = 3
GO_SECONDS = .75


def remaining_label(deadline, now):
    remaining = ceil(deadline - now)
    return str(remaining) if remaining > 0 else "Départ imminent…"
