"""
Neural Gambit — Dedicated Local Neural Chess Brain (NeuralGambitNet)
====================================================================
A lightweight, 100% local NNUE-inspired + Move-Policy neural network
stored in `models/neural_gambit_brain.npz` (with online user adaptation
saved to `ai_memory.json` / `models/neural_gambit_adaptive.npz`).

Architecture:
  - Input: 768 sparse piece-square planes (12 piece types x 64 squares)
           + 16 normalized positional/tactical macro features = 784 dims
  - Hidden 1: 784 -> 64 (Clipped-ReLU / LeakyReLU, sparse active-piece sum)
  - Hidden 2: 64 -> 32 (LeakyReLU)
  - Value Head: 32 -> 1 (tanh-bounded positional residual in [-180, +180] cp)
  - Policy Head: Learned 12x64 from-square & 12x64 to-square move priors
                 for fast Alpha-Beta move ordering.
"""

import os
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "models")
BRAIN_MODEL_PATH = os.path.join(MODEL_DIR, "neural_gambit_brain.npz")
ADAPTIVE_MODEL_PATH = os.path.join(MODEL_DIR, "neural_gambit_adaptive.npz")

PIECE_INDEX = {
    "wp": 0, "wN": 1, "wB": 2, "wR": 3, "wQ": 4, "wK": 5,
    "bp": 6, "bN": 7, "bB": 8, "bR": 9, "bQ": 10, "bK": 11,
}
PIECE_VALUES_NORM = {
    "p": 1.0, "N": 3.2, "B": 3.3, "R": 5.0, "Q": 9.0, "K": 0.0,
}


def extract_active_indices_and_macro(gs):
    """
    Extracts sparse active piece-square indices (in 0..767) and 16 dense
    macro features directly from GameState without building a 784-len array
    unless needed for training.
    """
    board = gs.board
    active = []
    w_mat = 0.0
    b_mat = 0.0
    w_bishops = 0
    b_bishops = 0
    center_occ = 0.0
    ext_center = 0.0
    w_pawn_files = [0] * 8
    b_pawn_files = [0] * 8
    w_pawns = []
    b_pawns = []
    w_rooks = []
    b_rooks = []
    phase = 0

    for r in range(8):
        row = board[r]
        for c in range(8):
            piece = row[c]
            if piece == "--":
                continue
            p_idx = PIECE_INDEX[piece]
            sq = (r << 3) + c
            active.append(p_idx * 64 + sq)

            color = piece[0]
            pt = piece[1]
            val = PIECE_VALUES_NORM[pt]
            if pt in ("N", "B"):
                phase += 1
            elif pt == "R":
                phase += 2
            elif pt == "Q":
                phase += 4

            if color == "w":
                w_mat += val
                if pt == "p":
                    w_pawn_files[c] += 1
                    w_pawns.append((r, c))
                elif pt == "B":
                    w_bishops += 1
                elif pt == "R":
                    w_rooks.append((r, c))
                if 3 <= r <= 4 and 3 <= c <= 4:
                    center_occ += 1.0
                elif 2 <= r <= 5 and 2 <= c <= 5:
                    ext_center += 0.5
            else:
                b_mat += val
                if pt == "p":
                    b_pawn_files[c] += 1
                    b_pawns.append((r, c))
                elif pt == "B":
                    b_bishops += 1
                elif pt == "R":
                    b_rooks.append((r, c))
                if 3 <= r <= 4 and 3 <= c <= 4:
                    center_occ -= 1.0
                elif 2 <= r <= 5 and 2 <= c <= 5:
                    ext_center -= 0.5

    w_passed = 0
    for r, c in w_pawns:
        if all(not (br < r and abs(bc - c) <= 1) for br, bc in b_pawns):
            w_passed += 1
    b_passed = 0
    for r, c in b_pawns:
        if all(not (wr > r and abs(wc - c) <= 1) for wr, wc in w_pawns):
            b_passed += 1

    w_doubled = sum(max(0, cnt - 1) for cnt in w_pawn_files)
    b_doubled = sum(max(0, cnt - 1) for cnt in b_pawn_files)

    w_open_rook = sum(1 for _, c in w_rooks if w_pawn_files[c] == 0)
    b_open_rook = sum(1 for _, c in b_rooks if b_pawn_files[c] == 0)

    wkr, wkc = gs.white_king_location
    bkr, bkc = gs.black_king_location
    w_shield = 0
    if wkr >= 6:
        for dc in (-1, 0, 1):
            nc = wkc + dc
            if 0 <= nc <= 7 and board[wkr - 1][nc] == "wp":
                w_shield += 1
    b_shield = 0
    if bkr <= 1:
        for dc in (-1, 0, 1):
            nc = bkc + dc
            if 0 <= nc <= 7 and board[bkr + 1][nc] == "bp":
                b_shield += 1

    cr = gs.current_castling_rights
    macro = (
        1.0 if gs.white_to_move else -1.0,
        1.0 if cr.wks else 0.0,
        1.0 if cr.wqs else 0.0,
        1.0 if cr.bks else 0.0,
        1.0 if cr.bqs else 0.0,
        min(24, phase) / 24.0,
        float(np.tanh((w_mat - b_mat) / 10.0)),
        float((1 if w_bishops >= 2 else 0) - (1 if b_bishops >= 2 else 0)),
        max(-1.0, min(1.0, center_occ / 4.0)),
        max(-1.0, min(1.0, ext_center / 4.0)),
        max(-1.0, min(1.0, (w_passed - b_passed) / 3.0)),
        max(-1.0, min(1.0, (b_doubled - w_doubled) / 3.0)),
        max(-1.0, min(1.0, (w_open_rook - b_open_rook) / 2.0)),
        max(-1.0, min(1.0, (w_shield - b_shield) / 3.0)),
        max(-1.0, min(1.0, (bkr - (7 - wkr)) / 7.0)),
        max(-1.0, min(1.0, (len(active) - 16) / 16.0)),
    )
    return active, macro


def encode_dense_features(gs):
    """Returns a dense 784-dim float32 feature vector for batch training."""
    active, macro = extract_active_indices_and_macro(gs)
    x = np.zeros(784, dtype=np.float32)
    x[active] = 1.0
    x[768:] = np.asarray(macro, dtype=np.float32)
    return x


class NeuralGambitNet:
    """
    Local dedicated Neural Chess Brain (`models/neural_gambit_brain.npz`).
    Combines:
      1. Fast sparse-input 784 -> 64 -> 32 -> 1 Value Head (positional cp residual)
      2. 12x64 From/To Policy Embeddings for Move Ordering
      3. Online TD(lambda) / outcome gradient updates after matches
    """

    INPUT_DIM = 784
    H1_DIM = 64
    H2_DIM = 32
    VALUE_SCALE_CP = 180.0

    def __init__(self, model_path=BRAIN_MODEL_PATH, adaptive_path=ADAPTIVE_MODEL_PATH):
        self.model_path = model_path
        self.adaptive_path = adaptive_path
        self.eval_cache = {}
        self.games_trained = 0
        self.positions_trained = 0
        self.loaded_from = "fresh-init"

        self._init_default_weights()
        self.load()

    def _init_default_weights(self):
        rng = np.random.default_rng(42)
        self.W1 = rng.normal(0.0, 0.05, (self.INPUT_DIM, self.H1_DIM)).astype(np.float32)
        self.b1 = np.zeros(self.H1_DIM, dtype=np.float32)
        self.W2 = rng.normal(0.0, 0.10, (self.H1_DIM, self.H2_DIM)).astype(np.float32)
        self.b2 = np.zeros(self.H2_DIM, dtype=np.float32)
        self.W3 = rng.normal(0.0, 0.12, (self.H2_DIM, 1)).astype(np.float32)
        self.b3 = np.zeros(1, dtype=np.float32)

        # Policy priors: (12, 64) for piece-from and piece-to squares
        self.P_from = np.zeros((12, 64), dtype=np.float32)
        self.P_to = np.zeros((12, 64), dtype=np.float32)
        self._seed_chess_policy_priors()
        self._sync_fast_policy()

    def _sync_fast_policy(self):
        self._p_from_py = [[int(round(v)) for v in row] for row in self.P_from.tolist()]
        self._p_to_py = [[int(round(v)) for v in row] for row in self.P_to.tolist()]

    def _seed_chess_policy_priors(self):
        """Seeds sensible central/development priors into the policy embeddings."""
        for p_idx in range(12):
            for sq in range(64):
                r, c = sq >> 3, sq & 7
                center_dist = abs(r - 3.5) + abs(c - 3.5)
                self.P_to[p_idx, sq] = max(0.0, (5.0 - center_dist) * 4.0)

    def load(self):
        for candidate, label in ((self.adaptive_path, "adaptive-local-model"), (self.model_path, "neural_gambit_brain.npz")):
            if os.path.exists(candidate):
                try:
                    data = np.load(candidate, allow_pickle=False)
                    self.W1 = data["W1"].astype(np.float32)
                    self.b1 = data["b1"].astype(np.float32)
                    self.W2 = data["W2"].astype(np.float32)
                    self.b2 = data["b2"].astype(np.float32)
                    self.W3 = data["W3"].astype(np.float32)
                    self.b3 = data["b3"].astype(np.float32)
                    if "P_from" in data and "P_to" in data:
                        self.P_from = data["P_from"].astype(np.float32)
                        self.P_to = data["P_to"].astype(np.float32)
                    if "meta" in data:
                        meta = data["meta"]
                        self.games_trained = int(meta[0])
                        self.positions_trained = int(meta[1])
                    self.loaded_from = label
                    self._sync_fast_policy()
                    self.eval_cache.clear()
                    return True
                except Exception:
                    continue
        return False

    def save(self, path=None):
        target = path or self.adaptive_path
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        tmp = target + ".tmp.npz"
        np.savez_compressed(
            tmp,
            W1=self.W1,
            b1=self.b1,
            W2=self.W2,
            b2=self.b2,
            W3=self.W3,
            b3=self.b3,
            P_from=self.P_from,
            P_to=self.P_to,
            meta=np.array([self.games_trained, self.positions_trained], dtype=np.int64),
        )
        os.replace(tmp, target)

    def forward_single(self, gs):
        """
        Fast sparse-input forward pass returning centipawn residual in
        [-VALUE_SCALE_CP, +VALUE_SCALE_CP] (+ = White advantage).
        """
        zkey = gs.zobrist_hash
        cached = self.eval_cache.get(zkey)
        if cached is not None:
            return cached

        active, macro = extract_active_indices_and_macro(gs)
        macro_arr = np.asarray(macro, dtype=np.float32)

        # Sparse gather for first 768 dims + dense 16 macro dims
        h1_raw = self.W1[active].sum(axis=0) + macro_arr @ self.W1[768:] + self.b1
        h1 = np.where(h1_raw > 0.0, h1_raw, 0.1 * h1_raw)

        h2_raw = h1 @ self.W2 + self.b2
        h2 = np.where(h2_raw > 0.0, h2_raw, 0.1 * h2_raw)

        out = float(np.tanh((h2 @ self.W3 + self.b3)[0]))
        cp = int(round(out * self.VALUE_SCALE_CP))

        if len(self.eval_cache) > 120000:
            self.eval_cache.clear()
        self.eval_cache[zkey] = cp
        return cp

    def inspect_activations(self, gs):
        """
        Runs a forward pass and returns live layer activations for the UI visualizer:
          - inputs: 8 normalized macro signals
          - h1: 12 sampled/grouped Layer-1 activations in [-1, 1]
          - h2: 8 sampled/grouped Layer-2 activations in [-1, 1]
          - output_cp: final Value Head output in centipawns
          - active_pieces: number of active board pieces
        """
        active, macro = extract_active_indices_and_macro(gs)
        macro_arr = np.asarray(macro, dtype=np.float32)

        h1_raw = self.W1[active].sum(axis=0) + macro_arr @ self.W1[768:] + self.b1
        h1 = np.where(h1_raw > 0.0, h1_raw, 0.1 * h1_raw)

        h2_raw = h1 @ self.W2 + self.b2
        h2 = np.where(h2_raw > 0.0, h2_raw, 0.1 * h2_raw)

        out = float(np.tanh((h2 @ self.W3 + self.b3)[0]))
        cp = int(round(out * self.VALUE_SCALE_CP))

        h1_norm = np.tanh(h1[:48].reshape(12, 4).mean(axis=1)).tolist()
        h2_norm = np.tanh(h2[:32].reshape(8, 4).mean(axis=1)).tolist()
        inputs_norm = [
            float(macro[6]),   # Material
            float(macro[8]),   # Center
            float(macro[13]),  # King Shield
            float(macro[10]),  # Passed Pawns
            float(macro[12]),  # Open Rooks
            float(macro[7]),   # Bishop Pair
            float(macro[5] * 2.0 - 1.0),  # Game Phase
            float(macro[15]),  # Piece Density
        ]
        return {
            "inputs": inputs_norm,
            "h1": [float(v) for v in h1_norm],
            "h2": [float(v) for v in h2_norm],
            "output_cp": cp,
            "output_norm": out,
            "active_pieces": len(active),
        }

    def move_policy_bonus(self, move):
        """Returns learned policy prior score for move ordering (pure-Python O(1) lookup)."""
        p_idx = PIECE_INDEX.get(move.piece_moved)
        if p_idx is None:
            return 0
        from_sq = (move.start_row << 3) + move.start_col
        to_sq = (move.end_row << 3) + move.end_col
        return self._p_to_py[p_idx][to_sq] - (self._p_from_py[p_idx][from_sq] >> 2)

    def train_batch(self, X, y_cp, lr=0.004, epochs=12, batch_size=256):
        """
        Trains value head weights with mini-batch Adam on (X: Nx784, y_cp: N).
        Target y_cp is normalized via tanh(y_cp / 450.0).
        """
        X = np.asarray(X, dtype=np.float32)
        y = np.tanh(np.asarray(y_cp, dtype=np.float32) / 450.0).reshape(-1, 1)
        n = len(X)
        if n == 0:
            return 0.0

        params = [self.W1, self.b1, self.W2, self.b2, self.W3, self.b3]
        m = [np.zeros_like(p) for p in params]
        v = [np.zeros_like(p) for p in params]
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        t = 0
        rng = np.random.default_rng(123)
        final_loss = 0.0

        for _ in range(epochs):
            perm = rng.permutation(n)
            total_loss = 0.0
            for start in range(0, n, batch_size):
                idx = perm[start:start + batch_size]
                xb = X[idx]
                yb = y[idx]
                bs = len(idx)

                # Forward
                z1 = xb @ self.W1 + self.b1
                a1 = np.where(z1 > 0.0, z1, 0.1 * z1)
                z2 = a1 @ self.W2 + self.b2
                a2 = np.where(z2 > 0.0, z2, 0.1 * z2)
                z3 = a2 @ self.W3 + self.b3
                pred = np.tanh(z3)

                diff = pred - yb
                loss = float(np.mean(diff * diff))
                total_loss += loss * bs

                # Backward
                dz3 = (2.0 / bs) * diff * (1.0 - pred * pred)
                dW3 = a2.T @ dz3
                db3 = dz3.sum(axis=0)

                da2 = dz3 @ self.W3.T
                dz2 = da2 * np.where(z2 > 0.0, 1.0, 0.1)
                dW2 = a1.T @ dz2
                db2 = dz2.sum(axis=0)

                da1 = dz2 @ self.W2.T
                dz1 = da1 * np.where(z1 > 0.0, 1.0, 0.1)
                dW1 = xb.T @ dz1
                db1 = dz1.sum(axis=0)

                grads = [dW1, db1, dW2, db2, dW3, db3]
                t += 1
                for i, (p, g) in enumerate(zip(params, grads)):
                    np.clip(g, -2.0, 2.0, out=g)
                    m[i] = beta1 * m[i] + (1.0 - beta1) * g
                    v[i] = beta2 * v[i] + (1.0 - beta2) * (g * g)
                    m_hat = m[i] / (1.0 - beta1 ** t)
                    v_hat = v[i] / (1.0 - beta2 ** t)
                    p -= lr * m_hat / (np.sqrt(v_hat) + eps)

            final_loss = total_loss / n

        self.positions_trained += n
        self.eval_cache.clear()
        return final_loss

    def learn_from_game(self, feature_vectors, eval_targets_cp, move_tuples, result_pgn):
        """
        Online reinforcement/distillation update after a completed match:
          - Blends tactical search targets with final game outcome (+400/-400/0 cp)
          - Updates policy square priors for the winning side's moves
        """
        outcome_cp = 400.0 if result_pgn == "1-0" else (-400.0 if result_pgn == "0-1" else 0.0)
        if feature_vectors:
            targets = [0.65 * float(ev) + 0.35 * outcome_cp for ev in eval_targets_cp]
            self.train_batch(np.stack(feature_vectors), np.array(targets, dtype=np.float32), lr=0.0015, epochs=4, batch_size=64)

        for piece, from_sq, to_sq, side_won in move_tuples:
            p_idx = PIECE_INDEX.get(piece)
            if p_idx is None:
                continue
            delta = 1.2 if side_won else -0.4
            self.P_to[p_idx, to_sq] = float(np.clip(self.P_to[p_idx, to_sq] + delta, -20.0, 60.0))
            self.P_from[p_idx, from_sq] = float(np.clip(self.P_from[p_idx, from_sq] + 0.3 * delta, -20.0, 40.0))

        self.games_trained += 1
        self._sync_fast_policy()
        self.save(self.adaptive_path)
