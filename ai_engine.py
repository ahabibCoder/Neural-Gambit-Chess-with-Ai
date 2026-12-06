import json
import os
import random
import time
from engine import ZOBRIST_EP, ZOBRIST_SIDE
import neural_brain
import xlsx_store

NEURAL_BRAIN = neural_brain.NeuralGambitNet()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_PATH = os.path.join(BASE_DIR, "ai_memory.json")

CHECKMATE = 100000
STALEMATE = 0
INF = 1000000

TT_EXACT = 0
TT_LOWER = 1
TT_UPPER = 2

MG_VALUES = {"p": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}
EG_VALUES = {"p": 125, "N": 310, "B": 340, "R": 525, "Q": 950, "K": 0}
PHASE_WEIGHTS = {"p": 0, "N": 1, "B": 1, "R": 2, "Q": 4, "K": 0}

PAWN_MG = (
    (0, 0, 0, 0, 0, 0, 0, 0),
    (55, 55, 55, 55, 55, 55, 55, 55),
    (14, 16, 24, 34, 34, 24, 16, 14),
    (6, 10, 18, 30, 30, 18, 10, 6),
    (2, 4, 14, 26, 26, 14, 4, 2),
    (4, -2, -6, 4, 4, -6, -2, 4),
    (6, 10, 10, -24, -24, 10, 10, 6),
    (0, 0, 0, 0, 0, 0, 0, 0),
)

PAWN_EG = (
    (0, 0, 0, 0, 0, 0, 0, 0),
    (85, 85, 85, 85, 85, 85, 85, 85),
    (52, 52, 52, 52, 52, 52, 52, 52),
    (32, 32, 34, 36, 36, 34, 32, 32),
    (16, 16, 18, 22, 22, 18, 16, 16),
    (6, 6, 6, 8, 8, 6, 6, 6),
    (0, 0, 0, 0, 0, 0, 0, 0),
    (0, 0, 0, 0, 0, 0, 0, 0),
)

KNIGHT_MG = (
    (-50, -40, -30, -30, -30, -30, -40, -50),
    (-40, -20, 0, 6, 6, 0, -20, -40),
    (-30, 8, 18, 24, 24, 18, 8, -30),
    (-30, 10, 20, 28, 28, 20, 10, -30),
    (-30, 8, 20, 28, 28, 20, 8, -30),
    (-30, 8, 16, 20, 20, 16, 8, -30),
    (-40, -20, 0, 8, 8, 0, -20, -40),
    (-50, -40, -30, -30, -30, -30, -40, -50),
)

KNIGHT_EG = (
    (-40, -30, -20, -20, -20, -20, -30, -40),
    (-30, -15, 0, 6, 6, 0, -15, -30),
    (-20, 0, 16, 20, 20, 16, 0, -20),
    (-20, 6, 20, 26, 26, 20, 6, -20),
    (-20, 6, 20, 26, 26, 20, 6, -20),
    (-20, 0, 16, 20, 20, 16, 0, -20),
    (-30, -15, 0, 6, 6, 0, -15, -30),
    (-40, -30, -20, -20, -20, -20, -30, -40),
)

BISHOP_MG = (
    (-20, -10, -10, -10, -10, -10, -10, -20),
    (-10, 6, 0, 0, 0, 0, 6, -10),
    (-10, 10, 14, 16, 16, 14, 10, -10),
    (-10, 6, 14, 18, 18, 14, 6, -10),
    (-10, 10, 12, 18, 18, 12, 10, -10),
    (-10, 14, 12, 12, 12, 12, 14, -10),
    (-10, 16, 0, 0, 0, 0, 16, -10),
    (-20, -10, -10, -10, -10, -10, -10, -20),
)

BISHOP_EG = (
    (-15, -8, -8, -8, -8, -8, -8, -15),
    (-8, 4, 6, 8, 8, 6, 4, -8),
    (-8, 6, 12, 14, 14, 12, 6, -8),
    (-8, 8, 14, 18, 18, 14, 8, -8),
    (-8, 8, 14, 18, 18, 14, 8, -8),
    (-8, 6, 12, 14, 14, 12, 6, -8),
    (-8, 4, 6, 8, 8, 6, 4, -8),
    (-15, -8, -8, -8, -8, -8, -8, -15),
)

ROOK_MG = (
    (0, 0, 0, 6, 6, 0, 0, 0),
    (10, 20, 20, 20, 20, 20, 20, 10),
    (-4, 0, 0, 0, 0, 0, 0, -4),
    (-4, 0, 0, 0, 0, 0, 0, -4),
    (-4, 0, 0, 0, 0, 0, 0, -4),
    (-4, 0, 0, 0, 0, 0, 0, -4),
    (-4, 0, 0, 0, 0, 0, 0, -4),
    (0, 0, 6, 12, 12, 10, 0, 0),
)

ROOK_EG = (
    (6, 6, 6, 10, 10, 6, 6, 6),
    (12, 16, 16, 16, 16, 16, 16, 12),
    (0, 2, 4, 4, 4, 4, 2, 0),
    (0, 2, 4, 4, 4, 4, 2, 0),
    (0, 2, 4, 4, 4, 4, 2, 0),
    (0, 2, 4, 4, 4, 4, 2, 0),
    (0, 2, 4, 4, 4, 4, 2, 0),
    (0, 2, 4, 6, 6, 4, 2, 0),
)

QUEEN_MG = (
    (-20, -10, -10, -5, -5, -10, -10, -20),
    (-10, 0, 2, 2, 2, 2, 0, -10),
    (-10, 2, 8, 8, 8, 8, 2, -10),
    (-5, 2, 8, 10, 10, 8, 2, -5),
    (0, 2, 8, 10, 10, 8, 2, -5),
    (-10, 8, 8, 8, 8, 8, 0, -10),
    (-10, 0, 8, 0, 0, 0, 0, -10),
    (-20, -10, -10, -5, -5, -10, -10, -20),
)

QUEEN_EG = (
    (-20, -10, -10, -5, -5, -10, -10, -20),
    (-10, 0, 6, 6, 6, 6, 0, -10),
    (-10, 6, 14, 16, 16, 14, 6, -10),
    (-5, 6, 16, 20, 20, 16, 6, -5),
    (-5, 6, 16, 20, 20, 16, 6, -5),
    (-10, 6, 14, 16, 16, 14, 6, -10),
    (-10, 0, 6, 6, 6, 6, 0, -10),
    (-20, -10, -10, -5, -5, -10, -10, -20),
)

KING_MG = (
    (-30, -40, -40, -50, -50, -40, -40, -30),
    (-30, -40, -40, -50, -50, -40, -40, -30),
    (-30, -40, -40, -50, -50, -40, -40, -30),
    (-30, -40, -40, -50, -50, -40, -40, -30),
    (-20, -30, -30, -40, -40, -30, -30, -20),
    (-10, -20, -20, -20, -20, -20, -20, -10),
    (16, 20, 0, -5, -5, 0, 20, 16),
    (22, 34, 16, -6, 0, 10, 36, 22),
)

KING_EG = (
    (-50, -30, -20, -15, -15, -20, -30, -50),
    (-30, -15, 0, 8, 8, 0, -15, -30),
    (-20, 0, 18, 24, 24, 18, 0, -20),
    (-15, 8, 24, 34, 34, 24, 8, -15),
    (-15, 8, 24, 34, 34, 24, 8, -15),
    (-20, 0, 18, 24, 24, 18, 0, -20),
    (-30, -15, 0, 8, 8, 0, -15, -30),
    (-50, -30, -20, -15, -15, -20, -30, -50),
)

MG_PST = {
    "wp": PAWN_MG, "bp": PAWN_MG[::-1],
    "wN": KNIGHT_MG, "bN": KNIGHT_MG[::-1],
    "wB": BISHOP_MG, "bB": BISHOP_MG[::-1],
    "wR": ROOK_MG, "bR": ROOK_MG[::-1],
    "wQ": QUEEN_MG, "bQ": QUEEN_MG[::-1],
    "wK": KING_MG, "bK": KING_MG[::-1],
}

EG_PST = {
    "wp": PAWN_EG, "bp": PAWN_EG[::-1],
    "wN": KNIGHT_EG, "bN": KNIGHT_EG[::-1],
    "wB": BISHOP_EG, "bB": BISHOP_EG[::-1],
    "wR": ROOK_EG, "bR": ROOK_EG[::-1],
    "wQ": QUEEN_EG, "bQ": QUEEN_EG[::-1],
    "wK": KING_EG, "bK": KING_EG[::-1],
}

OPENING_BOOK = {
    "": [("e2e4", 36), ("d2d4", 32), ("c2c4", 16), ("g1f3", 16)],
    "e2e4": [("c7c5", 34), ("e7e5", 32), ("e7e6", 14), ("c7c6", 12), ("d7d5", 8)],
    "e2e4 e7e5": [("g1f3", 56), ("f1c4", 16), ("b1c3", 14), ("f2f4", 14)],
    "e2e4 e7e5 f2f4": [("e5f4", 55), ("f8c5", 25), ("d7d5", 20)],
    "e2e4 e7e5 f2f4 e5f4": [("g1f3", 75), ("f1c4", 25)],
    "e2e4 e7e5 b1c3": [("g8f6", 60), ("b8c6", 40)],
    "e2e4 e7e5 b1c3 g8f6": [("f2f4", 65), ("f1c4", 35)],
    "e2e4 e7e5 g1f3": [("b8c6", 74), ("g8f6", 20), ("d7d6", 6)],
    "e2e4 e7e5 g1f3 g8f6": [("f3e5", 65), ("d2d4", 35)],
    "e2e4 e7e5 g1f3 b8c6": [("f1c4", 42), ("f1b5", 40), ("d2d4", 18)],
    "e2e4 e7e5 g1f3 b8c6 f1c4": [("f8c5", 52), ("g8f6", 48)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5": [("b2b4", 30), ("c2c3", 40), ("d2d3", 18), ("e1g1", 12)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4": [("c5b4", 80), ("c5b6", 20)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4 c5b4": [("c2c3", 100)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4 c5b4 c2c3": [("b4a5", 70), ("b4e7", 30)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3": [("g8f6", 75), ("d7d6", 25)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6": [("d2d4", 65), ("d2d3", 35)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6": [("f3g5", 48), ("d2d4", 30), ("d2d3", 22)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5": [("d7d5", 75), ("f8c5", 25)],
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5 d7d5": [("e4d5", 100)],
    "e2e4 e7e5 g1f3 b8c6 f1b5": [("a7a6", 60), ("g8f6", 30), ("f8c5", 10)],
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6": [("b5a4", 82), ("b5c6", 18)],
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4": [("g8f6", 85), ("d7d6", 15)],
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6": [("e1g1", 80), ("d2d3", 20)],
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1": [("f8e7", 65), ("b7b5", 35)],
    "e2e4 e7e5 g1f3 b8c6 d2d4": [("e5d4", 95), ("d7d6", 5)],
    "e2e4 e7e5 g1f3 b8c6 d2d4 e5d4": [("f3d4", 75), ("f1c4", 25)],
    "e2e4 c7c5": [("g1f3", 68), ("d2d4", 16), ("c2c3", 16)],
    "e2e4 c7c5 d2d4": [("c5d4", 100)],
    "e2e4 c7c5 d2d4 c5d4": [("c2c3", 70), ("d1d4", 30)],
    "e2e4 c7c5 g1f3": [("d7d6", 42), ("b8c6", 36), ("e7e6", 22)],
    "e2e4 c7c5 g1f3 d7d6": [("d2d4", 85), ("f1b5", 15)],
    "e2e4 c7c5 g1f3 d7d6 d2d4": [("c5d4", 100)],
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4": [("f3d4", 100)],
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4": [("g8f6", 88), ("b8c6", 12)],
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6": [("b1c3", 100)],
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3": [("a7a6", 48), ("g7g6", 30), ("b8c6", 22)],
    "e2e4 c7c5 g1f3 b8c6": [("d2d4", 75), ("f1b5", 25)],
    "e2e4 c7c5 g1f3 e7e6": [("d2d4", 82), ("d2d3", 18)],
    "e2e4 e7e6": [("d2d4", 92), ("d2d3", 8)],
    "e2e4 e7e6 d2d4": [("d7d5", 100)],
    "e2e4 e7e6 d2d4 d7d5": [("b1c3", 45), ("b1d2", 25), ("e4e5", 30)],
    "e2e4 c7c6": [("d2d4", 88), ("b1c3", 12)],
    "e2e4 c7c6 d2d4": [("d7d5", 100)],
    "e2e4 c7c6 d2d4 d7d5": [("b1c3", 45), ("e4e5", 35), ("e4d5", 20)],
    "e2e4 d7d5": [("e4d5", 95), ("g1f3", 5)],
    "e2e4 d7d5 e4d5": [("d1d5", 65), ("g8f6", 35)],
    "d2d4": [("g8f6", 44), ("d7d5", 40), ("f7f5", 8), ("e7e6", 8)],
    "d2d4 d7d5": [("c2c4", 68), ("c1f4", 20), ("g1f3", 12)],
    "d2d4 d7d5 c2c4": [("e7e6", 40), ("c7c6", 35), ("e7e5", 13), ("d5c4", 12)],
    "d2d4 d7d5 c2c4 e7e5": [("d4e5", 90), ("g1f3", 10)],
    "d2d4 d7d5 c2c4 e7e6": [("b1c3", 55), ("g1f3", 45)],
    "d2d4 d7d5 c2c4 e7e6 b1c3": [("g8f6", 78), ("f8e7", 22)],
    "d2d4 d7d5 c2c4 c7c6": [("g1f3", 55), ("b1c3", 45)],
    "d2d4 d7d5 c1f4": [("g8f6", 55), ("c7c5", 25), ("e7e6", 20)],
    "d2d4 g8f6": [("c2c4", 70), ("c1f4", 16), ("g1f3", 14)],
    "d2d4 g8f6 c2c4": [("e7e6", 44), ("g7g6", 38), ("c7c5", 18)],
    "d2d4 g8f6 c2c4 g7g6": [("b1c3", 70), ("g1f3", 30)],
    "d2d4 g8f6 c2c4 g7g6 b1c3": [("f8g7", 85), ("d7d5", 15)],
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7": [("e2e4", 75), ("g1f3", 25)],
    "d2d4 g8f6 c2c4 e7e6": [("b1c3", 50), ("g1f3", 50)],
    "d2d4 g8f6 c2c4 e7e6 b1c3": [("f8b4", 78), ("d7d5", 22)],
    "c2c4": [("e7e5", 38), ("g8f6", 36), ("c7c5", 26)],
    "g1f3": [("d7d5", 44), ("g8f6", 38), ("c7c5", 18)],
}

OPENING_NAMES = {
    "e2e4": "King's Pawn Opening",
    "e2e4 e7e5": "Open Game",
    "e2e4 e7e5 f2f4": "King's Gambit",
    "e2e4 e7e5 b1c3": "Vienna Game",
    "e2e4 e7e5 b1c3 g8f6 f2f4": "Vienna Gambit",
    "e2e4 e7e5 g1f3 b8c6 f1b5": "Ruy Lopez (Spanish)",
    "e2e4 e7e5 g1f3 b8c6 f1c4": "Italian Game",
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4": "Evans Gambit",
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5": "Fried Liver Attack",
    "e2e4 e7e5 g1f3 b8c6 d2d4": "Scotch Game",
    "e2e4 e7e5 g1f3 g8f6": "Petrov's Defense",
    "e2e4 c7c5": "Sicilian Defense",
    "e2e4 c7c5 d2d4 c5d4 c2c3": "Smith-Morra Gambit",
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6": "Sicilian Najdorf",
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6": "Sicilian Dragon",
    "e2e4 e7e6": "French Defense",
    "e2e4 c7c6": "Caro-Kann Defense",
    "e2e4 d7d5": "Scandinavian Defense",
    "d2d4": "Queen's Pawn Opening",
    "d2d4 d7d5 c2c4": "Queen's Gambit",
    "d2d4 d7d5 c2c4 e7e5": "Albin Countergambit",
    "d2d4 d7d5 c2c4 e7e6": "Queen's Gambit Declined",
    "d2d4 d7d5 c2c4 c7c6": "Slav Defense",
    "d2d4 d7d5 c1f4": "London System",
    "d2d4 g8f6 c2c4 g7g6": "King's Indian Defense",
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4": "Nimzo-Indian Defense",
    "d2d4 g8f6 c2c4 c7c5": "Benoni Defense",
    "d2d4 f7f5": "Dutch Defense",
    "c2c4": "English Opening",
    "g1f3": "Reti Opening",
}


def detectOpeningName(move_log):
    uci_seq = [m.uci() for m in move_log[:14]]
    best = "Starting Position" if not uci_seq else "Middlegame Battle"
    for length in range(len(uci_seq), 0, -1):
        key = " ".join(uci_seq[:length])
        if key in OPENING_NAMES:
            return OPENING_NAMES[key]
    return best


def classifyMoveQuality(eval_drop_cp, was_best=False, was_sacrifice=False):
    if was_best and was_sacrifice:
        return ("Brilliant !!", "#2EC4B6")
    if was_best or eval_drop_cp <= 15:
        return ("Best", "#4ADE80")
    if eval_drop_cp <= 55:
        return ("Good", "#A3E635")
    if eval_drop_cp <= 115:
        return ("Inaccuracy ?!", "#FACC15")
    if eval_drop_cp <= 230:
        return ("Mistake ?", "#FB923C")
    return ("Blunder ??", "#EF4444")


class SelfTrainer:
    """
    Persistent Self-Training AI Memory:
    - Learns every player's move habits per Zobrist position & opening prefix
    - Predicts upcoming player moves before AI calculates
    - Tunes evaluation weights & position value biases from match outcomes & .xlsx history
    """

    def __init__(self, memory_path=MEMORY_PATH):
        self.memory_path = memory_path
        self.games_learned = 0
        self.total_moves_learned = 0
        self.opponent_transitions = {}  # pos_hash_str -> {uci: count}
        self.prefix_transitions = {}    # "e2e4 c7c5" -> {uci: count}
        self.position_bias = {}         # pos_hash_str -> learned_cp (-60..+60)
        self.weights = {
            "king_attack": 1.08,
            "pawn_storm": 1.05,
            "passed_pawn": 1.05,
            "trap_aggression": 1.0,
        }
        self.load()

    def load(self):
        if os.path.exists(self.memory_path):
            try:
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.games_learned = int(data.get("games_learned", 0))
                self.total_moves_learned = int(data.get("total_moves_learned", 0))
                self.opponent_transitions = data.get("opponent_transitions", {})
                self.prefix_transitions = data.get("prefix_transitions", {})
                self.position_bias = data.get("position_bias", {})
                w = data.get("weights", {})
                for k in self.weights:
                    if k in w:
                        self.weights[k] = float(w[k])
                return
            except Exception:
                pass
        # Bootstrap from existing chess_analytics.xlsx if memory json doesn't exist yet
        rows = xlsx_store.load_xlsx_training_rows()
        for r in rows:
            if len(r) >= 6:
                uci = str(r[3])
                ph = str(r[5])
                self._inc_transition(self.opponent_transitions, ph, uci)
                self.total_moves_learned += 1
        self.save()

    def save(self):
        # Bound memory size safely
        if len(self.opponent_transitions) > 20000:
            keys = list(self.opponent_transitions.keys())[-15000:]
            self.opponent_transitions = {k: self.opponent_transitions[k] for k in keys}
        if len(self.position_bias) > 20000:
            keys = list(self.position_bias.keys())[-15000:]
            self.position_bias = {k: self.position_bias[k] for k in keys}

        tmp = self.memory_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "games_learned": self.games_learned,
                    "total_moves_learned": self.total_moves_learned,
                    "opponent_transitions": self.opponent_transitions,
                    "prefix_transitions": self.prefix_transitions,
                    "position_bias": self.position_bias,
                    "weights": self.weights,
                },
                f,
                indent=2,
            )
        os.replace(tmp, self.memory_path)

    def _inc_transition(self, table, key, uci):
        bucket = table.get(key)
        if bucket is None:
            table[key] = {uci: 1}
        else:
            bucket[uci] = bucket.get(uci, 0) + 1

    def observePlayerMove(self, pos_hash, move_uci, prefix_str):
        self._inc_transition(self.opponent_transitions, str(pos_hash), move_uci)
        if len(prefix_str) <= 90:
            self._inc_transition(self.prefix_transitions, prefix_str, move_uci)
        self.total_moves_learned += 1

    def predictPlayerMoves(self, gs, valid_moves, top_k=4):
        """Predicts the most likely moves the player will choose in gs based on learned habits."""
        if not valid_moves:
            return []
        uci_map = {m.uci(): m for m in valid_moves}
        counts = {}

        pos_bucket = self.opponent_transitions.get(str(gs.zobrist_hash), {})
        for uci, cnt in pos_bucket.items():
            if uci in uci_map:
                counts[uci] = counts.get(uci, 0.0) + cnt * 2.0

        prefix_key = " ".join(m.uci() for m in gs.move_log[:12])
        pref_bucket = self.prefix_transitions.get(prefix_key, {})
        for uci, cnt in pref_bucket.items():
            if uci in uci_map:
                counts[uci] = counts.get(uci, 0.0) + cnt * 1.2

        if not counts:
            return []
        total = sum(counts.values())
        ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
        return [(uci_map[u], c / total) for u, c in ranked]

    def getPositionBias(self, zobrist_hash):
        return self.position_bias.get(str(zobrist_hash), 0)

    def trainFromMatch(self, move_records, ai_is_white, result_pgn):
        """
        Reinforcement & Opponent-Model update after every finished match.
        Updates position value biases and evaluation weight multipliers.
        """
        self.games_learned += 1
        if result_pgn == "1-0":
            white_outcome = 1.0
        elif result_pgn == "0-1":
            white_outcome = -1.0
        else:
            white_outcome = 0.0

        ai_outcome = white_outcome if ai_is_white else -white_outcome

        # Update position biases along the game trajectory (White-perspective cp bias)
        lr = 8.0
        n = max(1, len(move_records))
        for idx, rec in enumerate(move_records):
            ph = str(rec["pos_hash"])
            discount = 0.35 + 0.65 * ((idx + 1) / n)
            target = white_outcome * 45.0 * discount
            old = self.position_bias.get(ph, 0.0)
            updated = max(-55.0, min(55.0, old * 0.8 + target * 0.2 + white_outcome * lr * 0.15))
            self.position_bias[ph] = round(updated, 1)

        # Tune heuristic weights based on match outcome
        if ai_outcome < 0:
            # AI lost: boost king safety / attack awareness and trap vigilance
            self.weights["king_attack"] = min(1.35, round(self.weights["king_attack"] + 0.03, 3))
            self.weights["pawn_storm"] = min(1.30, round(self.weights["pawn_storm"] + 0.02, 3))
            self.weights["trap_aggression"] = min(1.35, round(self.weights["trap_aggression"] + 0.04, 3))
        elif ai_outcome > 0:
            # AI won: slightly reinforce winning tactical balance
            self.weights["passed_pawn"] = min(1.25, round(self.weights["passed_pawn"] + 0.01, 3))
        else:
            # Draw: push slightly sharper play to break deadlocks next time
            self.weights["trap_aggression"] = min(1.35, round(self.weights["trap_aggression"] + 0.02, 3))

        self.save()


def _classical_evaluate(gs, trainer=None):
    """
    Self-Tuned Aggressive Grandmaster Evaluation (centipawns, + = White advantage).
    """
    board = gs.board
    mg_score = 0
    eg_score = 0
    phase = 0

    w_bishops = 0
    b_bishops = 0
    w_pawn_files = [0] * 8
    b_pawn_files = [0] * 8
    w_pawns = []
    b_pawns = []
    w_rooks = []
    b_rooks = []
    w_attackers = []
    b_attackers = []

    wkr, wkc = gs.white_king_location
    bkr, bkc = gs.black_king_location

    king_atk_w = trainer.weights["king_attack"] if trainer else 1.08
    storm_w = trainer.weights["pawn_storm"] if trainer else 1.05
    passed_w = trainer.weights["passed_pawn"] if trainer else 1.05

    for r in range(8):
        row = board[r]
        for c in range(8):
            piece = row[c]
            if piece == "--":
                continue
            color = piece[0]
            ptype = piece[1]
            phase += PHASE_WEIGHTS[ptype]
            mg_val = MG_VALUES[ptype] + MG_PST[piece][r][c]
            eg_val = EG_VALUES[ptype] + EG_PST[piece][r][c]

            if color == "w":
                mg_score += mg_val
                eg_score += eg_val
                if ptype == "p":
                    w_pawn_files[c] += 1
                    w_pawns.append((r, c))
                elif ptype == "B":
                    w_bishops += 1
                    w_attackers.append((ptype, r, c))
                elif ptype == "R":
                    w_rooks.append((r, c))
                    w_attackers.append((ptype, r, c))
                elif ptype in ("N", "Q"):
                    w_attackers.append((ptype, r, c))
            else:
                mg_score -= mg_val
                eg_score -= eg_val
                if ptype == "p":
                    b_pawn_files[c] += 1
                    b_pawns.append((r, c))
                elif ptype == "B":
                    b_bishops += 1
                    b_attackers.append((ptype, r, c))
                elif ptype == "R":
                    b_rooks.append((r, c))
                    b_attackers.append((ptype, r, c))
                elif ptype in ("N", "Q"):
                    b_attackers.append((ptype, r, c))

    if w_bishops >= 2:
        mg_score += 34
        eg_score += 48
    if b_bishops >= 2:
        mg_score -= 34
        eg_score -= 48

    passed_mg = (0, 72, 48, 30, 18, 10, 6, 0)
    passed_eg = (0, 130, 90, 55, 32, 18, 10, 0)

    for c in range(8):
        if w_pawn_files[c] > 1:
            pen = 14 * (w_pawn_files[c] - 1)
            mg_score -= pen
            eg_score -= pen + 5
        if b_pawn_files[c] > 1:
            pen = 14 * (b_pawn_files[c] - 1)
            mg_score += pen
            eg_score += pen + 5

    for r, c in w_pawns:
        has_left = c > 0 and w_pawn_files[c - 1] > 0
        has_right = c < 7 and w_pawn_files[c + 1] > 0
        if not has_left and not has_right:
            mg_score -= 14
            eg_score -= 18
        is_passed = True
        for br, bc in b_pawns:
            if br < r and abs(bc - c) <= 1:
                is_passed = False
                break
        if is_passed:
            mg_score += int(passed_mg[r] * passed_w)
            eg_score += int(passed_eg[r] * passed_w)
        if phase > 8 and abs(c - bkc) <= 1 and r <= 4:
            mg_score += int((5 - r) * 6 * storm_w)

    for r, c in b_pawns:
        has_left = c > 0 and b_pawn_files[c - 1] > 0
        has_right = c < 7 and b_pawn_files[c + 1] > 0
        if not has_left and not has_right:
            mg_score += 14
            eg_score += 18
        is_passed = True
        for wr, wc in w_pawns:
            if wr > r and abs(wc - c) <= 1:
                is_passed = False
                break
        if is_passed:
            mg_score -= int(passed_mg[7 - r] * passed_w)
            eg_score -= int(passed_eg[7 - r] * passed_w)
        if phase > 8 and abs(c - wkc) <= 1 and r >= 3:
            mg_score -= int((r - 2) * 6 * storm_w)

    for r, c in w_rooks:
        if w_pawn_files[c] == 0:
            bonus = 24 if b_pawn_files[c] == 0 else 13
            mg_score += bonus
            eg_score += bonus
        if r == 1:
            mg_score += 20
            eg_score += 28

    for r, c in b_rooks:
        if b_pawn_files[c] == 0:
            bonus = 24 if w_pawn_files[c] == 0 else 13
            mg_score -= bonus
            eg_score -= bonus
        if r == 6:
            mg_score -= 20
            eg_score -= 28

    if phase > 6:
        if wkr >= 6:
            for dc in (-1, 0, 1):
                nc = wkc + dc
                if 0 <= nc <= 7:
                    if board[wkr - 1][nc] == "wp":
                        mg_score += 12
                    elif wkr - 2 >= 0 and board[wkr - 2][nc] == "wp":
                        mg_score += 5
                    else:
                        mg_score -= 16
        elif wkr <= 5:
            mg_score -= 35

        if bkr <= 1:
            for dc in (-1, 0, 1):
                nc = bkc + dc
                if 0 <= nc <= 7:
                    if board[bkr + 1][nc] == "bp":
                        mg_score -= 12
                    elif bkr + 2 <= 7 and board[bkr + 2][nc] == "bp":
                        mg_score -= 5
                    else:
                        mg_score += 16
        elif bkr >= 2:
            mg_score += 35

        w_atk_count = 0
        w_atk_units = 0
        for ptype, pr, pc in w_attackers:
            dist = abs(pr - bkr) + abs(pc - bkc)
            if ptype == "Q" and dist <= 4:
                w_atk_count += 1
                w_atk_units += 14 - dist * 2
            elif ptype == "N" and dist <= 4:
                w_atk_count += 1
                w_atk_units += 10 - dist
            elif ptype == "B" and (abs(pr - bkr) == abs(pc - bkc) or dist <= 4):
                w_atk_count += 1
                w_atk_units += 8
            elif ptype == "R" and (abs(pc - bkc) <= 1 or abs(pr - bkr) <= 1):
                w_atk_count += 1
                w_atk_units += 9
        if w_atk_count >= 2:
            mg_score += min(195, int(((w_atk_units * w_atk_units) // 7) * king_atk_w))

        b_atk_count = 0
        b_atk_units = 0
        for ptype, pr, pc in b_attackers:
            dist = abs(pr - wkr) + abs(pc - wkc)
            if ptype == "Q" and dist <= 4:
                b_atk_count += 1
                b_atk_units += 14 - dist * 2
            elif ptype == "N" and dist <= 4:
                b_atk_count += 1
                b_atk_units += 10 - dist
            elif ptype == "B" and (abs(pr - wkr) == abs(pc - wkc) or dist <= 4):
                b_atk_count += 1
                b_atk_units += 8
            elif ptype == "R" and (abs(pc - wkc) <= 1 or abs(pr - wkr) <= 1):
                b_atk_count += 1
                b_atk_units += 9
        if b_atk_count >= 2:
            mg_score -= min(195, int(((b_atk_units * b_atk_units) // 7) * king_atk_w))

    clamped_phase = 24 if phase > 24 else phase
    score = (mg_score * clamped_phase + eg_score * (24 - clamped_phase)) // 24

    # Endgame mop-up evaluation: drive losing king to corner & bring winning king closer
    if clamped_phase <= 6 and abs(score) >= 240:
        king_dist = abs(wkr - bkr) + abs(wkc - bkc)
        if score > 0:
            lose_edge = max(abs(bkr - 3.5), abs(bkc - 3.5))
            score += int(lose_edge * 14) + (14 - king_dist) * 8
        else:
            lose_edge = max(abs(wkr - 3.5), abs(wkc - 3.5))
            score -= int(lose_edge * 14) + (14 - king_dist) * 8

    score += 12 if gs.white_to_move else -12
    if trainer is not None:
        score += int(trainer.getPositionBias(gs.zobrist_hash))
    return score


def evaluate(gs, trainer=None, use_neural=True):
    """
    Hybrid Grandmaster Evaluation:
    Combines exact tactical evaluation with the dedicated local NeuralGambitNet
    positional residual.
    """
    score = _classical_evaluate(gs, trainer)
    if use_neural and NEURAL_BRAIN is not None:
        score += int(NEURAL_BRAIN.forward_single(gs) * 0.45)
    return score


class PlayerProfiler:
    def __init__(self):
        self.reset()

    def reset(self):
        self.human_moves = 0
        self.captures = 0
        self.checks_given = 0
        self.early_queen_moves = 0
        self.king_pawn_pushes = 0
        self.blunders = 0
        self.mistakes = 0
        self.castled_ply = None
        self.aggression = 0.5
        self.sharpness = 0.5
        self.style_label = "Observing..."
        self.style_detail = "Learning your patterns"

    def recordHumanMove(self, move, ply_index, gave_check, eval_drop_cp=0):
        self.human_moves += 1
        if move.is_capture:
            self.captures += 1
        if gave_check:
            self.checks_given += 1
        if move.is_castle_move and self.castled_ply is None:
            self.castled_ply = ply_index
        if ply_index <= 12 and move.piece_moved[1] == "Q":
            self.early_queen_moves += 1
        if ply_index <= 16 and move.piece_moved[1] == "p" and move.start_col in (5, 6, 7):
            self.king_pawn_pushes += 1
        if eval_drop_cp >= 220:
            self.blunders += 1
        elif eval_drop_cp >= 100:
            self.mistakes += 1

        n = max(1, self.human_moves)
        cap_rate = self.captures / n
        chk_rate = self.checks_given / n
        raw_aggr = min(
            1.0,
            0.25 + cap_rate * 0.9 + chk_rate * 1.1 + self.king_pawn_pushes * 0.08 + self.early_queen_moves * 0.1,
        )
        self.aggression = 0.6 * self.aggression + 0.4 * raw_aggr
        self.sharpness = min(1.0, 0.35 + chk_rate * 1.2 + (self.blunders + self.mistakes * 0.5) / n)

        if self.human_moves < 3:
            self.style_label = "Observing..."
            self.style_detail = f"{self.human_moves} moves analyzed"
        elif self.aggression >= 0.65:
            self.style_label = "Aggressive Tactician"
            self.style_detail = "Counter-traps active"
        elif self.blunders + self.mistakes >= 2 and self.human_moves <= 16:
            self.style_label = "Bold Risk-Taker"
            self.style_detail = "Setting tactical baits"
        elif self.castled_ply is not None and self.aggression < 0.45:
            self.style_label = "Solid Defender"
            self.style_detail = "King-hunt squeeze active"
        elif self.aggression >= 0.48:
            self.style_label = "Dynamic Challenger"
            self.style_detail = "Sharp tactical duel"
        else:
            self.style_label = "Positional Grinder"
            self.style_detail = "Creating imbalances"


class _SearchTimeout(Exception):
    pass


class MasterAI:
    """
    Self-Training, Pre-Calculating Grandmaster Chess Brain:
    - Stage 1: Scans all possible opponent moves & threats + learned opponent predictions FIRST
    - Pondering: Pre-calculates responses into the Transposition Table during human's turn
    - Stage 2: Deep Iterative Deepening + Aspiration Windows + PVS + Null-Move + Quiescence
    - Trap Selector: Exploits predicted human weaknesses while staying objectively sound
    """

    def __init__(self, time_limit=2.8, max_depth=18):
        self.time_limit = time_limit
        self.max_depth = max_depth
        self.tt = {}
        self.killers = [[None, None] for _ in range(64)]
        self.history = {}
        self.nodes = 0
        self.start_time = 0.0
        self.stop_time = 0.0
        self.stop_event = None
        self.last_depth = 0
        self.last_eval_cp = 0
        self.last_threat_count = 0
        self.last_predicted_moves = []
        self.predicted_hits = 0
        self.predicted_total = 0
        self.rage_level = 0  # 0=Calm, 1=Focused, 2=Annoyed, 3=RAGING
        self.mood_label = "Neural Calm"
        self.last_commentary = "Neural Core online. Make your best move!"
        self.live_thought = {
            "state": "IDLE",
            "depth": 0,
            "nodes": 0,
            "nps": 0,
            "eval_cp": 0,
            "current_move": "",
            "current_sq": None,
            "candidates": [],
            "pv": [],
            "brain": None,
        }
        self.profiler = PlayerProfiler()
        self.trainer = SelfTrainer()
        self.neural = NEURAL_BRAIN

    def resetGameState(self):
        """Resets per-game search caches while preserving long-term self-trained memory."""
        self.tt.clear()
        self.killers = [[None, None] for _ in range(64)]
        self.history.clear()
        self.last_depth = 0
        self.last_eval_cp = 0
        self.last_threat_count = 0
        self.last_predicted_moves = []
        self.predicted_hits = 0
        self.predicted_total = 0
        self.rage_level = 0
        self.mood_label = "Neural Calm"
        self.last_commentary = "Neural Core online. Make your best move!"
        self.live_thought = {
            "state": "IDLE",
            "depth": 0,
            "nodes": 0,
            "nps": 0,
            "eval_cp": 0,
            "current_move": "",
            "current_sq": None,
            "candidates": [],
            "pv": [],
            "brain": None,
        }
        self.profiler.reset()

    def refreshBrainSnapshot(self, gs, state="IDLE"):
        """Updates live neuron activation snapshot for the current board position."""
        if self.neural is None:
            return
        snap = self.neural.inspect_activations(gs)
        cur = dict(self.live_thought)
        cur["state"] = state
        cur["brain"] = snap
        self.live_thought = cur

    def _extract_pv(self, gs, first_move, max_len=5):
        """Extracts the Principal Variation move list from TT starting with `first_move`."""
        pv = []
        made = []
        seen_hashes = {gs.zobrist_hash}
        try:
            cur_move = first_move
            for _ in range(max_len):
                if cur_move is None:
                    break
                pv.append(cur_move.getChessNotation())
                gs.makeMove(cur_move)
                made.append(cur_move)
                if gs.zobrist_hash in seen_hashes:
                    break
                seen_hashes.add(gs.zobrist_hash)
                tt_entry = self.tt.get(gs.zobrist_hash)
                if tt_entry is None:
                    break
                next_id = tt_entry[3]
                cur_move = next((m for m in gs.getValidMoves() if m.moveID == next_id), None)
        except Exception:
            pass
        finally:
            for _ in range(len(made)):
                gs.undoMove()
        return pv

    def clear(self):
        self.resetGameState()

    def _checkAbort(self):
        if self.stop_event is not None and self.stop_event.is_set():
            raise _SearchTimeout()
        if time.perf_counter() >= self.stop_time:
            raise _SearchTimeout()

    def _checkBook(self, gs, valid_moves):
        key = " ".join(m.uci() for m in gs.move_log)
        if key not in OPENING_BOOK:
            return None
        candidates = OPENING_BOOK[key]
        uci_map = {m.uci(): m for m in valid_moves}
        available = [(uci_map[u], w) for u, w in candidates if u in uci_map]
        if not available:
            return None
        moves, weights = zip(*available)
        return random.choices(moves, weights=weights, k=1)[0]

    def _scanOpponentThreats(self, gs):
        """
        Stage 1 Pre-Calculation:
        Enumerates ALL legal moves the human player could make next (via null-move scan)
        to detect captures, promotions, checks, and learned opponent tendencies BEFORE moving.
        """
        saved_ep = gs.enpassant_possible
        saved_hash = gs.zobrist_hash
        gs.white_to_move = not gs.white_to_move
        gs.enpassant_possible = ()
        threats = []
        threat_squares = set()
        try:
            opp_moves = gs.getValidMoves()
            for om in opp_moves:
                if om.is_capture or om.is_pawn_promotion:
                    threats.append(om)
                    threat_squares.add((om.end_row, om.end_col))
            predicted = self.trainer.predictPlayerMoves(gs, opp_moves, top_k=3)
            for pm, _ in predicted:
                threat_squares.add((pm.end_row, pm.end_col))
        finally:
            gs.white_to_move = not gs.white_to_move
            gs.enpassant_possible = saved_ep
            gs.zobrist_hash = saved_hash
            gs.checkmate = False
            gs.stalemate = False
        self.last_threat_count = len(opp_moves) if "opp_moves" in locals() else 0
        return threat_squares

    def _is_square_defended_by(self, board, row, col, by_color):
        """Fast check whether (row, col) is defended/attacked by `by_color`."""
        pawn_dir = 1 if by_color == "w" else -1
        pr = row + pawn_dir
        if 0 <= pr <= 7:
            if col - 1 >= 0 and board[pr][col - 1] == by_color + "p":
                return 100
            if col + 1 <= 7 and board[pr][col + 1] == by_color + "p":
                return 100
        for dr, dc in ((-2, -1), (-2, 1), (-1, 2), (1, 2), (2, -1), (2, 1), (-1, -2), (1, -2)):
            nr, nc = row + dr, col + dc
            if 0 <= nr <= 7 and 0 <= nc <= 7 and board[nr][nc] == by_color + "N":
                return 320
        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            for i in range(1, 8):
                nr, nc = row + dr * i, col + dc * i
                if not (0 <= nr <= 7 and 0 <= nc <= 7):
                    break
                pc = board[nr][nc]
                if pc != "--":
                    if pc[0] == by_color and pc[1] in ("B", "Q"):
                        return 330 if pc[1] == "B" else 900
                    break
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            for i in range(1, 8):
                nr, nc = row + dr * i, col + dc * i
                if not (0 <= nr <= 7 and 0 <= nc <= 7):
                    break
                pc = board[nr][nc]
                if pc != "--":
                    if pc[0] == by_color and pc[1] in ("R", "Q"):
                        return 500 if pc[1] == "R" else 900
                    break
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                kr, kc = row + dr, col + dc
                if 0 <= kr <= 7 and 0 <= kc <= 7 and board[kr][kc] == by_color + "K":
                    return 20000
        return 0

    def _see_capture(self, board, move):
        """Lightweight Static Exchange Evaluation (SEE) approximation for captures."""
        if not move.is_capture:
            return 0
        victim = MG_VALUES.get(move.piece_captured[1], 100)
        attacker = MG_VALUES.get(move.piece_moved[1], 100)
        if victim >= attacker:
            return victim - attacker + 40
        def_color = "b" if move.piece_moved[0] == "w" else "w"
        lowest_def = self._is_square_defended_by(board, move.end_row, move.end_col, def_color)
        if lowest_def == 0:
            return victim
        return victim - attacker

    def _scoreMove(self, move, tt_move_id, ply, threat_squares=(), board=None):
        if move.moveID == tt_move_id:
            return 2_000_000
        if move.is_pawn_promotion:
            return 1_500_000
        if move.is_capture:
            victim = MG_VALUES.get(move.piece_captured[1], 100)
            attacker = MG_VALUES.get(move.piece_moved[1], 100)
            if board is not None and victim < attacker:
                see = self._see_capture(board, move)
                if see < 0:
                    return 120_000 + see  # Losing captures searched AFTER quiet moves & killers
            return 1_000_000 + victim * 12 - attacker
        k1, k2 = self.killers[ply]
        if move.moveID == k1:
            return 850_000
        if move.moveID == k2:
            return 800_000
        score = self.history.get((move.piece_moved, move.end_row, move.end_col), 0)
        if self.neural is not None:
            score += self.neural.move_policy_bonus(move) * 18
        if (move.start_row, move.start_col) in threat_squares:
            score += 9000  # prioritize moving threatened pieces or defending
        if (move.end_row, move.end_col) in threat_squares:
            score += 4000
        if move.is_castle_move:
            score += 6500
        return score

    def _orderMoves(self, moves, tt_move_id, ply, threat_squares=(), board=None):
        if len(moves) <= 1:
            return moves
        scored = [(self._scoreMove(m, tt_move_id, ply, threat_squares, board), i, m) for i, m in enumerate(moves)]
        scored.sort(key=lambda x: x[0], reverse=True)
        return [x[2] for x in scored]

    def _hasNonPawnMaterial(self, gs):
        turn_char = "w" if gs.white_to_move else "b"
        board = gs.board
        for r in range(8):
            row = board[r]
            for c in range(8):
                p = row[c]
                if p[0] == turn_char and p[1] in ("N", "B", "R", "Q"):
                    return True
        return False

    def _quiescence(self, gs, alpha, beta, ply, q_depth=0):
        self.nodes += 1
        if (self.nodes & 511) == 0:
            self._checkAbort()

        turn_mult = 1 if gs.white_to_move else -1
        stand_pat = turn_mult * evaluate(gs, self.trainer)
        if stand_pat >= beta:
            return stand_pat
        if stand_pat > alpha:
            alpha = stand_pat

        if ply >= 22 or q_depth >= 4:
            return alpha

        valid_moves = gs.getValidMoves()
        if not valid_moves:
            if gs.in_check:
                return -CHECKMATE + ply
            return STALEMATE

        if gs.in_check:
            tactical = valid_moves
        else:
            tactical = [m for m in valid_moves if m.is_capture or m.is_pawn_promotion]

        if not tactical:
            return alpha

        tactical = self._orderMoves(tactical, None, min(ply, 63), board=gs.board)
        for move in tactical:
            if not gs.in_check and not move.is_pawn_promotion:
                if stand_pat + MG_VALUES.get(move.piece_captured[1], 100) + 180 < alpha:
                    continue
                if move.is_capture and self._see_capture(gs.board, move) < -25:
                    continue
            gs.makeMove(move)
            try:
                score = -self._quiescence(gs, -beta, -alpha, ply + 1, q_depth + 1)
            finally:
                gs.undoMove()
            if score >= beta:
                return score
            if score > alpha:
                alpha = score
        return alpha

    def _negamax(self, gs, depth, alpha, beta, ply, allow_null=True):
        self.nodes += 1
        if (self.nodes & 511) == 0:
            self._checkAbort()

        if ply > 0 and gs.isRepetition(2):
            return 0
        if gs.halfmove_clock >= 100:
            return 0

        key = gs.zobrist_hash
        tt_entry = self.tt.get(key)
        tt_move_id = None
        if tt_entry is not None:
            tt_depth, tt_flag, tt_score, tt_move_id = tt_entry
            if tt_depth >= depth and ply > 0:
                if tt_flag == TT_EXACT:
                    return tt_score
                elif tt_flag == TT_LOWER and tt_score >= beta:
                    return tt_score
                elif tt_flag == TT_UPPER and tt_score <= alpha:
                    return tt_score

        valid_moves = gs.getValidMoves()
        if not valid_moves:
            if gs.in_check:
                return -CHECKMATE + ply
            return STALEMATE

        in_check = gs.in_check
        if in_check and ply < 12:
            depth += 1

        if depth <= 0:
            return self._quiescence(gs, alpha, beta, ply, 0)

        if allow_null and depth >= 3 and not in_check and ply > 0 and self._hasNonPawnMaterial(gs):
            saved_ep = gs.enpassant_possible
            saved_hash = gs.zobrist_hash
            gs.white_to_move = not gs.white_to_move
            h = saved_hash ^ ZOBRIST_SIDE
            if saved_ep:
                h ^= ZOBRIST_EP[saved_ep[1]]
            gs.enpassant_possible = ()
            gs.zobrist_hash = h
            try:
                null_score = -self._negamax(gs, depth - 3, -beta, -beta + 1, ply + 1, allow_null=False)
            finally:
                gs.white_to_move = not gs.white_to_move
                gs.enpassant_possible = saved_ep
                gs.zobrist_hash = saved_hash
            if null_score >= beta:
                return null_score

        can_futility = False
        if depth == 1 and not in_check and abs(alpha) < CHECKMATE - 500:
            turn_mult = 1 if gs.white_to_move else -1
            if turn_mult * evaluate(gs, self.trainer) + 170 <= alpha:
                can_futility = True

        ordered = self._orderMoves(valid_moves, tt_move_id, min(ply, 63), board=gs.board)
        orig_alpha = alpha
        best_move_id = ordered[0].moveID
        best_score = -INF

        for idx, move in enumerate(ordered):
            if can_futility and idx > 0 and not move.is_capture and not move.is_pawn_promotion:
                continue

            gs.makeMove(move)
            try:
                if idx == 0:
                    score = -self._negamax(gs, depth - 1, -beta, -alpha, ply + 1, True)
                else:
                    reduction = 1 if (idx >= 4 and depth >= 3 and not in_check and not move.is_capture and not move.is_pawn_promotion) else 0
                    score = -self._negamax(gs, depth - 1 - reduction, -alpha - 1, -alpha, ply + 1, True)
                    if score > alpha and (score < beta or reduction > 0):
                        score = -self._negamax(gs, depth - 1, -beta, -alpha, ply + 1, True)
            finally:
                gs.undoMove()

            if score > best_score:
                best_score = score
                best_move_id = move.moveID

            if score > alpha:
                alpha = score
                if alpha >= beta:
                    if not move.is_capture and ply < 64:
                        k1, _ = self.killers[ply]
                        if k1 != move.moveID:
                            self.killers[ply][1] = k1
                            self.killers[ply][0] = move.moveID
                        hk = (move.piece_moved, move.end_row, move.end_col)
                        self.history[hk] = self.history.get(hk, 0) + depth * depth
                    break

        if len(self.tt) > 280000:
            self.tt.clear()

        if best_score <= orig_alpha:
            flag = TT_UPPER
        elif best_score >= beta:
            flag = TT_LOWER
        else:
            flag = TT_EXACT
        self.tt[key] = (depth, flag, best_score, best_move_id)
        return best_score

    def _computeTrapScore(self, gs, move, base_eval_ai):
        """
        Pre-calculates ALL possible human responses to `move`, prioritizing learned
        player habits + tempting captures, and rewards moves that set high-probability traps!
        """
        bonus = 0
        if 2 <= move.end_row <= 5 and 2 <= move.end_col <= 5:
            bonus += 4
        trap_mult = self.trainer.weights.get("trap_aggression", 1.0)

        gs.makeMove(move)
        try:
            opp_moves = gs.getValidMoves()
            if gs.in_check:
                bonus += 10
            if not opp_moves or time.perf_counter() >= self.stop_time:
                return bonus

            # Prioritize learned human habits + tempting tactical replies
            predicted = {m.uci(): prob for m, prob in self.trainer.predictPlayerMoves(gs, opp_moves, top_k=4)}
            ordered_opp = self._orderMoves(opp_moves, None, 1)[:10]
            trap_hits = 0.0
            for opp_m in ordered_opp:
                if time.perf_counter() >= self.stop_time:
                    break
                gs.makeMove(opp_m)
                try:
                    ai_reply_score = self._quiescence(gs, -INF, INF, 2, 2)
                    if ai_reply_score - base_eval_ai >= 130:
                        weight = 1.6 if opp_m.uci() in predicted else 1.0
                        trap_hits += weight
                finally:
                    gs.undoMove()
            bonus += min(24, int(trap_hits * 6 * trap_mult))
        finally:
            gs.undoMove()
        return bonus

    def predictAndRecordHumanChoice(self, gs_before, human_move, valid_moves_before):
        """Checks whether AI pre-predicted the human's move and updates SelfTrainer."""
        predicted = self.trainer.predictPlayerMoves(gs_before, valid_moves_before, top_k=3)
        pred_ucis = [m.uci() for m, _ in predicted]
        was_predicted = human_move.uci() in pred_ucis
        if predicted:
            self.predicted_total += 1
            if was_predicted:
                self.predicted_hits += 1
        prefix_str = " ".join(m.uci() for m in gs_before.move_log[:12])
        self.trainer.observePlayerMove(gs_before.zobrist_hash, human_move.uci(), prefix_str)
        self.last_predicted_moves = pred_ucis
        return was_predicted

    def ponder(self, gs, valid_moves, stop_event):
        """
        Runs during the human player's turn:
        1. Predicts the human's most likely moves (learned habits + top engine moves)
        2. Pre-calculates AI counter-responses into the shared Transposition Table!
        """
        if not valid_moves:
            return
        self.stop_event = stop_event
        self.start_time = time.perf_counter()
        self.stop_time = self.start_time + 8.0

        try:
            if self.neural is not None:
                self.refreshBrainSnapshot(gs, state="PONDERING")
            learned = [m for m, _ in self.trainer.predictPlayerMoves(gs, valid_moves, top_k=3)]
            tactical = self._orderMoves(valid_moves, None, 0)[:4]
            candidates = []
            seen = set()
            for m in learned + tactical:
                if m.moveID not in seen:
                    seen.add(m.moveID)
                    candidates.append(m)
            candidates = candidates[:4]

            for depth in range(2, 6):
                if stop_event.is_set():
                    break
                for hm in candidates:
                    if stop_event.is_set():
                        break
                    gs.makeMove(hm)
                    try:
                        self._negamax(gs, depth, -INF, INF, 1, True)
                        cur = dict(self.live_thought)
                        cur["state"] = "PONDERING"
                        cur["depth"] = depth
                        cur["nodes"] = self.nodes
                        cur["current_move"] = f"If {hm.getChessNotation()}"
                        cur["current_sq"] = ((hm.start_row, hm.start_col), (hm.end_row, hm.end_col))
                        self.live_thought = cur
                    finally:
                        gs.undoMove()
        except _SearchTimeout:
            pass
        finally:
            self.stop_event = None
            cur = dict(self.live_thought)
            if cur.get("state") == "PONDERING":
                cur["state"] = "IDLE"
                cur["current_sq"] = None
                self.live_thought = cur

    def findBestMove(self, gs, valid_moves):
        if not valid_moves:
            return None
        if len(valid_moves) == 1:
            self.last_depth = 1
            self.last_eval_cp = evaluate(gs, self.trainer)
            return valid_moves[0]

        # Stage 1: Scan all possible opponent threats & predictions FIRST
        self.stop_event = None
        threat_squares = self._scanOpponentThreats(gs)

        # Opening Book (still checks if book move exists)
        book_move = self._checkBook(gs, valid_moves)
        if book_move is not None:
            gs.makeMove(book_move)
            ev = evaluate(gs, self.trainer)
            brain_snap = self.neural.inspect_activations(gs) if self.neural else None
            gs.undoMove()
            self.last_eval_cp = ev
            self.last_depth = 0
            self.live_thought = {
                "state": "BOOK",
                "depth": 0,
                "nodes": 1,
                "nps": 0,
                "eval_cp": ev,
                "current_move": book_move.getChessNotation(),
                "current_sq": None,
                "candidates": [(book_move.getChessNotation(), ev)],
                "pv": [book_move.getChessNotation()],
                "brain": brain_snap,
            }
            return book_move

        # Stage 2: Deep Iterative Deepening Search (rage boosts search time slightly!)
        self.nodes = 0
        self.start_time = time.perf_counter()
        rage_bonus = 0.45 if self.rage_level >= 2 else 0.0
        eff_limit = self.time_limit + rage_bonus
        self.stop_time = self.start_time + eff_limit
        soft_stop = self.start_time + eff_limit * 0.68

        best_move = valid_moves[0]
        best_score_side = 0
        best_root_scores = []
        turn_mult = 1 if gs.white_to_move else -1

        for k in list(self.history.keys()):
            self.history[k] >>= 1

        prev_score = 0
        for depth in range(1, self.max_depth + 1):
            if depth > 1 and time.perf_counter() >= soft_stop:
                break

            try:
                tt_entry = self.tt.get(gs.zobrist_hash)
                tt_move_id = tt_entry[3] if tt_entry is not None else best_move.moveID
                ordered = self._orderMoves(valid_moves, tt_move_id, 0, threat_squares, board=gs.board)

                if depth >= 3 and abs(prev_score) < CHECKMATE - 500:
                    alpha = prev_score - 48
                    beta = prev_score + 48
                else:
                    alpha = -INF
                    beta = INF

                while True:
                    cur_best_move = ordered[0]
                    cur_best_score = -INF
                    cur_alpha = alpha
                    root_scores = []

                    for idx, move in enumerate(ordered):
                        elapsed = max(0.001, time.perf_counter() - self.start_time)
                        cur_snap = dict(self.live_thought)
                        cur_snap["state"] = "THINKING"
                        cur_snap["depth"] = depth
                        cur_snap["nodes"] = self.nodes
                        cur_snap["nps"] = int(self.nodes / elapsed)
                        cur_snap["current_move"] = move.getChessNotation()
                        cur_snap["current_sq"] = ((move.start_row, move.start_col), (move.end_row, move.end_col))
                        self.live_thought = cur_snap

                        is_full = False
                        gs.makeMove(move)
                        try:
                            if idx == 0:
                                score = -self._negamax(gs, depth - 1, -beta, -cur_alpha, 1, True)
                                is_full = True
                            else:
                                score = -self._negamax(gs, depth - 1, -cur_alpha - 1, -cur_alpha, 1, True)
                                if score > cur_alpha:
                                    score = -self._negamax(gs, depth - 1, -beta, -cur_alpha, 1, True)
                                    is_full = True
                        finally:
                            gs.undoMove()

                        if is_full:
                            root_scores.append((score, move))
                        if score > cur_best_score:
                            cur_best_score = score
                            cur_best_move = move
                        if score > cur_alpha:
                            cur_alpha = score

                    if cur_best_score <= alpha and alpha > -INF:
                        alpha = -INF
                    elif cur_best_score >= beta and beta < INF:
                        beta = INF
                    else:
                        break

                best_move = cur_best_move
                best_score_side = cur_best_score
                best_root_scores = root_scores
                prev_score = cur_best_score
                self.last_depth = depth
                self.last_eval_cp = turn_mult * best_score_side

                elapsed = max(0.001, time.perf_counter() - self.start_time)
                ranked = sorted(root_scores, key=lambda x: x[0], reverse=True)[:4]
                cand_list = [(m.getChessNotation(), turn_mult * s) for s, m in ranked]
                pv_list = self._extract_pv(gs, best_move, max_len=5)
                gs.makeMove(best_move)
                brain_snap = self.neural.inspect_activations(gs) if self.neural else None
                gs.undoMove()
                self.live_thought = {
                    "state": "THINKING",
                    "depth": depth,
                    "nodes": self.nodes,
                    "nps": int(self.nodes / elapsed),
                    "eval_cp": self.last_eval_cp,
                    "current_move": best_move.getChessNotation(),
                    "current_sq": ((best_move.start_row, best_move.start_col), (best_move.end_row, best_move.end_col)),
                    "candidates": cand_list,
                    "pv": pv_list,
                    "brain": brain_snap,
                }

                if abs(best_score_side) >= CHECKMATE - 50:
                    break
            except _SearchTimeout:
                break

        # Stage 3: Only break ties among truly equal best moves (<= 8 cp)
        if best_root_scores and abs(best_score_side) < CHECKMATE - 100 and time.perf_counter() < self.stop_time:
            near_best = [(s, m) for s, m in best_root_scores if s >= best_score_side - 8]
            if len(near_best) > 1:
                near_best.sort(key=lambda x: x[0], reverse=True)
                scored_traps = []
                for s, m in near_best[:3]:
                    trap_b = self._computeTrapScore(gs, m, s)
                    scored_traps.append((s + min(8, trap_b // 3), s, m))
                scored_traps.sort(key=lambda x: x[0], reverse=True)
                best_move = scored_traps[0][2]
                self.last_eval_cp = turn_mult * scored_traps[0][1]

        gs.makeMove(best_move)
        brain_snap = self.neural.inspect_activations(gs) if self.neural else None
        gs.undoMove()
        elapsed = max(0.001, time.perf_counter() - self.start_time)
        ranked = sorted(best_root_scores, key=lambda x: x[0], reverse=True)[:4] if best_root_scores else [(best_score_side, best_move)]
        self.live_thought = {
            "state": "IDLE",
            "depth": self.last_depth,
            "nodes": self.nodes,
            "nps": int(self.nodes / elapsed),
            "eval_cp": self.last_eval_cp,
            "current_move": best_move.getChessNotation(),
            "current_sq": None,
            "candidates": [(m.getChessNotation(), turn_mult * s) for s, m in ranked],
            "pv": self._extract_pv(gs, best_move, max_len=5),
            "brain": brain_snap,
        }
        return best_move

    def updateMoodAndReact(self, event_kind, gs, move=None, eval_before=0, eval_after=0, ai_is_white=False, was_predicted=False):
        """
        Generates AI emotion/rage updates and Ludo-King-style commentary + emoji.
        Returns (emoji, text, accent_hex, is_rage) or None.
        """
        ai_mult = 1 if ai_is_white else -1
        ai_eval = ai_mult * eval_after
        ai_swing = ai_mult * (eval_after - eval_before)

        def set_mood(level, label, comment):
            self.rage_level = max(0, min(3, level))
            self.mood_label = label
            self.last_commentary = comment

        if event_kind == "human_undo":
            set_mood(min(3, self.rage_level + 1), "Annoyed", "Taking back moves?! Face my Neural Brain!")
            return ("😤", "Undo?! Running from my trap!", "#FB923C", True)

        if event_kind == "human_taunt":
            set_mood(min(3, self.rage_level + 1), "RAGING" if self.rage_level >= 1 else "Fired Up", "Don't celebrate yet. Neural Core overclocked!")
            return ("😡", "Laugh while you can! Watch this!", "#EF4444", True)

        if event_kind == "human_move":
            if gs.in_check or ai_swing <= -140 or (move and move.is_capture and move.piece_captured[1] in ("Q", "R")):
                set_mood(min(3, self.rage_level + 2), "RAGING", "Impressive strike... Overclocking Neural Core!")
                choices = [
                    ("😡", "Whoa! Gloves are OFF now!", "#EF4444"),
                    ("🤬", "You took that?! Payback incoming!", "#EF4444"),
                    ("😤", "Neural Core OVERCLOCKING!", "#F97316"),
                ]
                em, msg, col = random.choice(choices)
                return (em, msg, col, True)
            if was_predicted and ai_eval >= 40:
                set_mood(max(0, self.rage_level - 1), "Locked In", "I predicted that move before you clicked!")
                return ("🧠", "Read you like an open book!", "#2EC4B6", False)
            return None

        if event_kind == "ai_move":
            if abs(self.last_eval_cp) >= CHECKMATE - 200 or gs.checkmate:
                set_mood(0, "Godmode", "Checkmate sequence locked. No escape!")
                return ("💀", "Checkmate incoming! Nowhere to run!", "#E2B857", False)
            if gs.in_check and ai_eval >= 100:
                set_mood(max(0, self.rage_level - 1), "Predator", "Check! Trapped inside the neural net!")
                return ("🔥", "Check! Caught in my neural net!", "#F97316", False)
            if move and move.is_capture and move.piece_captured[1] in ("Q", "R"):
                set_mood(0, "Dominant", "Material crushed! Clean tactical win.")
                return ("👑", "Thank you for the free heavy piece!", "#E2B857", False)
            if ai_swing >= 120 or ai_eval >= 220:
                set_mood(max(0, self.rage_level - 1), "Dominant", "Position locked down! Every square is mine.")
                choices = [
                    ("😎", "Locked down! Try escaping that!", "#2EC4B6"),
                    ("⚡", "Surgical tactical strike!", "#38BDF8"),
                    ("🧠", "Neural Brain sees everything!", "#2EC4B6"),
                ]
                em, msg, col = random.choice(choices)
                return (em, msg, col, False)
            if self.rage_level >= 2:
                set_mood(self.rage_level, "RAGING", "Full power Alpha-Beta counterattack!")
                return ("😡", "Take THAT! Counterattack launched!", "#EF4444", True)
        return None

    def trainNeuralFromMatch(self, move_log, move_records, result_pgn):
        """Replays the finished match to fine-tune the local NeuralGambitNet."""
        if self.neural is None or not move_log:
            return
        import engine as _eng
        sim = _eng.GameState()
        features = []
        targets = []
        move_tuples = []
        w_won = result_pgn == "1-0"
        b_won = result_pgn == "0-1"

        for idx, mv in enumerate(move_log):
            if idx >= 4:
                features.append(neural_brain.encode_dense_features(sim))
                ev = move_records[idx]["eval_after"] if idx < len(move_records) else _classical_evaluate(sim, self.trainer)
                targets.append(ev)
            from_sq = (mv.start_row << 3) + mv.start_col
            to_sq = (mv.end_row << 3) + mv.end_col
            side_won = (w_won and mv.piece_moved[0] == "w") or (b_won and mv.piece_moved[0] == "b")
            move_tuples.append((mv.piece_moved, from_sq, to_sq, side_won))
            sim.makeMove(mv)

        self.neural.learn_from_game(features, targets, move_tuples, result_pgn)
