#!/usr/bin/env python3
"""A45: PPO-Kern (eigener Snapshot, an rl_trader/train_rl.py angelehnt)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import torch
import torch.nn as nn
from torch.distributions import Categorical


class ActorCritic(nn.Module):
    def __init__(self, obs_dim: int, n_actions: int = 4, hidden: int = 64):
        super().__init__()
        self.trunk = nn.Sequential(
            nn.Linear(obs_dim, hidden), nn.Tanh(),
            nn.Linear(hidden, hidden), nn.Tanh(),
        )
        self.actor = nn.Linear(hidden, n_actions)
        self.critic = nn.Linear(hidden, 1)
        for m in (self.actor, self.critic):
            nn.init.orthogonal_(m.weight, gain=0.01 if m is self.actor else 1.0)
            nn.init.zeros_(m.bias)

    def forward(self, x: torch.Tensor):
        h = self.trunk(x)
        return self.actor(h), self.critic(h).squeeze(-1)


@dataclass
class PPOConfig:
    lr: float = 3e-4
    gamma: float = 0.99
    gae_lambda: float = 0.95
    clip: float = 0.2
    ent_coef: float = 0.01
    vf_coef: float = 0.5
    max_grad_norm: float = 0.5
    ppo_epochs: int = 4
    batch_size: int = 256
    target_kl: float = 0.03


class PPOAgent:
    def __init__(self, obs_dim: int, n_actions: int = 4,
                 cfg: PPOConfig = PPOConfig(), device: str = "cpu", seed: int = 0):
        torch.manual_seed(seed)
        self.cfg = cfg
        self.device = torch.device(device)
        self.model = ActorCritic(obs_dim, n_actions).to(self.device)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=cfg.lr, eps=1e-5)

    def act(self, obs: np.ndarray):
        x = torch.as_tensor(obs, dtype=torch.float32, device=self.device)
        with torch.no_grad():
            logits, value = self.model(x)
            dist = Categorical(logits=logits)
            action = dist.sample()
            logp = dist.log_prob(action)
        return action.cpu().numpy(), logp.cpu().numpy(), value.cpu().numpy()

    def value_only(self, obs: np.ndarray) -> np.ndarray:
        x = torch.as_tensor(obs, dtype=torch.float32, device=self.device)
        with torch.no_grad():
            _, value = self.model(x)
        return value.cpu().numpy()

    def greedy_action(self, obs: np.ndarray) -> np.ndarray:
        x = torch.as_tensor(obs, dtype=torch.float32, device=self.device)
        with torch.no_grad():
            logits, _ = self.model(x)
        return logits.argmax(dim=-1).cpu().numpy()

    def update(self, obs, actions, old_logp, rewards, dones, values) -> Dict[str, float]:
        cfg = self.cfg
        T, N = rewards.shape
        adv = np.zeros((T, N), dtype=np.float32)
        last = np.zeros(N, dtype=np.float32)
        for t in reversed(range(T)):
            next_val = values[t + 1]
            nonterminal = 1.0 - dones[t]
            delta = rewards[t] + cfg.gamma * next_val * nonterminal - values[t]
            last = delta + cfg.gamma * cfg.gae_lambda * nonterminal * last
            adv[t] = last
        returns = adv + values[:-1]
        b_obs = torch.as_tensor(obs.reshape(T * N, -1), dtype=torch.float32, device=self.device)
        b_actions = torch.as_tensor(actions.reshape(-1), dtype=torch.long, device=self.device)
        b_old_logp = torch.as_tensor(old_logp.reshape(-1), dtype=torch.float32, device=self.device)
        b_adv = torch.as_tensor(adv.reshape(-1), dtype=torch.float32, device=self.device)
        b_returns = torch.as_tensor(returns.reshape(-1), dtype=torch.float32, device=self.device)
        b_adv = (b_adv - b_adv.mean()) / (b_adv.std() + 1e-8)
        n = b_obs.shape[0]
        idx = np.arange(n)
        stats = {"policy_loss": 0.0, "value_loss": 0.0, "entropy": 0.0, "updates": 0}
        stop = False
        for _ in range(cfg.ppo_epochs):
            np.random.shuffle(idx)
            for start in range(0, n, cfg.batch_size):
                mb = idx[start:start + cfg.batch_size]
                logits, value = self.model(b_obs[mb])
                dist = Categorical(logits=logits)
                logp = dist.log_prob(b_actions[mb])
                entropy = dist.entropy().mean()
                ratio = torch.exp(logp - b_old_logp[mb])
                adv_mb = b_adv[mb]
                p_loss1 = -adv_mb * ratio
                p_loss2 = -adv_mb * torch.clamp(ratio, 1 - cfg.clip, 1 + cfg.clip)
                policy_loss = torch.max(p_loss1, p_loss2).mean()
                value_loss = 0.5 * ((value - b_returns[mb]) ** 2).mean()
                loss = policy_loss + cfg.vf_coef * value_loss - cfg.ent_coef * entropy
                self.optimizer.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(self.model.parameters(), cfg.max_grad_norm)
                self.optimizer.step()
                with torch.no_grad():
                    approx_kl = ((ratio - 1.0) - (logp - b_old_logp[mb])).mean().item()
                stats["policy_loss"] += float(policy_loss.item())
                stats["value_loss"] += float(value_loss.item())
                stats["entropy"] += float(entropy.item())
                stats["updates"] += 1
                if cfg.target_kl and approx_kl > 1.5 * cfg.target_kl:
                    stop = True
                    break
            if stop:
                break
        for k in ("policy_loss", "value_loss", "entropy"):
            stats[k] /= max(stats["updates"], 1)
        return stats


def collect_rollout(envs, agent: PPOAgent, rollout: int, obs: np.ndarray):
    N = len(envs)
    obs_list: List[np.ndarray] = []
    act_list: List[np.ndarray] = []
    logp_list: List[np.ndarray] = []
    rew_list: List[np.ndarray] = []
    done_list: List[np.ndarray] = []
    val_list: List[np.ndarray] = []
    episode_returns: List[float] = []
    episode_trades: List[int] = []
    for _ in range(rollout):
        actions, logp, values = agent.act(obs)
        next_obs = np.zeros_like(obs)
        rewards = np.zeros(N, dtype=np.float32)
        dones = np.zeros(N, dtype=np.float32)
        for i, env in enumerate(envs):
            o, r, d, _trunc, info = env.step(int(actions[i]))
            rewards[i] = r
            dones[i] = float(d)
            if d:
                episode_returns.append(float(info["net_return"]))
                episode_trades.append(int(info["trade_count"]))
                o, _ = env.reset()
            next_obs[i] = o
        obs_list.append(obs)
        act_list.append(actions)
        logp_list.append(logp)
        rew_list.append(rewards)
        done_list.append(dones)
        val_list.append(values)
        obs = next_obs
    last_values = agent.value_only(obs)
    vals = np.stack(val_list + [last_values], axis=0)
    rollout_data = {
        "obs": np.stack(obs_list),
        "actions": np.stack(act_list),
        "logp": np.stack(logp_list),
        "rewards": np.stack(rew_list),
        "dones": np.stack(done_list),
        "values": vals,
    }
    episodes = {
        "returns": episode_returns,
        "trades": episode_trades,
        "mean_step_reward": float(np.mean(np.stack(rew_list))),
    }
    return rollout_data, episodes, obs


def collect_bc_dataset(envs, n_samples: int, conf_min: float = 0.5):
    obs_list = []
    act_list = []
    obs = np.stack([env.reset()[0] for env in envs]).astype(np.float32)
    steps = 0
    while steps < n_samples:
        actions = np.zeros(len(envs), dtype=np.int64)
        for i, env in enumerate(envs):
            sig = env.current_signal()
            conf = env.current_signal_conf()
            target = sig if (sig != 0 and conf >= conf_min) else env.position
            if target == env.position:
                actions[i] = 0
            else:
                actions[i] = env.action_for_direction(target)
        next_obs = np.zeros_like(obs)
        for i, env in enumerate(envs):
            o, _r, d, _t, _info = env.step(int(actions[i]))
            if d:
                o, _ = env.reset()
            next_obs[i] = o
        obs_list.append(obs)
        act_list.append(actions)
        obs = next_obs
        steps += len(envs)
    return (np.concatenate(obs_list, axis=0), np.concatenate(act_list, axis=0))


def behaviour_clone(agent: PPOAgent, obs: np.ndarray, actions: np.ndarray,
                    epochs: int = 2, lr: float = 1e-3, batch_size: int = 128) -> float:
    X = torch.as_tensor(obs, dtype=torch.float32, device=agent.device)
    y = torch.as_tensor(actions, dtype=torch.long, device=agent.device)
    opt = torch.optim.Adam(agent.model.parameters(), lr=lr)
    n = X.shape[0]
    perm = torch.randperm(n)
    acc = 0.0
    for _ in range(epochs):
        correct = 0
        for start in range(0, n, batch_size):
            idx = perm[start:start + batch_size]
            logits, _ = agent.model(X[idx])
            loss = nn.functional.cross_entropy(logits, y[idx])
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(agent.model.parameters(), 0.5)
            opt.step()
            correct += int((logits.argmax(-1) == y[idx]).sum().item())
        acc = correct / max(n, 1)
    return acc
