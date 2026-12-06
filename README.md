# Neural Gambit: Chess with AI ♟️

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Pygame](https://img.shields.io/badge/Pygame-2.0+-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

*An adaptive Python chess engine featuring Alpha-Beta search, opponent style profiling, self-learning evaluation, and automatic XLSX match analytics.*

![Gameplay Preview](assets/chess_gameplay.gif)

</div>

## Overview

**Neural Gambit** is an interactive desktop chess application built with Python and Pygame. It pairs a complete FIDE-compliant chess rules engine with an adaptive AI (`MasterAI`) that profiles your playing style, predicts likely responses, and refines its evaluation weights across matches—while logging every game, move evaluation, and capture count to a local Excel workbook (`chess_analytics.xlsx`).

## Features

### Game Modes & Time Controls
- **Player vs Master AI**: Play as White or Black against an adaptive AI opponent.
- **Player vs Player**: Local two-player mode with flip-board support.
- **Time Controls**: `Unlimited`, `3+2 Blitz`, `5+3 Blitz`, and `10+0 Rapid` chess clocks.

### Adaptive AI Engine (`ai_engine.py`)
- **Search**: Iterative deepening Negamax with Alpha-Beta pruning, Transposition Table (Zobrist hashing), Quiescence search, Null-Move pruning, and Late Move Reductions (LMR).
- **Opening Detection**: Automatic opening recognition from move history.
- **Opponent Profiling (`PlayerProfiler`)**: Tracks tactical tendencies and classifies play styles to anticipate opponent moves.
- **Self-Learning (`SelfTrainer`)**: Tunes evaluation weights and position biases from completed games and historical move data, persisted locally in `ai_memory.json`.
- **Background Pondering**: Thinks during the opponent's turn for faster responses.

### Chess GUI & Quality-of-Life (`main.py`)
- **3 Board Themes**: `Emerald Court`, `Walnut Classic`, and `Obsidian Pro`.
- **Live Evaluation Bar**: Real-time centipawn advantage bar with smooth interpolation.
- **Move Analysis & Hints**: Move quality feedback, best-move hints (`H`), and premove support.
- **Board Annotations**: Right-click squares to highlight or drag to draw tactical arrows.
- **Sound & Animations**: Synthesized audio cues for moves, captures, checks, and game over, plus smooth piece animations.
- **PGN Export**: Save completed or in-progress games to `.pgn` files.

### Built-in XLSX Analytics (`xlsx_store.py`)
Automatically creates and updates `chess_analytics.xlsx` (using Python's standard library—no `openpyxl` or `pandas` required) with three sheets:
- **`Match_Scores`**: Game ID, timestamp, mode, players, scores, result, end reason, total plies, opening, average centipawn drop, **`White_Captures`**, and **`Black_Captures`**.
- **`Player_Stats`**: Leaderboard with games played, W/D/L, accuracy percentage, best moves, blunders, detected style, and **`Total_Captures`**.
- **`Move_Training_Data`**: Per-ply move UCI, algebraic notation, position hash, before/after evaluation, eval drop, quality, and AI prediction flag.

## Installation

### Prerequisites
- Python 3.8 or higher
- `pygame` 2.0 or higher

### Quick Start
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

# Launch the game
python main.py
```

## Controls

| Input | Action |
| :--- | :--- |
| **Left Click / Drag** | Select and move pieces |
| **Right Click** | Highlight square |
| **Right Drag** | Draw tactical arrow |
| **`Z`** | Undo last move |
| **`H`** | Show AI hint |
| **`F`** | Flip board |
| **`R`** | Start new game |

## Project Structure

```text
Neural-Gambit-Chess-with-Ai/
├── main.py            # Pygame UI, clocks, animations, sound, and game loop
├── engine.py          # Board state, legal move generation, Zobrist hashing, PGN export
├── ai_engine.py       # MasterAI search, evaluation, PlayerProfiler, and SelfTrainer
├── xlsx_store.py      # Zero-dependency .xlsx reader/writer for match & move analytics
├── assets/            # Chess piece sprites and preview media
├── requirements.txt   # Python dependencies
├── LICENSE            # MIT License
└── README.md          # Project documentation
```

## Contributing

Contributions, bug reports, and feature suggestions are welcome! Feel free to fork the repository and open a pull request.

## License

This project is licensed under the [MIT License](LICENSE).
