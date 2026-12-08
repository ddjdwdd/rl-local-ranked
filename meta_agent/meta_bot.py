"""RLBot v5 bot: one car driven by a Mux over several child bot processes."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rlbot import flat
from rlbot.managers import Bot

from meta_agent.chat_brain import ChatBrain
from meta_agent.child_host import ChildHost
from meta_agent.mux import Mux, MuxConfig
from meta_agent.router import RouterConfig
from meta_agent.roster import load_archetype_roster, load_roster, pick_for_bot

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROSTER = ROOT / "config" / "roster_phase1.toml"
ARCHETYPE_BOTS = ROOT / "config" / "archetype_bots.json"
RUNTIME = ROOT / "runtime"
CURRENT_MATCH = RUNTIME / "current_match.json"
ERROR_LOG = RUNTIME / "meta_bot_errors.log"
LIVE_STATS_EVERY = 600          # ticks (~5 s at 120 Hz) between live meta_stats.json writes


def _safe(name):
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(name))


def resolve_roster(bot_name, match_path=CURRENT_MATCH, mapping_path=ARCHETYPE_BOTS):
    """(roster, pick) for this car: the rolled archetype's children if available, else the static Phase 1 roster.
    META_ROSTER env var forces a static roster file; META_ARCHETYPE forces one archetype (headless calibration),
    META_MODE (1v1 | 2v2, default 1v1) picks its children / children_2v2 list."""
    forced = os.environ.get("META_ARCHETYPE")
    if forced:
        mapping = json.loads(Path(mapping_path).read_text(encoding="utf-8"))
        arch = json.loads((ROOT / "config" / "archetypes.json").read_text(encoding="utf-8"))["archetypes"]
        entry = next((a for a in arch if a["id"] == forced), None)
        if entry is None:   # SSL+ ladder step (L01..): one shared tuning block in config/ssl_plus_ladder.json
            ladder = json.loads((ROOT / "config" / "ssl_plus_ladder.json").read_text(encoding="utf-8"))
            if forced not in {s["id"] for s in ladder["steps"]}:
                raise KeyError(f"META_ARCHETYPE {forced!r} not in archetypes.json or ssl_plus_ladder.json")
            entry = {"tuning": ladder["tuning"]}
        mode = os.environ.get("META_MODE", "1v1")
        return load_archetype_roster(mapping, forced, mode), {"archetype": forced, "tuning": entry["tuning"]}
    if os.environ.get("META_ROSTER"):
        return load_roster(os.environ["META_ROSTER"]), None
    try:
        match = json.loads(Path(match_path).read_text(encoding="utf-8"))
        mapping = json.loads(Path(mapping_path).read_text(encoding="utf-8"))
        pick = pick_for_bot(match, bot_name)
        if pick and pick["archetype"] in mapping["archetypes"]:
            return load_archetype_roster(mapping, pick["archetype"], match.get("mode", "1v1")), pick
    except (OSError, ValueError, KeyError):
        pass
    return load_roster(DEFAULT_ROSTER), None


class MetaBot(Bot):
    def initialize(self):
        roster, pick = resolve_roster(self.name)
        tuning = (pick or {}).get("tuning", {})
        # one stdout/stderr file per child (live games: runtime/child_logs, overwritten each match; headless: only if set)
        log_dir = os.environ.get("META_CHILD_LOGS") or (None if os.environ.get("META_SIM") == "1" else str(RUNTIME / "child_logs"))
        if log_dir:
            Path(log_dir).mkdir(parents=True, exist_ok=True)
        self.hosts = {
            role: ChildHost(spec.agent_id, spec.command, spec.cwd, self.match_config, self.field_info,
                            self.team, self.index, self.player_id, spec.env,
                            log_file=str(Path(log_dir) / f"{_safe(self.name)}_child_{role.name}.log") if log_dir else None)
            for role, spec in roster.items()
        }
        with ThreadPoolExecutor(len(self.hosts)) as ex:  # children take 1-25 s to boot; do it in parallel
            list(ex.map(lambda h: h.start(timeout=180), self.hosts.values()))
        cfg = MuxConfig(router=RouterConfig(hysteresis_ticks=int(tuning.get("switch_hysteresis_ticks", 28))),
                        obs_delay_ticks=int(tuning.get("obs_delay_ticks", 0)),
                        lockstep=os.environ.get("META_SIM") == "1")
        self.mux = Mux(self.hosts, cfg, self.index)
        self._archetype = pick["archetype"] if pick else "phase1"
        self._step_ms = []
        self._roles = {}
        # 5C chat: personality rolled with the archetype; lines go to runtime/bot_chat.jsonl -> plugin -> real chat box
        mode = "1v1"
        try:
            mode = json.loads(CURRENT_MATCH.read_text(encoding="utf-8")).get("mode", "1v1")
        except (OSError, ValueError):
            pass
        self.chat = ChatBrain(self.name, self.index, self.team, (pick or {}).get("personality", "silent_grinder"), mode)
        self.logger.info("MetaBot ready: archetype=%s roles=%s tuning=%s chat=%s", self._archetype, [r.name for r in self.hosts], tuning, self.chat.personality)

    def get_output(self, packet: flat.GamePacket) -> flat.ControllerState:
        t0 = time.perf_counter()
        try:
            if os.environ.get("META_SIM") != "1":   # headless runs must not write lines the plugin would show in the real game
                self.chat.tick(packet)   # before the mux: also runs on ball-less packets (match end), where 'gg' is sent
        except Exception as e:   # chat must never break driving
            self.logger.warning("chat_brain: %r", e)
        if not packet.balls:     # no ball in the packet (seen after match end: IndexError in mux.views_from_packet) -> idle
            return flat.ControllerState()
        try:
            out = self.mux.step(packet)
        except Exception as e:   # never freeze the car on an error: log it, repeat the last output
            self._log_error(f"mux.step: {e!r}")
            return getattr(self, "_last_out", flat.ControllerState())
        self._last_out = out
        self._step_ms.append((time.perf_counter() - t0) * 1000)
        r = self.mux.active_role.name
        self._roles[r] = self._roles.get(r, 0) + 1
        if len(self._step_ms) % LIVE_STATS_EVERY == 0:
            try:
                self._write_stats(live=True)
            except Exception as e:
                self._log_error(f"live stats: {e!r}")
        return out

    def _log_error(self, msg):
        self.logger.warning(msg)
        try:
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {self.name} {msg}\n")
        except OSError:
            pass

    def _write_stats(self, live):
        ms = sorted(self._step_ms)
        if not ms:
            return
        q = lambda p: ms[min(len(ms) - 1, int(p * len(ms)))]
        out = {"live": live, "time": time.strftime("%H:%M:%S"), "ticks": len(ms), "p50": q(.5), "p95": q(.95),
               "p99": q(.99), "max": ms[-1], "roles": self._roles,
               "archetype": getattr(self, "_archetype", None), "children": [r.name for r in self.hosts],
               "children_alive": {r.name: bool(h.process and h.process.poll() is None and h._alive) for r, h in self.hosts.items()},
               "child_replies": {r.name: h.replies for r, h in self.hosts.items()},
               "stale_events": self.mux.stale_events, "fallback_ticks": self.mux.fallback_ticks,
               "driver": self.mux.driver.name}
        out["bot"] = self.name
        if os.environ.get("META_STATS"):
            Path(os.environ["META_STATS"]).write_text(json.dumps(out))
        else:   # one file per bot (2v2 runs 3 MetaBots), plus the shared file kept for older tools
            (RUNTIME / f"meta_stats_{_safe(self.name)}.json").write_text(json.dumps(out))
            (RUNTIME / "meta_stats.json").write_text(json.dumps(out))

    def retire(self):
        if getattr(self, "_step_ms", None) and hasattr(self, "mux"):
            self._write_stats(live=False)
        for h in getattr(self, "hosts", {}).values():
            h.stop()


if __name__ == "__main__":
    MetaBot("meta/ranked").run(wants_match_communications=False, wants_ball_predictions=False)
