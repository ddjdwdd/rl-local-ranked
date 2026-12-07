"""Read-only live view of the headless runs (ladder + SSL+ round robin). Closing the window stops nothing."""
import ctypes
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "logs" / "bench" / "sim"
NAMES = {b["id"]: b["name"] for b in json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]}
GREEN, RED, YELLOW, CYAN, GREY, OFF = "\x1b[92m", "\x1b[91m", "\x1b[93m", "\x1b[96m", "\x1b[90m", "\x1b[0m"


def ladder_line(text):
    if text.startswith('{"bot"'):
        r = json.loads(text)
        name = NAMES.get(r["bot"], r["bot"])
        if not r.get("score"):
            return f"{GREY}ladder  {name:<22} vs {r['tier']:<4} error: {r.get('error', '')[:50]}{OFF}"
        mine, theirs = r["score"][r["bot_team"]], r["score"][1 - r["bot_team"]]
        colour = GREEN if r["result"] == "win" else RED
        extra = "  mercy" if r.get("mercy") else "  overtime" if r.get("overtime") else ""
        return f"ladder  {name:<22} vs {r['tier']:<4} {colour}{mine:>2}-{theirs:<2} {r['result']}{OFF}{extra}"
    if text.startswith("RANK "):
        bot, rest = text[5:].split(": ", 1)
        if rest.startswith("None"):
            return None
        d = dict(p.split("': ") for p in rest.strip("{}").split(", "))
        d = {k.strip("'"): v.strip("'") for k, v in d.items()}
        div = "" if d["division"] == "None" else " " + d["division"]
        return f"{YELLOW}RANKED  {NAMES.get(bot, bot):<22} {d['rank']}{div}{OFF}"
    if text.startswith(("Starting the ladder", "DONE")):
        return f"{GREY}ladder  {text[:90]}{OFF}"
    return None


def robin_line(text):
    if " vs " in text and "ERROR" in text:
        return f"{GREY}ssl     {text[:90]}{OFF}"
    if text and text[0] != "S" and "-" in text and not text.startswith("DONE"):
        return f"{CYAN}ssl     {text}{OFF}"
    if text.startswith(("SSL", "DONE")):
        return f"{CYAN}ssl     {text[:90]}{OFF}"
    return None


def main():
    kernel = ctypes.windll.kernel32
    kernel.SetConsoleTitleW("Bot ladder - live")
    kernel.SetConsoleMode(kernel.GetStdHandle(-11), 7)            # enable ANSI colours
    sources = {OUT / "run.log": (ladder_line, [0, ""]), OUT / "round_robin.log": (robin_line, [0, ""])}
    print("Live view of the headless runs. Closing this window stops nothing.\n")
    first = True
    while True:
        for path, (fmt, state) in sources.items():
            if not path.exists():
                continue
            size = path.stat().st_size
            if size < state[0]:                                     # log restarted
                state[0], state[1] = 0, ""
            if size == state[0]:
                continue
            with open(path, "rb") as f:
                f.seek(state[0])
                data = state[1] + f.read().decode("utf-8", "replace")
            state[0] = size
            *lines, state[1] = data.split("\n")
            shown = []
            for line in lines:
                try:
                    out = fmt(line.strip())
                except (ValueError, KeyError):
                    out = None
                if out:
                    shown.append(out)
            for out in (shown[-15:] if first else shown):
                print(out, flush=True)
        first = False
        time.sleep(1)


if __name__ == "__main__":
    main()
