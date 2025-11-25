class Tile:
    """Represents a single hexagonal tile in the game."""
    def __init__(self, color, is_king=False):
        if color not in ['blue', 'red']:
            raise ValueError("Tile color must be 'blue' or 'red'.")
        self.color = color
        self.is_king = is_king
        # Dots on alternating vertices 0, 2, and 4 (clockwise from top-right)
        self.dots = {0, 2, 4}

    def __repr__(self):
        king_char = "K" if self.is_king else " "
        return f"({self.color[0].upper()}{king_char})"

    def copy(self):
        return Tile(self.color, self.is_king)
