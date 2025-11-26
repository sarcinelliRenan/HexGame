import functools
import numpy as np
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gymnasium.spaces import Discrete, Box
from pettingzoo import AECEnv
from pettingzoo.utils.agent_selector import agent_selector
from pettingzoo.utils import wrappers
from game_engine import GameEngine
from board import Board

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
        return Box(low=0, high=1, shape=(self.grid_size, self.grid_size, self.max_height, 3), dtype=np.float32)

    @functools.lru_cache(maxsize=None)
    def action_space(self, agent):
        return Discrete(self.total_actions)

    def render(self):
        if self.render_mode == "human":
            # We could hook into the pygame GUI here if we wanted visualization during training
            pass

    def observe(self, agent):
        return self._engine.get_observation_tensor()

    def close(self):
        pass

    def reset(self, seed=None, options=None):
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
        self._agent_selector = agent_selector(self.agents)
        self.agent_selection = self._agent_selector.next()

    def step(self, action):
        if (
            self.terminations[self.agent_selection]
            or self.truncations[self.agent_selection]
        ):
            self._was_dead_step(action)
            return

        agent = self.agent_selection
        
        # Convert action to coord
        q, r, z = self._engine.action_to_coord(action)
        
        # Execute action in engine
        valid = False
        try:
            if self._engine.turn_state == 'normal':
                valid, _ = self._engine.place_tile(q, r, z)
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
                self.rewards["player_0"] = 1
                self.rewards["player_1"] = -1
            else:
                self.rewards["player_0"] = -1
                self.rewards["player_1"] = 1
            
            self.terminations = {a: True for a in self.agents}
        else:
            # Small reward for staying alive? Or zero sum?
            # Zero sum is usually best for self-play.
            pass

        # Switch agent
        self.agent_selection = self._agent_selector.next()
        self._accumulate_rewards()
