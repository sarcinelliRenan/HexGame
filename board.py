import collections
from tile import Tile

# The coordinate system is now 3D to handle stacking (q, r for plane, z for height)
Point3D = collections.namedtuple("Point3D", ["q", "r", "z"])

class Board:
    """Represents the game board, now in 3D, and the tiles on it."""
    # Axial directions for the 6 neighbors on the same plane
    DIRECTIONS_2D = [
        Point3D(1, 0, 0), Point3D(1, -1, 0), Point3D(0, -1, 0),
        Point3D(-1, 0, 0), Point3D(-1, 1, 0), Point3D(0, 1, 0)
    ]
    
    def __init__(self):
        self.tiles = {} # Maps Point3D coordinates to Tile objects

    def copy(self):
        """Creates a deep copy of the board."""
        new_board = Board()
        for coord, tile in self.tiles.items():
            new_board.tiles[coord] = tile.copy()
        return new_board

    def place_tile(self, tile, q, r, z):
        coord = Point3D(q, r, z)
        if coord in self.tiles:
            raise ValueError(f"A tile already exists at coordinate {coord}.")
        
        # Check for Win Condition: Placing on top of enemy King
        if z > 0:
            coords_bellow = self.get_supporting_coords(q, r, z)
            for coord_bellow in coords_bellow:
                if coord_bellow in self.tiles:
                    tile_bellow = self.tiles[coord_bellow]
                    if tile_bellow.is_king and tile_bellow.color != tile.color:
                        self.tiles[coord] = tile
                        return "win", []

        # Check for Passive King Move: Placing on top of own King
        if z > 0:
            coords_bellow = self.get_supporting_coords(q, r, z)
            for coord_bellow in coords_bellow:
                if coord_bellow in self.tiles:
                    tile_bellow = self.tiles[coord_bellow]
                    if tile_bellow.is_king and tile_bellow.color == tile.color:
                        tile_bellow.is_king = False
                        tile.is_king = True
                        self.tiles[coord] = tile
                        return "king_move", []

        self.tiles[coord] = tile
        
        # Chain Reaction Removal
        status, removed_items = self.process_chain_reaction(coord)
        removed_tiles = [item[1] for item in removed_items]
        
        if status == "win_by_capture":
             return "win_by_capture", removed_tiles
             
        return "normal", removed_tiles

    def find_king(self, color):
        """Returns the coordinate of the King for the given color."""
        for coord, tile in self.tiles.items():
            if tile.is_king and tile.color == color:
                return coord
        return None

    def move_king(self, color, target_coord):
        """Moves the King status from the current King tile to the target tile."""
        current_king_coord = self.find_king(color)
        if current_king_coord:
            self.tiles[current_king_coord].is_king = False
        
        if target_coord in self.tiles:
            self.tiles[target_coord].is_king = True

    def get_valid_king_moves(self, color):
        """
        Returns a list of coordinates where the King can be actively moved.
        Rule: Any tile of the same color that has no tile directly above it.
        """
        valid_moves = []
        for coord, tile in self.tiles.items():
            if tile.color == color and not tile.is_king:
                coords_above = self.get_supportive_coords(coord.q, coord.r, coord.z)
                if not any (coord_above in self.tiles for coord_above in coords_above):
                    valid_moves.append(coord)
        return valid_moves

    def get_neighbors_on_layer(self, q, r, z):
        """Returns a list of all 6 neighboring coordinates on the same layer."""
        coord = Point3D(q, r, z)
        return [Point3D(coord.q + d.q, coord.r + d.r, z) for d in self.DIRECTIONS_2D]

    def get_all_adjacent_coords(self, q, r, z):
        """Gets all adjacent coordinates, including the layer below."""
        # Neighbors on the same level
        adj_coords = self.get_neighbors_on_layer(q, r, z)
        
        # Add potential neighbors from the layer below
        if z > 0:
            adj_coords.extend(self.get_neighbors_on_layer(q, r, z - 1))
            adj_coords.append(Point3D(q, r, z - 1)) # Tile directly underneath
        return adj_coords

    def get_supporting_coords(self, q, r, z):
        """
        Returns the list of 3 coordinates at z-1 that support the position (q, r, z).
        A tile at (q, r, z) sits on the intersection of:
        (q, r, z-1), (q+1, r, z-1), (q, r+1, z-1)
        """
        if z == 0:
            return []
        return [
            Point3D(q, r, z - 1),
            Point3D(q + 1, r, z - 1),
            Point3D(q, r + 1, z - 1)
        ]

    def get_supportive_coords(self, q, r, z):
        """
        Returns the list of 3 coordinates at z+1 that support the position (q, r, z).
        A tile at (q, r, z) sits on the intersection of:
        (q, r, z+1), (q-1, r, z+1), (q, r-1, z+1)
        """
        return [
            Point3D(q, r, z + 1),
            Point3D(q - 1, r, z + 1),
            Point3D(q, r - 1, z + 1)
        ]

    def is_valid_placement(self, q, r, z, color):
        """
        Checks if placing a tile is valid with the new stacking and neighbor rules.
        """
        coord = Point3D(q, r, z)
        # Rule 1: Space must be empty.
        if coord in self.tiles:
            return False

        # Rule 2: Stacking support.
        # If z > 0, it must be supported by ALL 3 tiles below.
        supporting_coords = self.get_supporting_coords(q, r, z)
        if z > 0:
            for support_coord in supporting_coords:
                if support_coord not in self.tiles:
                    return False

        # Rule 3: Adjacency Score (Allies >= Enemies)
        # Neighbors on the same layer count as 3.
        # Supporting tiles (directly below) count as 1.
        
        ally_score = 0
        enemy_score = 0
        
        # Check neighbors on the same layer
        neighbors_same_layer = self.get_neighbors_on_layer(q, r, z)
        for neighbor in neighbors_same_layer:
            if neighbor in self.tiles:
                if self.tiles[neighbor].color == color:
                    ally_score += 3
                else:
                    enemy_score += 3
        
        # Check supporting tiles (below)
        supporting_coords = self.get_supporting_coords(q, r, z)
        for support in supporting_coords:
             if support in self.tiles:
                if self.tiles[support].color == color:
                    ally_score += 1
                else:
                    enemy_score += 1

        # Must touch at least one tile (implicit in generation, but good for safety)
        if ally_score + enemy_score == 0:
            return False

        return ally_score >= enemy_score

    def get_adjacency_score(self, coord, color):
        """Calculates ally and enemy scores for a given coordinate."""
        ally_score = 0
        enemy_score = 0
        
        # Check neighbors on the same layer
        neighbors_same_layer = self.get_neighbors_on_layer(coord.q, coord.r, coord.z)
        for neighbor in neighbors_same_layer:
            if neighbor in self.tiles:
                if self.tiles[neighbor].color == color:
                    ally_score += 3
                else:
                    enemy_score += 3
        
        # Check supporting tiles (below)
        supporting_coords = self.get_supporting_coords(coord.q, coord.r, coord.z)
        for support in supporting_coords:
             if support in self.tiles:
                if self.tiles[support].color == color:
                    ally_score += 1
                else:
                    enemy_score += 1
        
        return ally_score, enemy_score

    def is_supporting_anything(self, coord):
        """Checks if the tile at coord is supporting any tile above it."""
        potential_supported = self.get_supportive_coords(coord.q, coord.r, coord.z)
        for supported in potential_supported:
            if supported in self.tiles:
                return True
        return False

    def process_chain_reaction(self, start_coord):
        """
        Recursively checks and removes vulnerable tiles starting from neighbors of start_coord.
        Returns (status, removed_tiles_list).
        """
        removed_tiles = []
        queue = collections.deque()
        
        # Add initial neighbors to queue
        initial_neighbors = self.get_all_adjacent_coords(start_coord.q, start_coord.r, start_coord.z)
        for neighbor in initial_neighbors:
            if neighbor in self.tiles:
                queue.append(neighbor)
                
        processed = set()
        
        while queue:
            curr_coord = queue.popleft()
            if curr_coord in processed:
                continue
            processed.add(curr_coord)
            
            if curr_coord not in self.tiles:
                continue
                
            tile = self.tiles[curr_coord]
            
            # Check if vulnerable
            ally_score, enemy_score = self.get_adjacency_score(curr_coord, tile.color)
            
            if ally_score < enemy_score:
                # Check if supporting anything
                if not self.is_supporting_anything(curr_coord):
                    # Check if King
                    if tile.is_king:
                        # King captured! Game Over.
                        removed_tile = self.tiles.pop(curr_coord)
                        removed_tiles.append((curr_coord, removed_tile))
                        return "win_by_capture", removed_tiles

                    # Remove tile
                    removed_tile = self.tiles.pop(curr_coord)
                    removed_tiles.append((curr_coord, removed_tile))
                    
                    # Add neighbors of removed tile to queue to re-evaluate
                    neighbors = self.get_all_adjacent_coords(curr_coord.q, curr_coord.r, curr_coord.z)
                    for n in neighbors:
                        if n in self.tiles:
                            queue.append(n)
                            if n in processed:
                                processed.remove(n)

        return "normal", removed_tiles

    def get_all_valid_placements(self, color):
        """
        Calculates all possible valid moves for a player.
        """
        valid_placements = set()
        
        # Iterate through existing tiles to find adjacent empty spots
        for coord in self.tiles:
            # Check empty neighbors on the same layer
            for neighbor in self.get_neighbors_on_layer(coord.q, coord.r, coord.z):
                if self.is_valid_placement(neighbor.q, neighbor.r, neighbor.z, color):
                    valid_placements.add(neighbor)
            
            # Check for possible stacking locations ABOVE this tile.
            potential_stack_coords = [
                Point3D(coord.q, coord.r, coord.z + 1),
                Point3D(coord.q - 1, coord.r, coord.z + 1),
                Point3D(coord.q, coord.r - 1, coord.z + 1)
            ]
            
            for stack_coord in potential_stack_coords:
                if self.is_valid_placement(stack_coord.q, stack_coord.r, stack_coord.z, color):
                    valid_placements.add(stack_coord)

        return list(valid_placements)

    def setup_initial_board(self):
        """Clears and sets up the initial board on layer z=0."""
        self.tiles.clear()
        z = 0
        # Blue Player Setup
        self.place_tile(Tile('blue', is_king=True), -1, 0, z)
        self.place_tile(Tile('blue'), 0, 0, z)
        self.place_tile(Tile('blue'), -1, 1, z)
        self.place_tile(Tile('blue'), 0, -1, z)
        # Red Player Setup
        self.place_tile(Tile('red', is_king=True), 2, 0, z)
        self.place_tile(Tile('red'), 1, 0, z)
        self.place_tile(Tile('red'), 1, 1, z)
        self.place_tile(Tile('red'), 2, -1, z)
        print("Initial board setup complete.")

    def simulate_removal(self, coord):
        """
        Simulates removing a tile to see if it causes the player's own King to be captured.
        Returns True if safe (King not captured), False otherwise.
        Optimized to avoid full board copy.
        """
        if coord not in self.tiles:
            return False
            
        color = self.tiles[coord].color
        
        # 1. Remove the target tile
        target_tile = self.tiles.pop(coord)
        
        # 2. Run chain reaction on self (in-place)
        # process_chain_reaction now returns list of (coord, tile)
        status, removed_items = self.process_chain_reaction(coord)
        
        # 3. Check if own King is still alive
        king_alive = self.find_king(color) is not None
        
        # 4. Restore everything
        # Restore chain reaction tiles
        for c, t in removed_items:
            self.tiles[c] = t
            
        # Restore target tile
        self.tiles[coord] = target_tile
        
        return king_alive

    def get_all_connected_neighbors(self, coord):
        """Returns all coordinates that are physically connected to the given coordinate."""
        neighbors = []
        
        # 1. Same layer neighbors
        neighbors.extend(self.get_neighbors_on_layer(coord.q, coord.r, coord.z))
        
        # 2. Tiles below (supporting)
        if coord.z > 0:
            neighbors.extend(self.get_supporting_coords(coord.q, coord.r, coord.z))
            
        # 3. Tiles above (supported)
        neighbors.extend(self.get_supportive_coords(coord.q, coord.r, coord.z))
        
        return neighbors

    def check_connectivity(self, color, excluded_coord=None):
        """
        Checks if all tiles of the given color are connected.
        If excluded_coord is provided, it simulates the board without that tile.
        """
        # Get all tiles of this color
        player_tiles = set(c for c, t in self.tiles.items() if t.color == color)
        
        if excluded_coord and excluded_coord in player_tiles:
            player_tiles.remove(excluded_coord)
            
        if not player_tiles:
            return True
            
        # BFS
        # Convert set to list to index
        player_tiles_list = list(player_tiles)
        start_node = player_tiles_list[0]
        queue = collections.deque([start_node])
        visited = {start_node}
        
        count = 0
        while queue:
            curr = queue.popleft()
            count += 1
            
            # Get neighbors
            potential_neighbors = self.get_all_connected_neighbors(curr)
            
            for neighbor in potential_neighbors:
                if neighbor in player_tiles and neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
                    
        return count == len(player_tiles)

    def get_valid_removals(self, color):
        """
        Returns a list of coordinates of tiles that can be recycled.
        Rules:
        1. Tile belongs to player.
        2. Tile is NOT supporting any other tile.
        3. Removal does NOT result in own King's death (suicide).
        4. Removal does NOT break connectivity of remaining tiles.
        """
        valid_removals = []
        # Iterate over a copy of items because simulate_removal modifies self.tiles
        for coord, tile in list(self.tiles.items()):
            if tile.color == color:
                # Check if supporting anything
                if not self.is_supporting_anything(coord):
                    # Check for suicide move
                    if self.simulate_removal(coord):
                        # Check for connectivity
                        if self.check_connectivity(color, excluded_coord=coord):
                            valid_removals.append(coord)
        return valid_removals

    def remove_tile_for_recycling(self, coord):
        """
        Removes a tile for recycling and triggers chain reaction.
        Returns list of ALL removed tiles (including the recycled one).
        """
        if coord not in self.tiles:
            return []
            
        removed_tiles = []
        
        # Remove the target tile
        recycled_tile = self.tiles.pop(coord)
        removed_tiles.append(recycled_tile)
        
        # Trigger chain reaction from this spot
        status, reaction_removed_items = self.process_chain_reaction(coord)
        reaction_removed_tiles = [item[1] for item in reaction_removed_items]
        removed_tiles.extend(reaction_removed_tiles)
        
        return removed_tiles

    def remove_disconnected_tiles(self, color):
        """
        Identifies and removes all tiles of the given color that are not connected to the King.
        Returns a list of (coord, tile) tuples for the removed tiles.
        """
        king_coord = self.find_king(color)
        if not king_coord:
            return [] # Should not happen if game is not over, but safety first
            
        # BFS to find all connected tiles
        connected_tiles = set()
        queue = collections.deque([king_coord])
        connected_tiles.add(king_coord)
        
        # Get all tiles of this color for quick lookup
        player_tiles_coords = {c for c, t in self.tiles.items() if t.color == color}
        
        while queue:
            curr = queue.popleft()
            
            # Get neighbors
            potential_neighbors = self.get_all_connected_neighbors(curr)
            
            for neighbor in potential_neighbors:
                if neighbor in player_tiles_coords and neighbor not in connected_tiles:
                    connected_tiles.add(neighbor)
                    queue.append(neighbor)
        
        # Identify disconnected tiles
        disconnected_coords = player_tiles_coords - connected_tiles
        
        removed_items = []
        for coord in disconnected_coords:
            tile = self.tiles.pop(coord)
            removed_items.append((coord, tile))
            
        return removed_items
