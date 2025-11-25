class Player:
    """Represents a player in the game."""
    def __init__(self, color, tiles_remaining=16):
        self.color = color
        self.tiles_remaining = tiles_remaining

    def __repr__(self):
        return f"Player({self.color}, tiles={self.tiles_remaining})"
