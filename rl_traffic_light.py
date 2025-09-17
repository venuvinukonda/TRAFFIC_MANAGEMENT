"""
Reinforcement Learning for Traffic Light Optimization
"""
import gym
import numpy as np
from stable_baselines3 import PPO

class TrafficEnv(gym.Env):
    def __init__(self):
        super().__init__()
        self.action_space = gym.spaces.Discrete(3)  # 0: Red, 1: Yellow, 2: Green
        self.observation_space = gym.spaces.Box(
            low=0, high=100, shape=(4,), dtype=np.float32
        )  # [vehicle_count_ns, vehicle_count_ew, wait_time_ns, wait_time_ew]
        self.state = np.zeros(4, dtype=np.float32)
        self.time_step = 0
        self.max_steps = 1000
        self.yellow_time = 3  # Duration of yellow light
        self.min_green_time = 10  # Minimum green light duration
        self.current_phase_duration = 0
        
    def reset(self):
        self.state = np.zeros(4, dtype=np.float32)
        self.time_step = 0
        self.current_phase_duration = 0
        return self.state
        
    def step(self, action):
        self.time_step += 1
        self.current_phase_duration += 1
        
        # Implement realistic traffic flow dynamics
        # Simulate vehicles arriving and leaving
        for i in [0, 1]:  # For both north-south and east-west
            # Add new vehicles with some probability
            if np.random.random() < 0.3:  # 30% chance of new vehicle
                self.state[i] = min(self.state[i] + 1, 100)
            
            # Remove vehicles if light is green (action == 2)
            if action == 2:  # Green light
                if self.current_phase_duration >= self.yellow_time:
                    vehicles_leaving = min(3, self.state[i])  # Max 3 vehicles can leave per step
                    self.state[i] = max(0, self.state[i] - vehicles_leaving)
        
        # Update waiting times
        self.state[2:] += self.state[:2] * 0.1  # Waiting time increases based on queue length
        
        # Calculate reward
        total_waiting_time = np.sum(self.state[2:])
        total_vehicles = np.sum(self.state[:2])
        reward = -(total_waiting_time + 0.5 * total_vehicles)  # Penalize both waiting time and queue length
        
        # Handle yellow light timing
        if action == 1:  # Yellow light
            reward -= 10  # Penalize unnecessary yellow light usage
        
        # Enforce minimum green time
        if self.current_phase_duration < self.min_green_time and action != 2:
            reward -= 50  # Heavy penalty for changing too quickly
        
        # Check if episode is done
        done = self.time_step >= self.max_steps
        
        info = {
            'vehicles_ns': self.state[0],
            'vehicles_ew': self.state[1],
            'wait_time_ns': self.state[2],
            'wait_time_ew': self.state[3]
        }
        
        return self.state, reward, done, info

def train_rl_model():
    """
    Train the RL model with custom parameters for traffic control
    """
    env = TrafficEnv()
    
    # Create PPO model with custom parameters
    model = PPO(
        'MlpPolicy',
        env,
        verbose=1,
        learning_rate=0.0003,
        n_steps=2048,
        batch_size=64,
        n_epochs=10,
        gamma=0.99,
        gae_lambda=0.95,
        clip_range=0.2,
        ent_coef=0.01,  # Encourage exploration
        policy_kwargs=dict(
            net_arch=[dict(pi=[64, 64], vf=[64, 64])]  # Separate policy and value networks
        )
    )
    
    # Train the model
    total_timesteps = 100000  # Increased training time for better performance
    model.learn(total_timesteps=total_timesteps)
    
    # Save the trained model
    model.save('traffic_rl_model')
    return model

def get_model_action(model, observation):
    """
    Get action from trained model for current traffic state
    """
    action, _ = model.predict(observation, deterministic=True)
    return int(action)

if __name__ == "__main__":
    train_rl_model()
