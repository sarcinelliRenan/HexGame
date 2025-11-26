import pygame
import numpy as np
import sys
import math
from tile import Tile
from board import Point3D
from game_engine import GameEngine

class HexGameGUI:
    """Manages the Pygame window and 3D rendering, delegating logic to GameEngine."""
    def __init__(self, game_engine, screen_width=800, screen_height=600, hex_size=40):
        pygame.init()
        self.engine = game_engine
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.base_hex_size = hex_size # Store base size
        
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("Hex Tile Game")
        self.clock = pygame.time.Clock()
        # Use a better font if available, fallback to default
        try:
            self.ui_font = pygame.font.SysFont("Segoe UI", 24, bold=True)
        except:
            self.ui_font = pygame.font.SysFont("Arial", 24, bold=True)

        # UI state variables
        self.hover_coord = None
        self.selected_king_coord = None
        self.valid_king_moves = []

        # Navigation State
        self.zoom_level = 1.0
        self.camera_offset_x = 0
        self.camera_offset_y = 0
        self.is_panning = False
        self.last_mouse_pos = None

        # --- Pastel Color Palette ---
        self.BG_COLOR = (250, 249, 246) # Off-white
        self.BLUE_TILE_COLOR = (174, 198, 207) # Pastel Blue
        self.RED_TILE_COLOR = (255, 105, 97)   # Pastel Red
        self.EDGE_COLOR = (93, 64, 55)         # Thick Brown
        self.DOT_COLOR = (93, 64, 55)          # Same as Edge
        self.TEXT_COLOR = (93, 64, 55)
        
        self.BLUE_GHOST_COLOR = (174, 198, 207, 100)
        self.RED_GHOST_COLOR = (255, 105, 97, 100)
        
        self.HIGHLIGHT_MOVE_COLOR = (255, 255, 150) # Pastel Yellow
        self.HIGHLIGHT_REMOVE_COLOR = (150, 255, 150) # Pastel Green
        self.HIGHLIGHT_DANGER_COLOR = (255, 150, 150) # Pastel Red/Pink

    @property
    def current_hex_size(self):
        return self.base_hex_size * self.zoom_level

    def pixel_to_axial(self, x, y):
        """Converts pixel coordinates back to axial hex coordinates for the base layer."""
        # Adjust for camera offset
        x_adj = x - self.camera_offset_x
        y_adj = y - self.camera_offset_y
        
        x_centered = x_adj - self.screen_width // 2
        y_centered = y_adj - self.screen_height // 2
        
        # Adjust for z-offset to get the base layer coordinate
        # Using current_hex_size for zoom support
        q_frac = (np.sqrt(3) / 3 * x_centered - 1 / 3 * y_centered) / self.current_hex_size
        r_frac = (2 / 3 * y_centered) / self.current_hex_size
        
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
        
        return Point3D(q, r, 0)

    def axial_to_pixel(self, q, r, z):
        """Converts 3D axial hex coordinates to pixel coordinates with a Z-offset for depth."""
        shift = z / 3.0
        r_shifted = r + shift
        q_shifted = q + shift

        x = self.current_hex_size * (np.sqrt(3) * q_shifted + np.sqrt(3) / 2 * r_shifted)
        y = self.current_hex_size * (1.5 * r_shifted)
        
        y -= z * (self.current_hex_size * 0.2)
        
        # Add center offset and camera offset
        return (x + self.screen_width // 2 + self.camera_offset_x, 
                y + self.screen_height // 2 + self.camera_offset_y)

    def draw_rounded_hex(self, surface, color, center, size, radius=5, width=0):
        """
        Draws a hexagon with rounded corners.
        radius: Corner radius.
        """
        x, y = center
        n = 6
        
        # Scale radius with zoom, but keep it reasonable
        scaled_radius = radius * self.zoom_level
        
        # Adjust size for the corner radius
        inner_size = size - scaled_radius
        
        inner_points = []
        for i in range(n):
            angle_deg = 60 * i - 30
            angle_rad = np.radians(angle_deg)
            px = x + inner_size * np.cos(angle_rad)
            py = y + inner_size * np.sin(angle_rad)
            inner_points.append((px, py))
            
        # Draw fill
        if width == 0:
            pygame.draw.polygon(surface, color, inner_points)
            for point in inner_points:
                pygame.draw.circle(surface, color, point, int(scaled_radius))
            
            # We also need to fill the rectangular areas between circle centers.
            for i in range(n):
                p1 = inner_points[i]
                p2 = inner_points[(i + 1) % n]
                pygame.draw.line(surface, color, p1, p2, int(scaled_radius * 2))

        # Draw outline (if needed, but we usually draw the tile filled then the edge on top)
        else:
             # Scale width
             scaled_width = max(1, int(width * self.zoom_level))
             for i in range(n):
                p1 = inner_points[i]
                p2 = inner_points[(i + 1) % n]
                pygame.draw.line(surface, color, p1, p2, scaled_width)
                # Draw round caps for the lines (circles at vertices)
                pygame.draw.circle(surface, color, p1, scaled_width // 2)

    def draw_crown(self, center_x, center_y, size, color):
        """Draws a crown icon."""
        w = size * 0.6
        h = size * 0.4
        
        # Crown points
        # Base
        base_y = center_y + h * 0.5
        top_y = center_y - h * 0.5
        
        # Redefine for 3 peaks
        points = [
            (center_x - w * 0.5, base_y),
            (center_x - w * 0.5, center_y),
            (center_x - w * 0.3, top_y), # Left Peak
            (center_x - w * 0.15, center_y), # Valley
            (center_x, top_y - h * 0.3), # Middle Peak (Higher)
            (center_x + w * 0.15, center_y), # Valley
            (center_x + w * 0.3, top_y), # Right Peak
            (center_x + w * 0.5, center_y),
            (center_x + w * 0.5, base_y),
        ]
        pygame.draw.polygon(self.screen, color, points)


    def draw_tile(self, tile, q, r, z):
        """Draws a single solid tile on the screen, adjusted for its Z-level."""
        center_x, center_y = self.axial_to_pixel(q, r, z)
        
        color = self.BLUE_TILE_COLOR if tile.color == 'blue' else self.RED_TILE_COLOR
        
        # Draw the main filled tile with rounded corners
        self.draw_rounded_hex(self.screen, color, (center_x, center_y), self.current_hex_size, radius=5)
        
        # Draw the thick border
        # Outline
        scaled_radius = 5 * self.zoom_level
        inner_size = self.current_hex_size - scaled_radius 
        n = 6
        inner_points = []
        for i in range(n):
            angle_deg = 60 * i - 30
            angle_rad = np.radians(angle_deg)
            px = center_x + inner_size * np.cos(angle_rad)
            py = center_y + inner_size * np.sin(angle_rad)
            inner_points.append((px, py))
            
        scaled_width = max(2, int(4 * self.zoom_level))
        for i in range(n):
            p1 = inner_points[i]
            p2 = inner_points[(i + 1) % n]
            pygame.draw.line(self.screen, self.EDGE_COLOR, p1, p2, scaled_width)
            pygame.draw.circle(self.screen, self.EDGE_COLOR, p1, scaled_width // 2) # Cap

        # Draw Dots
        for vertex_id in tile.dots:
            angle_deg = 60 * vertex_id - 30
            angle_rad = np.radians(angle_deg)
            # Move dots slightly inward to not overlap the thick border too much
            dot_dist = self.current_hex_size * 0.75 
            dot_x = center_x + dot_dist * np.cos(angle_rad)
            dot_y = center_y + dot_dist * np.sin(angle_rad)
            pygame.draw.circle(self.screen, self.DOT_COLOR, (dot_x, dot_y), max(2, int(4 * self.zoom_level)))

        # Draw King Crown
        if tile.is_king:
            self.draw_crown(center_x, center_y, self.current_hex_size, self.EDGE_COLOR)
            
    def draw_ghost_tile(self, q, r, z, color):
        """Draws a semi-transparent 'ghost' tile for placement preview."""
        center_x, center_y = self.axial_to_pixel(q, r, z)
        
        # For ghost, we can just use a simple polygon with alpha
        # We need to recreate the surface if size changes, or just draw directly on screen with special blend mode?
        # Pygame primitives don't support alpha directly on main screen without a surface.
        # Let's create a surface of appropriate size.
        surf_size = int(self.current_hex_size * 2.2)
        hex_surface = pygame.Surface((surf_size, surf_size), pygame.SRCALPHA)
        
        points = [(surf_size // 2 + self.current_hex_size * np.cos(np.radians(60 * i - 30)),
                   surf_size // 2 + self.current_hex_size * np.sin(np.radians(60 * i - 30))) for i in range(6)]

        ghost_color = self.BLUE_GHOST_COLOR if color == 'blue' else self.RED_GHOST_COLOR
        pygame.draw.polygon(hex_surface, ghost_color, points)
        self.screen.blit(hex_surface, (center_x - surf_size // 2, center_y - surf_size // 2))

    def draw_ui(self):
        """Draws game state information on the screen."""
        player_text = f"Current Player: {self.engine.current_player.capitalize()}"
        player_color = self.BLUE_TILE_COLOR if self.engine.current_player == 'blue' else self.RED_TILE_COLOR
        # Make text darker version of tile color for readability or just use standard text color
        text_color = self.TEXT_COLOR
        
        text_surf = self.ui_font.render(player_text, True, text_color)
        self.screen.blit(text_surf, (20, 20))

        tiles_text = f"Blue: {self.engine.blue_tiles_remaining} | Red: {self.engine.red_tiles_remaining}"
        tiles_surf = self.ui_font.render(tiles_text, True, self.TEXT_COLOR)
        self.screen.blit(tiles_surf, (20, 55))
        
        # Controls Hint
        controls_text = "Right-Click to Pan | Scroll to Zoom"
        controls_surf = pygame.font.SysFont("Arial", 16).render(controls_text, True, (150, 150, 150))
        self.screen.blit(controls_surf, (self.screen_width - controls_surf.get_width() - 10, self.screen_height - 30))

        if self.engine.game_over:
            game_over_text = f"GAME OVER! {self.engine.winner.capitalize()} Wins!"
            game_over_surf = self.ui_font.render(game_over_text, True, self.TEXT_COLOR)
            # Draw a background box for the game over text
            rect = game_over_surf.get_rect(center=(self.screen_width // 2, self.screen_height // 2))
            pygame.draw.rect(self.screen, (255, 255, 255), rect.inflate(20, 20), border_radius=10)
            pygame.draw.rect(self.screen, self.EDGE_COLOR, rect.inflate(20, 20), 3, border_radius=10)
            self.screen.blit(game_over_surf, rect)
            
        # elif self.engine.turn_state == 'recycling':
        #     recycle_text = "Recycling Phase: Select a tile to remove"
        #     recycle_surf = self.ui_font.render(recycle_text, True, self.TEXT_COLOR)
        #     self.screen.blit(recycle_surf, (self.screen_width // 2 - recycle_surf.get_width() // 2, 50))

    def render(self):
        """Draws the current game state."""
        self.screen.fill(self.BG_COLOR)
        
        # Sort tiles by Z-level to draw from back to front
        sorted_tiles = sorted(self.engine.board.tiles.items(), key=lambda item: item[0].z)
        
        for coord, tile in sorted_tiles:
            self.draw_tile(tile, coord.q, coord.r, coord.z)
            
            # Highlight valid king moves if king is selected
            if self.selected_king_coord and coord in self.valid_king_moves:
                    center_x, center_y = self.axial_to_pixel(coord.q, coord.r, coord.z)
                    pygame.draw.circle(self.screen, self.HIGHLIGHT_MOVE_COLOR, (center_x, center_y), self.current_hex_size * 0.3)

            # Highlight valid removals in recycling mode
            if self.engine.turn_state == 'recycling' and coord in self.engine.valid_removals:
                    center_x, center_y = self.axial_to_pixel(coord.q, coord.r, coord.z)
                    pygame.draw.circle(self.screen, self.HIGHLIGHT_REMOVE_COLOR, (center_x, center_y), self.current_hex_size * 0.3)

        if self.hover_coord and not self.engine.game_over and not self.selected_king_coord:
            if self.engine.turn_state == 'normal':
                self.draw_ghost_tile(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z, self.engine.current_player)
            elif self.engine.turn_state == 'recycling':
                # Highlight the tile to be removed
                center_x, center_y = self.axial_to_pixel(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                pygame.draw.circle(self.screen, self.HIGHLIGHT_DANGER_COLOR, (center_x, center_y), self.current_hex_size * 0.4, 3)

        self.draw_ui()
        pygame.display.flip()

    def run(self):
        """The main game loop."""
        running = True
        while running:
            # --- Event Handling ---
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                # Zooming
                if event.type == pygame.MOUSEWHEEL:
                    old_zoom = self.zoom_level
                    if event.y > 0:
                        self.zoom_level = min(2.0, self.zoom_level + 0.1)
                    elif event.y < 0:
                        self.zoom_level = max(0.5, self.zoom_level - 0.1)
                    
                    # Optional: Adjust offset to zoom towards mouse?
                    # For simplicity, we just zoom center for now, or keep offset.
                    # If we want to zoom towards mouse, we need more complex math.
                    # Let's stick to simple zoom.
                
                # Panning Start
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 3: # Right click
                        self.is_panning = True
                        self.last_mouse_pos = event.pos
                
                # Panning Stop
                if event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 3:
                        self.is_panning = False
                        self.last_mouse_pos = None

                # Mouse Motion (Panning & Hover)
                if event.type == pygame.MOUSEMOTION:
                    mouse_x, mouse_y = event.pos
                    
                    if self.is_panning and self.last_mouse_pos:
                        dx = mouse_x - self.last_mouse_pos[0]
                        dy = mouse_y - self.last_mouse_pos[1]
                        self.camera_offset_x += dx
                        self.camera_offset_y += dy
                        self.last_mouse_pos = (mouse_x, mouse_y)
                    
                    # Hover Logic
                    if self.engine.turn_state == 'recycling':
                         # Find closest valid removal
                        closest_coord = None
                        min_dist = float('inf')
                        for coord in self.engine.valid_removals:
                            px, py = self.axial_to_pixel(coord.q, coord.r, coord.z)
                            dist = (mouse_x - px)**2 + (mouse_y - py)**2
                            if dist < min_dist:
                                min_dist = dist
                                closest_coord = coord
                        
                        if min_dist < (self.current_hex_size * 0.8)**2:
                             self.hover_coord = closest_coord
                        else:
                            self.hover_coord = None
                    else:
                        # Find the closest valid placement spot to the mouse cursor
                        closest_coord = None
                        min_dist = float('inf')
                        for coord in self.engine.valid_placements:
                            px, py = self.axial_to_pixel(coord.q, coord.r, coord.z)
                            dist = (mouse_x - px)**2 + (mouse_y - py)**2
                            if dist < min_dist:
                                min_dist = dist
                                closest_coord = coord
                        
                        # If the mouse is close enough to a valid spot, set it as the hover coord
                        if min_dist < (self.current_hex_size * 0.8)**2:
                             self.hover_coord = closest_coord
                        else:
                            self.hover_coord = None

                if event.type == pygame.MOUSEBUTTONDOWN and not self.engine.game_over:
                    if event.button == 1: # Left Click
                        # Check for King Click (Active Move Selection)
                        mouse_x, mouse_y = event.pos
                        
                        # Check if clicked on own King
                        king_coord = self.engine.board.find_king(self.engine.current_player)
                        if king_coord:
                            kx, ky = self.axial_to_pixel(king_coord.q, king_coord.r, king_coord.z)
                            dist = (mouse_x - kx)**2 + (mouse_y - ky)**2
                            if dist < (self.current_hex_size * 0.8)**2:
                                if self.selected_king_coord:
                                    self.selected_king_coord = None # Deselect
                                    self.valid_king_moves = []
                                else:
                                    self.selected_king_coord = king_coord
                                    self.valid_king_moves = self.engine.get_valid_king_moves()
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
                            
                            if min_dist_move < (self.current_hex_size * 0.8)**2:
                                self.engine.move_king(clicked_move_target)
                                self.selected_king_coord = None
                                self.valid_king_moves = []
                                continue

                        # Handle Recycling Removal
                        if self.engine.turn_state == 'recycling' and self.hover_coord in self.engine.valid_removals:
                            self.engine.remove_tile_for_recycling(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                            self.hover_coord = None
                            continue

                        # Handle Tile Placement
                        if self.engine.turn_state == 'normal' and self.hover_coord:
                            self.engine.place_tile(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                            self.hover_coord = None
                        
            # --- Drawing ---
            self.render()
            self.clock.tick(60)

        pygame.quit()
        sys.exit()
