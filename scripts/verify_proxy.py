"""Headless RocketSim check of the MetaBot proxy (2026-12-09).

1. L08 MetaBot (GalactusV2 behind the proxy) vs raw GalactusV2, MetaBot on Blue and on Orange: 0 timeouts, ball
   prediction requested by the child, strict passthrough, score/touches comparable to the raw bot.
2. Two contrasting same-rank archetypes (default C3: A39 aerial_mechanical vs A38 counter_attacker), both sides:
   distinct role/driver distributions, MetaBot overhead p95 < 1.5 ms (step time minus waiting for children).

Usage: python scripts/verify_proxy.py [seconds] [case ...]   cases: galactus contrast (default both), seconds default 300
Report: logs/bench/verify_proxy/report.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from sim_match import SimMatch  # noqa: E402

META_TOML = str(ROOT / "meta_agent" / "bot.toml")
GALACTUS = "D:/ranked mode/botpack/GalactusV2/bot.toml"
OUT = ROOT / "logs" / "bench" / "verify_proxy"
CONTRAST = ("A39", "A38")


def meta_env(arch, d, tag):
    return {"META_ARCHETYPE": arch, "META_MODE": "1v1", "META_SIM": "1",
            "META_STATS": str(d / f"stats_{tag}.json"), "META_CHILD_LOGS": str(d / f"children_{tag}")}


def run(name, blue, orange, envs, seconds, seed, stats_tags):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    for t in stats_tags:
        (d / f"stats_{t}.json").unlink(missing_ok=True)
    res = {"case": name}
    try:
        res["match"] = SimMatch(blue, orange, seconds=seconds, seed=seed, log_dir=d, bot_env=envs).run()
    except Exception as exc:
        res["error"] = repr(exc)
    res["metabots"] = {}
    for t in stats_tags:
        p = d / f"stats_{t}.json"
        res["metabots"][t] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    return res


def galactus(seconds):
    out = []
    for side, seed in (("blue", 11), ("orange", 12)):
        name = f"L08_{side}_vs_raw_galactus"
        env = meta_env("L08", OUT / name, "meta")
        if side == "blue":
            r = run(name, META_TOML, GALACTUS, [env, None], seconds, seed, ["meta"])
        else:
            r = run(name, GALACTUS, META_TOML, [None, env], seconds, seed, ["meta"])
        s, m = r["metabots"]["meta"], r.get("match") or {}
        r["ok"] = bool("error" not in r and s and not any(m.get("timeouts", [1])) and s.get("passthrough")
                       and all(s.get("wants_ball_predictions", {}).values()) and s.get("live_wait_timeouts", 1) == 0)
        out.append(r)
    return out


def contrast(seconds):
    a, b = CONTRAST
    out = []
    for blue, orange, seed in ((a, b, 21), (b, a, 22)):
        name = f"{blue}_vs_{orange}"
        r = run(name, META_TOML, META_TOML, [meta_env(blue, OUT / name, blue), meta_env(orange, OUT / name, orange)],
                seconds, seed, [blue, orange])
        m = r.get("match") or {}
        sts = list(r["metabots"].values())
        r["ok"] = bool("error" not in r and all(sts) and not any(m.get("timeouts", [1]))
                       and all(s["overhead_ms"]["p95"] < 1.5 for s in sts))
        out.append(r)
    return out


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 300.0
    cases = sys.argv[2:] or ["galactus", "contrast"]
    OUT.mkdir(parents=True, exist_ok=True)
    rp = OUT / "report.json"
    report = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
    for c in cases:
        report[c] = {"galactus": galactus, "contrast": contrast}[c](seconds)
        rp.write_text(json.dumps(report, indent=1), encoding="utf-8")
    for c in cases:
        for r in report[c]:
            m = r.get("match") or {}
            print(r["case"], "OK" if r["ok"] else "FAIL", "score", m.get("score"), "touches", m.get("touches"),
                  "timeouts", m.get("timeouts"), "ms/tick", m.get("ms_per_tick"), r.get("error", ""))
            for t, s in r["metabots"].items():
                if s:
                    print("   ", t, "passthrough", s.get("passthrough"), "drivers", s.get("drivers"), "switches",
                          s.get("router_switches"), "overhead", s.get("overhead_ms"), "step p95", round(s["p95"], 3),
                          "bp", s.get("wants_ball_predictions"), "same_tick", s.get("same_tick_hits"),
                          "wait_timeouts", s.get("live_wait_timeouts"), "fallback", s.get("fallback_ticks"))
    sys.exit(0 if all(r["ok"] for c in cases for r in report[c]) else 1)


if __name__ == "__main__":
    main()
