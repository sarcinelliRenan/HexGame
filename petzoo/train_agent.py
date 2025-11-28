import os
import torch
import numpy as np
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tianshou.data import Collector, VectorReplayBuffer, Batch
from tianshou.env import DummyVectorEnv, PettingZooEnv
from tianshou.policy import DQNPolicy, MultiAgentPolicyManager, RandomPolicy
from tianshou.trainer import offpolicy_trainer
from tianshou.utils.net.common import Net
from hex_zoo_env import HexGameEnv

def get_env():
    return PettingZooEnv(HexGameEnv())

class MaskedDQN(torch.nn.Module):
    def __init__(self, state_shape, action_shape, device="cpu", hidden_sizes=[1024, 1024, 1024, 1024]):
        super().__init__()
        self.device = device
        self.net = Net(
            state_shape=state_shape,
            action_shape=action_shape,
            hidden_sizes=hidden_sizes,
            device=device,
        )
    
    def forward(self, obs, state=None, info={}):
        if not isinstance(obs, torch.Tensor):
            # Assume obs is a Batch or Dict
            if hasattr(obs, 'observation'):
                x = obs.observation
                mask = obs.action_mask
            elif hasattr(obs, 'obs'):
                x = obs.obs
                mask = obs.mask if hasattr(obs, 'mask') else None
            elif isinstance(obs, dict):
                if 'observation' in obs:
                    x = obs['observation']
                    mask = obs['action_mask']
                elif 'obs' in obs:
                    x = obs['obs']
                    mask = obs['mask'] if 'mask' in obs else None
                else:
                        x = obs
                        mask = None
            else:
                x = obs
                mask = None
        else:
            x = obs
            mask = None

        x = torch.as_tensor(x, device=self.device, dtype=torch.float32)
        logits, state = self.net(x, state, info)
        
        if mask is not None:
            mask = torch.as_tensor(mask, device=self.device, dtype=torch.bool)
            logits[~mask] = -1e9
            
        return logits, state

class MaskedRandomPolicy(RandomPolicy):
    def forward(self, batch, state=None, **kwargs):
        mask = None
        if hasattr(batch.obs, 'action_mask'):
            mask = batch.obs.action_mask
        elif hasattr(batch.obs, 'mask'):
            mask = batch.obs.mask
        elif isinstance(batch.obs, dict) and 'action_mask' in batch.obs:
            mask = batch.obs['action_mask']
        elif isinstance(batch.obs, dict) and 'mask' in batch.obs:
            mask = batch.obs['mask']
        else:
            # print("DEBUG: Could not find action_mask in batch.obs!")
            # Fallback might be risky, but let's assume valid if no mask found (shouldn't happen in our env)
            pass

        if mask is not None:
            logits = np.random.rand(*mask.shape)
            logits[~mask] = -np.inf
            act = logits.argmax(axis=-1)
            return Batch(act=act, state=state)
        else:
            return super().forward(batch, state, **kwargs)

def get_agents(env, mode="self_play"):
    # Observation shape is now a Dict with 'observation' and 'action_mask'
    # We need to extract the shape of the 'observation' part for the Net
    state_shape = env.observation_space['observation'].shape
    action_shape = env.action_space.shape or env.action_space.n
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if torch.cuda.is_available():
        print("Using GPU")
    else:
        print("Using CPU")

    net = MaskedDQN(
        state_shape=state_shape,
        action_shape=action_shape,
        device=device,
    ).to(device)
    
    optim = torch.optim.Adam(net.parameters(), lr=1e-4)
    
    policy = DQNPolicy(
        model=net,
        optim=optim,
        discount_factor=0.9,
        estimation_step=3,
        target_update_freq=320,
    )
    
    if mode == "vs_random":
        random_policy = MaskedRandomPolicy(action_space=env.action_space)
        agents = MultiAgentPolicyManager([policy, random_policy], env)
        return agents, policy
        
    else:
        # Self-play
        agents = MultiAgentPolicyManager([policy, policy], env)
        return agents, policy

def train():
    env = get_env()
    # Train Agent 0 (DQN) vs Agent 1 (Random)
    agents, policy = get_agents(env, mode="vs_random")
    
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
        max_epoch=1024,
        step_per_epoch=1000,
        step_per_collect=10,
        episode_per_test=10,
        batch_size=1024,
        train_fn=lambda epoch, env_step: policy.set_eps(0.1),
        test_fn=lambda epoch, env_step: policy.set_eps(0.05),
        stop_fn=lambda mean_rewards: mean_rewards >= 0.8, # Stop if win rate is high?
    )
    
    print(f"Training finished! Result: {result}")
    
    # Save model
    torch.save(policy.state_dict(), "hex_policy.pth")

if __name__ == "__main__":
    try:
        train()
    except Exception as e:
        import traceback
        with open("error.log", "w") as f:
            f.write(traceback.format_exc())
        print("An error occurred. Check error.log")
        raise e
