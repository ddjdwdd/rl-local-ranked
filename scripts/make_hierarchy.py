"""Write docs/BOT_HIERARCHY.md from the headless results (top group = round robin order, the rest = ladder rank)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bench_ladder as b  # noqa: E402
import sim_ladder as s  # noqa: E402

LONG = {"B": "Bronze", "S": "Silver", "G": "Gold", "P": "Platinum", "D": "Diamond", "C": "Champion"}
ROMAN = {"1": "I", "2": "II", "3": "III"}


def pretty(tier, div=None):
    if tier.startswith("GC"):
        name = f"Grand Champion {ROMAN[tier[2]]}"
    elif tier.startswith("SSL"):
        return tier
    else:
        name = f"{LONG[tier[0]]} {ROMAN[tier[1]]}"
    return f"{name} {div}" if div else name


def main():
    bots = json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]
    names = {x["id"]: x["name"] + (" (v4)" if x["id"].startswith("v4") else "") for x in bots}
    names["kilobyte_SSL"] = "Kilobyte SSL (the ruler)"
    human = json.loads((ROOT / "config" / "human_checks.json").read_text(encoding="utf-8"))["checks"]
    res = s.load()
    ranks = {x["id"]: b.rank_of(res.get(x["id"], [])) for x in bots}

    rr = (ROOT / "logs" / "bench" / "sim" / "round_robin.txt").read_text(encoding="utf-8").split("\n\n")[0].splitlines()[1:]
    byname = {v.replace(" (v4)", "").replace(" (the ruler)", ""): k for k, v in names.items()}
    top, L = [], ["# Bot hierarchy", "",
                  f"Generated {time.strftime('%Y-%m-%d %H:%M')}. Headless simulator (RocketSim), 1v1. Ranks are relative to Kilobyte's "
                  "own skill labels, not measured against human players.", "",
                  "## Top group (everyone played everyone, best of 3)", "",
                  "| # | Bot | Series won-lost | Matches won | Goals | Ladder rank |", "|---|---|---|---|---|---|",
                  "| - | Titan (RocketHost, **seen by you**: beat GalactusV2 by mercy, one match) | - | - | - | not benched |"]
    for line in rr:
        n, rest = line.split(None, 1)
        series, games, goals = rest.split()[-3:]
        name = rest.rsplit(None, 3)[0].strip()
        bid = byname[name]
        top.append(bid)
        rk = ranks.get(bid)
        L.append(f"| {n} | {names[bid]} | {series} | {games} of {3 * (len(rr) - 1)} | {goals} | "
                 f"{pretty(rk['rank'], rk['division']) if rk else '-'} |")

    order = {t: i for i, t in enumerate(b.TIERS + ["SSL+"])}
    div = {None: 5, "Div I": 1, "Div II": 2, "Div III": 3, "Div IV": 4}
    rest = sorted((i for i, r in ranks.items() if r and i not in top),
                  key=lambda i: (order[ranks[i]["rank"]], div[ranks[i]["division"]]), reverse=True)
    L += ["", "## Everyone else (ladder against Kilobyte)", "", "| Rank | Bot | Your note |", "|---|---|---|"]
    for i in rest:
        L.append(f"| {pretty(ranks[i]['rank'], ranks[i]['division'])} | {names[i]} | {human.get(i, '')} |")

    speeds = json.loads((ROOT / "logs" / "bench" / "sim" / "speeds.json").read_text(encoding="utf-8"))
    broken = [x["id"] for x in bots if not ranks[x["id"]] and x["id"] in speeds and not speeds[x["id"]].get("ok")
              or not ranks[x["id"]] and sum(r["result"] == "error" for r in res.get(x["id"], [])) >= 2]
    playing = [x["id"] for x in bots if not ranks[x["id"]] and x["id"] not in broken]
    L += ["", "## Still playing", "", ", ".join(names[i] for i in playing) or "none",
          "", "## Not ranked (broken, or does not run in the simulator)", "", ", ".join(names[i] for i in broken) or "none", "",
          "## Your own results", ""] + [f"- **{names.get(k, k)}**: {v}" for k, v in human.items()]
    (ROOT / "docs" / "BOT_HIERARCHY.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"top group {len(top)}, others {len(rest)}, playing {len(playing)}: {[names[i] for i in playing]}, broken {len(broken)}")


if __name__ == "__main__":
    main()
