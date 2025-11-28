from board import Board
from tile import Tile
import numpy as np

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

        # Handle Disconnections (New Rule)
        # If any tiles were removed, check if this caused disconnections for either player
        if removed_tiles:
            disconnected_blue = self.board.remove_disconnected_tiles('blue')
            disconnected_red = self.board.remove_disconnected_tiles('red')
            
            for c, t in disconnected_blue:
                removed_tiles.append(t)
                self.blue_tiles_remaining += 1
                
            for c, t in disconnected_red:
                removed_tiles.append(t)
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
                
        # Handle Disconnections (New Rule)
        # Removing a tile might disconnect others of the SAME player (or opponent if supported?)
        disconnected_blue = self.board.remove_disconnected_tiles('blue')
        disconnected_red = self.board.remove_disconnected_tiles('red')
        
        for c, t in disconnected_blue:
            removed_tiles.append(t)
            self.blue_tiles_remaining += 1
            
        for c, t in disconnected_red:
            removed_tiles.append(t)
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

    # --- RL Helper Methods ---

    def get_observation_tensor(self):
        """
        Returns a numpy array representation of the board state.
        Shape: (Width, Height, Layers, Features)
        Features: [IsBlue, IsRed, IsKing, IsEmpty]
        We need to define a fixed grid size. Let's assume a 11x11 grid centered at (0,0) and 5 layers height.
        """
        # Grid settings
        grid_radius = 5 # -5 to +5
        grid_size = grid_radius * 2 + 1
        max_height = 5
        
        # Features: 0: Blue, 1: Red, 2: King, 3: ValidPlacement (Optional, but good for masking)
        # Actually, let's keep it simple: Blue, Red, King.
        obs = np.zeros((grid_size, grid_size, max_height, 3), dtype=np.float32)
        
        for coord, tile in self.board.tiles.items():
            # Map axial (q, r) to array indices
            # q: -5..5 -> 0..10
            # r: -5..5 -> 0..10
            q_idx = coord.q + grid_radius
            r_idx = coord.r + grid_radius
            z_idx = coord.z
            
            if 0 <= q_idx < grid_size and 0 <= r_idx < grid_size and 0 <= z_idx < max_height:
                if tile.color == 'blue':
                    obs[q_idx, r_idx, z_idx, 0] = 1
                else:
                    obs[q_idx, r_idx, z_idx, 1] = 1
                
                if tile.is_king:
                    obs[q_idx, r_idx, z_idx, 2] = 1
                    
        return obs

    def action_to_coord(self, action_id):
        """Maps a discrete action ID to a (q, r, z) coordinate."""
        # We need a consistent mapping.
        # Grid: 11x11x5 = 605 possible positions.
        # Action ID = (q_idx * 11 + r_idx) * 5 + z_idx
        grid_radius = 5
        grid_size = 11
        max_height = 5
        
        z_idx = action_id % max_height
        rem = action_id // max_height
        r_idx = rem % grid_size
        q_idx = rem // grid_size
        
        q = q_idx - grid_radius
        r = r_idx - grid_radius
        z = z_idx
        
        return q, r, z

    def coord_to_action(self, q, r, z):
        """Maps a (q, r, z) coordinate to a discrete action ID."""
        grid_radius = 5
        grid_size = 11
        max_height = 5
        
        q_idx = q + grid_radius
        r_idx = r + grid_radius
        z_idx = z
        
        if not (0 <= q_idx < grid_size and 0 <= r_idx < grid_size and 0 <= z_idx < max_height):
            return None # Out of bounds
            
        return (q_idx * grid_size + r_idx) * max_height + z_idx

    def get_action_mask(self):
        """Returns a boolean mask of valid actions."""
        grid_radius = 5
        grid_size = 11
        max_height = 5
        total_actions = grid_size * grid_size * max_height
        
        mask = np.zeros(total_actions, dtype=bool)
        
        if self.turn_state == 'normal':
            for coord in self.valid_placements:
                action_id = self.coord_to_action(coord.q, coord.r, coord.z)
                if action_id is not None:
                    mask[action_id] = True
        elif self.turn_state == 'recycling':
             for coord in self.valid_removals:
                action_id = self.coord_to_action(coord.q, coord.r, coord.z)
                if action_id is not None:
                    mask[action_id] = True
                    
        # Note: King moves are complex because they have a source and target.
        # For simplicity in this initial RL version, we might ignore King moves or model them differently.
        # Or we treat "placing on own king" as a special action if we want.
        # But standard placement covers "passive king move".
        # "Active king move" is harder. Let's ignore active king moves for the first RL iteration to keep action space simple.
        
        return mask
