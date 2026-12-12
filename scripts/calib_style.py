"""Same-tier style calibration (2026-12-09): each archetype vs its tier's ruler (MetaBot with the archetype's own BASE
child alone = Kilobyte at the archetype's --skill), one match per side, RocketSim lockstep.

2v2 (--2v2): two MetaBots of the archetype (children_2v2) vs two rulers (its 2v2 BASE child).
Usage: python scripts/calib_style.py <seconds> [--2v2] <archetype> [archetype ...]
Report: logs/bench/calib_style/<archetype>[_2v2].json (score from the archetype's view, goal diff, drivers).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from sim_match import SimMatch  # noqa: E402

META_TOML = str(ROOT / "meta_agent" / "bot.toml")
OUT = ROOT / "logs" / "bench" / "calib_style"


def ruler_roster(arch_id: str, mode: str) -> Path:
    key = "children" if mode == "1v1" else "children_2v2"
    base = next(c for c in json.loads((ROOT / "config" / "archetype_bots.json").read_text(encoding="utf-8"))
                ["archetypes"][arch_id][key] if c["role"] == "BASE")
    p = OUT / f"ruler_{arch_id}_{mode}.toml"
    args = ", ".join(json.dumps(a) for a in base["args"])
    p.write_text(f"[[child]]\nrole = \"BASE\"\nbot_toml = '{base['bot_toml']}'\nargs = [{args}]\n", encoding="utf-8")
    return p


def main():
    import os
    if os.environ.get("CALIB_LOW_PRIORITY"):   # user may be playing RL: below-normal CPU priority (children inherit it)
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    seconds = float(sys.argv[1])
    args = sys.argv[2:]
    seeds = [31, 32]
    if "--seeds" in args:                      # --seeds 31,32,33,34: one match per seed, sides alternate
        i = args.index("--seeds")
        seeds = [int(x) for x in args[i + 1].split(",")]
        del args[i:i + 2]
    mode = "2v2" if "--2v2" in args else "1v1"
    n = 2 if mode == "2v2" else 1
    sfx = "_2v2" if mode == "2v2" else ""
    OUT.mkdir(parents=True, exist_ok=True)
    for arch in [a for a in args if a != "--2v2"]:
        ruler = ruler_roster(arch, mode)
        res = {"archetype": arch, "ruler": ruler.read_text(encoding="utf-8"), "matches": []}
        for k, seed in enumerate(seeds):
            side = "blue" if k % 2 == 0 else "orange"
            d = OUT / f"{arch}{sfx}_{side}_{seed}"
            d.mkdir(parents=True, exist_ok=True)
            st = d / "stats_arch.json"
            st.unlink(missing_ok=True)
            a_envs = [{"META_ARCHETYPE": arch, "META_MODE": mode, "META_SIM": "1",
                       "META_STATS": str(st if i == 0 else d / f"stats_arch{i}.json")} for i in range(n)]
            r_envs = [{"META_ROSTER": str(ruler), "META_SIM": "1", "META_STATS": str(d / f"stats_ruler{i}.json")}
                      for i in range(n)]
            envs = a_envs + r_envs if side == "blue" else r_envs + a_envs
            team = [META_TOML] * n
            m = SimMatch(team, team, seconds=seconds, seed=seed, log_dir=d, bot_env=envs).run()
            me, opp = (0, 1) if side == "blue" else (1, 0)
            s = json.loads(st.read_text(encoding="utf-8")) if st.exists() else {}
            res["matches"].append({"side": side, "seed": seed, "for": m["score"][me], "against": m["score"][opp],
                                   "timeouts": m["timeouts"], "drivers": s.get("drivers"),
                                   "overhead_p95": (s.get("overhead_ms") or {}).get("p95")})
        res["goal_diff"] = sum(x["for"] - x["against"] for x in res["matches"])
        res["mode"] = mode
        (OUT / f"{arch}{sfx}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(arch, mode, "diff", res["goal_diff"], [(x["side"], x["for"], x["against"], x["timeouts"], x["drivers"]) for x in res["matches"]],
              flush=True)


if __name__ == "__main__":
    main()
