import pygame
import numpy as np
import sys
from tile import Tile
from board import Point3D

class HexGame:
    """Manages the Pygame window, game loop, and 3D rendering."""
    def __init__(self, board, screen_width=800, screen_height=600, hex_size=40):
        pygame.init()
        self.board = board
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.hex_size = hex_size
        
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("Hex Tile Game")
        self.clock = pygame.time.Clock()
        self.king_font = pygame.font.SysFont("Arial", int(self.hex_size * 0.8), bold=True)
        self.ui_font = pygame.font.SysFont("Arial", 24, bold=True)

        # Game state variables
        self.current_player = 'blue'
        self.blue_tiles_remaining = 16
        self.red_tiles_remaining = 16
        self.hover_coord = None
        self.valid_placements = []
        self.selected_king_coord = None
        self.valid_king_moves = []
        self.valid_king_moves = []
        self.game_over = False
        self.winner = None
        self.turn_state = 'normal' # 'normal' or 'recycling'
        self.valid_removals = []

        # Colors
        self.WHITE = (255, 255, 255)
        self.BLACK = (0, 0, 0)
        self.GRAY = (200, 200, 200)
        self.BLUE_COLOR = pygame.Color('blue')
        self.RED_COLOR = pygame.Color('red')
        self.BLUE_GHOST_COLOR = (0, 0, 255, 128)
        self.RED_GHOST_COLOR = (255, 0, 0, 128)

    def pixel_to_axial(self, x, y):
        """Converts pixel coordinates back to axial hex coordinates for the base layer."""
        x_centered = x - self.screen_width // 2
        y_centered = y - self.screen_height // 2
        
        # Adjust for z-offset to get the base layer coordinate
        # This is an approximation, real selection logic will be handled differently
        q_frac = (np.sqrt(3) / 3 * x_centered - 1 / 3 * y_centered) / self.hex_size
        r_frac = (2 / 3 * y_centered) / self.hex_size
        
        return self.hex_round(q_frac, r_frac)

    def hex_round(self, q_frac, r_frac):
        """Rounds fractional hex coordinates to the nearest integer hex coordinate."""
        s_frac = -q_frac - r_frac
        q, r, s = round(q_frac), round(r_frac), round(s_frac)
        q_diff, r_diff, s_diff = abs(q - q_frac), abs(r - r_frac), abs(s - s_frac)
        
        if q_diff > r_diff and q_diff > s_diff:
            q = -r - s
        elif r_diff > s_diff:
            r = -q - s
        
        return Point3D(q, r, 0) # Returns a 3D point on the base layer

    def axial_to_pixel(self, q, r, z):
        """Converts 3D axial hex coordinates to pixel coordinates with a Z-offset for depth."""
        # Shift for stacking: each layer shifts by 1/3 of a hex width/height relative to the one below
        shift = z / 3.0

        r_shifted = r + shift
        q_shifted = q + shift

        x = self.hex_size * (np.sqrt(3) * q_shifted + np.sqrt(3) / 2 * r_shifted)
        y = self.hex_size * (1.5 * r_shifted)
        
        # Add vertical offset to represent height (z-axis)
        # Higher z means "up" on the screen (lower y value)
        y -= z * (self.hex_size * 0.2)
        
        return x + self.screen_width // 2, y + self.screen_height // 2

    def draw_tile(self, tile, q, r, z):
        """Draws a single solid tile on the screen, adjusted for its Z-level."""
        center_x, center_y = self.axial_to_pixel(q, r, z)
        points = []
        for i in range(6):
            angle_deg = 60 * i - 30
            angle_rad = np.radians(angle_deg)
            points.append((center_x + self.hex_size * np.cos(angle_rad), center_y + self.hex_size * np.sin(angle_rad)))

        color = self.BLUE_COLOR if tile.color == 'blue' else self.RED_COLOR
        pygame.draw.polygon(self.screen, color, points)
        pygame.draw.polygon(self.screen, self.BLACK, points, 2)

        for vertex_id in tile.dots:
            angle_deg = 60 * vertex_id - 30
            angle_rad = np.radians(angle_deg)
            dot_x = center_x + (self.hex_size * 0.95) * np.cos(angle_rad)
            dot_y = center_y + (self.hex_size * 0.95) * np.sin(angle_rad)
            pygame.draw.circle(self.screen, self.WHITE, (dot_x, dot_y), self.hex_size * 0.1)

        if tile.is_king:
            text_surf = self.king_font.render('K', True, self.WHITE)
            text_rect = text_surf.get_rect(center=(center_x, center_y))
            self.screen.blit(text_surf, text_rect)
            
    def draw_ghost_tile(self, q, r, z, color):
        """Draws a semi-transparent 'ghost' tile for placement preview."""
        center_x, center_y = self.axial_to_pixel(q, r, z)
        hex_surface = pygame.Surface((self.hex_size * 2.2, self.hex_size * 2.2), pygame.SRCALPHA)
        
        points = [(self.hex_size * 1.1 + self.hex_size * np.cos(np.radians(60 * i - 30)),
                   self.hex_size * 1.1 + self.hex_size * np.sin(np.radians(60 * i - 30))) for i in range(6)]

        ghost_color = self.BLUE_GHOST_COLOR if color == 'blue' else self.RED_GHOST_COLOR
        pygame.draw.polygon(hex_surface, ghost_color, points)
        self.screen.blit(hex_surface, (center_x - self.hex_size * 1.1, center_y - self.hex_size * 1.1))

    def draw_ui(self):
        """Draws game state information on the screen."""
        player_text = f"Current Player: {self.current_player.capitalize()}"
        player_color = self.BLUE_COLOR if self.current_player == 'blue' else self.RED_COLOR
        text_surf = self.ui_font.render(player_text, True, player_color)
        self.screen.blit(text_surf, (10, 10))

        tiles_text = f"Blue: {self.blue_tiles_remaining} | Red: {self.red_tiles_remaining}"
        tiles_surf = self.ui_font.render(tiles_text, True, self.BLACK)
        self.screen.blit(tiles_surf, (10, 40))

        if self.game_over:
            game_over_text = f"GAME OVER! {self.winner.capitalize()} Wins!"
            game_over_surf = self.ui_font.render(game_over_text, True, self.BLACK)
        if self.game_over:
            game_over_text = f"GAME OVER! {self.winner.capitalize()} Wins!"
            game_over_surf = self.ui_font.render(game_over_text, True, self.BLACK)
            self.screen.blit(game_over_surf, (self.screen_width // 2 - 150, self.screen_height // 2))
        elif self.turn_state == 'recycling':
            recycle_text = "Recycling Phase: Select a tile to remove"
            recycle_surf = self.ui_font.render(recycle_text, True, self.BLACK)
            self.screen.blit(recycle_surf, (self.screen_width // 2 - 200, 50))

    def update_valid_placements(self):
        """Recalculates the list of valid moves for the current player."""
        self.valid_placements = self.board.get_all_valid_placements(self.current_player)

    def switch_turn(self):
        if self.current_player == 'blue':
            self.blue_tiles_remaining -= 1 
            self.current_player = 'red'
        else:
            self.red_tiles_remaining -= 1
            self.current_player = 'blue'
            
        # Check if the new player has tiles remaining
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

    def switch_turn_no_cost(self):
        """Switches turn without decrementing tile count (for King move)."""
        if self.current_player == 'blue':
            self.current_player = 'red'
        else:
            self.current_player = 'blue'
            
        # Check if the new player has tiles remaining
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
                self.valid_placements = []
        else:
            self.turn_state = 'normal'
            self.update_valid_placements()

    def run(self):
        """The main game loop."""
        self.update_valid_placements() # Initial calculation of valid moves
        running = True
        while running:
            # --- Event Handling ---
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                if event.type == pygame.MOUSEMOTION:
                    mouse_x, mouse_y = event.pos
                    
                    if self.turn_state == 'recycling':
                         # Find closest valid removal
                        closest_coord = None
                        min_dist = float('inf')
                        for coord in self.valid_removals:
                            px, py = self.axial_to_pixel(coord.q, coord.r, coord.z)
                            dist = (mouse_x - px)**2 + (mouse_y - py)**2
                            if dist < min_dist:
                                min_dist = dist
                                closest_coord = coord
                        
                        if min_dist < (self.hex_size * 0.8)**2:
                             self.hover_coord = closest_coord
                        else:
                            self.hover_coord = None
                    else:
                        # Find the closest valid placement spot to the mouse cursor
                        closest_coord = None
                        min_dist = float('inf')
                        for coord in self.valid_placements:
                            px, py = self.axial_to_pixel(coord.q, coord.r, coord.z)
                            dist = (mouse_x - px)**2 + (mouse_y - py)**2
                            if dist < min_dist:
                                min_dist = dist
                                closest_coord = coord
                        
                        # If the mouse is close enough to a valid spot, set it as the hover coord
                        if min_dist < (self.hex_size * 0.8)**2:
                             self.hover_coord = closest_coord
                        else:
                            self.hover_coord = None

                if event.type == pygame.MOUSEBUTTONDOWN and not self.game_over:
                    # Check for King Click (Active Move Selection)
                    mouse_x, mouse_y = event.pos
                    
                    # Check if clicked on own King
                    king_coord = self.board.find_king(self.current_player)
                    if king_coord:
                        kx, ky = self.axial_to_pixel(king_coord.q, king_coord.r, king_coord.z)
                        dist = (mouse_x - kx)**2 + (mouse_y - ky)**2
                        if dist < (self.hex_size * 0.8)**2:
                            if self.selected_king_coord:
                                self.selected_king_coord = None # Deselect
                                self.valid_king_moves = []
                            else:
                                self.selected_king_coord = king_coord
                                self.valid_king_moves = self.board.get_valid_king_moves(self.current_player)
                            continue # Skip placement logic if clicking king

                    # Handle King Move Execution
                    if self.selected_king_coord:
                        clicked_move_target = None
                        min_dist_move = float('inf')
                        for move_coord in self.valid_king_moves:
                            mx, my = self.axial_to_pixel(move_coord.q, move_coord.r, move_coord.z)
                            dist_move = (mouse_x - mx)**2 + (mouse_y - my)**2
                            if dist_move < min_dist_move:
                                min_dist_move = dist_move
                                clicked_move_target = move_coord
                        
                        if min_dist_move < (self.hex_size * 0.8)**2:
                            self.board.move_king(self.current_player, clicked_move_target)
                            self.selected_king_coord = None
                            self.valid_king_moves = []
                            self.switch_turn_no_cost()
                            continue

                    # Handle Recycling Removal
                    if self.turn_state == 'recycling' and self.hover_coord in self.valid_removals:
                        removed_tiles = self.board.remove_tile_for_recycling(self.hover_coord)
                        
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
                        self.hover_coord = None
                        continue

                    # Handle Tile Placement
                    if self.turn_state == 'normal' and self.hover_coord:
                        result, removed_tiles = self.board.place_tile(Tile(self.current_player), self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                        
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
                        
                        self.hover_coord = None
            # --- Drawing ---
            self.screen.fill(self.GRAY)
            
            # Sort tiles by Z-level to draw from back to front
            sorted_tiles = sorted(self.board.tiles.items(), key=lambda item: item[0].z)
            
            for coord, tile in sorted_tiles:
                self.draw_tile(tile, coord.q, coord.r, coord.z)
                
                # Highlight valid king moves if king is selected
                if self.selected_king_coord and coord in self.valid_king_moves:
                     center_x, center_y = self.axial_to_pixel(coord.q, coord.r, coord.z)
                     pygame.draw.circle(self.screen, (255, 255, 0), (center_x, center_y), self.hex_size * 0.3)

                # Highlight valid removals in recycling mode
                if self.turn_state == 'recycling' and coord in self.valid_removals:
                     center_x, center_y = self.axial_to_pixel(coord.q, coord.r, coord.z)
                     pygame.draw.circle(self.screen, (0, 255, 0), (center_x, center_y), self.hex_size * 0.3)

            if self.hover_coord and not self.game_over and not self.selected_king_coord:
                if self.turn_state == 'normal':
                    self.draw_ghost_tile(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z, self.current_player)
                elif self.turn_state == 'recycling':
                    # Highlight the tile to be removed
                    center_x, center_y = self.axial_to_pixel(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                    pygame.draw.circle(self.screen, (255, 0, 0), (center_x, center_y), self.hex_size * 0.4, 3)

            self.draw_ui()
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()
        sys.exit()
