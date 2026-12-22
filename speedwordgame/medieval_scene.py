"""Géométrie relative de la scène, sans dépendance au transport Ingescape."""
from math import ceil

from .difficulty import DEFAULT_LEVEL, LABELS

SKY = "#DFEEF2"
INK = "#263955"
GOLD = "#D49B48"
PARCHMENT = "#FFF3D6"
# Réservation de disposition, indépendante de la police choisie par Whiteboard.
TEXT_BAND = 44
TEXT_INSET = 6
RESULT_TEXT = {
    "player": ("Manche gagnée !", "#205C38"),
    "bot": ("Manche perdue !", "#8F2939"),
}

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
    "player": ("#3A649D", "#729DD1", "#24456F"),
    "bot": ("#9E414E", "#D57A78", "#612B3C"),
}


def health_color(health, maximum):
    if health * 10 >= maximum * 7:
        return "#3C8663"
    if health * 10 >= maximum * 4:
        return "#B97527"
    return "#AA4250"


def text_width(text):
    # Estimation de centrage ajustée sur la capture Windows. Les services
    # renvoient le point de placement, jamais les dimensions des glyphes.
    return sum(9 if c in " iIl.,:!/'" else 26 if c in "MWmw" else 18 for c in text)


def text_budget(text):
    """Largeur indicative augmentée d'une réserve pour le rendu natif."""
    return text_width(text) + 24


def scene(width, height, state, word, feedback, round_number, last_winner):
    width, height = width or 640, height or 420
    margin = min(24, .04 * width)
    content_width = width - 2 * margin
    gap = min(16, 8 + max(0, height - 440) * .025)
    if height < 220:
        gap = 6
    top = min(18, max(8, .022 * height))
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

    # Réserver d'abord les zones indispensables, puis employer l'espace restant
    # pour le verdict, l'instruction et l'en-tête. Les places ne bougent pas
    # lorsque le verdict ou le retour de saisie change.
    column_width = content_width / 2 - gap
    health_text_width = text_budget(f"{maximum}/{maximum}")
    bar_gap = 12
    health_inline = column_width >= health_text_width + bar_gap + 20
    bar_height = min(10, max(5, .018 * height))
    health_height = TEXT_BAND if health_inline else TEXT_BAND + gap + bar_height
    score_height = TEXT_BAND + 12
    word_height = min(96, max(58, height * .15))
    if height < 220:
        word_height = 50
    ground_top = height - min(45, max(7, .07 * height))
    castle_base = ground_top - 4
    spare = castle_base - top - score_height - word_height - health_height - 3 * gap
    extra_band = TEXT_BAND + gap
    show_verdict = spare + height - castle_base >= extra_band + 6
    spare -= extra_band if show_verdict else 0
    castle_reserve = min(100, max(44, .125 * height))
    show_status = spare >= castle_reserve + extra_band
    spare -= extra_band if show_status else 0
    show_header = spare >= castle_reserve + extra_band

    if show_header:
        difficulty = LABELS[state.get("difficulty") or DEFAULT_LEVEL]
        header = "/start · /help" if menu else f"M. {round_number} · {difficulty}"
        text("header", header, width / 2, top + TEXT_INSET, "#526578")
        top += extra_band

    panel_width = min(content_width, 540)
    panel_x = (width - panel_width) / 2
    shape("score-panel", panel_x, top, panel_width, score_height, "#F3E4C5", GOLD, 1)
    accent_width = min(4, .02 * panel_width)
    shape("score-player-accent", panel_x + 4, top + 8, accent_width, score_height - 16, SIDES["player"][0])
    shape("score-bot-accent", panel_x + panel_width - 4 - accent_width, top + 8,
          accent_width, score_height - 16, SIDES["bot"][0])
    player_wins = state.get("score", 0)
    bot_wins = maximum - state.get("playerHealth", maximum)
    if panel_width - 24 >= text_budget(f"Joueur {maximum} - {maximum} Bot"):
        counts = f"Joueur {player_wins} - {bot_wins} Bot"
    else:
        counts = f"J {player_wins} - {bot_wins} B"
    text("score-count", counts, width / 2, top + 2 * TEXT_INSET)
    top += score_height + gap

    result = RESULT_TEXT.get(winner if ended else last_winner)
    if result and show_verdict:
        label, color = result
        if text_budget(label) > content_width:
            label = label.removeprefix("Manche ").capitalize()
        text("round-result", label, width / 2, top + TEXT_INSET, color)
    if show_verdict:
        top += extra_band

    # Sur une toile étroite, donner au mot les marges latérales minimales.
    word_width = min(width - 2 * min(margin, 4), max(360, .86 * width))
    word_x = (width - word_width) / 2
    shape("word-rim", word_x, top, word_width, word_height, INK)
    shape("word-card", word_x + 3, top + 3, word_width - 6, word_height - 6, PARCHMENT)
    shape("word-gold", .43 * width, top + word_height - 9, .14 * width, 2, GOLD)
    headline = word or "Préparation…"
    status = ""
    if word:
        status = "Incorrect" if feedback else "Entrée"
    if menu:
        headline = "Jouer ou /start" if content_width >= text_width("Jouer ou /start") else "/start"
    elif ended:
        headline = "Victoire !" if winner == "player" else "Défaite"
        status = "Rejouer"
    text("word", headline, width / 2, top + (word_height - TEXT_BAND) / 2 + TEXT_INSET,
         "#542D3A" if ended and winner == "bot" else INK)

    health_top = top + word_height + gap
    if show_status:
        if status:
            text("status", status, width / 2, health_top + TEXT_INSET, "#526578")
        health_top += extra_band

    castle_space = castle_base - (health_top + health_height + gap)
    scale = min(.32 * width / 160, castle_space / 104)
    castle_height = 104 * scale
    castle_top = castle_base - castle_height
    if width >= 480 and castle_height >= 60:
        shape("cloud-left", margin, top + .13 * word_height, .09 * width, .30 * word_height, "#F7FCFA",
              kind="ellipse")
        shape("cloud-right", width - margin - .09 * width, top + .46 * word_height,
              .09 * width, .28 * word_height, "#F7FCFA", kind="ellipse")
        shape("hill-left", .015 * width, castle_top + .12 * castle_height,
              .55 * width, .87 * castle_height, "#9EBDB2", kind="ellipse")
        shape("hill-right", .46 * width, castle_top + .04 * castle_height,
              .52 * width, .95 * castle_height, "#8BAEA4", kind="ellipse")
    if castle_height >= 24:
        shape("ground", 0, ground_top, width, height - ground_top, "#84A58A")

    for side, center in (("player", .25 * width), ("bot", .75 * width)):
        main, light, dark = SIDES[side]
        health = state.get(f"{side}Health", maximum)
        if health_inline:
            left = center - column_width / 2
            label_center = left + health_text_width / 2
            bar_x = left + health_text_width + bar_gap
            bar_top = health_top + (TEXT_BAND - bar_height) / 2
            bar_width = column_width - health_text_width - bar_gap
        else:
            label_center = center
            bar_width = .82 * column_width
            bar_x = center - bar_width / 2
            bar_top = health_top + TEXT_BAND + gap
        text(f"{side}-pv", f"{health}/{maximum}", label_center, health_top + TEXT_INSET, dark)
        if bar_top + bar_height <= height:
            shape(f"{side}-bar-track", bar_x, bar_top, bar_width, bar_height, dark)
            fill = health_color(health, maximum) if health else dark
            shape(f"{side}-bar-fill", bar_x, bar_top, max(1, bar_width * health / maximum), bar_height, fill)

        if castle_height < 24:
            continue
        palette = {"medium": main, "light": light, "dark": dark}
        if ended and side == winner:
            palette["light"] = "#E8B75D"
        left = center - 80 * scale
        shape(f"{side}-socle", left - 6, castle_base, 160 * scale + 12, 4,
              GOLD if ended and side == winner else "#638675")
        if width >= 360 and castle_height >= 40:
            # Une enseigne permanente reste visible même quand le château est détruit.
            shape(f"{side}-enseigne", left - 9, castle_top + .34 * castle_height, 4, .62 * castle_height, dark)
            shape(f"{side}-fanion", left - 18, castle_top + .34 * castle_height, 13, .17 * castle_height, light)
        lost = len(CASTLE) - ceil(len(CASTLE) * health / maximum)
        for part, x, y, w, h, tone in CASTLE[lost:]:
            shape(f"{side}-castle-{part}", left + x * scale, castle_top + y * scale, w * scale, h * scale,
                  palette[tone], dark, 1)
    return texts, shapes
