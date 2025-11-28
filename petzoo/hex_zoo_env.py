import functools
import numpy as np
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gymnasium.spaces import Discrete, Box, Dict
from pettingzoo import AECEnv
from pettingzoo.utils.agent_selector import AgentSelector
from pettingzoo.utils import wrappers
from game_engine import GameEngine
from board import Board, Point3D

class HexGameEnv(AECEnv):
    """
    The HexGame environment for PettingZoo.
    """
    metadata = {"render_modes": ["human"], "name": "hex_game_v0"}

    def __init__(self, render_mode=None):
        self.possible_agents = ["player_0", "player_1"] # 0: Blue, 1: Red
        self.agent_name_mapping = dict(zip(self.possible_agents, list(range(len(self.possible_agents)))))
        self.render_mode = render_mode
        
        # Grid settings matching GameEngine
        self.grid_radius = 5
        self.grid_size = 11
        self.max_height = 5
        self.total_actions = self.grid_size * self.grid_size * self.max_height
        
        self._engine = None

    @functools.lru_cache(maxsize=None)
    def observation_space(self, agent):
        # 11x11x5 grid with 3 features (Blue, Red, King)
        return Dict({
            "observation": Box(low=0, high=1, shape=(self.grid_size, self.grid_size, self.max_height, 3), dtype=np.float32),
            "action_mask": Box(low=0, high=1, shape=(self.total_actions,), dtype=bool)
        })

    @functools.lru_cache(maxsize=None)
    def action_space(self, agent):
        return Discrete(self.total_actions)

    def render(self):
        if self.render_mode == "human":
            # We could hook into the pygame GUI here if we wanted visualization during training
            pass

    def observe(self, agent):
        return {
            "observation": self._engine.get_observation_tensor(),
            "action_mask": self._engine.get_action_mask()
        }

    def close(self):
        pass



    def step(self, action):
        if (
            self.terminations[self.agent_selection]
            or self.truncations[self.agent_selection]
        ):
            self._was_dead_step(action)
            return

        agent = self.agent_selection
        current_color = 'blue' if agent == "player_0" else 'red'
        
        # Convert action to coord
        q, r, z = self._engine.action_to_coord(action)
        
        # Execute action in engine
        valid = False
        try:
            if self._engine.turn_state == 'normal':
                valid, removed_tiles = self._engine.place_tile(q, r, z)
                
                # Reward for locking enemy pieces
                if valid and z > 0:
                    supporters = self._engine.board.get_supporting_coords(q, r, z)
                    locked_enemies = 0
                    for coord in supporters:
                        if coord in self._engine.board.tiles:
                            tile = self._engine.board.tiles[coord]
                            if tile.color != current_color:
                                locked_enemies += 1
                    
                    if locked_enemies > 0:
                        reward = locked_enemies * 0.002
                        self.rewards[agent] += reward
                        # print(f"DEBUG: Agent {agent} locked {locked_enemies} enemies. Reward: {reward}")

                # Reward for overwhelming (capturing) enemy tiles
                if valid and removed_tiles:
                    captured_enemies = 0
                    for tile in removed_tiles:
                        if tile.color != current_color:
                            captured_enemies += 1
                    
                    if captured_enemies > 0:
                        reward = captured_enemies * 0.005
                        self.rewards[agent] += reward
                        # print(f"DEBUG: Agent {agent} captured {captured_enemies} enemies. Reward: {reward}")

            elif self._engine.turn_state == 'recycling':
                removed = self._engine.remove_tile_for_recycling(q, r, z)
                valid = len(removed) > 0
        except ValueError:
            valid = False
            
        if not valid:
            # Invalid move punishment
            self.rewards[agent] = -100
            self.terminations = {a: True for a in self.agents}
            self._cumulative_rewards[agent] = 0
            self._accumulate_rewards()
            return

        # Check for game over
        if self._engine.game_over:
            winner = self._engine.winner
            if winner == 'blue':
                self.rewards["player_0"] += 1
                self.rewards["player_1"] -= 1
            else:
                self.rewards["player_0"] -= 1
                self.rewards["player_1"] += 1
            
            self.terminations = {a: True for a in self.agents}
        else:
            # Small reward for staying alive? Or zero sum?
            # Zero sum is usually best for self-play.
            pass

        # Step penalty to discourage stalling/looping
        self.rewards[agent] -= 0.01

        # Switch agent
        self.agent_selection = self._agent_selector.next()
        self._accumulate_rewards()
        self.steps += 1
        
        if self.steps % 100 == 0:
            print(f"Step {self.steps} in current game.")
            
        # Check for truncation (max steps)
        if self.steps >= self.max_steps:
            print(f"Game truncated at step {self.steps}")
            self.truncations = {a: True for a in self.agents}
            # Optional: negative reward for stalling?
            # self.rewards = {a: -1 for a in self.agents} 
            # self._accumulate_rewards()
            return

    def reset(self, seed=None, options=None):
        self.steps = 0
        self.max_steps = 5000 # Hard limit to prevent infinite loops
        self.agents = self.possible_agents[:]
        self.rewards = {agent: 0 for agent in self.agents}
        self._cumulative_rewards = {agent: 0 for agent in self.agents}
        self.terminations = {agent: False for agent in self.agents}
        self.truncations = {agent: False for agent in self.agents}
        self.infos = {agent: {} for agent in self.agents}
        
        # Initialize Game Engine
        board = Board()
        board.setup_initial_board()
        self._engine = GameEngine(board)
        
        # Blue starts
        self._agent_selector = AgentSelector(self.agents)
        self.agent_selection = self._agent_selector.next()

