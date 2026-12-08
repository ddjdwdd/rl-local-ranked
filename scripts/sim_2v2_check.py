"""Headless 2v2 check: four MetaBots (2 per team) in RocketSim lockstep, one match per tier.

Checks that several MetaBot instances run at once with their 2v2 children (config/archetype_bots.json children_2v2):
no handshake/child start failures, no timeouts, step time and role switches per bot.
Usage: python scripts/sim_2v2_check.py [seconds] [tier ...]     tiers: low mid high (default all), seconds default 60
Report: logs/bench/sim_2v2/report.json. Not comparable to live 120 Hz: lockstep step time includes waiting for children.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from sim_match import SimMatch  # noqa: E402

META_TOML = str(ROOT / "meta_agent" / "bot.toml")
OUT = ROOT / "logs" / "bench" / "sim_2v2"
# blue pair vs orange pair; children_2v2 of these: low = Kilobyte only, mid = Kilobyte + Justin / Necto, high = Kilobyte + Rain / Fury
TIERS = {
    "low": ["A12", "A13", "A14", "A15"],    # G2/G3
    "mid": ["A31", "A32", "A33", "A34"],    # C1/C2
    "high": ["A47", "A48", "A49", "A50"],   # SSL
}


def run_tier(name, archetypes, seconds):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    envs = []
    for i, arch in enumerate(archetypes):
        (d / f"stats_{i}.json").unlink(missing_ok=True)
        envs.append({"META_ARCHETYPE": arch, "META_MODE": "2v2", "META_SIM": "1",
                     "META_STATS": str(d / f"stats_{i}.json"), "META_CHILD_LOGS": str(d / f"children_{i}")})
    result = {"archetypes": archetypes}
    try:
        result["match"] = SimMatch([META_TOML, META_TOML], [META_TOML, META_TOML], seconds=seconds, seed=7, log_dir=d,
                                   bot_env=envs).run()
    except Exception as exc:   # report, do not stop the other tiers
        result["error"] = repr(exc)
    stats = []
    for i in range(4):
        p = d / f"stats_{i}.json"
        stats.append(json.loads(p.read_text(encoding="utf-8")) if p.exists() else None)
    result["metabots"] = stats
    m = result.get("match") or {}
    result["ok"] = ("error" not in result and all(s and s["ticks"] >= 1000 for s in stats)
                    and not any(m.get("timeouts", [1])))
    return result


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    names = sys.argv[2:] or list(TIERS)
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for n in names:
        report[n] = run_tier(n, TIERS[n], seconds)
        print(n, json.dumps(report[n]), flush=True)
        (OUT / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if all(r["ok"] for r in report.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
