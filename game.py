import pygame
import numpy as np
import sys
import os
import math
import torch
import pickle
import datetime
from tile import Tile
from board import Point3D
from game_engine import GameEngine
from network import NetworkManager
import socket

# Add petzoo to path for AI imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'petzoo'))
try:
    from tianshou.data import Batch
    from tianshou.env import PettingZooEnv
    from hex_zoo_env import HexGameEnv
    from train_agent import get_agents
except ImportError:
    print("Warning: Could not import AI modules. AI modes will not work.")

class Button:
    def __init__(self, x, y, width, height, text, font, color, hover_color, text_color, action):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.font = font
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.action = action
        self.is_hovered = False

    def draw(self, screen):
        color = self.hover_color if self.is_hovered else self.color
        pygame.draw.rect(screen, color, self.rect, border_radius=10)
        pygame.draw.rect(screen, (93, 64, 55), self.rect, 2, border_radius=10) # Border
        
        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)

    def check_hover(self, mouse_pos):
        self.is_hovered = self.rect.collidepoint(mouse_pos)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.is_hovered:
            if self.action:
                self.action()

class HexGameGUI:
    """Manages the Pygame window and 3D rendering, delegating logic to GameEngine."""
    def __init__(self, game_engine=None, screen_width=800, screen_height=600, hex_size=40):
        pygame.init()
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.base_hex_size = hex_size # Store base size
        
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("Hex Tile Game")
        self.clock = pygame.time.Clock()
        
        # Fonts
        try:
            self.ui_font = pygame.font.SysFont("Segoe UI", 24, bold=True)
            self.title_font = pygame.font.SysFont("Segoe UI", 48, bold=True)
            self.button_font = pygame.font.SysFont("Segoe UI", 32, bold=True)
        except:
            self.ui_font = pygame.font.SysFont("Arial", 24, bold=True)
            self.title_font = pygame.font.SysFont("Arial", 48, bold=True)
            self.button_font = pygame.font.SysFont("Arial", 32, bold=True)

        # Game Engine
        if game_engine:
            self.engine = game_engine
        else:
            from board import Board
            board = Board()
            board.setup_initial_board()
            self.engine = GameEngine(board)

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
        
        # --- Game Modes & States ---
        self.STATE_MENU = "MENU"
        self.STATE_GAME = "GAME"
        self.STATE_GAME_OVER = "GAME_OVER"
        self.current_state = self.STATE_MENU
        
        self.MODE_PVP = "PVP"
        self.MODE_PVAI = "PVAI"
        self.MODE_AIVAI = "AIVAI"
        self.MODE_PVP = "PVP"
        self.MODE_PVAI = "PVAI"
        self.MODE_AIVAI = "AIVAI"
        self.MODE_NETWORK = "NETWORK"
        self.game_mode = self.MODE_PVP
        
        # Network State
        self.network = None
        self.is_host = False
        self.network_ip = ""
        self.network_public_ip = ""
        self.network_port = ""
        self.network_upnp = ""
        self.input_ip = "127.0.0.1"
        self.input_port = ""
        self.input_active = None # 'ip' or 'port'
        
        self.STATE_HOST_LOBBY = "HOST_LOBBY"
        self.STATE_CONNECT_MENU = "CONNECT_MENU"
        
        # AI Agents
        self.policy = None
        self.ai_env = None
        
        # Data Recording
        self.human_data = []
        
        # Menu Buttons
        self.menu_buttons = []
        self.setup_menu()
        
        # Game Over Buttons
        self.game_over_buttons = []
        self.setup_game_over_menu()

    def setup_menu(self):
        cx, cy = self.screen_width // 2, self.screen_height // 2
        w, h = 300, 60
        gap = 20
        
        self.menu_buttons = [
            Button(cx - w//2, cy - h - gap - h, w, h, "Player vs Player", self.button_font, self.BLUE_TILE_COLOR, self.HIGHLIGHT_MOVE_COLOR, self.TEXT_COLOR, lambda: self.start_game(self.MODE_PVP)),
            Button(cx - w//2, cy - h//2, w, h, "Player vs AI", self.button_font, self.BLUE_TILE_COLOR, self.HIGHLIGHT_MOVE_COLOR, self.TEXT_COLOR, lambda: self.start_game(self.MODE_PVAI)),
            Button(cx - w//2, cy + h//2 + gap, w, h, "AI vs AI", self.button_font, self.BLUE_TILE_COLOR, self.HIGHLIGHT_MOVE_COLOR, self.TEXT_COLOR, lambda: self.start_game(self.MODE_AIVAI)),
            
            # Web Multiplayer Separator/Section
            # We'll just add buttons below for now
            Button(cx - w//2, cy + h + gap*2 + h, w, h, "Create Game", self.button_font, self.EDGE_COLOR, self.HIGHLIGHT_MOVE_COLOR, (255, 255, 255), lambda: self.show_host_lobby()),
            Button(cx - w//2, cy + h + gap*3 + h*2, w, h, "Connect to Game", self.button_font, self.EDGE_COLOR, self.HIGHLIGHT_MOVE_COLOR, (255, 255, 255), lambda: self.show_connect_menu()),
            
            Button(cx - w//2, cy + h + gap*4 + h*3, w, h, "Quit", self.button_font, self.RED_TILE_COLOR, self.HIGHLIGHT_DANGER_COLOR, self.TEXT_COLOR, lambda: self.quit_game())
        ]

    def setup_game_over_menu(self):
        cx, cy = self.screen_width // 2, self.screen_height // 2
        w, h = 250, 50
        gap = 20
        
        self.game_over_buttons = [
            Button(cx - w//2, cy + 50, w, h, "Play Again", self.button_font, self.BLUE_TILE_COLOR, self.HIGHLIGHT_MOVE_COLOR, self.TEXT_COLOR, lambda: self.return_to_menu()),
            Button(cx - w//2, cy + 50 + h + gap, w, h, "Save Replay", self.button_font, self.BLUE_TILE_COLOR, self.HIGHLIGHT_MOVE_COLOR, self.TEXT_COLOR, lambda: self.save_replay()),
            Button(cx - w//2, cy + 50 + (h + gap)*2, w, h, "Quit", self.button_font, self.RED_TILE_COLOR, self.HIGHLIGHT_DANGER_COLOR, self.TEXT_COLOR, lambda: self.quit_game())
        ]

    def start_game(self, mode):
        self.game_mode = mode
        self.current_state = self.STATE_GAME
        self.human_data = [] # Reset data
        
        # Reset Game Engine
        from board import Board
        board = Board()
        board.setup_initial_board()
        self.engine = GameEngine(board)
        
        # Load AI if needed
        if mode in [self.MODE_PVAI, self.MODE_AIVAI]:
            self.load_ai()
            
        # If AIvAI, or PvAI (and AI starts?), we might need to trigger AI immediately
        # But Blue starts, and usually Player is Blue in PvAI.
        
    def show_host_lobby(self):
        self.current_state = self.STATE_HOST_LOBBY
        self.is_host = True
        self.network = NetworkManager(is_host=True)
        if self.network.start_host():
            self.network_ip = self.network.ip
            self.network_public_ip = self.network.public_ip
            self.network_port = str(self.network.port)
            self.network_upnp = self.network.upnp_status
        else:
            print("Failed to start host")
            self.return_to_menu()

    def show_connect_menu(self):
        self.current_state = self.STATE_CONNECT_MENU
        self.is_host = False
        self.input_ip = "127.0.0.1"
        self.input_port = ""
        
    def connect_to_server(self):
        if not self.input_port:
            print("Please enter a port")
            return
            
        try:
            port = int(self.input_port)
            self.network = NetworkManager(is_host=False, ip=self.input_ip, port=port)
            if self.network.connect_to_host():
                self.start_game(self.MODE_NETWORK)
            else:
                print("Failed to connect")
        except ValueError:
            print("Invalid port")

    def handle_network_update(self):
        if not self.network:
            return
            
        # Check connection status
        if not self.network.connected:
            print("Network disconnected")
            # self.return_to_menu() # Or show error
            return

        messages = self.network.get_messages()
        for msg in messages:
            msg_type = msg[0]
            
            if msg_type == 'MOVE':
                # Opponent moved
                q, r, z = msg[1], msg[2], msg[3]
                if self.engine.turn_state == 'normal':
                    self.engine.place_tile(q, r, z)
                    
            elif msg_type == 'RECYCLE':
                # Opponent recycled
                q, r, z = msg[1], msg[2], msg[3]
                if self.engine.turn_state == 'recycling':
                    self.engine.remove_tile_for_recycling(q, r, z)
                    
            elif msg_type == 'KING_MOVE':
                 target_q, target_r, target_z = msg[1], msg[2], msg[3]
                 # We need to find the target coord object
                 # Reconstruct Point3D
                 from board import Point3D
                 target_coord = Point3D(target_q, target_r, target_z)
                 self.engine.move_king(target_coord)

    def send_move(self, action_type, *args):
        if self.network and self.network.connected:
            self.network.send((action_type, *args))
        
    def return_to_menu(self):
        self.current_state = self.STATE_MENU
        
    def quit_game(self):
        pygame.quit()
        sys.exit()

    def load_ai(self):
        if self.policy:
            return # Already loaded
            
        print("Loading AI Policy...")
        try:
            # Setup dummy env for policy creation
            dummy_env = PettingZooEnv(HexGameEnv())
            agents, policy = get_agents(dummy_env)
            
            # Load weights
            model_path = "hex_policy.pth"
            if not os.path.exists(model_path):
                model_path = os.path.join(os.path.dirname(__file__), "petzoo", "hex_policy.pth")
                
            if os.path.exists(model_path):
                policy.load_state_dict(torch.load(model_path))
                print(f"Loaded trained policy from {model_path}.")
            else:
                print("No policy found, using random weights.")
                
            policy.eval()
            self.policy = policy
            
            # We also need an env wrapper to generate observations for the AI
            # We can use the HexGameEnv but we need to sync it with our engine
            # Or we can just use our engine's get_observation_tensor method directly
            # and wrap it in a batch.
            
        except Exception as e:
            print(f"Error loading AI: {e}")

    def get_ai_action(self, agent_id):
        if not self.policy:
            return None
            
        # Create observation dict
        obs = self.engine.get_observation_tensor()
        mask = self.engine.get_action_mask()
        
        obs_dict = {
            "observation": obs,
            "action_mask": mask
        }
        
        # Wrap in Batch
        batch = Batch(obs=[obs_dict], info={})
        
        # Query policy
        result = self.policy(batch)
        action = result.act[0]
        
        return action

    def save_replay(self):
        if not self.human_data:
            print("No data to save.")
            return
            
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"human_replay_{timestamp}.pkl"
        
        # Ensure directory exists
        data_dir = "human_data"
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
            
        filepath = os.path.join(data_dir, filename)
        
        try:
            with open(filepath, "wb") as f:
                pickle.dump(self.human_data, f)
            print(f"Replay saved to {filepath}")
        except Exception as e:
            print(f"Error saving replay: {e}")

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

    def draw_menu(self):
        self.screen.fill(self.BG_COLOR)
        
        title_surf = self.title_font.render("HEX GAME", True, self.TEXT_COLOR)
        title_rect = title_surf.get_rect(center=(self.screen_width // 2, 100))
        self.screen.blit(title_surf, title_rect)
        
        mouse_pos = pygame.mouse.get_pos()
        for button in self.menu_buttons:
            button.check_hover(mouse_pos)
            button.draw(self.screen)
            
        # pygame.display.flip() # Moved to main loop

    def draw_game_over(self):
        # Draw the game state in background (dimmed?)
        # For now just draw UI on top
        
        # Overlay
        overlay = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        overlay.fill((255, 255, 255, 150))
        self.screen.blit(overlay, (0, 0))
        
        winner_text = f"{self.engine.winner.capitalize()} Wins!"
        winner_surf = self.title_font.render(winner_text, True, self.TEXT_COLOR)
        winner_rect = winner_surf.get_rect(center=(self.screen_width // 2, self.screen_height // 2 - 100))
        self.screen.blit(winner_surf, winner_rect)
        
        mouse_pos = pygame.mouse.get_pos()
        for button in self.game_over_buttons:
            button.check_hover(mouse_pos)
            button.draw(self.screen)
            
        # pygame.display.flip() # Moved to main loop

    def render(self):
        """Draws the current game state."""
        self.screen.fill(self.BG_COLOR)
        
        # Sort tiles by Z-level to draw from back to front
        sorted_tiles = sorted(self.engine.board.tiles.items(), key=lambda item: item[0].z)
        
        for coord, tile in sorted_tiles:
            self.draw_tile(tile, coord.q, coord.r, coord.z)
            
            # Highlight valid removals in recycling mode
            if self.engine.turn_state == 'recycling' and coord in self.engine.valid_removals:
                    center_x, center_y = self.axial_to_pixel(coord.q, coord.r, coord.z)
                    pygame.draw.circle(self.screen, self.HIGHLIGHT_REMOVE_COLOR, (center_x, center_y), self.current_hex_size * 0.3)

            # Highlight valid king moves if king is selected
            if self.selected_king_coord and coord in self.valid_king_moves:
                    center_x, center_y = self.axial_to_pixel(coord.q, coord.r, coord.z)
                    pygame.draw.circle(self.screen, self.HIGHLIGHT_MOVE_COLOR, (center_x, center_y), self.current_hex_size * 0.4) # Slightly larger to be visible on top

        if self.hover_coord and not self.engine.game_over and not self.selected_king_coord:
            if self.engine.turn_state == 'normal':
                self.draw_ghost_tile(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z, self.engine.current_player)
            elif self.engine.turn_state == 'recycling':
                # Highlight the tile to be removed
                center_x, center_y = self.axial_to_pixel(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                pygame.draw.circle(self.screen, self.HIGHLIGHT_DANGER_COLOR, (center_x, center_y), self.current_hex_size * 0.4, 3)

        self.draw_ui()
        # pygame.display.flip() # Moved to main loop

    def update_ai(self):
        """Handles AI moves."""
        if self.engine.game_over:
            return

        is_ai_turn = False
        if self.game_mode == self.MODE_AIVAI:
            is_ai_turn = True
        elif self.game_mode == self.MODE_PVAI:
            # Assume Player is Blue, AI is Red
            if self.engine.current_player == 'red':
                is_ai_turn = True
        
        if is_ai_turn:
            # Small delay for visual pacing
            # pygame.time.wait(200) # This blocks the UI, better to use a timer check
            
            agent_id = "player_0" if self.engine.current_player == 'blue' else "player_1"
            action = self.get_ai_action(agent_id)
            
            if action is not None:
                # Convert action to coord
                q, r, z = self.engine.action_to_coord(action)
                
                # Execute move
                if self.engine.turn_state == 'normal':
                    self.engine.place_tile(q, r, z)
                elif self.engine.turn_state == 'recycling':
                    self.engine.remove_tile_for_recycling(q, r, z)
            else:
                # Random fallback if no policy or error
                pass

    def run(self):
        """The main game loop."""
        running = True
        while running:
            # --- Event Handling ---
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                if self.current_state == self.STATE_MENU:
                    for button in self.menu_buttons:
                        button.handle_event(event)

                elif self.current_state == self.STATE_HOST_LOBBY:
                    # Check if client connected
                    if self.network and self.network.connected:
                        self.start_game(self.MODE_NETWORK)
                        
                    # Back button?
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        if self.network:
                            self.network.close()
                        self.return_to_menu()

                elif self.current_state == self.STATE_CONNECT_MENU:
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            self.return_to_menu()
                        elif event.key == pygame.K_RETURN:
                            self.connect_to_server()
                        elif event.key == pygame.K_BACKSPACE:
                            if self.input_active == 'ip':
                                self.input_ip = self.input_ip[:-1]
                            elif self.input_active == 'port':
                                self.input_port = self.input_port[:-1]
                        elif event.key == pygame.K_TAB:
                             self.input_active = 'port' if self.input_active == 'ip' else 'ip'
                        else:
                            if self.input_active == 'ip':
                                self.input_ip += event.unicode
                            elif self.input_active == 'port':
                                if event.unicode.isdigit():
                                    self.input_port += event.unicode
                                    
                    if event.type == pygame.MOUSEBUTTONDOWN:
                        # Simple hit test for input boxes (hardcoded coords for now)
                        mx, my = event.pos
                        cx, cy = self.screen_width // 2, self.screen_height // 2
                        if cx - 100 <= mx <= cx + 100:
                            if cy - 50 <= my <= cy - 10:
                                self.input_active = 'ip'
                            elif cy + 10 <= my <= cy + 50:
                                self.input_active = 'port'
                            elif cy + 70 <= my <= cy + 120: # Connect Button area
                                self.connect_to_server()
                        else:
                            self.input_active = None
                        
                elif self.current_state == self.STATE_GAME_OVER:
                    for button in self.game_over_buttons:
                        button.handle_event(event)
                        
                elif self.current_state == self.STATE_GAME:
                    # Zooming
                    if event.type == pygame.MOUSEWHEEL:
                        if event.y > 0:
                            self.zoom_level = min(2.0, self.zoom_level + 0.1)
                        elif event.y < 0:
                            self.zoom_level = max(0.5, self.zoom_level - 0.1)
                    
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
                        
                        # Hover Logic (Only for Human turns)
                        is_human_turn = True
                        if self.game_mode == self.MODE_AIVAI:
                            is_human_turn = False
                        elif self.game_mode == self.MODE_PVAI and self.engine.current_player == 'red':
                            is_human_turn = False
                        elif self.game_mode == self.MODE_NETWORK:
                            # Host is Blue, Client is Red
                            if self.is_host and self.engine.current_player != 'blue':
                                is_human_turn = False
                            elif not self.is_host and self.engine.current_player != 'red':
                                is_human_turn = False
                            
                        if is_human_turn:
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
                                
                                if min_dist < (self.current_hex_size * 0.8)**2:
                                     self.hover_coord = closest_coord
                                else:
                                    self.hover_coord = None
                        else:
                            self.hover_coord = None

                    if event.type == pygame.MOUSEBUTTONDOWN and not self.engine.game_over:
                        if event.button == 1: # Left Click
                            # Check for Human Turn
                            is_human_turn = True
                            if self.game_mode == self.MODE_AIVAI:
                                is_human_turn = False
                            elif self.game_mode == self.MODE_PVAI and self.engine.current_player == 'red':
                                is_human_turn = False
                            elif self.game_mode == self.MODE_NETWORK:
                                if self.is_host and self.engine.current_player != 'blue':
                                    is_human_turn = False
                                elif not self.is_host and self.engine.current_player != 'red':
                                    is_human_turn = False
                            
                            if is_human_turn:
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
                                        if self.game_mode == self.MODE_NETWORK:
                                            self.send_move('KING_MOVE', clicked_move_target.q, clicked_move_target.r, clicked_move_target.z)
                                        self.selected_king_coord = None
                                        self.valid_king_moves = []
                                        continue

                                # Handle Recycling Removal
                                if self.engine.turn_state == 'recycling' and self.hover_coord in self.engine.valid_removals:
                                    # Record Data
                                    if self.game_mode == self.MODE_PVAI:
                                        obs = self.engine.get_observation_tensor()
                                        mask = self.engine.get_action_mask()
                                        action = self.engine.coord_to_action(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                                        self.human_data.append({"obs": obs, "mask": mask, "action": action})

                                    self.engine.remove_tile_for_recycling(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                                    if self.game_mode == self.MODE_NETWORK:
                                        self.send_move('RECYCLE', self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                                    self.hover_coord = None
                                    continue

                                # Handle Tile Placement
                                if self.engine.turn_state == 'normal' and self.hover_coord:
                                    # Record Data
                                    if self.game_mode == self.MODE_PVAI:
                                        obs = self.engine.get_observation_tensor()
                                        mask = self.engine.get_action_mask()
                                        action = self.engine.coord_to_action(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                                        self.human_data.append({"obs": obs, "mask": mask, "action": action})

                                    self.engine.place_tile(self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                                    if self.game_mode == self.MODE_NETWORK:
                                        self.send_move('MOVE', self.hover_coord.q, self.hover_coord.r, self.hover_coord.z)
                                    self.hover_coord = None
                            
            # --- Logic & Rendering ---
            if self.current_state == self.STATE_MENU:
                self.draw_menu()
            
            elif self.current_state == self.STATE_HOST_LOBBY:
                self.screen.fill(self.BG_COLOR)
                title = self.title_font.render("Waiting for Player...", True, self.TEXT_COLOR)
                self.screen.blit(title, title.get_rect(center=(self.screen_width//2, 150)))
                
                info_local = self.ui_font.render(f"Local IP: {self.network_ip}   Port: {self.network_port}", True, self.TEXT_COLOR)
                self.screen.blit(info_local, info_local.get_rect(center=(self.screen_width//2, 250)))
                
                info_public = self.ui_font.render(f"Public IP: {self.network_public_ip}", True, self.TEXT_COLOR)
                self.screen.blit(info_public, info_public.get_rect(center=(self.screen_width//2, 300)))
                
                info_upnp = self.ui_font.render(f"UPnP Status: {self.network_upnp}", True, (50, 150, 50) if self.network_upnp == "Success" else (200, 50, 50))
                self.screen.blit(info_upnp, info_upnp.get_rect(center=(self.screen_width//2, 350)))
                
                hint = self.ui_font.render("Press ESC to Cancel", True, (150, 150, 150))
                self.screen.blit(hint, hint.get_rect(center=(self.screen_width//2, 500)))
                
            elif self.current_state == self.STATE_CONNECT_MENU:
                self.screen.fill(self.BG_COLOR)
                title = self.title_font.render("Connect to Game", True, self.TEXT_COLOR)
                self.screen.blit(title, title.get_rect(center=(self.screen_width//2, 150)))
                
                cx, cy = self.screen_width // 2, self.screen_height // 2
                
                # IP Input
                ip_color = self.HIGHLIGHT_MOVE_COLOR if self.input_active == 'ip' else (255, 255, 255)
                pygame.draw.rect(self.screen, ip_color, (cx - 100, cy - 50, 200, 40))
                pygame.draw.rect(self.screen, self.EDGE_COLOR, (cx - 100, cy - 50, 200, 40), 2)
                ip_surf = self.ui_font.render(self.input_ip, True, self.TEXT_COLOR)
                self.screen.blit(ip_surf, (cx - 90, cy - 45))
                self.screen.blit(self.ui_font.render("IP:", True, self.TEXT_COLOR), (cx - 150, cy - 45))
                
                # Port Input
                port_color = self.HIGHLIGHT_MOVE_COLOR if self.input_active == 'port' else (255, 255, 255)
                pygame.draw.rect(self.screen, port_color, (cx - 100, cy + 10, 200, 40))
                pygame.draw.rect(self.screen, self.EDGE_COLOR, (cx - 100, cy + 10, 200, 40), 2)
                port_surf = self.ui_font.render(self.input_port, True, self.TEXT_COLOR)
                self.screen.blit(port_surf, (cx - 90, cy + 15))
                self.screen.blit(self.ui_font.render("Port:", True, self.TEXT_COLOR), (cx - 160, cy + 15))
                
                # Connect Button
                pygame.draw.rect(self.screen, self.BLUE_TILE_COLOR, (cx - 100, cy + 70, 200, 50), border_radius=10)
                pygame.draw.rect(self.screen, self.EDGE_COLOR, (cx - 100, cy + 70, 200, 50), 2, border_radius=10)
                btn_text = self.button_font.render("Connect", True, self.TEXT_COLOR)
                self.screen.blit(btn_text, btn_text.get_rect(center=(cx, cy + 95)))
                
            elif self.current_state == self.STATE_GAME:
                if self.game_mode == self.MODE_NETWORK:
                    self.handle_network_update()
                self.update_ai()
                self.render()
                
                if self.engine.game_over:
                    # Small delay before showing game over screen?
                    # pygame.time.wait(1000) 
                    self.current_state = self.STATE_GAME_OVER
                    
            elif self.current_state == self.STATE_GAME_OVER:
                self.render() # Draw game in background
                self.draw_game_over()

            self.clock.tick(60)
            pygame.display.flip()

        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    gui = HexGameGUI()
    gui.run()
