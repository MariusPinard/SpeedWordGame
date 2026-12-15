"""Géométrie relative de la scène, sans dépendance au transport Ingescape."""
from math import ceil

from .difficulty import DEFAULT_LEVEL, LABELS

SKY = "#DFEEF2"
INK = "#263955"
GOLD = "#D49B48"
PARCHMENT = "#FFF3D6"

# Ordre de perte. Les pièces ne se recouvrent pas, même lors d'une reconstruction.
CASTLE = (
    ("creneau-ouest", 4, 0, 21, 14, "light"),
    ("rempart-haut", 42, 43, 76, 17, "medium"),
    ("creneau-est", 135, 0, 21, 14, "light"),
    ("couronne-ouest", 0, 14, 38, 17, "light"),
    ("rempart-est", 103, 60, 15, 44, "medium"),
    ("couronne-est", 122, 14, 38, 17, "light"),
    ("porte", 61, 71, 38, 33, "dark"),
    ("tour-est", 122, 31, 31, 73, "medium"),
    ("tour-ouest", 7, 31, 31, 73, "medium"),
    ("rempart-ouest", 42, 60, 15, 44, "medium"),
)
SIDES = {
    "player": ("Joueur", "#3A649D", "#729DD1", "#24456F"),
    "bot": ("Adversaire", "#9E414E", "#D57A78", "#612B3C"),
}


def health_color(health, maximum):
    if health * 10 >= maximum * 7:
        return "#3C8663"
    if health * 10 >= maximum * 4:
        return "#B97527"
    return "#AA4250"


def text_width(text):
    # Whiteboard utilise son propre corps de texte et ne fournit pas ses métriques.
    return sum(8 if c in " iIl.,:!/'" else 23 if c in "MWmw" else 16 for c in text)


def scene(width, height, state, word, feedback, round_number, last_winner):
    width, height = width or 640, height or 420
    field = min(0.86 * height, max(0.66 * height, height - 122))
    maximum = state.get("maxHealth", 10)
    screen = state.get("state", "MENU")
    ended = screen == "GAME_OVER"
    menu = screen == "MENU"
    winner = state.get("winner")
    shapes = {}
    texts = {}

    def shape(role, x, y, w, h, color, stroke="transparent", line=0, kind="rectangle"):
        shapes[role] = (kind, float(x), float(y), float(w), float(h), color, stroke, float(line))

    def text(role, value, center, top, color=INK):
        x = max(4, min(center - text_width(value) / 2, width - text_width(value) - 4))
        texts[role] = value, float(x), float(top), color

    def backdrop(role, x, y, w, h, color, kind="rectangle"):
        shape(role, x * width, y * field, w * width, h * field, color, kind=kind)

    backdrop("cloud-left", .05, .19, .18, .07, "#F7FCFA", "ellipse")
    backdrop("cloud-right", .79, .29, .16, .06, "#F7FCFA", "ellipse")
    backdrop("hill-left", .015, .57, .55, .40, "#9EBDB2", "ellipse")
    backdrop("hill-right", .46, .54, .52, .43, "#8BAEA4", "ellipse")
    backdrop("ground", 0, .86, 1, height / field - .86, "#84A58A")
    backdrop("word-rim", .16, .15, .68, .19, INK)
    backdrop("word-card", .166, .16, .668, .17, PARCHMENT)
    backdrop("word-gold", .43, .327, .14, .006, GOLD)

    for side, center in (("player", .25 * width), ("bot", .75 * width)):
        name, main, light, dark = SIDES[side]
        health = state.get(f"{side}Health", maximum)
        palette = {"medium": main, "light": light, "dark": dark}
        if ended and side == winner:
            palette["light"] = "#E8B75D"
        bar = width * .31
        shape(f"{side}-bar-track", center - bar / 2, .62 * field, bar, .037 * field, dark)
        # Le remplissage garde le même ID. À zéro, le fond de la barre reste apparent.
        fill = health_color(health, maximum) if health else dark
        shape(f"{side}-bar-fill", center - bar / 2, .62 * field, max(1, bar * health / maximum),
              .037 * field, fill)
        sx = width * .32 / 160
        sy = field * .21 / 104
        left = center - 80 * sx
        top = field * .66
        shape(f"{side}-socle", left - 6, field * .872, 160 * sx + 12, 4,
              GOLD if ended and side == winner else "#638675")
        # Une enseigne permanente reste visible même quand le château est détruit.
        shape(f"{side}-enseigne", left - 9, field * .73, 4, field * .13, dark)
        shape(f"{side}-fanion", left - 18, field * .73, 13, field * .036, light)
        lost = len(CASTLE) - ceil(len(CASTLE) * health / maximum)
        for part, x, y, w, h, tone in CASTLE[lost:]:
            shape(f"{side}-castle-{part}", left + x * sx, top + y * sy, w * sx, h * sy,
                  palette[tone], dark, 1)
        short_name = "Bot" if side == "bot" and width < 760 else name
        label = f"{short_name} · {health}/{maximum} PV"
        if width < 550:
            label = f"{short_name} {health}/{maximum}"
        text(f"{side}-pv", label, center, .50 * field, dark)

    headline = word or "Préparation…"
    status = "Tapez le mot, puis Entrée"
    if last_winner:
        status = "Manche gagnée" if last_winner == "player" else "Manche perdue"
    if feedback and word:
        status = "Mot incorrect. Réessayez."
    if menu:
        headline = "SPEEDWORDGAME"
        status = "Tapez /start pour jouer"
    elif ended:
        headline = "Victoire !" if winner == "player" else "Défaite"
        status = "Rejouer dans le panneau"
    elif screen == "ROUND_RESULT":
        headline = "Manche gagnée" if winner == "player" else "Manche perdue"
        status = ""

    difficulty = LABELS[state.get("difficulty") or DEFAULT_LEVEL]
    if menu:
        top = "/easy   /normal   /hard"
        if width >= 720:
            top = "Facile /easy   Normal /normal   Difficile /hard"
        status = "Le mot le plus rapide gagne"
        text("instructions", status, width / 2, .34 * field)
        status = "Tapez /start pour jouer"
    else:
        top = f"Manche {round_number}    Score : {state.get('score', 0)}    {difficulty}"
        text("instructions", "", width / 2, .34 * field)
    text("header", top, width / 2, .015 * field)
    text("word", headline, width / 2, .178 * field, "#542D3A" if ended and winner == "bot" else INK)
    text("status", status, width / 2, .93 * field if menu else .34 * field)
    return texts, shapes
