import os
import torch
import numpy as np
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tianshou.data import Collector, VectorReplayBuffer
from tianshou.env import DummyVectorEnv, PettingZooEnv
from tianshou.policy import DQNPolicy, MultiAgentPolicyManager, RandomPolicy
from tianshou.trainer import offpolicy_trainer
from tianshou.utils.net.common import Net
from hex_zoo_env import HexGameEnv

def get_env():
    return PettingZooEnv(HexGameEnv())

def get_agents(env):
    # Model architecture
    # Observation shape: (11, 11, 5, 3) -> Flattened or CNN?
    # Tianshou Net usually takes flat input unless we specify CNN.
    # Let's flatten for simplicity first: 11*11*5*3 = 1815 inputs.
    # Action space: 605.
    
    state_shape = env.observation_space.shape
    action_shape = env.action_space.shape or env.action_space.n
    
    if torch.cuda.is_available():
        print("Using GPU")
    else:
        print("Using CPU")
    # Define Network
    net = Net(
        state_shape=state_shape,
        action_shape=action_shape,
        hidden_sizes=[1024, 1024, 1024],
        device="cuda" if torch.cuda.is_available() else "cpu",
    ).to("cuda" if torch.cuda.is_available() else "cpu")
    
    optim = torch.optim.Adam(net.parameters(), lr=1e-4)
    
    policy = DQNPolicy(
        model=net,
        optim=optim,
        discount_factor=0.9,
        estimation_step=3,
        target_update_freq=320,
    )
    
    # We can use the same policy for both agents (self-play with shared weights)
    # or separate policies. Shared weights is faster for convergence in symmetric games.
    # But this game is slightly asymmetric (Blue moves first).
    # Let's try shared policy first.
    
    agents = MultiAgentPolicyManager([policy, policy], env)
    return agents, policy

def train():
    env = get_env()
    agents, policy = get_agents(env)
    
    # Collectors
    train_collector = Collector(
        agents,
        DummyVectorEnv([get_env for _ in range(10)]),
        VectorReplayBuffer(20000, 10),
        exploration_noise=True
    )
    
    test_collector = Collector(
        agents,
        DummyVectorEnv([get_env for _ in range(5)]),
        exploration_noise=True # Epsilon greedy
    )
    
    # Training Loop
    result = offpolicy_trainer(
        policy=agents,
        train_collector=train_collector,
        test_collector=test_collector,
        max_epoch=128,
        step_per_epoch=1000,
        step_per_collect=10,
        episode_per_test=10,
        batch_size=128,
        train_fn=lambda epoch, env_step: policy.set_eps(0.1),
        test_fn=lambda epoch, env_step: policy.set_eps(0.05),
        stop_fn=lambda mean_rewards: mean_rewards >= 0.8, # Stop if win rate is high?
    )
    
    print(f"Training finished! Result: {result}")
    
    # Save model
    torch.save(policy.state_dict(), "hex_policy.pth")

if __name__ == "__main__":
    train()
