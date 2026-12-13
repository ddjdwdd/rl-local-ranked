"""Rank-based defense depth and rotation mistakes for the router (config/rank_rotation.json, user 2026-12-13)."""
import dataclasses
import json
from pathlib import Path

from meta_agent.skill_limits import TIERS

CONFIG = Path(__file__).resolve().parents[1] / "config" / "rank_rotation.json"
HALF_Y = 5120.0
BASE_DEPTH = HALF_Y - 2500.0     # the router's default defense_depth_y, as distance from the own goal line


def rank_values(tier, mode, cfg=None):
    """(depth from own goal, mistake chance) for a sub-rank; None for unknown tiers (SSL+ ladder)."""
    if tier not in TIERS:
        return None
    cfg = cfg or json.loads(CONFIG.read_text(encoding="utf-8"))
    table = cfg["2v2" if mode == "2v2" else "1v1"]
    group = "SSL" if tier == "SSL" else "GC" if tier.startswith("GC") else tier[0]
    g = cfg["groups"].index(group)
    sub = 2 if tier == "SSL" else int(tier[-1])
    other = max(0, g - 1) if sub == 1 else min(len(cfg["groups"]) - 1, g + 1) if sub == 3 else g
    return tuple((2 * table[k][g] + table[k][other]) / 3 for k in ("depth", "mistake"))


def apply_rank_rotation(router_cfg, tier, mode):
    """Rank sets the baseline; the archetype's own depth style still shifts it by at most 15%."""
    v = rank_values(tier, mode)
    if v is None:
        return router_cfg
    style = min(1.15, max(0.85, (HALF_Y - router_cfg.defense_depth_y) / BASE_DEPTH))
    return dataclasses.replace(router_cfg, defense_depth_y=HALF_Y - v[0] * style, rotation_mistake=v[1])
