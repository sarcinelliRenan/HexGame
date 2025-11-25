from board import Board
from tile import Tile

class GameEngine:
    """
    Manages the game state and logic, independent of the rendering/UI.
    """
    def __init__(self, board):
        self.board = board
        
        # Game state variables
        self.current_player = 'blue'
        self.blue_tiles_remaining = 16
        self.red_tiles_remaining = 16
        self.game_over = False
        self.winner = None
        self.turn_state = 'normal' # 'normal' or 'recycling'
        
        # Cached valid moves to avoid re-calculating every frame in UI if needed,
        # though strictly the engine could just calculate on demand.
        # We'll calculate them when state changes.
        self.valid_placements = []
        self.valid_removals = []
        
        # Initial calculation
        self.update_valid_placements()

    def update_valid_placements(self):
        """Recalculates the list of valid moves for the current player."""
        if self.turn_state == 'normal':
            self.valid_placements = self.board.get_all_valid_placements(self.current_player)
        else:
            self.valid_placements = []

    def switch_turn(self):
        """Switches turn and decrements tile count."""
        if self.current_player == 'blue':
            self.blue_tiles_remaining -= 1 
            self.current_player = 'red'
        else:
            self.red_tiles_remaining -= 1
            self.current_player = 'blue'
            
        self._check_turn_state()

    def switch_turn_no_cost(self):
        """Switches turn without decrementing tile count (for King move)."""
        if self.current_player == 'blue':
            self.current_player = 'red'
        else:
            self.current_player = 'blue'
            
        self._check_turn_state()

    def _check_turn_state(self):
        """Checks if the current player needs to recycle tiles or has lost."""
        tiles_remaining = self.blue_tiles_remaining if self.current_player == 'blue' else self.red_tiles_remaining
        
        if tiles_remaining <= 0:
            # Enter Recycling Mode
            self.valid_removals = self.board.get_valid_removals(self.current_player)
            if not self.valid_removals:
                # No valid removals -> Loss
                self.game_over = True
                self.winner = 'red' if self.current_player == 'blue' else 'blue'
                self.turn_state = 'normal'
            else:
                self.turn_state = 'recycling'
                self.valid_placements = [] # No placements allowed yet
        else:
            self.turn_state = 'normal'
            self.update_valid_placements()

    def place_tile(self, q, r, z):
        """Attempts to place a tile at the given coordinates."""
        if self.game_over or self.turn_state != 'normal':
            return False, []

        result, removed_tiles = self.board.place_tile(Tile(self.current_player), q, r, z)
        
        if result == "win":
            self.game_over = True
            self.winner = self.current_player
        elif result == "win_by_capture":
            self.game_over = True
            self.winner = self.current_player
        
        # Handle removed tiles (return to player's pile)
        for tile in removed_tiles:
            if tile.color == 'blue':
                self.blue_tiles_remaining += 1
            else:
                self.red_tiles_remaining += 1

        # Decrement tiles and switch turn
        if self.current_player == 'blue':
            self.blue_tiles_remaining -= 1
        else:
            self.red_tiles_remaining -= 1
        
        self.switch_turn_no_cost() # Already decremented above
        
        return True, removed_tiles

    def remove_tile_for_recycling(self, q, r, z):
        """Removes a tile in recycling mode."""
        if self.turn_state != 'recycling':
            return []
            
        # We assume the UI has validated that (q,r,z) is in self.valid_removals
        # But we can check again if we want to be safe, or rely on board logic.
        # The board logic doesn't strictly check if it's in valid_removals (which checks for suicide),
        # so we should probably rely on the passed coordinate being valid.
        
        # Ideally, we should check if coord is in valid_removals here for safety.
        # But valid_removals is a list of Point3D.
        # We need to construct a Point3D to check.
        # Let's assume the caller sends valid coords or we check against board logic.
        
        # Actually, let's find the coord object in valid_removals if possible, or just reconstruct it.
        # Since Point3D is a named tuple, equality works by value.
        from board import Point3D
        coord = Point3D(q, r, z)
        
        if coord not in self.valid_removals:
             # This might happen if UI is out of sync, but let's allow it if the board allows it?
             # No, valid_removals enforces the "no suicide" rule. We must respect it.
             return []

        removed_tiles = self.board.remove_tile_for_recycling(coord)
        
        # Return tiles to players
        for tile in removed_tiles:
            if tile.color == 'blue':
                self.blue_tiles_remaining += 1
            else:
                self.red_tiles_remaining += 1
        
        # Player must now place the tile they just got back (and any others)
        # The turn does NOT switch yet. We go back to normal placement mode for the SAME player.
        self.turn_state = 'normal'
        self.update_valid_placements()
        
        return removed_tiles

    def move_king(self, target_coord):
        """Moves the king to the target coordinate."""
        self.board.move_king(self.current_player, target_coord)
        self.switch_turn_no_cost()

    def get_valid_king_moves(self):
        """Returns valid king moves for the current player."""
        return self.board.get_valid_king_moves(self.current_player)
