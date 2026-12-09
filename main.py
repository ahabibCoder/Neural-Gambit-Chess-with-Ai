import copy
import ctypes
import io
import math
import os
import random
import struct
import threading
import time
import wave
import pygame as p

import ai_engine
import engine
import xlsx_store

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
GAMES_DIR = os.path.join(BASE_DIR, "games")

DIMENSION = 8
MIN_WIDTH = 860
MIN_HEIGHT = 600
MAX_FPS = 60

# Dynamic layout globals (updated on startup & resize via updateLayout)
WIDTH = 1260
HEIGHT = 700
BOX_SIZE = 73
BOARD_SIZE = BOX_SIZE * DIMENSION
COURT_PAD = 24
COURT_SIZE = BOARD_SIZE + COURT_PAD * 2
EVAL_BAR_W = 28
MARGIN_Y = 24
COURT_X = 64
COURT_Y = 24
BOARD_X = COURT_X + COURT_PAD
BOARD_Y = COURT_Y + COURT_PAD
EVAL_X = 20
SIDEBAR_X = 740
SIDEBAR_W = 284
NEURAL_PANEL_X = 1038
NEURAL_PANEL_W = 244
SHOW_NEURAL_PANEL = True

BG_DARK = p.Color("#11161E")
CARD_BG = p.Color("#1A222E")
CARD_BORDER = p.Color("#2C3748")
TEXT_PRIMARY = p.Color("#F1F5F9")
TEXT_MUTED = p.Color("#94A3B8")
ACCENT_GOLD = p.Color("#E2B857")
ACCENT_TEAL = p.Color("#2EC4B6")
ACCENT_RED = p.Color("#EF4444")

COURT_THEMES = [
    {
        "name": "Emerald Court",
        "light": p.Color("#EEEED2"),
        "dark": p.Color("#4B7355"),
        "frame": p.Color("#241D17"),
        "trim": p.Color("#C9A24D"),
        "coord": p.Color("#D6C7A9"),
    },
    {
        "name": "Walnut Classic",
        "light": p.Color("#F0D9B5"),
        "dark": p.Color("#9E6B47"),
        "frame": p.Color("#291911"),
        "trim": p.Color("#D9AE62"),
        "coord": p.Color("#DEC8A8"),
    },
    {
        "name": "Obsidian Pro",
        "light": p.Color("#DCE3EA"),
        "dark": p.Color("#4A5D73"),
        "frame": p.Color("#1A2029"),
        "trim": p.Color("#60A5FA"),
        "coord": p.Color("#A8B8CC"),
    },
]

TIME_CONTROLS = [
    ("Unlimited", None, 0),
    ("3+2 Blitz", 180.0, 2.0),
    ("5+3 Blitz", 300.0, 3.0),
    ("10+0 Rapid", 600.0, 0.0),
]

CHESS_QUOTES = [
    ('"Chess is the struggle against the error."', "Johannes Zukertort"),
    ('"Tactics flow from a superior position."', "Bobby Fischer"),
    ('"You must take your opponent into a deep dark forest."', "Mikhail Tal"),
    ('"Chess is 99 percent tactics."', "Richard Teichmann"),
    ('"When you see a good move, look for a better one."', "Emanuel Lasker"),
]

RAW_IMAGES = {}
IMAGES = {}
SMALL_IMAGES = {}
_LAST_SCALED_BOX = 0
_FONT_CACHE = {}
_EMOJI_FONT_CACHE = {}

HUMAN_EMOJIS = [
    ("😎", "Easy!", "taunt"),
    ("😂", "Haha!", "taunt"),
    ("🔥", "Fire!", "hype"),
    ("🤔", "Hmm...", "think"),
    ("😡", "Bring it!", "taunt"),
    ("👏", "Well played!", "respect"),
]


class SoundBank:
    """Pure-Python synthesized wooden chess sound effects."""

    def __init__(self):
        self.enabled = True
        self.available = False
        self.sounds = {}
        try:
            if not p.mixer.get_init():
                p.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.sounds["move"] = self._makeTone(240, 0.065, decay=32, volume=0.35)
            self.sounds["capture"] = self._makeTone(170, 0.09, decay=26, volume=0.48, overtone=420)
            self.sounds["castle"] = self._makeDoubleTone(220, 280, 0.14)
            self.sounds["check"] = self._makeTone(520, 0.14, decay=18, volume=0.45, overtone=780)
            self.sounds["gameover"] = self._makeDoubleTone(392, 523, 0.28)
            self.available = True
        except Exception:
            self.available = False

    def _makeTone(self, freq, duration, decay=25, volume=0.4, overtone=0):
        sr = 22050
        n = int(sr * duration)
        buf = bytearray()
        for i in range(n):
            t = i / sr
            env = math.exp(-decay * t)
            val = math.sin(2 * math.pi * freq * t)
            if overtone:
                val = 0.65 * val + 0.35 * math.sin(2 * math.pi * overtone * t)
            sample = max(-32767, min(32767, int(32767 * volume * env * val)))
            buf.extend(struct.pack("<h", sample))
        return self._wavToSound(sr, bytes(buf))

    def _makeDoubleTone(self, f1, f2, duration):
        sr = 22050
        n = int(sr * duration)
        half = n // 2
        buf = bytearray()
        for i in range(n):
            t = i / sr
            freq = f1 if i < half else f2
            lt = t if i < half else (i - half) / sr
            env = math.exp(-22 * lt)
            sample = max(-32767, min(32767, int(32767 * 0.38 * env * math.sin(2 * math.pi * freq * lt))))
            buf.extend(struct.pack("<h", sample))
        return self._wavToSound(sr, bytes(buf))

    def _wavToSound(self, sr, pcm_bytes):
        bio = io.BytesIO()
        with wave.open(bio, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm_bytes)
        bio.seek(0)
        return p.mixer.Sound(file=bio)

    def play(self, name):
        if self.enabled and self.available and name in self.sounds:
            try:
                self.sounds[name].play()
            except Exception:
                pass


def loadImages():
    pieces = ["bR", "bN", "bB", "bQ", "bK", "bp", "wR", "wN", "wB", "wQ", "wK", "wp"]
    for piece in pieces:
        RAW_IMAGES[piece] = p.image.load(os.path.join(ASSETS_DIR, piece + ".png")).convert_alpha()
        SMALL_IMAGES[piece] = p.transform.smoothscale(RAW_IMAGES[piece], (20, 20))
    rescaleImages(BOX_SIZE)


def rescaleImages(box_size):
    global _LAST_SCALED_BOX
    if not RAW_IMAGES or _LAST_SCALED_BOX == box_size:
        return
    for piece, raw in RAW_IMAGES.items():
        IMAGES[piece] = p.transform.smoothscale(raw, (box_size, box_size))
    _LAST_SCALED_BOX = box_size


def updateLayout(win_w, win_h):
    """Recomputes all board, eval-bar, sidebar, and neural-panel coordinates for any window size."""
    global WIDTH, HEIGHT, BOX_SIZE, BOARD_SIZE, COURT_PAD, COURT_SIZE
    global EVAL_BAR_W, MARGIN_Y, COURT_X, COURT_Y, BOARD_X, BOARD_Y, EVAL_X
    global SIDEBAR_X, SIDEBAR_W, NEURAL_PANEL_X, NEURAL_PANEL_W

    WIDTH = max(MIN_WIDTH, int(win_w))
    HEIGHT = max(MIN_HEIGHT, int(win_h))

    show_np = SHOW_NEURAL_PANEL and WIDTH >= 1040
    NEURAL_PANEL_W = max(226, min(268, int(WIDTH * 0.20))) if show_np else 0
    gap_neural = 14 if show_np else 0

    SIDEBAR_W = max(274, min(336, int(WIDTH * (0.23 if show_np else 0.27))))
    EVAL_BAR_W = 26
    COURT_PAD = max(22, min(28, int(min(WIDTH, HEIGHT) * 0.034)))
    outer_pad = 16
    gap_eval = 12
    gap_side = 14

    avail_w = WIDTH - (outer_pad * 2 + EVAL_BAR_W + gap_eval + gap_side + SIDEBAR_W + gap_neural + NEURAL_PANEL_W)
    avail_h = HEIGHT - outer_pad * 2
    max_court = min(avail_w, avail_h)

    BOX_SIZE = max(48, (max_court - COURT_PAD * 2) // DIMENSION)
    BOARD_SIZE = BOX_SIZE * DIMENSION
    COURT_SIZE = BOARD_SIZE + COURT_PAD * 2

    total_w = EVAL_BAR_W + gap_eval + COURT_SIZE + gap_side + SIDEBAR_W + gap_neural + NEURAL_PANEL_W
    EVAL_X = max(12, (WIDTH - total_w) // 2)
    COURT_X = EVAL_X + EVAL_BAR_W + gap_eval
    COURT_Y = max(14, (HEIGHT - COURT_SIZE) // 2)
    BOARD_X = COURT_X + COURT_PAD
    BOARD_Y = COURT_Y + COURT_PAD
    SIDEBAR_X = COURT_X + COURT_SIZE + gap_side
    NEURAL_PANEL_X = SIDEBAR_X + SIDEBAR_W + gap_neural
    MARGIN_Y = COURT_Y

    rescaleImages(BOX_SIZE)


def handleWindowResize(event_w, event_h):
    new_w = max(MIN_WIDTH, event_w)
    new_h = max(MIN_HEIGHT, event_h)
    screen = p.display.set_mode((new_w, new_h), p.RESIZABLE)
    updateLayout(new_w, new_h)
    return screen


def getFont(size, bold=False, mono=False):
    key = (size, bold, mono)
    f = _FONT_CACHE.get(key)
    if f is None:
        names = "Consolas,Courier New" if mono else "Segoe UI,Arial"
        f = p.font.SysFont(names, size, bold=bold)
        _FONT_CACHE[key] = f
    return f


def getEmojiFont(size):
    f = _EMOJI_FONT_CACHE.get(size)
    if f is None:
        try:
            f = p.font.SysFont("segoeuiemoji,applecoloremoji,notocoloremoji,Segoe UI", size)
        except Exception:
            f = getFont(size)
        _EMOJI_FONT_CACHE[size] = f
    return f


def spawnFloatingReaction(reactions, emoji, text, speaker, color_hex="#2EC4B6", is_ai=False, is_rage=False):
    """Spawns a Ludo-King-style bottom-to-top floating emoji & commentary bubble."""
    base_x = (BOARD_X + int(BOARD_SIZE * (0.28 if is_ai else 0.72)))
    jitter_x = random.randint(-28, 28)
    reactions.append({
        "emoji": emoji,
        "text": text,
        "speaker": speaker,
        "color": p.Color(color_hex),
        "is_rage": is_rage,
        "base_x": base_x + jitter_x,
        "phase": random.uniform(0.0, 6.28),
        "created_at": time.perf_counter(),
        "duration": 3.3,
    })
    if len(reactions) > 8:
        del reactions[0]


def drawFloatingReactions(screen, reactions):
    """Animates floating reactions from bottom to top, fading out smoothly at the top."""
    if not reactions:
        return
    now = time.perf_counter()
    alive = []
    start_y = max(COURT_Y + 120, HEIGHT - 54)
    end_y = max(14, COURT_Y + 6)

    for item in reactions:
        t = (now - item["created_at"]) / item["duration"]
        if t >= 1.0:
            continue
        alive.append(item)

        ease = 1.0 - (1.0 - t) ** 1.45
        y = start_y - (start_y - end_y) * ease
        sway = math.sin(t * 7.2 + item["phase"]) * 14.0
        x = item["base_x"] + sway

        if t < 0.12:
            alpha = int(255 * (t / 0.12))
            scale = 0.78 + 0.28 * (t / 0.12)
        elif t > 0.70:
            alpha = int(255 * max(0.0, (1.0 - t) / 0.30))
            scale = 1.0
        else:
            alpha = 255
            scale = 1.0

        if alpha <= 4:
            continue

        em_surf = getEmojiFont(26).render(item["emoji"], True, TEXT_PRIMARY)
        spk_surf = getFont(10, bold=True).render(item["speaker"].upper(), True, item["color"])
        msg_surf = getFont(13, bold=True).render(item["text"], True, TEXT_PRIMARY)

        text_w = max(spk_surf.get_width(), msg_surf.get_width())
        pad_x, pad_y = 12, 8
        pill_w = min(BOARD_SIZE - 24, em_surf.get_width() + text_w + pad_x * 2 + 10)
        pill_h = max(em_surf.get_height(), spk_surf.get_height() + msg_surf.get_height()) + pad_y * 2

        card = p.Surface((pill_w, pill_h), p.SRCALPHA)
        bg_rgba = (68, 16, 24, 232) if item["is_rage"] else (15, 23, 42, 228)
        b_col = item["color"]
        p.draw.rect(card, bg_rgba, p.Rect(0, 0, pill_w, pill_h), border_radius=16)
        p.draw.rect(card, (b_col.r, b_col.g, b_col.b, 235), p.Rect(0, 0, pill_w, pill_h), width=2, border_radius=16)

        card.blit(em_surf, (pad_x, (pill_h - em_surf.get_height()) // 2))
        tx = pad_x + em_surf.get_width() + 8
        card.blit(spk_surf, (tx, pad_y - 1))
        card.blit(msg_surf, (tx, pad_y + spk_surf.get_height() + 1))

        if abs(scale - 1.0) > 0.02:
            sw = max(16, int(pill_w * scale))
            sh = max(16, int(pill_h * scale))
            card = p.transform.smoothscale(card, (sw, sh))

        card.set_alpha(alpha)
        draw_x = max(BOARD_X + 6, min(BOARD_X + BOARD_SIZE - card.get_width() - 6, int(x - card.get_width() // 2)))
        draw_y = int(y - card.get_height() // 2)
        screen.blit(card, (draw_x, draw_y))

    reactions[:] = alive


def renderFitText(text, size, color, max_width, bold=False, mono=False):
    """Renders text guaranteed to stay within max_width without overlapping adjacent UI."""
    font = getFont(size, bold=bold, mono=mono)
    surf = font.render(text, True, color)
    if surf.get_width() <= max_width:
        return surf
    # Try slightly smaller font first, then ellipsis
    if size > 11:
        small = getFont(size - 1, bold=bold, mono=mono)
        surf2 = small.render(text, True, color)
        if surf2.get_width() <= max_width:
            return surf2
        font = small
    t = text
    while len(t) > 3 and font.size(t + "...")[0] > max_width:
        t = t[:-1]
    return font.render(t + "...", True, color)


def boardToScreen(row, col, flipped):
    if flipped:
        return BOARD_X + (7 - col) * BOX_SIZE, BOARD_Y + (7 - row) * BOX_SIZE
    return BOARD_X + col * BOX_SIZE, BOARD_Y + row * BOX_SIZE


def screenToBoard(mx, my, flipped):
    if not (BOARD_X <= mx < BOARD_X + BOARD_SIZE and BOARD_Y <= my < BOARD_Y + BOARD_SIZE):
        return None
    c = (mx - BOARD_X) // BOX_SIZE
    r = (my - BOARD_Y) // BOX_SIZE
    return (7 - r, 7 - c) if flipped else (r, c)


def formatClock(seconds):
    if seconds is None:
        return "--:--"
    s = max(0.0, seconds)
    if s < 20.0:
        return f"0:{s:04.1f}"
    mins = int(s) // 60
    secs = int(s) % 60
    return f"{mins:02d}:{secs:02d}"


def getCapturedPieces(board):
    start_counts = {"Q": 1, "R": 2, "B": 2, "N": 2, "p": 8}
    values = {"Q": 9, "R": 5, "B": 3, "N": 3, "p": 1}
    w_on_board = {k: 0 for k in start_counts}
    b_on_board = {k: 0 for k in start_counts}
    for r in range(8):
        for c in range(8):
            piece = board[r][c]
            if piece != "--" and piece[1] != "K":
                if piece[0] == "w":
                    w_on_board[piece[1]] += 1
                else:
                    b_on_board[piece[1]] += 1

    captured_by_white, captured_by_black = [], []
    w_mat = b_mat = 0
    for pt in ("Q", "R", "B", "N", "p"):
        w_mat += w_on_board[pt] * values[pt]
        b_mat += b_on_board[pt] * values[pt]
        captured_by_white.extend(["b" + pt] * max(0, start_counts[pt] - b_on_board[pt]))
        captured_by_black.extend(["w" + pt] * max(0, start_counts[pt] - w_on_board[pt]))
    return captured_by_white, captured_by_black, w_mat - b_mat


def drawArrow(surface, start_sq, end_sq, flipped, color=(46, 196, 182, 185), width=8):
    x1, y1 = boardToScreen(start_sq[0], start_sq[1], flipped)
    x2, y2 = boardToScreen(end_sq[0], end_sq[1], flipped)
    cx1, cy1 = x1 + BOX_SIZE // 2, y1 + BOX_SIZE // 2
    cx2, cy2 = x2 + BOX_SIZE // 2, y2 + BOX_SIZE // 2
    dx, dy = cx2 - cx1, cy2 - cy1
    dist = math.hypot(dx, dy)
    if dist < 10:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux

    arrow_surf = p.Surface((WIDTH, HEIGHT), p.SRCALPHA)
    p.draw.line(arrow_surf, color, (cx1, cy1), (cx2 - ux * 16, cy2 - uy * 16), width)
    tip = (cx2 - ux * 3, cy2 - uy * 3)
    left = (cx2 - ux * 22 + px * 13, cy2 - uy * 22 + py * 13)
    right = (cx2 - ux * 22 - px * 13, cy2 - uy * 22 - py * 13)
    p.draw.polygon(arrow_surf, color, [tip, left, right])
    surface.blit(arrow_surf, (0, 0))


def drawStartMenu(screen, clock, selected_theme_idx, selected_tc_idx, player_name):
    human_is_white = True
    editing_name = False
    quote_text, quote_author = random.choice(CHESS_QUOTES)

    while True:
        mouse_pos = p.mouse.get_pos()
        screen.fill(BG_DARK)

        # Subtle tiled background
        watermark = p.Surface((WIDTH, HEIGHT), p.SRCALPHA)
        tile_w = max(80, WIDTH // 8)
        tile_h = max(60, HEIGHT // 8)
        for r in range(9):
            for c in range(9):
                if (r + c) % 2 == 0:
                    p.draw.rect(watermark, (255, 255, 255, 5), p.Rect(c * tile_w, r * tile_h, tile_w, tile_h))
        screen.blit(watermark, (0, 0))

        cx = WIDTH // 2
        top_y = max(20, (HEIGHT - 580) // 2)

        # Header block
        title_surf = getFont(40, bold=True).render("NEURAL GAMBIT", True, TEXT_PRIMARY)
        screen.blit(title_surf, (cx - title_surf.get_width() // 2, top_y))

        badge_surf = renderFitText(
            "LOCAL NEURAL CHESS AI  •  ALPHA-BETA  •  XLSX ANALYTICS", 13, ACCENT_GOLD, WIDTH - 40, bold=True
        )
        screen.blit(badge_surf, (cx - badge_surf.get_width() // 2, top_y + 48))

        q_surf = renderFitText(f"{quote_text} — {quote_author}", 13, TEXT_MUTED, WIDTH - 60)
        screen.blit(q_surf, (cx - q_surf.get_width() // 2, top_y + 72))

        # Player Name Box
        name_box = p.Rect(cx - 165, top_y + 100, 330, 34)
        p.draw.rect(screen, p.Color("#1E293B") if editing_name else CARD_BG, name_box, border_radius=8)
        p.draw.rect(screen, ACCENT_TEAL if editing_name else CARD_BORDER, name_box, width=2 if editing_name else 1, border_radius=8)
        disp_name = player_name + ("|" if editing_name and int(time.perf_counter() * 2) % 2 == 0 else "")
        n_lbl = renderFitText(f"Player Name:  {disp_name}", 14, TEXT_PRIMARY, name_box.w - 20)
        screen.blit(n_lbl, n_lbl.get_rect(center=name_box.center))

        # Two Symmetrical Mode Cards (all controls neatly INSIDE each card)
        card_w = min(380, (WIDTH - 96) // 2)
        card_h = 210
        gap = 28
        start_x = cx - card_w - gap // 2
        card_y = top_y + 150

        pvai_rect = p.Rect(start_x, card_y, card_w, card_h)
        pvp_rect = p.Rect(start_x + card_w + gap, card_y, card_w, card_h)

        icon_size = 54
        pvai_icon = p.transform.smoothscale(RAW_IMAGES["wK" if human_is_white else "bK"], (icon_size, icon_size))
        pvp_icon = p.transform.smoothscale(RAW_IMAGES["wQ"], (icon_size, icon_size))

        # Card 1: Player vs AI
        pvai_hover = pvai_rect.collidepoint(mouse_pos)
        p.draw.rect(screen, p.Color("#202B3A") if pvai_hover else CARD_BG, pvai_rect, border_radius=14)
        p.draw.rect(screen, ACCENT_GOLD if pvai_hover else CARD_BORDER, pvai_rect, width=2, border_radius=14)

        screen.blit(pvai_icon, (pvai_rect.x + 18, pvai_rect.y + 16))
        tx = pvai_rect.x + 18 + icon_size + 12
        tw = pvai_rect.right - tx - 16
        screen.blit(renderFitText("Player vs AI", 20, TEXT_PRIMARY, tw, bold=True), (tx, pvai_rect.y + 16))
        screen.blit(renderFitText("Pre-Calculating Master Brain", 13, TEXT_MUTED, tw), (tx, pvai_rect.y + 44))
        screen.blit(
            renderFitText("Pondering • Threat Scan • Traps", 12, ACCENT_TEAL, pvai_rect.w - 36, bold=True),
            (pvai_rect.x + 18, pvai_rect.y + 78),
        )

        pill_gap = 12
        pill_w = (pvai_rect.w - 36 - pill_gap) // 2
        white_pill = p.Rect(pvai_rect.x + 18, pvai_rect.y + 108, pill_w, 34)
        black_pill = p.Rect(white_pill.right + pill_gap, pvai_rect.y + 108, pill_w, 34)
        p.draw.rect(screen, ACCENT_GOLD if human_is_white else p.Color("#273244"), white_pill, border_radius=8)
        p.draw.rect(screen, ACCENT_GOLD if not human_is_white else p.Color("#273244"), black_pill, border_radius=8)
        w_lbl = renderFitText("Play White", 13, p.Color("#11161E") if human_is_white else TEXT_PRIMARY, pill_w - 10, bold=True)
        b_lbl = renderFitText("Play Black", 13, p.Color("#11161E") if not human_is_white else TEXT_PRIMARY, pill_w - 10, bold=True)
        screen.blit(w_lbl, w_lbl.get_rect(center=white_pill.center))
        screen.blit(b_lbl, b_lbl.get_rect(center=black_pill.center))

        play_ai_btn = p.Rect(pvai_rect.x + 18, pvai_rect.y + 154, pvai_rect.w - 36, 40)
        p.draw.rect(screen, p.Color("#F0C96D") if play_ai_btn.collidepoint(mouse_pos) else ACCENT_GOLD, play_ai_btn, border_radius=10)
        ai_lbl = renderFitText(
            f"Start vs Master AI ({'White' if human_is_white else 'Black'})", 14, p.Color("#11161E"), play_ai_btn.w - 16, bold=True
        )
        screen.blit(ai_lbl, ai_lbl.get_rect(center=play_ai_btn.center))

        # Card 2: Player vs Player
        pvp_hover = pvp_rect.collidepoint(mouse_pos)
        p.draw.rect(screen, p.Color("#202B3A") if pvp_hover else CARD_BG, pvp_rect, border_radius=14)
        p.draw.rect(screen, ACCENT_TEAL if pvp_hover else CARD_BORDER, pvp_rect, width=2, border_radius=14)

        screen.blit(pvp_icon, (pvp_rect.x + 18, pvp_rect.y + 16))
        tx2 = pvp_rect.x + 18 + icon_size + 12
        tw2 = pvp_rect.right - tx2 - 16
        screen.blit(renderFitText("Player vs Player", 20, TEXT_PRIMARY, tw2, bold=True), (tx2, pvp_rect.y + 16))
        screen.blit(renderFitText("Local 2-Player Match", 13, TEXT_MUTED, tw2), (tx2, pvp_rect.y + 44))
        screen.blit(
            renderFitText("Clocks • Arrows • XLSX Score Log", 12, ACCENT_GOLD, pvp_rect.w - 36, bold=True),
            (pvp_rect.x + 18, pvp_rect.y + 78),
        )
        screen.blit(
            renderFitText("Full Castling, PGN & Move Review", 12, TEXT_MUTED, pvp_rect.w - 36),
            (pvp_rect.x + 18, pvp_rect.y + 114),
        )

        start_pvp_btn = p.Rect(pvp_rect.x + 18, pvp_rect.y + 154, pvp_rect.w - 36, 40)
        p.draw.rect(screen, ACCENT_TEAL if start_pvp_btn.collidepoint(mouse_pos) else p.Color("#238B82"), start_pvp_btn, border_radius=10)
        pvp_lbl = renderFitText("Start 2-Player Match", 14, p.Color("#0B131A"), start_pvp_btn.w - 16, bold=True)
        screen.blit(pvp_lbl, pvp_lbl.get_rect(center=start_pvp_btn.center))

        # Time Control Selector
        tc_y = card_y + card_h + 20
        tc_title = renderFitText("Time Control (Chess Clock)", 13, TEXT_MUTED, WIDTH - 40)
        screen.blit(tc_title, (cx - tc_title.get_width() // 2, tc_y))
        tc_w = min(156, (WIDTH - 120) // 4)
        tc_h, tc_gap = 36, 14
        tc_start_x = cx - (4 * tc_w + 3 * tc_gap) // 2
        tc_rects = []
        for idx, (tc_name, _, _) in enumerate(TIME_CONTROLS):
            r = p.Rect(tc_start_x + idx * (tc_w + tc_gap), tc_y + 22, tc_w, tc_h)
            tc_rects.append((r, idx))
            sel = idx == selected_tc_idx
            p.draw.rect(screen, p.Color("#253244") if sel else CARD_BG, r, border_radius=9)
            p.draw.rect(screen, ACCENT_TEAL if sel else CARD_BORDER, r, width=2 if sel else 1, border_radius=9)
            t_surf = renderFitText(tc_name, 13, TEXT_PRIMARY if sel else TEXT_MUTED, r.w - 12, bold=True)
            screen.blit(t_surf, t_surf.get_rect(center=r.center))

        # Court Theme Selector
        th_y = tc_y + 72
        th_title = renderFitText("Chess Court Style", 13, TEXT_MUTED, WIDTH - 40)
        screen.blit(th_title, (cx - th_title.get_width() // 2, th_y))
        sw_w = min(186, (WIDTH - 100) // 3)
        sw_h, sw_gap = 42, 16
        sw_start_x = cx - (3 * sw_w + 2 * sw_gap) // 2
        swatch_rects = []
        for idx, theme in enumerate(COURT_THEMES):
            r = p.Rect(sw_start_x + idx * (sw_w + sw_gap), th_y + 22, sw_w, sw_h)
            swatch_rects.append((r, idx))
            sel = idx == selected_theme_idx
            p.draw.rect(screen, CARD_BG, r, border_radius=10)
            p.draw.rect(screen, theme["trim"] if sel else CARD_BORDER, r, width=2 if sel else 1, border_radius=10)
            px, py = r.x + 10, r.y + 8
            p.draw.rect(screen, theme["light"], p.Rect(px, py, 13, 13))
            p.draw.rect(screen, theme["dark"], p.Rect(px + 13, py, 13, 13))
            p.draw.rect(screen, theme["dark"], p.Rect(px, py + 13, 13, 13))
            p.draw.rect(screen, theme["light"], p.Rect(px + 13, py + 13, 13, 13))
            lbl = renderFitText(theme["name"], 13, TEXT_PRIMARY if sel else TEXT_MUTED, r.w - 48, bold=True)
            screen.blit(lbl, (px + 34, r.centery - lbl.get_height() // 2))

        footer = renderFitText(
            "Resize or Maximize window anytime  •  Scores & moves auto-saved to chess_analytics.xlsx",
            12, TEXT_MUTED, WIDTH - 40
        )
        screen.blit(footer, (cx - footer.get_width() // 2, th_y + 78))

        p.display.flip()
        clock.tick(MAX_FPS)

        for e in p.event.get():
            if e.type == p.QUIT:
                return None
            elif e.type == p.VIDEORESIZE:
                screen = handleWindowResize(e.w, e.h)
            elif e.type == p.KEYDOWN and editing_name:
                if e.key in (p.K_RETURN, p.K_ESCAPE):
                    editing_name = False
                    if not player_name.strip():
                        player_name = "Player"
                elif e.key == p.K_BACKSPACE:
                    player_name = player_name[:-1]
                elif len(player_name) < 16 and e.unicode.isprintable() and e.unicode not in '\\/:*?"<>|':
                    player_name += e.unicode
            elif e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                if name_box.collidepoint(e.pos):
                    editing_name = True
                    continue
                editing_name = False
                clean_name = player_name.strip() or "Player"
                if white_pill.collidepoint(e.pos):
                    human_is_white = True
                elif black_pill.collidepoint(e.pos):
                    human_is_white = False
                elif play_ai_btn.collidepoint(e.pos):
                    return (screen, "pvai", human_is_white, selected_theme_idx, selected_tc_idx, clean_name)
                elif start_pvp_btn.collidepoint(e.pos) or pvp_rect.collidepoint(e.pos):
                    return (screen, "pvp", True, selected_theme_idx, selected_tc_idx, clean_name)
                elif pvai_rect.collidepoint(e.pos):
                    return (screen, "pvai", human_is_white, selected_theme_idx, selected_tc_idx, clean_name)
                else:
                    for r, idx in tc_rects:
                        if r.collidepoint(e.pos):
                            selected_tc_idx = idx
                    for r, idx in swatch_rects:
                        if r.collidepoint(e.pos):
                            selected_theme_idx = idx


def drawEvalBar(screen, eval_cp, display_ratio, flipped):
    if abs(eval_cp) >= ai_engine.CHECKMATE - 500:
        target = 0.98 if eval_cp > 0 else 0.02
    else:
        target = 1.0 / (1.0 + math.exp(-eval_cp / 260.0))
        target = max(0.04, min(0.96, target))

    display_ratio += (target - display_ratio) * 0.16

    bar_rect = p.Rect(EVAL_X, BOARD_Y, EVAL_BAR_W, BOARD_SIZE)
    p.draw.rect(screen, p.Color("#1E242E"), bar_rect, border_radius=6)

    white_h = int(BOARD_SIZE * display_ratio)
    if not flipped:
        black_rect = p.Rect(EVAL_X, BOARD_Y, EVAL_BAR_W, BOARD_SIZE - white_h)
        white_rect = p.Rect(EVAL_X, BOARD_Y + (BOARD_SIZE - white_h), EVAL_BAR_W, white_h)
    else:
        white_rect = p.Rect(EVAL_X, BOARD_Y, EVAL_BAR_W, white_h)
        black_rect = p.Rect(EVAL_X, BOARD_Y + white_h, EVAL_BAR_W, BOARD_SIZE - white_h)

    p.draw.rect(screen, p.Color("#252B36"), black_rect)
    p.draw.rect(screen, p.Color("#EDEFF2"), white_rect)
    p.draw.rect(screen, CARD_BORDER, bar_rect, width=1, border_radius=6)

    font = getFont(10, bold=True)
    label = "M" if abs(eval_cp) >= ai_engine.CHECKMATE - 500 else f"{abs(eval_cp) / 100:.1f}"
    if eval_cp >= 0 and white_rect.h >= 20:
        txt = font.render(label, True, p.Color("#11161E"))
        y_pos = white_rect.bottom - 16 if not flipped else white_rect.top + 4
        screen.blit(txt, (bar_rect.centerx - txt.get_width() // 2, y_pos))
    elif eval_cp < 0 and black_rect.h >= 20:
        txt = font.render(label, True, p.Color("#F1F5F9"))
        y_pos = black_rect.top + 4 if not flipped else black_rect.bottom - 16
        screen.blit(txt, (bar_rect.centerx - txt.get_width() // 2, y_pos))
    return display_ratio


def drawCourtAndBoard(screen, theme, flipped):
    court_rect = p.Rect(COURT_X, COURT_Y, COURT_SIZE, COURT_SIZE)
    p.draw.rect(screen, theme["frame"], court_rect, border_radius=12)
    p.draw.rect(screen, theme["trim"], court_rect, width=2, border_radius=12)

    inner_border = p.Rect(BOARD_X - 2, BOARD_Y - 2, BOARD_SIZE + 4, BOARD_SIZE + 4)
    p.draw.rect(screen, theme["trim"], inner_border, width=2)

    for r in range(8):
        for c in range(8):
            color = theme["light"] if (r + c) % 2 == 0 else theme["dark"]
            sx, sy = boardToScreen(r, c, flipped)
            p.draw.rect(screen, color, p.Rect(sx, sy, BOX_SIZE, BOX_SIZE))

    coord_font = getFont(12, bold=True, mono=True)
    files = "hgfedcba" if flipped else "abcdefgh"
    ranks = "12345678" if flipped else "87654321"
    for i in range(8):
        f_surf = coord_font.render(files[i], True, theme["coord"])
        fx = BOARD_X + i * BOX_SIZE + BOX_SIZE // 2 - f_surf.get_width() // 2
        screen.blit(f_surf, (fx, BOARD_Y + BOARD_SIZE + 4))
        screen.blit(f_surf, (fx, COURT_Y + 4))

        r_surf = coord_font.render(ranks[i], True, theme["coord"])
        ry = BOARD_Y + i * BOX_SIZE + BOX_SIZE // 2 - r_surf.get_height() // 2
        screen.blit(r_surf, (COURT_X + 7, ry))
        screen.blit(r_surf, (BOARD_X + BOARD_SIZE + 8, ry))


def drawHighlights(screen, gs, display_board, valid_moves, selected_sq, premove, marked_squares, arrows, hint_move, flipped, is_live):
    overlay = p.Surface((BOX_SIZE, BOX_SIZE), p.SRCALPHA)

    if is_live and gs.move_log:
        last = gs.move_log[-1]
        overlay.fill((245, 200, 66, 75))
        for r, c in ((last.start_row, last.start_col), (last.end_row, last.end_col)):
            sx, sy = boardToScreen(r, c, flipped)
            screen.blit(overlay, (sx, sy))

    for mr, mc in marked_squares:
        sx, sy = boardToScreen(mr, mc, flipped)
        overlay.fill((239, 68, 68, 105))
        screen.blit(overlay, (sx, sy))

    if premove is not None:
        overlay.fill((251, 146, 60, 105))
        for r, c in premove:
            sx, sy = boardToScreen(r, c, flipped)
            screen.blit(overlay, (sx, sy))

    if is_live and gs.in_check:
        kr, kc = gs.white_king_location if gs.white_to_move else gs.black_king_location
        sx, sy = boardToScreen(kr, kc, flipped)
        check_surf = p.Surface((BOX_SIZE, BOX_SIZE), p.SRCALPHA)
        p.draw.circle(check_surf, (239, 68, 68, 175), (BOX_SIZE // 2, BOX_SIZE // 2), BOX_SIZE // 2 - 2)
        screen.blit(check_surf, (sx, sy))

    if is_live and selected_sq is not None:
        sr, sc = selected_sq
        piece = display_board[sr][sc]
        if piece[0] == ("w" if gs.white_to_move else "b"):
            sx, sy = boardToScreen(sr, sc, flipped)
            overlay.fill((56, 189, 248, 95))
            screen.blit(overlay, (sx, sy))
            p.draw.rect(screen, p.Color("#38BDF8"), p.Rect(sx, sy, BOX_SIZE, BOX_SIZE), width=2)

            for move in valid_moves:
                if move.start_row == sr and move.start_col == sc:
                    tx, ty = boardToScreen(move.end_row, move.end_col, flipped)
                    hint_surf = p.Surface((BOX_SIZE, BOX_SIZE), p.SRCALPHA)
                    if move.is_castle_move:
                        p.draw.circle(hint_surf, (226, 184, 87, 170), (BOX_SIZE // 2, BOX_SIZE // 2), max(10, BOX_SIZE // 5))
                        p.draw.circle(hint_surf, (226, 184, 87, 220), (BOX_SIZE // 2, BOX_SIZE // 2), BOX_SIZE // 2 - 6, width=3)
                        screen.blit(hint_surf, (tx, ty))
                        c_lbl = getFont(11, bold=True).render("O-O-O" if move.end_col == 2 else "O-O", True, p.Color("#11161E"))
                        pill = p.Rect(0, 0, c_lbl.get_width() + 8, 16)
                        pill.center = (tx + BOX_SIZE // 2, ty + BOX_SIZE - 10)
                        p.draw.rect(screen, ACCENT_GOLD, pill, border_radius=6)
                        screen.blit(c_lbl, c_lbl.get_rect(center=pill.center))
                        rook_col = 7 if move.end_col == 6 else 0
                        rx, ry = boardToScreen(move.end_row, rook_col, flipped)
                        p.draw.rect(screen, ACCENT_GOLD, p.Rect(rx + 2, ry + 2, BOX_SIZE - 4, BOX_SIZE - 4), width=2, border_radius=6)
                    elif move.is_capture or move.is_enpassant_move:
                        p.draw.circle(hint_surf, (17, 22, 30, 120), (BOX_SIZE // 2, BOX_SIZE // 2), BOX_SIZE // 2 - 4, width=5)
                        screen.blit(hint_surf, (tx, ty))
                    else:
                        p.draw.circle(hint_surf, (17, 22, 30, 90), (BOX_SIZE // 2, BOX_SIZE // 2), max(8, BOX_SIZE // 7))
                        screen.blit(hint_surf, (tx, ty))

            # If player selected a Rook and castling on that side is legal, highlight the King!
            if piece[1] == "R" and sc in (0, 7):
                for move in valid_moves:
                    if move.is_castle_move and move.start_row == sr:
                        if (sc == 7 and move.end_col == 6) or (sc == 0 and move.end_col == 2):
                            kx, ky = boardToScreen(move.start_row, move.start_col, flipped)
                            p.draw.rect(screen, ACCENT_GOLD, p.Rect(kx + 2, ky + 2, BOX_SIZE - 4, BOX_SIZE - 4), width=3, border_radius=6)
                            c_lbl = getFont(11, bold=True).render("O-O-O" if sc == 0 else "O-O", True, p.Color("#11161E"))
                            pill = p.Rect(0, 0, c_lbl.get_width() + 8, 16)
                            pill.center = (kx + BOX_SIZE // 2, ky + BOX_SIZE - 10)
                            p.draw.rect(screen, ACCENT_GOLD, pill, border_radius=6)
                            screen.blit(c_lbl, c_lbl.get_rect(center=pill.center))

    if is_live and hint_move is not None:
        drawArrow(
            screen,
            (hint_move.start_row, hint_move.start_col),
            (hint_move.end_row, hint_move.end_col),
            flipped,
            color=(46, 196, 182, 200),
            width=9,
        )

    for a_start, a_end in arrows:
        drawArrow(screen, a_start, a_end, flipped, color=(245, 158, 11, 200), width=8)


def drawLiveThinkingArrow(screen, ai, ai_thinking, flipped):
    """Draws a subtle live cyan arrow showing the move MasterAI is currently scanning."""
    if not ai_thinking:
        return
    sq_pair = getattr(ai, "live_thought", {}).get("current_sq")
    if sq_pair is not None:
        drawArrow(screen, sq_pair[0], sq_pair[1], flipped, color=(56, 189, 248, 115), width=6)


def drawPieces(screen, board, flipped, skip_squares=()):
    for r in range(8):
        for c in range(8):
            if (r, c) in skip_squares:
                continue
            piece = board[r][c]
            if piece != "--":
                sx, sy = boardToScreen(r, c, flipped)
                screen.blit(IMAGES[piece], (sx, sy))


def drawSidebar(
    screen, gs, display_board, mode, human_is_white, player_name, ai, ai_thinking, pondering,
    w_clock, b_clock, last_review, sound_on, view_ply, total_plies, toast_msg, mouse_pos
):
    buttons = {}
    cap_by_w, cap_by_b, mat_diff = getCapturedPieces(display_board)
    top_is_white = False if mode == "pvp" else (not human_is_white)
    top_title = "Player 2" if mode == "pvp" else ("Master AI" if not top_is_white else "Master AI (W)")
    bot_title = player_name if mode == "pvp" else (player_name if human_is_white else f"{player_name} (B)")

    card_h = 70
    info_h = 116 if mode == "pvai" else 52
    controls_h = 104
    emoji_h = 34
    gap = 8

    def drawPlayerCard(y, title, is_white_side, is_turn, captured_list, advantage, clock_val, is_ai_card=False):
        rect = p.Rect(SIDEBAR_X, y, SIDEBAR_W, card_h)
        is_raging = is_ai_card and getattr(ai, "rage_level", 0) >= 2
        p.draw.rect(screen, p.Color("#2A151B") if is_raging else CARD_BG, rect, border_radius=10)
        border_col = ACCENT_RED if is_raging else (ACCENT_GOLD if is_turn else CARD_BORDER)
        p.draw.rect(screen, border_col, rect, width=2 if (is_turn or is_raging) else 1, border_radius=10)

        badge_col = p.Color("#F1F5F9") if is_white_side else p.Color("#334155")
        p.draw.circle(screen, badge_col, (rect.x + 18, rect.y + 20), 8)
        p.draw.circle(screen, ACCENT_GOLD if is_turn else CARD_BORDER, (rect.x + 18, rect.y + 20), 8, width=2)

        # Reserve right area for status/clock so title NEVER overlaps it
        right_reserve = 96 if clock_val is None else 76
        title_max_w = rect.w - 32 - right_reserve
        display_title = title
        if is_ai_card:
            mood_icons = ("🧠", "⚡", "😤", "😡")
            m_ic = mood_icons[min(3, getattr(ai, "rage_level", 0))]
            display_title = f"{title} {m_ic}"
            screen.blit(getEmojiFont(14).render(m_ic, True, TEXT_PRIMARY), (rect.x + 32, rect.y + 10))
            screen.blit(renderFitText(title, 15, TEXT_PRIMARY, title_max_w - 22, bold=True), (rect.x + 54, rect.y + 10))
        else:
            screen.blit(renderFitText(display_title, 15, TEXT_PRIMARY, title_max_w, bold=True), (rect.x + 32, rect.y + 10))

        if clock_val is not None:
            low_time = clock_val < 20.0
            c_bg = p.Color("#451A1A") if (low_time and is_turn) else (p.Color("#263244") if is_turn else p.Color("#141A23"))
            c_fg = p.Color("#FCA5A5") if low_time else (ACCENT_GOLD if is_turn else TEXT_MUTED)
            c_rect = p.Rect(rect.right - 72, rect.y + 8, 62, 24)
            p.draw.rect(screen, c_bg, c_rect, border_radius=6)
            c_txt = getFont(14, bold=True, mono=True).render(formatClock(clock_val), True, c_fg)
            screen.blit(c_txt, c_txt.get_rect(center=c_rect.center))
        elif is_ai_card and ai_thinking:
            st = getFont(12, bold=True).render("Thinking...", True, ACCENT_TEAL)
            screen.blit(st, (rect.right - st.get_width() - 10, rect.y + 12))
        elif is_ai_card and pondering:
            st = getFont(12).render("Pre-Calc...", True, p.Color("#60A5FA"))
            screen.blit(st, (rect.right - st.get_width() - 10, rect.y + 12))
        elif is_turn:
            st = getFont(12, bold=True).render("Turn", True, ACCENT_GOLD)
            screen.blit(st, (rect.right - st.get_width() - 10, rect.y + 12))

        cx, cy = rect.x + 10, rect.y + 40
        max_icons = max(4, (rect.w - 52) // 16)
        for idx, cp in enumerate(captured_list[:max_icons]):
            screen.blit(SMALL_IMAGES[cp], (cx + idx * 16, cy))
        if advantage > 0:
            adv_s = getFont(12, bold=True).render(f"+{advantage}", True, ACCENT_GOLD)
            screen.blit(adv_s, (rect.right - adv_s.get_width() - 10, cy + 2))

    if mode == "pvai":
        top_adv = mat_diff if top_is_white else -mat_diff
        bot_adv = -top_adv
        top_clk = w_clock if top_is_white else b_clock
        bot_clk = b_clock if top_is_white else w_clock
        drawPlayerCard(
            COURT_Y, top_title, top_is_white, gs.white_to_move == top_is_white,
            cap_by_w if top_is_white else cap_by_b, top_adv, top_clk, is_ai_card=True,
        )
    else:
        drawPlayerCard(COURT_Y, top_title, False, not gs.white_to_move, cap_by_b, -mat_diff, b_clock)

    # Opening + Self-Training + Move Review Box
    info_rect = p.Rect(SIDEBAR_X, COURT_Y + card_h + gap, SIDEBAR_W, info_h)
    p.draw.rect(screen, CARD_BG, info_rect, border_radius=10)
    p.draw.rect(screen, CARD_BORDER, info_rect, width=1, border_radius=10)

    inner_w = info_rect.w - 20
    opening = ai_engine.detectOpeningName(gs.move_log)
    screen.blit(renderFitText(opening, 13, ACCENT_GOLD, inner_w, bold=True), (info_rect.x + 10, info_rect.y + 7))

    if mode == "pvai":
        prof = ai.profiler
        depth_txt = "Book" if ai.last_depth == 0 and len(gs.move_log) > 0 else f"D{ai.last_depth}"
        screen.blit(renderFitText(f"Style: {prof.style_label}", 12, TEXT_PRIMARY, inner_w), (info_rect.x + 10, info_rect.y + 29))

        right_tag = renderFitText(f"AI {depth_txt}", 12, TEXT_MUTED, 70)
        left_max = inner_w - right_tag.get_width() - 8
        if last_review is not None:
            r_label, r_col = last_review
            left_surf = renderFitText(f"Move: {r_label}", 12, p.Color(r_col), left_max, bold=True)
        else:
            left_surf = renderFitText(prof.style_detail, 12, TEXT_MUTED, left_max)
        screen.blit(left_surf, (info_rect.x + 10, info_rect.y + 49))
        screen.blit(right_tag, (info_rect.right - right_tag.get_width() - 10, info_rect.y + 49))

        pred_str = f"Pred: {ai.predicted_hits}/{ai.predicted_total}" if ai.predicted_total else f"Threats: {ai.last_threat_count}"
        p_surf = renderFitText(pred_str, 12, TEXT_MUTED, 95)
        nn_pos = ai.neural.positions_trained if getattr(ai, "neural", None) else 0
        learned_str = f"NN: {nn_pos}p | {ai.trainer.games_learned}g"
        l_surf = renderFitText(learned_str, 12, ACCENT_TEAL, inner_w - p_surf.get_width() - 8)
        screen.blit(l_surf, (info_rect.x + 10, info_rect.y + 70))
        screen.blit(p_surf, (info_rect.right - p_surf.get_width() - 10, info_rect.y + 70))

        mood_col = ACCENT_RED if ai.rage_level >= 2 else (ACCENT_GOLD if ai.rage_level == 1 else ACCENT_TEAL)
        comm = getattr(ai, "last_commentary", "Neural Core online.")
        screen.blit(renderFitText(f"[{ai.mood_label}] {comm}", 11, mood_col, inner_w, bold=True), (info_rect.x + 10, info_rect.y + 92))
    else:
        view_lbl = f"Review {view_ply}/{total_plies}" if view_ply is not None else f"Move {len(gs.move_log) // 2 + 1}"
        screen.blit(renderFitText(view_lbl, 12, TEXT_MUTED, inner_w), (info_rect.x + 10, info_rect.y + 28))

    # Move Log stretches cleanly to fill remaining height matching COURT_SIZE
    log_top = info_rect.bottom + gap
    bot_card_y = COURT_Y + COURT_SIZE - emoji_h - gap - controls_h - gap - card_h
    log_h = max(84, bot_card_y - gap - log_top)
    log_rect = p.Rect(SIDEBAR_X, log_top, SIDEBAR_W, log_h)
    p.draw.rect(screen, CARD_BG, log_rect, border_radius=10)
    p.draw.rect(screen, CARD_BORDER, log_rect, width=1, border_radius=10)

    hdr_txt = "MOVE LOG" if view_ply is None else f"REVIEW {view_ply}/{total_plies}"
    screen.blit(renderFitText(hdr_txt, 12, TEXT_MUTED, log_rect.w - 76, bold=True), (log_rect.x + 10, log_rect.y + 7))

    prev_b = p.Rect(log_rect.right - 56, log_rect.y + 5, 22, 18)
    next_b = p.Rect(log_rect.right - 30, log_rect.y + 5, 22, 18)
    buttons["hist_prev"] = prev_b
    buttons["hist_next"] = next_b
    for rb, sym in ((prev_b, "<"), (next_b, ">")):
        p.draw.rect(screen, p.Color("#293548") if rb.collidepoint(mouse_pos) else p.Color("#202938"), rb, border_radius=4)
        st = getFont(12, bold=True).render(sym, True, TEXT_PRIMARY)
        screen.blit(st, st.get_rect(center=rb.center))

    move_pairs = []
    for i in range(0, len(gs.move_log), 2):
        num = f"{i // 2 + 1:2}."
        wm = gs.move_log[i].getChessNotation()
        bm = gs.move_log[i + 1].getChessNotation() if i + 1 < len(gs.move_log) else ""
        move_pairs.append(f"{num} {wm:<7} {bm:<7}")

    line_h = 20
    max_rows = max(1, (log_rect.h - 32) // line_h)
    visible = move_pairs[-max_rows:]
    for idx, line in enumerate(visible):
        ry = log_rect.y + 28 + idx * line_h
        if idx % 2 == 0:
            p.draw.rect(screen, p.Color("#202A38"), p.Rect(log_rect.x + 4, ry, log_rect.w - 8, line_h), border_radius=4)
        screen.blit(renderFitText(line, 13, TEXT_PRIMARY, log_rect.w - 20, mono=True), (log_rect.x + 10, ry + 2))

    # Bottom Player Card
    if mode == "pvai":
        drawPlayerCard(
            bot_card_y, bot_title, human_is_white, gs.white_to_move == human_is_white,
            cap_by_w if human_is_white else cap_by_b, bot_adv, bot_clk,
        )
    else:
        drawPlayerCard(bot_card_y, bot_title, True, gs.white_to_move, cap_by_w, mat_diff, w_clock)

    # Action Buttons Grid
    btn_y0 = bot_card_y + card_h + gap
    col_w = (SIDEBAR_W - 12) // 3
    btn_h = 30
    grid_specs = [
        ("undo", "Undo (Z)", 0, 0),
        ("hint", "Hint (H)", 1, 0),
        ("flip", "Flip (F)", 2, 0),
        ("reset", "New (R)", 0, 1),
        ("resign", "Resign", 1, 1),
        ("pgn", "Save PGN", 2, 1),
        ("theme", "Theme", 0, 2),
        ("sound", "Sound: On" if sound_on else "Muted", 1, 2),
        ("menu", "Menu", 2, 2),
    ]
    for key, label, gc, gr in grid_specs:
        bx = SIDEBAR_X + gc * (col_w + 6)
        by = btn_y0 + gr * (btn_h + 6)
        r_btn = p.Rect(bx, by, col_w, btn_h)
        buttons[key] = r_btn
        hov = r_btn.collidepoint(mouse_pos)
        p.draw.rect(screen, p.Color("#2A374B") if hov else CARD_BG, r_btn, border_radius=7)
        p.draw.rect(screen, ACCENT_GOLD if hov else CARD_BORDER, r_btn, width=1, border_radius=7)
        lbl = renderFitText(label, 12, TEXT_PRIMARY, col_w - 8, bold=True)
        screen.blit(lbl, lbl.get_rect(center=r_btn.center))

    # Human Emoji Reaction Bar (1-6 keys or click)
    em_y = btn_y0 + controls_h + gap - 2
    em_n = len(HUMAN_EMOJIS)
    em_gap = 5
    em_w = (SIDEBAR_W - em_gap * (em_n - 1)) // em_n
    for idx, (em_char, _, _) in enumerate(HUMAN_EMOJIS):
        ex = SIDEBAR_X + idx * (em_w + em_gap)
        er = p.Rect(ex, em_y, em_w, emoji_h)
        buttons[f"emoji_{idx}"] = er
        hov = er.collidepoint(mouse_pos)
        p.draw.rect(screen, p.Color("#263347") if hov else CARD_BG, er, border_radius=8)
        p.draw.rect(screen, ACCENT_TEAL if hov else CARD_BORDER, er, width=1, border_radius=8)
        es = getEmojiFont(18).render(em_char, True, TEXT_PRIMARY)
        screen.blit(es, es.get_rect(center=er.center))

    # Toast banner cleanly inside top of board when active
    if toast_msg:
        t_surf = renderFitText(toast_msg, 13, p.Color("#0B131A"), BOARD_SIZE - 40, bold=True)
        pill = p.Rect(0, 0, t_surf.get_width() + 24, 28)
        pill.center = (BOARD_X + BOARD_SIZE // 2, BOARD_Y + 20)
        p.draw.rect(screen, ACCENT_TEAL, pill, border_radius=14)
        screen.blit(t_surf, t_surf.get_rect(center=pill.center))

    return buttons


def drawNeuralPanel(screen, ai, ai_thinking, pondering):
    """Renders live neuron activations, synapses, PV line, and search candidates."""
    if NEURAL_PANEL_W <= 0:
        return

    panel = p.Rect(NEURAL_PANEL_X, COURT_Y, NEURAL_PANEL_W, COURT_SIZE)
    is_raging = getattr(ai, "rage_level", 0) >= 2
    p.draw.rect(screen, p.Color("#131A24"), panel, border_radius=12)
    border_col = ACCENT_RED if is_raging else (ACCENT_TEAL if (ai_thinking or pondering) else CARD_BORDER)
    p.draw.rect(screen, border_col, panel, width=2 if (ai_thinking or is_raging) else 1, border_radius=12)

    thought = getattr(ai, "live_thought", {}) or {}
    state = "THINKING" if ai_thinking else ("PONDER" if pondering else thought.get("state", "IDLE"))
    now = time.perf_counter()
    pulse = 0.5 + 0.5 * math.sin(now * 6.5)

    # Header + Live Pulse Dot
    dot_col = ACCENT_RED if is_raging else (ACCENT_TEAL if state == "THINKING" else (p.Color("#60A5FA") if state == "PONDER" else TEXT_MUTED))
    p.draw.circle(screen, dot_col, (panel.x + 16, panel.y + 18), 5)
    screen.blit(renderFitText("NEURAL BRAIN LIVE", 13, TEXT_PRIMARY, panel.w - 92, bold=True), (panel.x + 28, panel.y + 10))

    st_bg = p.Color("#3B1620") if is_raging else (p.Color("#103234") if state == "THINKING" else p.Color("#1E293B"))
    st_lbl = getFont(10, bold=True).render(state, True, dot_col)
    st_rect = p.Rect(panel.right - st_lbl.get_width() - 18, panel.y + 9, st_lbl.get_width() + 10, 18)
    p.draw.rect(screen, st_bg, st_rect, border_radius=6)
    screen.blit(st_lbl, st_lbl.get_rect(center=st_rect.center))

    # Neural Network Graph Box (784 -> 64 -> 32 -> 1)
    graph_rect = p.Rect(panel.x + 10, panel.y + 34, panel.w - 20, min(230, max(160, int(COURT_SIZE * 0.35))))
    p.draw.rect(screen, p.Color("#0D1219"), graph_rect, border_radius=9)
    p.draw.rect(screen, p.Color("#223044"), graph_rect, width=1, border_radius=9)

    brain = thought.get("brain") or {}
    inputs = brain.get("inputs", [0.0] * 8)
    h1 = brain.get("h1", [0.0] * 12)
    h2 = brain.get("h2", [0.0] * 8)
    out_norm = float(brain.get("output_norm", 0.0))
    out_cp = int(brain.get("output_cp", 0))

    layers = [inputs, h1, h2, [out_norm]]
    lx_list = [
        graph_rect.x + 22,
        graph_rect.x + int(graph_rect.w * 0.38),
        graph_rect.x + int(graph_rect.w * 0.70),
        graph_rect.right - 22,
    ]
    layer_pts = []
    for li, vals in enumerate(layers):
        n = len(vals)
        pts = []
        top_pad = graph_rect.y + 22
        usable_h = graph_rect.h - 36
        for i, val in enumerate(vals):
            py = top_pad + usable_h // 2 if n == 1 else int(top_pad + i * (usable_h / max(1, n - 1)))
            pts.append((lx_list[li], py, float(val)))
        layer_pts.append(pts)

    # Synapses between consecutive layers (brightness reflects real activation product)
    wave_pos = (now * 2.4) % 3.0 if (ai_thinking or pondering) else -1.0
    syn_surf = p.Surface((graph_rect.w, graph_rect.h), p.SRCALPHA)
    for li in range(3):
        a_pts = layer_pts[li]
        b_pts = layer_pts[li + 1]
        wave_boost = 1.0 + 0.55 * max(0.0, 1.0 - abs(wave_pos - li)) if wave_pos >= 0 else 1.0
        for ai_idx, (x1, y1, v1) in enumerate(a_pts):
            for bi_idx, (x2, y2, v2) in enumerate(b_pts):
                if li < 2 and (ai_idx + bi_idx) % 2 == 1 and abs(v1 * v2) < 0.08:
                    continue
                strength = min(1.0, (abs(v1) * 0.5 + abs(v2) * 0.5) * wave_boost)
                if strength < 0.06:
                    alpha = 18
                    col = (71, 85, 105, alpha)
                elif v1 * v2 >= 0:
                    alpha = int(35 + 150 * strength)
                    col = (46, 196, 182, alpha)
                else:
                    alpha = int(35 + 140 * strength)
                    col = (249, 115, 22, alpha)
                p.draw.line(syn_surf, col, (x1 - graph_rect.x, y1 - graph_rect.y), (x2 - graph_rect.x, y2 - graph_rect.y), 1)
    screen.blit(syn_surf, graph_rect.topleft)

    # Neurons
    layer_names = ("IN", "H1", "H2", "OUT")
    for li, pts in enumerate(layer_pts):
        lbl = getFont(9, bold=True).render(layer_names[li], True, TEXT_MUTED)
        screen.blit(lbl, (lx_list[li] - lbl.get_width() // 2, graph_rect.y + 5))
        for nx, ny, val in pts:
            mag = min(1.0, abs(val))
            rad = 9 if li == 3 else (4 + int(mag * 3))
            if mag < 0.08:
                ncol = p.Color("#334155")
            elif val > 0:
                ncol = p.Color("#2EC4B6") if mag < 0.6 else p.Color("#4ADE80")
            else:
                ncol = p.Color("#FB923C") if mag < 0.6 else p.Color("#EF4444")
            if ai_thinking and mag > 0.35:
                glow = int(4 + rad + pulse * 3)
                gsurf = p.Surface((glow * 2 + 2, glow * 2 + 2), p.SRCALPHA)
                p.draw.circle(gsurf, (ncol.r, ncol.g, ncol.b, 55), (glow + 1, glow + 1), glow)
                screen.blit(gsurf, (nx - glow - 1, ny - glow - 1))
            p.draw.circle(screen, ncol, (nx, ny), rad)
            p.draw.circle(screen, p.Color("#E2E8F0"), (nx, ny), rad, width=1)

    # Telemetry Stats Box
    tel_y = graph_rect.bottom + 8
    tel_rect = p.Rect(panel.x + 10, tel_y, panel.w - 20, 74)
    p.draw.rect(screen, CARD_BG, tel_rect, border_radius=8)
    p.draw.rect(screen, CARD_BORDER, tel_rect, width=1, border_radius=8)

    d_val = thought.get("depth", 0)
    n_val = thought.get("nodes", 0)
    nps_val = thought.get("nps", 0)
    cur_mv = thought.get("current_move", "") or "-"
    nn_str = f"{out_cp:+d} cp"

    screen.blit(renderFitText(f"Depth: D{d_val}   Nodes: {n_val:,}", 12, TEXT_PRIMARY, tel_rect.w - 16, mono=True), (tel_rect.x + 8, tel_rect.y + 6))
    nps_txt = f"{nps_val / 1000:.1f}k/s" if nps_val >= 1000 else f"{nps_val}/s"
    screen.blit(renderFitText(f"NPS: {nps_txt}   Scan: {cur_mv}", 12, ACCENT_TEAL, tel_rect.w - 16, mono=True), (tel_rect.x + 8, tel_rect.y + 27))
    nn_col = p.Color("#4ADE80") if out_cp >= 0 else p.Color("#FB923C")
    screen.blit(renderFitText(f"NN Residual: {nn_str}   Act: {brain.get('active_pieces', 32)}", 12, nn_col, tel_rect.w - 16, mono=True), (tel_rect.x + 8, tel_rect.y + 48))

    # Principal Variation (Thought Line)
    pv_y = tel_rect.bottom + 8
    pv_rect = p.Rect(panel.x + 10, pv_y, panel.w - 20, 44)
    p.draw.rect(screen, CARD_BG, pv_rect, border_radius=8)
    p.draw.rect(screen, CARD_BORDER, pv_rect, width=1, border_radius=8)
    pv_list = thought.get("pv", [])
    pv_str = " -> ".join(pv_list) if pv_list else "Awaiting search..."
    screen.blit(renderFitText("AI THOUGHT LINE (PV)", 10, TEXT_MUTED, pv_rect.w - 16, bold=True), (pv_rect.x + 8, pv_rect.y + 5))
    screen.blit(renderFitText(pv_str, 12, ACCENT_GOLD, pv_rect.w - 16, mono=True, bold=True), (pv_rect.x + 8, pv_rect.y + 21))

    # Top Candidate Move Bars
    cand_y = pv_rect.bottom + 8
    cand_h = max(60, panel.bottom - 26 - cand_y)
    cand_rect = p.Rect(panel.x + 10, cand_y, panel.w - 20, cand_h)
    p.draw.rect(screen, CARD_BG, cand_rect, border_radius=8)
    p.draw.rect(screen, CARD_BORDER, cand_rect, width=1, border_radius=8)
    screen.blit(renderFitText("CANDIDATE EVALUATION", 10, TEXT_MUTED, cand_rect.w - 16, bold=True), (cand_rect.x + 8, cand_rect.y + 6))

    candidates = thought.get("candidates", [])
    max_rows = max(1, (cand_rect.h - 28) // 26)
    for idx, (mv_txt, cp_val) in enumerate(candidates[:max_rows]):
        ry = cand_rect.y + 26 + idx * 26
        bar_w = cand_rect.w - 16
        ratio = max(0.08, min(1.0, 0.5 + cp_val / 600.0))
        bg_r = p.Rect(cand_rect.x + 8, ry, bar_w, 20)
        p.draw.rect(screen, p.Color("#141B26"), bg_r, border_radius=5)
        fill_col = p.Color("#1E5F5B") if idx == 0 else p.Color("#253346")
        p.draw.rect(screen, fill_col, p.Rect(bg_r.x, bg_r.y, int(bar_w * ratio), 20), border_radius=5)
        cp_lbl = f"{cp_val / 100:+.2f}" if abs(cp_val) < 90000 else ("MATE" if cp_val > 0 else "-MATE")
        screen.blit(renderFitText(f"{idx + 1}. {mv_txt}", 12, TEXT_PRIMARY, bar_w - 58, mono=True, bold=(idx == 0)), (bg_r.x + 6, bg_r.y + 2))
        s_surf = getFont(11, bold=True, mono=True).render(cp_lbl, True, ACCENT_GOLD if idx == 0 else TEXT_MUTED)
        screen.blit(s_surf, (bg_r.right - s_surf.get_width() - 6, bg_r.y + 3))

    foot = renderFitText("Toggle Neural Panel: Press [N]", 10, TEXT_MUTED, panel.w - 20)
    screen.blit(foot, (panel.centerx - foot.get_width() // 2, panel.bottom - 18))


def drawGameState(
    screen, gs, display_board, theme, valid_moves, selected_sq, premove, marked_squares, arrows,
    hint_move, flipped, mode, human_is_white, player_name, ai, ai_thinking, pondering, eval_ratio,
    w_clock, b_clock, last_review, sound_on, view_ply, total_plies, toast_msg,
    skip_squares=(), dragging=None
):
    is_live = view_ply is None
    screen.fill(BG_DARK)
    eval_ratio = drawEvalBar(screen, ai.last_eval_cp, eval_ratio, flipped)
    drawCourtAndBoard(screen, theme, flipped)
    drawHighlights(screen, gs, display_board, valid_moves, selected_sq, premove, marked_squares, arrows, hint_move, flipped, is_live)
    drawLiveThinkingArrow(screen, ai, ai_thinking, flipped)
    drawPieces(screen, display_board, flipped, skip_squares=skip_squares)
    if dragging is not None:
        piece, mx, my = dragging
        screen.blit(IMAGES[piece], (mx - BOX_SIZE // 2, my - BOX_SIZE // 2))
    buttons = drawSidebar(
        screen, gs, display_board, mode, human_is_white, player_name, ai, ai_thinking, pondering,
        w_clock, b_clock, last_review, sound_on, view_ply, total_plies, toast_msg, p.mouse.get_pos()
    )
    drawNeuralPanel(screen, ai, ai_thinking, pondering)
    return buttons, eval_ratio


def animateMove(
    move, screen, gs, theme, valid_moves, flipped, mode, human_is_white, player_name, ai, ai_thinking,
    eval_ratio, w_clock, b_clock, last_review, sound_on, total_plies, toast_msg, clock
):
    sx0, sy0 = boardToScreen(move.start_row, move.start_col, flipped)
    sx1, sy1 = boardToScreen(move.end_row, move.end_col, flipped)

    skip = {(move.end_row, move.end_col)}
    rook_anim = None
    if move.is_castle_move:
        if move.end_col - move.start_col == 2:
            r_start_col, r_end_col = move.end_col + 1, move.end_col - 1
        else:
            r_start_col, r_end_col = move.end_col - 2, move.end_col + 1
        skip.add((move.end_row, r_end_col))
        rx0, ry0 = boardToScreen(move.end_row, r_start_col, flipped)
        rx1, ry1 = boardToScreen(move.end_row, r_end_col, flipped)
        rook_piece = gs.board[move.end_row][r_end_col]
        rook_anim = (rook_piece, rx0, ry0, rx1, ry1)

    moving_piece = gs.board[move.end_row][move.end_col]
    frames = 12
    for frame in range(1, frames + 1):
        for e in p.event.get(p.QUIT):
            p.event.post(e)
            return eval_ratio

        ease = 1.0 - (1.0 - frame / frames) ** 3
        _, eval_ratio = drawGameState(
            screen, gs, gs.board, theme, valid_moves, None, None, set(), [], None,
            flipped, mode, human_is_white, player_name, ai, ai_thinking, False, eval_ratio,
            w_clock, b_clock, last_review, sound_on, None, total_plies, toast_msg,
            skip_squares=skip
        )

        if move.piece_captured != "--" and not move.is_enpassant_move:
            screen.blit(IMAGES[move.piece_captured], (sx1, sy1))
        if rook_anim is not None:
            rp, rx0, ry0, rx1, ry1 = rook_anim
            screen.blit(IMAGES[rp], (rx0 + (rx1 - rx0) * ease, ry0 + (ry1 - ry0) * ease))

        screen.blit(IMAGES[moving_piece], (sx0 + (sx1 - sx0) * ease, sy0 + (sy1 - sy0) * ease))
        p.display.flip()
        clock.tick(MAX_FPS)
    return eval_ratio


def askPromotionChoice(screen, color_char, clock):
    choices = ["Q", "R", "B", "N"]
    while True:
        slot = max(68, min(84, BOX_SIZE))
        box_w = 4 * slot + 30
        box_h = slot + 58
        modal = p.Rect(BOARD_X + BOARD_SIZE // 2 - box_w // 2, BOARD_Y + BOARD_SIZE // 2 - box_h // 2, box_w, box_h)

        mouse_pos = p.mouse.get_pos()
        dim = p.Surface((WIDTH, HEIGHT), p.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        screen.blit(dim, (0, 0))

        p.draw.rect(screen, CARD_BG, modal, border_radius=14)
        p.draw.rect(screen, ACCENT_GOLD, modal, width=2, border_radius=14)
        t = getFont(16, bold=True).render("Promote Pawn To:", True, TEXT_PRIMARY)
        screen.blit(t, (modal.centerx - t.get_width() // 2, modal.y + 12))

        rects = []
        for idx, pt in enumerate(choices):
            r = p.Rect(modal.x + 15 + idx * slot, modal.y + 42, slot - 6, slot - 6)
            rects.append((r, pt))
            hov = r.collidepoint(mouse_pos)
            p.draw.rect(screen, p.Color("#293548") if hov else p.Color("#1E2736"), r, border_radius=10)
            p.draw.rect(screen, ACCENT_GOLD if hov else CARD_BORDER, r, width=1, border_radius=10)
            icon = p.transform.smoothscale(RAW_IMAGES[color_char + pt], (r.w, r.h))
            screen.blit(icon, (r.x, r.y))

        p.display.flip()
        clock.tick(MAX_FPS)

        for e in p.event.get():
            if e.type == p.QUIT:
                return None, screen
            elif e.type == p.VIDEORESIZE:
                screen = handleWindowResize(e.w, e.h)
            elif e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                for r, pt in rects:
                    if r.collidepoint(e.pos):
                        return pt, screen


def drawGameOverModal(screen, text, subtext):
    dim = p.Surface((BOARD_SIZE, BOARD_SIZE), p.SRCALPHA)
    dim.fill((10, 14, 20, 170))
    screen.blit(dim, (BOARD_X, BOARD_Y))

    card_w = min(430, BOARD_SIZE - 60)
    card_h = 196
    card = p.Rect(BOARD_X + (BOARD_SIZE - card_w) // 2, BOARD_Y + (BOARD_SIZE - card_h) // 2, card_w, card_h)
    p.draw.rect(screen, CARD_BG, card, border_radius=16)
    p.draw.rect(screen, ACCENT_GOLD, card, width=2, border_radius=16)

    t_surf = renderFitText(text, 26, TEXT_PRIMARY, card_w - 32, bold=True)
    s_surf = renderFitText(subtext, 15, ACCENT_GOLD, card_w - 32)
    screen.blit(t_surf, (card.centerx - t_surf.get_width() // 2, card.y + 26))
    screen.blit(s_surf, (card.centerx - s_surf.get_width() // 2, card.y + 68))

    mouse_pos = p.mouse.get_pos()
    btn_w = (card_w - 72) // 2
    play_btn = p.Rect(card.x + 26, card.y + 122, btn_w, 44)
    menu_btn = p.Rect(card.right - 26 - btn_w, card.y + 122, btn_w, 44)

    p.draw.rect(screen, p.Color("#F0C96D") if play_btn.collidepoint(mouse_pos) else ACCENT_GOLD, play_btn, border_radius=10)
    p.draw.rect(screen, p.Color("#2D3A4F") if menu_btn.collidepoint(mouse_pos) else p.Color("#222C3C"), menu_btn, border_radius=10)
    p.draw.rect(screen, CARD_BORDER, menu_btn, width=1, border_radius=10)

    p_lbl = renderFitText("Play Again", 15, p.Color("#11161E"), btn_w - 12, bold=True)
    m_lbl = renderFitText("Main Menu", 15, TEXT_PRIMARY, btn_w - 12, bold=True)
    screen.blit(p_lbl, p_lbl.get_rect(center=play_btn.center))
    screen.blit(m_lbl, m_lbl.get_rect(center=menu_btn.center))
    return play_btn, menu_btn


def runGame(screen, clock, sound, mode, human_is_white, theme_idx, tc_idx, player_name):
    gs = engine.GameState()
    valid_moves = gs.getValidMoves()
    ai = ai_engine.MasterAI(time_limit=2.6, max_depth=18)
    hint_ai = ai_engine.MasterAI(time_limit=0.6, max_depth=6)
    ai.refreshBrainSnapshot(gs, state="IDLE")

    _, base_sec, inc_sec = TIME_CONTROLS[tc_idx]
    w_clock = base_sec
    b_clock = base_sec
    last_tick = time.perf_counter()

    flipped = (mode == "pvai" and not human_is_white)
    selected_sq = None
    dragging_sq = None
    drag_pos = None
    premove = None
    marked_squares = set()
    arrows = []
    rdrag_start = None
    hint_move = None
    last_review = None
    board_snapshots = [copy.deepcopy(gs.board)]
    match_move_records = []
    view_ply = None

    eval_ratio = 0.5
    game_over = False
    match_recorded = False
    end_title = ""
    end_sub = ""
    result_pgn = "*"
    toast_msg = ""
    toast_until = 0.0
    floating_reactions = []

    ai_thinking = False
    ai_result = None
    ai_lock = threading.Lock()
    game_generation = 0

    ponder_thread = None
    ponder_stop_event = threading.Event()
    ponder_ply = -1

    def showToast(msg):
        nonlocal toast_msg, toast_until
        toast_msg = msg
        toast_until = time.perf_counter() + 3.0

    def stopPonder():
        nonlocal ponder_thread
        if ponder_thread is not None and ponder_thread.is_alive():
            ponder_stop_event.set()
            ponder_thread.join(timeout=0.25)
        ponder_thread = None

    def maybeStartPonder():
        nonlocal ponder_thread, ponder_ply
        if mode != "pvai" or game_over or ai_thinking:
            return
        cur_ply = len(gs.move_log)
        if ponder_thread is not None and ponder_thread.is_alive():
            return
        if ponder_ply == cur_ply:
            return
        ponder_ply = cur_ply
        ponder_stop_event.clear()
        gs_copy = copy.deepcopy(gs)
        moves_copy = copy.deepcopy(valid_moves)

        def p_worker():
            ai.ponder(gs_copy, moves_copy, ponder_stop_event)

        ponder_thread = threading.Thread(target=p_worker, daemon=True)
        ponder_thread.start()

    def finalizeMatch():
        nonlocal match_recorded
        if match_recorded:
            return
        match_recorded = True
        stopPonder()
        w_name = player_name if (mode == "pvai" and human_is_white) else ("Master AI" if mode == "pvai" else player_name)
        b_name = "Master AI" if (mode == "pvai" and human_is_white) else (player_name if mode == "pvai" else "Player 2")
        opening_name = ai_engine.detectOpeningName(gs.move_log)
        w_captures = sum(1 for m in gs.move_log if m.is_capture and m.piece_moved[0] == "w")
        b_captures = sum(1 for m in gs.move_log if m.is_capture and m.piece_moved[0] == "b")
        try:
            xlsx_store.record_match_to_xlsx(
                mode="Player vs AI" if mode == "pvai" else "Player vs Player",
                white_name=w_name,
                black_name=b_name,
                result_pgn=result_pgn,
                end_reason=end_sub,
                opening_name=opening_name,
                move_records=match_move_records,
                white_captures=w_captures,
                black_captures=b_captures,
            )
            if mode == "pvai":
                ai.trainer.trainFromMatch(match_move_records, ai_is_white=(not human_is_white), result_pgn=result_pgn)
                ai.trainNeuralFromMatch(gs.move_log, match_move_records, result_pgn)
                showToast("Saved .xlsx & Neural Brain Trained!")
            else:
                showToast("Saved to chess_analytics.xlsx!")
        except Exception:
            showToast("XLSX save warning")

    def startAIWorker(cur_gs, cur_moves, gen):
        nonlocal ai_thinking, ai_result
        stopPonder()
        ai_thinking = True
        ai_result = None
        gs_copy = copy.deepcopy(cur_gs)
        moves_copy = copy.deepcopy(cur_moves)

        def worker():
            nonlocal ai_thinking, ai_result
            mv = ai.findBestMove(gs_copy, moves_copy)
            with ai_lock:
                if gen == game_generation:
                    ai_result = mv
                ai_thinking = False

        threading.Thread(target=worker, daemon=True).start()

    def playMoveSound(move):
        if gs.checkmate or gs.stalemate:
            sound.play("gameover")
        elif gs.in_check:
            sound.play("check")
        elif move.is_castle_move:
            sound.play("castle")
        elif move.is_capture:
            sound.play("capture")
        else:
            sound.play("move")

    def evaluateGameOver():
        nonlocal game_over, end_title, end_sub, result_pgn
        if gs.checkmate:
            game_over = True
            if gs.white_to_move:
                end_title, end_sub, result_pgn = "Black Wins!", "Victory by Checkmate", "0-1"
            else:
                end_title, end_sub, result_pgn = "White Wins!", "Victory by Checkmate", "1-0"
        elif gs.stalemate:
            game_over = True
            end_title, end_sub, result_pgn = "Draw", "Stalemate", "1/2-1/2"
        elif gs.draw_by_repetition:
            game_over = True
            end_title, end_sub, result_pgn = "Draw", "Threefold Repetition", "1/2-1/2"
        elif gs.insufficient_material:
            game_over = True
            end_title, end_sub, result_pgn = "Draw", "Insufficient Material", "1/2-1/2"
        elif gs.fifty_move_draw:
            game_over = True
            end_title, end_sub, result_pgn = "Draw", "50-Move Rule", "1/2-1/2"
        if game_over:
            finalizeMatch()

    def applyHumanMove(chosen_move):
        nonlocal screen, valid_moves, selected_sq, eval_ratio, hint_move, last_review, view_ply, w_clock, b_clock
        if chosen_move.is_pawn_promotion:
            choice, screen = askPromotionChoice(screen, chosen_move.piece_moved[0], clock)
            if choice is None:
                return False
            chosen_move.promotion_piece = choice

        stopPonder()
        view_ply = None
        hint_move = None
        marked_squares.clear()
        arrows.clear()
        floating_reactions.clear()

        pos_hash_before = gs.zobrist_hash
        eval_before = ai_engine.evaluate(gs, ai.trainer)
        moved_white = gs.white_to_move
        was_predicted = ai.predictAndRecordHumanChoice(gs, chosen_move, valid_moves) if mode == "pvai" else False

        gs.makeMove(chosen_move)
        valid_moves = gs.getValidMoves()
        board_snapshots.append(copy.deepcopy(gs.board))
        eval_after = ai_engine.evaluate(gs, ai.trainer)

        if base_sec is not None and len(gs.move_log) >= 2:
            if moved_white and w_clock is not None:
                w_clock += inc_sec
            elif not moved_white and b_clock is not None:
                b_clock += inc_sec

        side_mult = 1 if moved_white else -1
        eval_drop = max(0, (eval_before - eval_after) * side_mult)
        was_sac = chosen_move.is_capture and ai_engine.MG_VALUES.get(chosen_move.piece_moved[1], 0) > ai_engine.MG_VALUES.get(chosen_move.piece_captured[1], 0)
        last_review = ai_engine.classifyMoveQuality(eval_drop, was_best=(eval_drop <= 12), was_sacrifice=was_sac)

        if mode == "pvai":
            ai.profiler.recordHumanMove(chosen_move, len(gs.move_log), gs.in_check, eval_drop)
            react = ai.updateMoodAndReact(
                "human_move", gs, chosen_move, eval_before, eval_after,
                ai_is_white=(not human_is_white), was_predicted=was_predicted,
            )
            if react is not None:
                em, msg, col, is_rage = react
                spawnFloatingReaction(floating_reactions, em, msg, "Master AI", col, is_ai=True, is_rage=is_rage)
        ai.last_eval_cp = eval_after
        ai.refreshBrainSnapshot(gs, state="THINKING" if mode == "pvai" else "IDLE")

        match_move_records.append({
            "ply": len(gs.move_log),
            "side": "White" if moved_white else "Black",
            "uci": chosen_move.uci(),
            "notation": chosen_move.getChessNotation(),
            "pos_hash": pos_hash_before,
            "eval_before": eval_before,
            "eval_after": eval_after,
            "eval_drop": eval_drop,
            "quality": last_review[0],
            "predicted": was_predicted,
            "style": ai.profiler.style_label if mode == "pvai" else "PvP",
        })

        selected_sq = None
        playMoveSound(chosen_move)
        eval_ratio = animateMove(
            chosen_move, screen, gs, COURT_THEMES[theme_idx], valid_moves, flipped, mode,
            human_is_white, player_name, ai, ai_thinking, eval_ratio, w_clock, b_clock, last_review,
            sound.enabled, len(board_snapshots) - 1, toast_msg, clock
        )
        evaluateGameOver()
        return True

    def triggerHumanEmoji(idx):
        if not (0 <= idx < len(HUMAN_EMOJIS)):
            return
        em_char, em_text, kind = HUMAN_EMOJIS[idx]
        spawnFloatingReaction(floating_reactions, em_char, em_text, player_name, "#E2B857", is_ai=False, is_rage=False)
        if mode == "pvai" and kind == "taunt":
            react = ai.updateMoodAndReact("human_taunt", gs, ai_is_white=(not human_is_white))
            if react is not None:
                em, msg, col, is_rage = react
                spawnFloatingReaction(floating_reactions, em, msg, "Master AI", col, is_ai=True, is_rage=is_rage)

    def performUndo():
        nonlocal valid_moves, selected_sq, view_ply, hint_move, ponder_ply, game_over
        stopPonder()
        undone = False
        if mode == "pvai":
            if len(gs.move_log) >= 2:
                gs.undoMove()
                gs.undoMove()
                board_snapshots.pop()
                board_snapshots.pop()
                if len(match_move_records) >= 2:
                    match_move_records.pop()
                    match_move_records.pop()
                undone = True
        else:
            if gs.move_log:
                gs.undoMove()
                board_snapshots.pop()
                if match_move_records:
                    match_move_records.pop()
                undone = True
        valid_moves = gs.getValidMoves()
        ai.last_eval_cp = ai_engine.evaluate(gs, ai.trainer)
        ai.refreshBrainSnapshot(gs, state="IDLE")
        selected_sq = None
        view_ply = None
        hint_move = None
        ponder_ply = -1
        game_over = False
        if undone and mode == "pvai":
            react = ai.updateMoodAndReact("human_undo", gs, ai_is_white=(not human_is_white))
            if react is not None:
                em, msg, col, is_rage = react
                spawnFloatingReaction(floating_reactions, em, msg, "Master AI", col, is_ai=True, is_rage=is_rage)

    def resetMatch():
        nonlocal gs, valid_moves, selected_sq, dragging_sq, drag_pos, premove, hint_move, last_review
        nonlocal eval_ratio, game_over, match_recorded, ai_thinking, ai_result, game_generation, w_clock, b_clock, last_tick, view_ply, result_pgn, ponder_ply
        stopPonder()
        game_generation += 1
        ai_thinking = False
        ai_result = None
        ponder_ply = -1
        gs = engine.GameState()
        valid_moves = gs.getValidMoves()
        ai.resetGameState()
        ai.refreshBrainSnapshot(gs, state="IDLE")
        selected_sq = None
        dragging_sq = None
        drag_pos = None
        premove = None
        hint_move = None
        last_review = None
        marked_squares.clear()
        arrows.clear()
        floating_reactions.clear()
        board_snapshots[:] = [copy.deepcopy(gs.board)]
        match_move_records.clear()
        view_ply = None
        w_clock = base_sec
        b_clock = base_sec
        last_tick = time.perf_counter()
        eval_ratio = 0.5
        game_over = False
        match_recorded = False
        result_pgn = "*"

    while True:
        now = time.perf_counter()
        dt = now - last_tick
        last_tick = now
        if toast_msg and now >= toast_until:
            toast_msg = ""

        human_turn = True if mode == "pvp" else (gs.white_to_move == human_is_white)
        theme = COURT_THEMES[theme_idx]

        if not game_over and base_sec is not None and len(gs.move_log) >= 1:
            if gs.white_to_move:
                w_clock -= dt
                if w_clock <= 0:
                    w_clock = 0.0
                    game_over = True
                    end_title, end_sub, result_pgn = "Black Wins!", "White Flagged on Time", "0-1"
                    sound.play("gameover")
                    finalizeMatch()
            else:
                b_clock -= dt
                if b_clock <= 0:
                    b_clock = 0.0
                    game_over = True
                    end_title, end_sub, result_pgn = "White Wins!", "Black Flagged on Time", "1-0"
                    sound.play("gameover")
                    finalizeMatch()

        if mode == "pvai" and not game_over and human_turn and premove is None:
            maybeStartPonder()

        if mode == "pvai" and not game_over and human_turn and premove is not None:
            pm_start, pm_end = premove
            premove = None
            matched_pm = engine.resolvePlayerMove(pm_start, pm_end, gs.board, valid_moves)
            if matched_pm is not None:
                if not applyHumanMove(matched_pm):
                    stopPonder()
                    return ("quit", theme_idx, screen)
                continue

        if mode == "pvai" and not game_over and not human_turn:
            pending_move = None
            with ai_lock:
                if ai_result is not None:
                    pending_move = ai_result
                    ai_result = None
            if pending_move is not None:
                matched = next((m for m in valid_moves if m == pending_move), pending_move)
                pos_hash_before = gs.zobrist_hash
                eval_before = ai_engine.evaluate(gs, ai.trainer)
                ai_moved_white = gs.white_to_move

                gs.makeMove(matched)
                valid_moves = gs.getValidMoves()
                board_snapshots.append(copy.deepcopy(gs.board))
                eval_after = ai_engine.evaluate(gs, ai.trainer)

                if base_sec is not None and len(gs.move_log) >= 2:
                    if ai_moved_white and w_clock is not None:
                        w_clock += inc_sec
                    elif not ai_moved_white and b_clock is not None:
                        b_clock += inc_sec

                match_move_records.append({
                    "ply": len(gs.move_log),
                    "side": "White" if ai_moved_white else "Black",
                    "uci": matched.uci(),
                    "notation": matched.getChessNotation(),
                    "pos_hash": pos_hash_before,
                    "eval_before": eval_before,
                    "eval_after": eval_after,
                    "eval_drop": 0,
                    "quality": "Best",
                    "predicted": False,
                    "style": "MasterAI",
                })

                view_ply = None
                ponder_ply = -1
                playMoveSound(matched)
                react = ai.updateMoodAndReact(
                    "ai_move", gs, matched, eval_before, eval_after, ai_is_white=(not human_is_white),
                )
                if react is not None:
                    em, msg, col, is_rage = react
                    spawnFloatingReaction(floating_reactions, em, msg, "Master AI", col, is_ai=True, is_rage=is_rage)
                eval_ratio = animateMove(
                    matched, screen, gs, theme, valid_moves, flipped, mode, human_is_white,
                    player_name, ai, False, eval_ratio, w_clock, b_clock, last_review,
                    sound.enabled, len(board_snapshots) - 1, toast_msg, clock
                )
                evaluateGameOver()
            elif not ai_thinking and len(valid_moves) > 0:
                startAIWorker(gs, valid_moves, game_generation)

        display_board = board_snapshots[view_ply] if view_ply is not None else gs.board
        is_pondering = ponder_thread is not None and ponder_thread.is_alive()

        dragging_render = None
        skip_sq = ()
        if view_ply is None and dragging_sq is not None and drag_pos is not None:
            piece = gs.board[dragging_sq[0]][dragging_sq[1]]
            if piece != "--":
                dragging_render = (piece, drag_pos[0], drag_pos[1])
                skip_sq = (dragging_sq,)

        buttons, eval_ratio = drawGameState(
            screen, gs, display_board, theme, valid_moves, selected_sq, premove, marked_squares, arrows,
            hint_move, flipped, mode, human_is_white, player_name, ai, ai_thinking, is_pondering, eval_ratio,
            w_clock, b_clock, last_review, sound.enabled, view_ply, len(board_snapshots) - 1, toast_msg,
            skip_squares=skip_sq, dragging=dragging_render
        )
        drawFloatingReactions(screen, floating_reactions)

        play_again_btn = menu_modal_btn = None
        if game_over and view_ply is None:
            play_again_btn, menu_modal_btn = drawGameOverModal(screen, end_title, end_sub)

        p.display.flip()
        clock.tick(MAX_FPS)

        for e in p.event.get():
            if e.type == p.QUIT:
                stopPonder()
                return ("quit", theme_idx, screen)

            elif e.type == p.VIDEORESIZE:
                screen = handleWindowResize(e.w, e.h)

            elif e.type == p.KEYDOWN:
                if e.key == p.K_ESCAPE:
                    stopPonder()
                    game_generation += 1
                    return ("menu", theme_idx, screen)
                elif e.key == p.K_f:
                    flipped = not flipped
                elif e.key == p.K_r:
                    resetMatch()
                elif e.key == p.K_h and not game_over and human_turn and view_ply is None:
                    hint_move = hint_ai.findBestMove(copy.deepcopy(gs), copy.deepcopy(valid_moves))
                elif e.key == p.K_LEFT:
                    cur = (len(board_snapshots) - 1) if view_ply is None else view_ply
                    if cur > 0:
                        view_ply = cur - 1
                        selected_sq = None
                elif e.key == p.K_RIGHT and view_ply is not None:
                    if view_ply + 1 >= len(board_snapshots) - 1:
                        view_ply = None
                    else:
                        view_ply += 1
                elif e.key == p.K_n:
                    global SHOW_NEURAL_PANEL
                    SHOW_NEURAL_PANEL = not SHOW_NEURAL_PANEL
                    updateLayout(WIDTH, HEIGHT)
                elif e.key in (p.K_1, p.K_2, p.K_3, p.K_4, p.K_5, p.K_6):
                    triggerHumanEmoji(e.key - p.K_1)
                elif e.key == p.K_z and not ai_thinking:
                    performUndo()

            elif e.type == p.MOUSEBUTTONDOWN and e.button == 3:
                sq = screenToBoard(e.pos[0], e.pos[1], flipped)
                if premove is not None:
                    premove = None
                elif sq is not None:
                    rdrag_start = sq

            elif e.type == p.MOUSEBUTTONUP and e.button == 3 and rdrag_start is not None:
                sq = screenToBoard(e.pos[0], e.pos[1], flipped)
                if sq is not None:
                    if sq == rdrag_start:
                        if sq in marked_squares:
                            marked_squares.remove(sq)
                        else:
                            marked_squares.add(sq)
                    else:
                        pair = (rdrag_start, sq)
                        if pair in arrows:
                            arrows.remove(pair)
                        else:
                            arrows.append(pair)
                rdrag_start = None

            elif e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                if game_over and view_ply is None:
                    if play_again_btn and play_again_btn.collidepoint(e.pos):
                        resetMatch()
                        continue
                    if menu_modal_btn and menu_modal_btn.collidepoint(e.pos):
                        stopPonder()
                        game_generation += 1
                        return ("menu", theme_idx, screen)

                if buttons["menu"].collidepoint(e.pos):
                    stopPonder()
                    game_generation += 1
                    return ("menu", theme_idx, screen)
                elif buttons["flip"].collidepoint(e.pos):
                    flipped = not flipped
                    continue
                elif buttons["theme"].collidepoint(e.pos):
                    theme_idx = (theme_idx + 1) % len(COURT_THEMES)
                    continue
                elif buttons["sound"].collidepoint(e.pos):
                    sound.enabled = not sound.enabled
                    continue
                elif buttons["reset"].collidepoint(e.pos):
                    resetMatch()
                    continue
                elif buttons["hist_prev"].collidepoint(e.pos):
                    cur = (len(board_snapshots) - 1) if view_ply is None else view_ply
                    if cur > 0:
                        view_ply = cur - 1
                        selected_sq = None
                    continue
                elif buttons["hist_next"].collidepoint(e.pos):
                    if view_ply is not None:
                        if view_ply + 1 >= len(board_snapshots) - 1:
                            view_ply = None
                        else:
                            view_ply += 1
                    continue
                elif buttons["hint"].collidepoint(e.pos) and not game_over and human_turn and view_ply is None:
                    hint_move = hint_ai.findBestMove(copy.deepcopy(gs), copy.deepcopy(valid_moves))
                    continue
                elif buttons["resign"].collidepoint(e.pos) and not game_over:
                    game_over = True
                    view_ply = None
                    if mode == "pvai":
                        end_title = "Master AI Wins!"
                        end_sub = f"{player_name} Resigned"
                        result_pgn = "0-1" if human_is_white else "1-0"
                    else:
                        if gs.white_to_move:
                            end_title, end_sub, result_pgn = "Player 2 Wins!", f"{player_name} Resigned", "0-1"
                        else:
                            end_title, end_sub, result_pgn = f"{player_name} Wins!", "Player 2 Resigned", "1-0"
                    sound.play("gameover")
                    finalizeMatch()
                    continue
                elif buttons["pgn"].collidepoint(e.pos):
                    os.makedirs(GAMES_DIR, exist_ok=True)
                    w_name = player_name if (mode == "pvai" and human_is_white) else ("Master AI" if mode == "pvai" else player_name)
                    b_name = "Master AI" if (mode == "pvai" and human_is_white) else (player_name if mode == "pvai" else "Player 2")
                    pgn_txt = engine.exportPGN(gs.move_log, w_name, b_name, result_pgn)
                    fname = time.strftime("match_%Y%m%d_%H%M%S.pgn")
                    with open(os.path.join(GAMES_DIR, fname), "w", encoding="utf-8") as f:
                        f.write(pgn_txt)
                    showToast(f"Saved {fname}")
                    continue
                elif buttons["undo"].collidepoint(e.pos) and not ai_thinking:
                    performUndo()
                    continue
                elif any(buttons.get(f"emoji_{i}") and buttons[f"emoji_{i}"].collidepoint(e.pos) for i in range(len(HUMAN_EMOJIS))):
                    for i in range(len(HUMAN_EMOJIS)):
                        if buttons[f"emoji_{i}"].collidepoint(e.pos):
                            triggerHumanEmoji(i)
                            break
                    continue

                sq = screenToBoard(e.pos[0], e.pos[1], flipped)
                if sq is not None and not game_over:
                    if view_ply is not None:
                        view_ply = None
                    marked_squares.clear()
                    arrows.clear()

                    r, c = sq
                    if human_turn:
                        turn_char = "w" if gs.white_to_move else "b"
                        clicked_piece = gs.board[r][c]

                        if selected_sq is not None:
                            if selected_sq == sq:
                                selected_sq = None
                                continue
                            matched = engine.resolvePlayerMove(selected_sq, sq, gs.board, valid_moves)
                            if matched is not None:
                                if not applyHumanMove(matched):
                                    stopPonder()
                                    return ("quit", theme_idx, screen)
                                continue

                        if clicked_piece[0] == turn_char:
                            selected_sq = sq
                            dragging_sq = sq
                            drag_pos = e.pos
                        else:
                            selected_sq = None
                    elif mode == "pvai":
                        human_char = "w" if human_is_white else "b"
                        clicked_piece = gs.board[r][c]
                        if selected_sq is not None and selected_sq != sq:
                            premove = (selected_sq, sq)
                            selected_sq = None
                        elif clicked_piece[0] == human_char:
                            selected_sq = sq
                            dragging_sq = sq
                            drag_pos = e.pos
                        else:
                            selected_sq = None
                            premove = None

            elif e.type == p.MOUSEMOTION and dragging_sq is not None:
                drag_pos = e.pos

            elif e.type == p.MOUSEBUTTONUP and e.button == 1 and dragging_sq is not None:
                drop_sq = screenToBoard(e.pos[0], e.pos[1], flipped)
                start_sq = dragging_sq
                dragging_sq = None
                drag_pos = None
                if drop_sq is not None and drop_sq != start_sq and not game_over:
                    if human_turn:
                        matched = engine.resolvePlayerMove(start_sq, drop_sq, gs.board, valid_moves)
                        if matched is not None:
                            if not applyHumanMove(matched):
                                stopPonder()
                                return ("quit", theme_idx, screen)
                    elif mode == "pvai":
                        premove = (start_sq, drop_sq)
                        selected_sq = None


def main():
    if os.name == "nt":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    xlsx_store.ensure_analytics_workbook()
    p.init()
    p.display.set_caption("Neural Gambit — Master Chess AI")
    screen = p.display.set_mode((WIDTH, HEIGHT), p.RESIZABLE)
    loadImages()
    updateLayout(WIDTH, HEIGHT)
    clock = p.time.Clock()
    sound = SoundBank()

    theme_idx = 0
    tc_idx = 0
    player_name = "Player"
    while True:
        choice = drawStartMenu(screen, clock, theme_idx, tc_idx, player_name)
        if choice is None:
            break
        screen, mode, human_is_white, theme_idx, tc_idx, player_name = choice
        result, theme_idx, screen = runGame(screen, clock, sound, mode, human_is_white, theme_idx, tc_idx, player_name)
        if result == "quit":
            break

    p.quit()


if __name__ == "__main__":
    main()
