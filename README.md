# HexGame

A 3D Hexagonal Strategy Game built with Python and Pygame.

## Rules

### Objective
The goal of the game is to defeat your opponent by either:
1.  **Crushing the King**: Placing one of your tiles directly on top of the enemy King.
2.  **Capturing the King**: Triggering a chain reaction that removes the enemy King from the board.

### Components
-   **Tiles**: Hexagonal tiles in Blue and Red. Each player starts with 16 tiles.
-   **King**: One special tile per player is designated as the King (marked with 'K').

### Gameplay
Players take turns placing one tile from their hand onto the board. Blue goes first.

#### Placement Rules
To place a tile at a specific position (coordinate), the following conditions must be met:
1.  **Empty Space**: The position must be empty.
2.  **Support**: If placing on a higher level (stacking), the tile must be supported by **all 3** tiles directly below it.
3.  **Adjacency Rule**: You can only place a tile if it is "safe" or "supported" by allies.
    -   **Ally Score** must be greater than or equal to **Enemy Score**.
    -   **Scoring**:
        -   Neighbor on the same level: **1 point**.
        -   Supporting tile (directly below): **0.5 points**.
    -   The tile must touch at least one other tile.

#### King Mechanics
-   **Passive Move**: If you place a tile on top of your **own** King, the King status automatically moves up to the new tile.
-   **Active Move**: Instead of placing a tile, you can click your King to select it, then click another valid tile of your color to move the King there.
    -   **Valid Target**: Any of your own tiles that does not have a tile directly above it.
    -   This consumes your turn.

#### Chain Reaction
After a tile is placed, a chain reaction may occur:
1.  All neighboring tiles are checked.
2.  If a tile's **Ally Score** becomes strictly less than its **Enemy Score** (`Ally < Enemy`), it is considered "overwhelmed".
3.  **Removal**: Overwhelmed tiles are removed from the board and returned to the player's hand, **UNLESS** they are supporting other tiles above them.
    -   Structural integrity is preserved; you cannot remove a tile that is holding up others.
4.  **King Capture**: If a King is removed by this process, the owner loses immediately.
5.  This process repeats recursively for any tiles affected by the removal.

## Controls
-   **Mouse Move**: Hover to see valid placement spots (ghost tiles).
-   **Left Click**: Place a tile or Select/Move King.
-   **King Selection**: Click your King to see valid moves (highlighted in yellow), then click a target tile to move. Click King again to deselect.

## Installation & Running

1.  Ensure you have Python installed.
2.  Install dependencies:
    ```bash
    pip install pygame numpy
    ```
3.  Run the game:
    ```bash
    python main.py
    ```
