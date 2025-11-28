import pygame
import torch
import time
import sys
import os
import numpy as np

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tianshou.data import Batch
from tianshou.env import PettingZooEnv
from hex_zoo_env import HexGameEnv
from game import HexGameGUI
from train_agent import get_agents

def watch():
    print("Initializing Environment...")
    # 1. Setup Environment
    # Raw env for stepping
    env = HexGameEnv(render_mode="human")
    env.reset()
    
    # 2. Setup GUI
    print("Initializing GUI...")
    # We use the engine from the environment so they share state
    gui = HexGameGUI(env._engine)
    
    # 3. Load Policy
    print("Loading Policy...")
    # We need to create the agents/policy structure first
    # We use a dummy wrapped env for initialization to match train_agent expectation
    dummy_env = PettingZooEnv(HexGameEnv())
    agents, policy = get_agents(dummy_env)
    
    # Load weights
    try:
        # Check if model is in current dir or parent
        model_path = "hex_policy.pth"
        if not os.path.exists(model_path):
            # Try parent
            model_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hex_policy.pth")
            
        policy.load_state_dict(torch.load(model_path))
        print(f"Loaded trained policy from {model_path}.")
    except FileNotFoundError:
        print("No policy found, using random weights.")
    except Exception as e:
        print(f"Error loading policy: {e}")
        print("Using random weights.")
    
    policy.eval()
    
    # 4. Game Loop
    print("Starting Game Loop...")
    running = True
    while running:
        # Handle Pygame Events (Quit)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                pygame.quit()
                sys.exit()
        
        # Get current agent
        agent_id = env.agent_selection
        # print(f"Turn: {agent_id}")
        
        # Observe
        obs_dict = env.observe(agent_id)
        
        # Select Action
        # Tianshou policy expects a Batch or numpy array
        # obs_dict is a dict with 'observation' and 'action_mask'
        # We need to wrap it in a Batch
        batch = Batch(obs=[obs_dict], info={})
        result = policy(batch)
        action = result.act[0]
        
        # Execute Action
        # With MaskedDQN, the policy should already pick a valid action.
        # But we can double check or just execute.
        # If the mask worked, action should be valid.
        
        # We can still check for debugging
        mask = env._engine.get_action_mask()
        if not mask[action]:
            print(f"Agent {agent_id} picked invalid action {action} despite masking! This shouldn't happen.")
            # Pick random valid action as fallback
            valid_indices = np.where(mask)[0]
            if len(valid_indices) > 0:
                action = np.random.choice(valid_indices)
            else:
                print("No valid actions available!")
                pass

        # We need to check if the game is done for this agent
        if env.terminations[agent_id] or env.truncations[agent_id]:
            env.step(None)
        else:
            env.step(action)
        
        # Render
        gui.render()
        
        # Delay for visibility
        time.sleep(0.2)
        
        # Check if all done
        if all(env.terminations.values()):
            print("Game Over!")
            time.sleep(2)
            env.reset()
            # Reset GUI engine reference
            gui.engine = env._engine

if __name__ == "__main__":
    try:
        watch()
    except Exception as e:
        print(f"Critical Error: {e}")
        import traceback
        traceback.print_exc()
        input("Press Enter to exit...")
