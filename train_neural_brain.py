"""
Offline / Local Trainer for Neural Gambit Chess Brain (`models/neural_gambit_brain.npz`)
=====================================================================================
Generates diverse chess positions across openings, tactical middlegames, and
endgames, evaluates them with tactical quiescence search + strategic heuristics,
and trains `NeuralGambitNet` (784 -> 64 -> 32 -> 1 + Move Policy Embeddings).

Usage:
    python train_neural_brain.py
"""

import random
import time
import numpy as np

import engine
import ai_engine
import neural_brain


def _teacher_eval_quiescence(gs, depth=2):
    """Lightweight 2-ply tactical teacher to label training positions."""
    valid = gs.getValidMoves()
    if not valid:
        if gs.in_check:
            return -9000.0 if gs.white_to_move else 9000.0
        return 0.0
    if depth <= 0:
        return float(ai_engine._classical_evaluate(gs))

    # Pick top 6 tactical/central candidates
    scored = []
    for m in valid:
        s = 0
        if m.is_capture:
            s += 200 + ai_engine.MG_VALUES.get(m.piece_captured[1], 100)
        if m.is_pawn_promotion:
            s += 800
        if 2 <= m.end_row <= 5 and 2 <= m.end_col <= 5:
            s += 15
        scored.append((s, m))
    scored.sort(key=lambda x: x[0], reverse=True)

    best = -99999.0 if gs.white_to_move else 99999.0
    for _, m in scored[:6]:
        gs.makeMove(m)
        val = _teacher_eval_quiescence(gs, depth - 1)
        gs.undoMove()
        if gs.white_to_move:
            if val > best:
                best = val
        else:
            if val < best:
                best = val
    return best


def generate_training_dataset(num_games=140, seed=2026):
    rng = random.Random(seed)
    X_list = []
    y_list = []
    seen_hashes = set()

    # 1. Include all opening book positions
    book_keys = list(ai_engine.OPENING_BOOK.keys())
    for seq in book_keys:
        gs = engine.GameState()
        ok = True
        if seq:
            for uci in seq.split():
                ms = gs.getValidMoves()
                match = next((m for m in ms if m.uci() == uci), None)
                if match is None:
                    ok = False
                    break
                gs.makeMove(match)
        if ok and gs.zobrist_hash not in seen_hashes:
            seen_hashes.add(gs.zobrist_hash)
            X_list.append(neural_brain.encode_dense_features(gs))
            y_list.append(_teacher_eval_quiescence(gs, depth=2))

    # 2. Generate self-play / tactical rollout positions across opening, midgame, endgame
    for g in range(num_games):
        gs = engine.GameState()
        # Start some games from book lines for realistic structures
        if g % 2 == 0 and book_keys:
            seq = rng.choice(book_keys)
            if seq:
                for uci in seq.split():
                    ms = gs.getValidMoves()
                    match = next((m for m in ms if m.uci() == uci), None)
                    if match:
                        gs.makeMove(match)

        max_plies = rng.randint(18, 56)
        for ply in range(max_plies):
            valid = gs.getValidMoves()
            if not valid:
                break

            # Epsilon-greedy tactical move selection
            if rng.random() < 0.78:
                best_m = valid[0]
                best_s = -99999 if gs.white_to_move else 99999
                sample = valid if len(valid) <= 16 else rng.sample(valid, 16)
                for m in sample:
                    gs.makeMove(m)
                    sc = ai_engine._classical_evaluate(gs) + rng.randint(-28, 28)
                    gs.undoMove()
                    if (gs.white_to_move and sc > best_s) or (not gs.white_to_move and sc < best_s):
                        best_s = sc
                        best_m = m
                chosen = best_m
            else:
                chosen = rng.choice(valid)

            gs.makeMove(chosen)
            if ply >= 3 and gs.zobrist_hash not in seen_hashes and len(X_list) < 3600:
                seen_hashes.add(gs.zobrist_hash)
                X_list.append(neural_brain.encode_dense_features(gs))
                y_list.append(_teacher_eval_quiescence(gs, depth=1))

    return np.stack(X_list), np.array(y_list, dtype=np.float32)


def main():
    t0 = time.perf_counter()
    print("[NeuralGambit] Generating chess training positions...")
    X, y = generate_training_dataset(num_games=150)
    print(f"[NeuralGambit] Collected {len(X)} unique positions in {time.perf_counter() - t0:.2f}s")

    net = neural_brain.NeuralGambitNet()
    net._init_default_weights()

    t1 = time.perf_counter()
    loss = net.train_batch(X, y, lr=0.005, epochs=24, batch_size=256)
    net.games_trained = 150
    net.save(neural_brain.BRAIN_MODEL_PATH)
    print(
        f"[NeuralGambit] Trained 784->64->32->1 brain in {time.perf_counter() - t1:.2f}s | "
        f"Final MSE Loss: {loss:.5f} | Saved -> {neural_brain.BRAIN_MODEL_PATH}"
    )


if __name__ == "__main__":
    main()
