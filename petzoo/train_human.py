import os
import pickle
import torch
import numpy as np
import sys
from tianshou.data import Batch
from tianshou.policy import ImitationPolicy
from torch.utils.tensorboard import SummaryWriter

# Add parent directory to path to import game modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from petzoo.train_agent import MaskedDQN, get_agents
from petzoo.hex_zoo_env import HexGameEnv
from tianshou.env import PettingZooEnv

def load_human_data(data_dir="human_data"):
    if not os.path.exists(data_dir):
        print(f"Data directory {data_dir} not found.")
        return []
    
    all_data = []
    files = [f for f in os.listdir(data_dir) if f.endswith(".pkl")]
    if not files:
        print("No replay files found.")
        return []
        
    print(f"Found {len(files)} replay files.")
    for f in files:
        path = os.path.join(data_dir, f)
        try:
            with open(path, "rb") as f_obj:
                data = pickle.load(f_obj)
                all_data.extend(data)
                print(f"Loaded {len(data)} samples from {f}")
        except Exception as e:
            print(f"Error loading {f}: {e}")
            
    return all_data

def train_human():
    # 1. Load Data
    raw_data = load_human_data()
    if not raw_data:
        print("No training data available.")
        return

    print(f"Total samples: {len(raw_data)}")
    
    # 2. Prepare Batch
    # raw_data is list of {"obs": np.array, "mask": np.array, "action": int}
    # We need to convert this to Tianshou Batch
    # MaskedDQN expects batch.obs to have .observation and .action_mask (if using Dict)
    # OR if we manually construct it:
    
    # Let's look at how MaskedDQN is implemented in train_agent.py
    # It accesses `batch.obs['observation']` and `batch.obs['action_mask']` 
    # OR `batch.obs.observation` if it's a Batch object.
    
    obs_list = []
    mask_list = []
    act_list = []
    
    for item in raw_data:
        obs_list.append(item["obs"])
        mask_list.append(item["mask"])
        act_list.append(item["action"])
        
    obs_np = np.array(obs_list)
    mask_np = np.array(mask_list)
    act_np = np.array(act_list)
    
    # Create Batch
    # We structure it so batch.obs is a Batch containing observation and action_mask
    batch_obs = Batch(observation=obs_np, action_mask=mask_np)
    train_batch = Batch(obs=batch_obs, act=act_np)
    
    # 3. Setup Agent
    # We use a dummy env to get shapes
    env = PettingZooEnv(HexGameEnv())
    
    # We can reuse get_agents but we need to swap the policy for ImitationPolicy
    # get_agents returns (agents, policy) where policy is DQNPolicy
    # We want the underlying net.
    
    # Let's manually setup MaskedDQN and ImitationPolicy
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using {device}")
    
    # Define Net
    net = MaskedDQN(
        state_shape=env.observation_space['observation'].shape, # Fixed access to Dict space
        action_shape=env.action_space.shape,
        device=device,
        hidden_sizes=[1024, 1024, 1024, 1024] # Match train_agent.py
    ).to(device)
    
    optim = torch.optim.Adam(net.parameters(), lr=1e-4)
    
    # Load existing weights if available
    model_path = os.path.join(os.path.dirname(__file__), "hex_policy.pth")
    if os.path.exists(model_path):
        print(f"Loading existing weights from {model_path}")
        # Note: We are loading into the NET, not the POLICY. 
        # DQNPolicy state_dict structure might differ from Net state_dict?
        # Usually DQNPolicy.load_state_dict loads the model into policy.model
        # So if we load net directly, it should be fine.
        # BUT wait, hex_policy.pth was saved from policy.state_dict().
        # So it contains "model.encoder..." keys.
        
        # Let's try to load it into a DQNPolicy first to handle keys, then extract net?
        # Or just use ImitationPolicy with the net and try to load.
        
        # Actually, ImitationPolicy also has a .model attribute.
        # If we wrap net in ImitationPolicy, we can try loading.
        pass

    policy = ImitationPolicy(net, optim, action_space=env.action_space)
    
    if os.path.exists(model_path):
        try:
            policy.load_state_dict(torch.load(model_path))
            print("Weights loaded successfully.")
        except Exception as e:
            print(f"Warning: Could not load existing weights directly: {e}")
            print("Starting with fresh/partial weights.")

    # 4. Train Loop
    print("Starting training...")
    policy.train()
    
    epochs = 10
    batch_size = 32
    
    for epoch in range(epochs):
        # Shuffle
        indices = np.random.permutation(len(train_batch))
        losses = []
        
        for i in range(0, len(train_batch), batch_size):
            batch_indices = indices[i:i+batch_size]
            minibatch = train_batch[batch_indices]
            
            # Tianshou's learn method returns a dict
            result = policy.learn(minibatch)
            losses.append(result["loss"])
            
        avg_loss = np.mean(losses)
        print(f"Epoch {epoch+1}/{epochs}, Loss: {avg_loss:.4f}")
        
    # 5. Save
    print(f"Saving policy to {model_path}")
    torch.save(policy.state_dict(), model_path)
    print("Done!")

if __name__ == "__main__":
    train_human()
