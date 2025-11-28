# HexGame

A 3D Hexagonal Strategy Game built with Python and Pygame, featuring AI opponents and Network Multiplayer.

## Rules

### Objective
The goal of the game is to defeat your opponent by either:
1.  **Crushing the King**: Placing one of your tiles directly on top of the enemy King.
2.  **Capturing the King**: Triggering a chain reaction that removes the enemy King from the board.

### Components
-   **Tiles**: Hexagonal tiles in Blue and Red. Each player starts with 16 tiles.
-   **King**: One special tile per player is designated as the King (marked with a Crown).

### Gameplay
Players take turns placing one tile from their hand onto the board. Blue goes first.

#### Placement Rules
To place a tile at a specific position (coordinate), the following conditions must be met:
1.  **Empty Space**: The position must be empty.
2.  **Support**: If placing on a higher level (stacking), the tile must be supported by **all 3** tiles directly below it.
3.  **Adjacency Rule**: You can only place a tile if it is "safe" or "supported" by allies.
    -   **Ally Score** must be greater than or equal to **Enemy Score**.
    -   **Scoring**:
        -   Neighbor on the same level: **3 points**.
        -   Supporting tile (directly below): **1 point**.
        -   (This means 3 supporting tiles = 1 neighbor).
    -   The tile must touch at least one other tile.

#### King Mechanics
-   **Passive Move**: If you place a tile on top of your **own** King, the King status automatically moves up to the new tile.
-   **Active Move**: Instead of placing a tile, you can click your King to select it, then click another valid tile of your color to move the King there.
    -   **Valid Target**: Any of your own tiles that does not have a tile directly above it.
    -   This consumes your turn.

#### Chain Reaction & Disconnection
After a tile is placed, a chain reaction may occur:
1.  **Overwhelming**: If a tile's **Ally Score** becomes strictly less than its **Enemy Score** (`Ally < Enemy`), it is removed and returned to the player's hand (unless it supports others).
2.  **Disconnection**: Any tiles that are no longer connected to the King (by a path of friendly tiles) are automatically removed and returned to the player's hand.
3.  **King Capture**: If a King is removed by either process, the owner loses immediately.

## Game Modes
-   **Player vs Player**: Local hotseat multiplayer.
-   **Player vs AI**: Play against a trained Reinforcement Learning agent.
-   **AI vs AI**: Watch two AI agents battle.
-   **Network Multiplayer**:
    -   **Create Game**: Host a game. Displays your Local and Public IP. Supports UPnP for automatic port forwarding.
    -   **Connect to Game**: Join a host by entering their IP and Port.

## Controls
-   **Left Click**: Place a tile or Select/Move King.
-   **Right Click + Drag**: Pan the camera.
-   **Scroll**: Zoom in/out.
-   **ESC**: Cancel / Back.

## Installation & Running

### Automatic (Recommended)
Run the `play` script for your OS. It will set up a virtual environment, install dependencies, and start the game.

**Windows (PowerShell):**
```powershell
.\play.ps1
```

**Windows (CMD):**
```cmd
play.bat
```

**Linux / macOS / Git Bash:**
```bash
./play.sh
```

### Manual
1.  Ensure you have Python 3.10+ installed.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Run the game:
    ```bash
    python main.py
    ```
