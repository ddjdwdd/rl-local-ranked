"""A/B in RocketSim: archetype with skill limits (new) vs the same archetype with META_LIMITS=0 (old), both sides.

Usage: python scripts/verify_limits.py <seconds> <archetype> [archetype ...]
Report: logs/bench/verify_limits/<archetype>.json (score, boost habits per side, what the limits did).
Runs at below-normal CPU priority (children inherit it)."""
import json
import sys
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from sim_match import SimMatch  # noqa: E402

META_TOML = str(ROOT / "meta_agent" / "bot.toml")
OUT = ROOT / "logs" / "bench" / "verify_limits"


def habits(stats):
    """Boost habits over all drivers, tick-weighted."""
    rows = list((stats.get("boost_by_driver") or {}).values())
    n = sum(r["ticks"] for r in rows) or 1
    keys = ("empty_pct", "avg_boost", "pickups_per_min", "boost_used_per_min", "boost_at_supersonic_pct_of_boosting")
    return {k: round(sum(r[k] * r["ticks"] for r in rows) / n, 1) for k in keys}


def main():
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    seconds = float(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for arch in sys.argv[2:]:
        res = {"archetype": arch, "matches": []}
        for side, seed in (("blue", 41), ("orange", 42)):
            d = OUT / f"{arch}_{side}"
            d.mkdir(parents=True, exist_ok=True)
            envs = []
            for tag in ("new", "old"):
                (d / f"stats_{tag}.json").unlink(missing_ok=True)
                envs.append({"META_ARCHETYPE": arch, "META_MODE": "1v1", "META_SIM": "1",
                             "META_STATS": str(d / f"stats_{tag}.json"), "META_LIMITS": "1" if tag == "new" else "0"})
            order = envs if side == "blue" else envs[::-1]
            m = SimMatch(META_TOML, META_TOML, seconds=seconds, seed=seed, log_dir=d, bot_env=order).run()
            me = 0 if side == "blue" else 1
            row = {"side": side, "score_new": m["score"][me], "score_old": m["score"][1 - me], "timeouts": m["timeouts"]}
            for tag in ("new", "old"):
                s = json.loads((d / f"stats_{tag}.json").read_text(encoding="utf-8"))
                row[tag] = habits(s)
                row[f"limits_{tag}"] = s.get("limits")
            res["matches"].append(row)
        (OUT / f"{arch}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
