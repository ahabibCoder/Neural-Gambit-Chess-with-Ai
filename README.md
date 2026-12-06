# Neural Gambit: Chess with AI ♟️

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Pygame](https://img.shields.io/badge/Pygame-2.0+-green.svg)
![NumPy](https://img.shields.io/badge/NumPy-1.24+-013243.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

*A dedicated local Neural Chess AI powered by a custom `784 → 64 → 32 → 1` neural brain, MasterAI Alpha-Beta Search with Static Exchange Evaluation, live AI emotions/rage, Ludo-King-style floating reactions, and automatic XLSX match analytics.*

![Neural Gambit Gameplay Preview](assets/neural_gambit_preview.gif)

</div>

## Overview

**Neural Gambit** is an offline, local-first intelligent chess engine and Pygame desktop suite. Just like running a dedicated local coding model on your own machine, **Neural Gambit** ships with its own trained local neural network weights ([`models/neural_gambit_brain.npz`](models/neural_gambit_brain.npz)) built in [`neural_brain.py`](neural_brain.py), paired with **MasterAI Alpha-Beta Search** in [`ai_engine.py`](ai_engine.py).

Every move is evaluated through a hybrid pipeline: exact tactical search (Alpha-Beta + Principal Variation Search + Static Exchange Evaluation + Quiescence + Transposition Table) fused with the local neural brain's positional intuition and move-policy priors—while **Live AI Mood & Rage** and **Ludo-King-style floating emoji & commentary bubbles** bring every tactical strike to life.

## How the Dedicated Local Neural Brain Works

```text
Board State (8x8)
   ├──► 768 Sparse Piece-Square Planes (12 piece types × 64 squares)
   └──► 16 Tactical/Positional Macro Features (castling, phase, pawn structure, king safety)
            │
            ▼  [784 dims]
     Dense Layer 1 (784 → 64, LeakyReLU) — Sparse active-piece gather
            │
            ▼  [64 dims]
     Dense Layer 2 (64 → 32, LeakyReLU)
            │
            ▼  [32 dims]
     Value Head (32 → 1, tanh) ──► Positional Residual (±180 cp, Zobrist-cached)
     + 12×64 From/To Policy Embeddings ──► Alpha-Beta Move Ordering Priors
```

1. **Pre-Trained Local Model (`models/neural_gambit_brain.npz`)**: Trained with mini-batch Adam on thousands of chess positions evaluated via multi-ply tactical teacher search. You can retrain or inspect it anytime via `python train_neural_brain.py`.
2. **Online Self-Learning After Every Match**: When a match ends, `MasterAI.trainNeuralFromMatch()` and `SelfTrainer.trainFromMatch()` update position biases, policy square priors, and adaptive weights (`models/neural_gambit_adaptive.npz` & `ai_memory.json`) from your games.

## Features

### Game Modes & Time Controls
- **Player vs Master AI**: Play as White or Black against the local Neural Chess AI.
- **Player vs Player**: Local two-player mode with flip-board support.
- **Time Controls**: `Unlimited`, `3+2 Blitz`, `5+3 Blitz`, and `10+0 Rapid` chess clocks.

### MasterAI Alpha-Beta Search (`ai_engine.py`)
- **Search Engine**: Iterative Deepening **MasterAI Alpha-Beta Search** with Aspiration Windows, Principal Variation Search (PVS), Transposition Table (Zobrist hashing), Quiescence Search, Null-Move Pruning, Futility Pruning, Killer/History Heuristics, and **Static Exchange Evaluation (SEE)**.
- **Endgame Mop-Up**: Drives losing kings to the edge and brings the winning king closer for decisive checkmates.
- **Opponent Profiling (`PlayerProfiler`)**: Tracks player aggression and tactical patterns to predict human moves during background pondering.

### Live Neural Brain Visualizer (`main.py` & `neural_brain.py`)
- **Real-Time Neuron Graph (`IN → H1 → H2 → OUT`)**: Watch live Layer-1 & Layer-2 neuron activations and weighted synaptic firing pulse across the network as the AI evaluates the board.
- **Live Search Telemetry & Board Scanning Arrow**: Displays live depth, node count, nodes/sec (NPS), neural residual, Principal Variation (`AI THOUGHT LINE (PV)`), top 4 candidate evaluation bars, and a subtle cyan scanning arrow on the board while thinking.
- **Toggle Anytime**: Press **`N`** to show or hide the Live Neural Brain panel.

### Ludo-King-Style Floating Emojis, Commentary & AI Rage (`main.py`)
- **Floating Bottom-to-Top Reactions**: Smoothly animated, glowing commentary & emoji cards float upward from the bottom of the board and fade out at the top.
- **Smart-Move Commentary**: When AI delivers check, spots a trap, predicts your move, or wins material, it drops contextual commentary and emojis (`🧠`, `🔥`, `⚡`, `👑`, `💀`).
- **AI Rage & Overclock Mode**: Capture AI's heavy pieces, check its king, undo moves (`Z`), or send taunt emojis (`😎`, `😂`, `😡`) and watch AI's mood escalate from `Neural Calm` → `Fired Up` → `RAGING 😡` (giving itself extra search focus!).
- **Human Emoji Bar**: Click any of the 6 emoji buttons (`😎`, `😂`, `🔥`, `🤔`, `😡`, `👏`) or press keys `1`–`6` to send floating reactions—and Master AI responds dynamically.

### Chess GUI & Built-in XLSX Analytics
- **3 Board Themes**: `Emerald Court`, `Walnut Classic`, and `Obsidian Pro`.
- **Live Evaluation Bar, Hints (`H`), Premoves, Right-Click Arrows, Sound Effects & PGN Export**.
- **Zero-Dependency XLSX Logger (`xlsx_store.py`)**: Automatically saves `chess_analytics.xlsx` with:
  - **`Match_Scores`**: Game ID, timestamp, players, scores, result, end reason, plies, opening, avg centipawn drop, **`White_Captures`**, and **`Black_Captures`**.
  - **`Player_Stats`**: Leaderboard with W/D/L, accuracy %, best moves, blunders, detected style, and **`Total_Captures`**.
  - **`Move_Training_Data`**: Per-ply UCI, notation, position hash, eval before/after, eval drop, quality, and AI prediction flag.

## Installation & Quick Start

```bash
# Clone the repository
git clone https://github.com/ahabibCoder/Neural-Gambit-Chess-with-Ai.git
cd Neural-Gambit-Chess-with-Ai

# Create and activate a virtual environment (recommended)
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# (Optional) Re-train the local neural chess model
python train_neural_brain.py

# Launch the game
python main.py
```

## Controls

| Input | Action |
| :--- | :--- |
| **Left Click / Drag** | Select and move pieces |
| **Right Click** | Highlight square |
| **Right Drag** | Draw tactical arrow |
| **`1` – `6`** | Send floating emoji reaction |
| **`N`** | Toggle Live Neural Brain visualizer panel |
| **`Z`** | Undo last move |
| **`H`** | Show AI best-move hint |
| **`F`** | Flip board |
| **`R`** | Start new game |

## Project Structure

```text
Neural-Gambit-Chess-with-Ai/
├── main.py                        # Pygame GUI, clocks, animations, floating emojis & AI rage UI
├── engine.py                      # Board state, legal move generation, Zobrist hashing, PGN export
├── ai_engine.py                   # MasterAI Alpha-Beta Search, SEE, PlayerProfiler & SelfTrainer
├── neural_brain.py                # Local NeuralGambitNet (784 -> 64 -> 32 -> 1 + Policy Priors)
├── train_neural_brain.py          # Offline/local trainer to build & tune neural_gambit_brain.npz
├── xlsx_store.py                  # Zero-dependency .xlsx analytics & capture count tracker
├── models/
│   └── neural_gambit_brain.npz    # Pre-trained local neural chess model weights
├── assets/                        # Chess piece sprites and preview media
├── requirements.txt               # Python dependencies
├── LICENSE                        # MIT License
└── README.md                      # Project documentation
```

## Contributing

Contributions, bug reports, and feature suggestions are welcome! Feel free to fork the repository and open a pull request.

## License

This project is licensed under the [MIT License](LICENSE).
