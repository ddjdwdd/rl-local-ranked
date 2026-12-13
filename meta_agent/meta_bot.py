"""RLBot v5 bot: one car driven by a Mux over several child bot processes."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rlbot import flat
from rlbot.managers import Bot

from meta_agent.boost_sense import BoostSense
from meta_agent.chat_brain import ChatBrain
from meta_agent.demo_sense import DemoSense
from meta_agent.kickoff import Kickoff
from meta_agent.child_host import ChildHost
from meta_agent.mux import Mux, MuxConfig
from meta_agent.quirks import QuirkConfig
from meta_agent.rank_rotation import apply_rank_rotation
from meta_agent.router import RouterConfig
from meta_agent.skill_limits import SkillLimits, equiv_2s
from meta_agent.roster import load_archetype_roster, load_roster, pick_for_bot

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROSTER = ROOT / "config" / "roster_phase1.toml"
ARCHETYPE_BOTS = ROOT / "config" / "archetype_bots.json"
RUNTIME = ROOT / "runtime"
CURRENT_MATCH = RUNTIME / "current_match.json"
ERROR_LOG = RUNTIME / "meta_bot_errors.log"
SETTINGS = ROOT / "data" / "settings.json"
SKILL_LIMITS = ROOT / "config" / "skill_limits.json"
LIVE_STATS_EVERY = 600          # ticks (~5 s at 120 Hz) between live meta_stats.json writes


def _quant(values):
    v = sorted(values)
    if not v:
        return None
    q = lambda p: round(v[min(len(v) - 1, int(p * len(v)))], 4)
    return {"p50": q(.5), "p95": q(.95), "p99": q(.99), "max": round(v[-1], 4)}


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
            entry = {"tuning": ladder["tuning"], "tier": "SSL"}
        mode = os.environ.get("META_MODE", "1v1")
        return load_archetype_roster(mapping, forced, mode), {"archetype": forced, "tuning": entry["tuning"],
                                                              "tier": entry.get("tier")}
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


NO_QUIRK_TIERS = {"GC1", "GC2", "GC3", "SSL"}


def _settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}


def quirks_allowed(archetype, tier, settings=None):
    """Style quirks only below GC1, never on the SSL+ ladder (L01..), and only with the launcher toggle on."""
    st = _settings() if settings is None else settings
    if not st.get("style_quirks", False):
        return False
    if archetype is None or str(archetype).startswith("L") or tier is None or tier in NO_QUIRK_TIERS:
        return False
    return True


def mux_config_from_tuning(tuning, archetype=None, tier=None, lockstep=False, settings=None, mode="1v1"):
    tuning = tuning or {}
    quirks = QuirkConfig.from_tuning(tuning) if quirks_allowed(archetype, tier, settings) else QuirkConfig()
    ladder = str(archetype or "").startswith("L")
    router = apply_rank_rotation(RouterConfig.from_tuning(tuning, mode), None if ladder else tier, mode)
    return MuxConfig(router=router, quirks=quirks,
                     obs_delay_ticks=int(tuning.get("obs_delay_ticks", 0)), lockstep=lockstep)


def build_limits(pick, roster, index, field_info, path=SKILL_LIMITS, seed=None, mode="2v2"):
    """Boost / challenge-jump corrections for this car; off for SSL+ ladder steps, unknown tiers and META_LIMITS=0."""
    arch = str((pick or {}).get("archetype") or "")
    try:
        cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    tier = None if arch.startswith("L") or os.environ.get("META_LIMITS") == "0" else equiv_2s((pick or {}).get("tier"), mode)
    kilobyte = {r.name for r, spec in roster.items() if "kilobyte" in " ".join(map(str, spec.command)).lower()
                or "kilobyte" in str(spec.cwd).lower()}
    return SkillLimits(cfg, tier, index, field_info, kilobyte, seed=seed)


class MetaBot(Bot):
    def initialize(self):
        roster, pick = resolve_roster(self.name)
        tuning = (pick or {}).get("tuning", {})
        log_dir = os.environ.get("META_CHILD_LOGS") or (None if os.environ.get("META_SIM") == "1" else str(RUNTIME / "child_logs"))
        if log_dir:
            Path(log_dir).mkdir(parents=True, exist_ok=True)
        self.hosts = {
            role: ChildHost(spec.agent_id, spec.command, spec.cwd, self.match_config, self.field_info,
                            self.team, self.index, self.player_id, spec.env,
                            log_file=str(Path(log_dir) / f"{_safe(self.name)}_child_{role.name}.log") if log_dir else None)
            for role, spec in roster.items()
        }
        with ThreadPoolExecutor(len(self.hosts)) as ex:
            list(ex.map(lambda h: h.start(timeout=180), self.hosts.values()))
        mode = "1v1"
        try:
            mode = json.loads(CURRENT_MATCH.read_text(encoding="utf-8")).get("mode", "1v1")
        except (OSError, ValueError):
            pass
        if os.environ.get("META_ARCHETYPE"):    # headless forced archetype: same mode resolve_roster used
            mode = os.environ.get("META_MODE", "1v1")
        cfg = mux_config_from_tuning(tuning, (pick or {}).get("archetype"), (pick or {}).get("tier"),
                                     lockstep=os.environ.get("META_SIM") == "1", mode=mode)
        self.mux = Mux(self.hosts, cfg, self.index)
        self.limits = build_limits(pick, roster, self.index, self.field_info, mode=mode)
        arch = str((pick or {}).get("archetype") or "")
        self.demo = DemoSense(None if arch.startswith("L") else equiv_2s((pick or {}).get("tier"), mode), self.index,
                              enabled=os.environ.get("META_DEMO") != "0")
        self.boost_sense = BoostSense(None if arch.startswith("L") else equiv_2s((pick or {}).get("tier"), mode), self.index,
                                      self.field_info, enabled=os.environ.get("META_BOOST") != "0")
        self.kickoff = Kickoff(None if arch.startswith("L") else equiv_2s((pick or {}).get("tier"), mode), self.index,
                               enabled=os.environ.get("META_KICKOFF") != "0")
        self._archetype = pick["archetype"] if pick else "phase1"
        self._step_ms = []
        self._over_ms = []        # step time minus time waiting for child answers = MetaBot's own overhead
        self._drivers = {}
        self._roles = {}
        self.chat = ChatBrain(self.name, self.index, self.team, (pick or {}).get("personality", "silent_grinder"), mode)
        self.logger.info(
            "MetaBot ready: archetype=%s team=%s index=%s id=%s roles=%s wants_bp=%s tuning=%s chat=%s",
            self._archetype, self.team, self.index, self.player_id, [r.name for r in self.hosts],
            {r.name: h.wants_ball_predictions for r, h in self.hosts.items()}, tuning, self.chat.personality,
        )

    def get_output(self, packet: flat.GamePacket) -> flat.ControllerState:
        t0 = time.perf_counter()
        try:
            if os.environ.get("META_SIM") != "1":
                self.chat.tick(packet)
        except Exception as e:
            self.logger.warning("chat_brain: %r", e)
        if not packet.balls:
            return flat.ControllerState()
        if not hasattr(self, "_seen_players"):
            self._seen_players = [
                {"i": i, "name": p.name, "team": p.team, "id": p.player_id, "bot": p.is_bot}
                for i, p in enumerate(packet.players)
            ]
        try:
            bp = getattr(self, "ball_prediction", None)
            out = self.mux.step(packet, ball_prediction=bp)
            out = self.limits.apply(out, packet, self.mux.driver.name)
            out = self.demo.apply(out, packet)
            out = self.boost_sense.apply(out, packet)
            out = self.kickoff.apply(out, packet)
        except Exception as e:
            self._log_error(f"mux.step: {e!r}")
            return getattr(self, "_last_out", flat.ControllerState())
        self._last_out = out
        step = (time.perf_counter() - t0) * 1000
        self._step_ms.append(step)
        self._over_ms.append(step - self.mux.last_wait_s * 1000)
        r = self.mux.active_role.name
        self._roles[r] = self._roles.get(r, 0) + 1
        d = self.mux.driver.name
        self._drivers[d] = self._drivers.get(d, 0) + 1
        try:
            self._boost_stats(packet, out, d)
        except Exception:
            pass
        try:
            self._idle_watch(packet, out, d)
        except Exception:
            pass
        if len(self._step_ms) % LIVE_STATS_EVERY == 0:
            try:
                self._write_stats(live=True)
            except Exception as e:
                self._log_error(f"live stats: {e!r}")
        return out

    def _idle_watch(self, packet, out, driver):
        """User 2026-12-12 'bots randomly pause': record every stretch of >= 90 ticks (0.75 s) in Active play where this
        car sits on the ground at < 150 uu/s, with who drove and what the controls were (zero controls = no input)."""
        if not hasattr(self, "_idle"):
            self._idle, self._idle_events = None, []
        me = packet.players[self.index]
        v = me.physics.velocity
        still = (packet.match_info.match_phase == flat.MatchPhase.Active and me.air_state == flat.AirState.OnGround
                 and (v.x * v.x + v.y * v.y) ** 0.5 < 150 and not me.demolished_timeout > 0)
        zero = not (out.throttle or out.steer or out.boost or out.jump or out.handbrake)
        if still:
            if self._idle is None:
                b = packet.balls[0].physics.location
                self._idle = {"start_tick": len(self._step_ms), "game_time": round(packet.match_info.seconds_elapsed, 1),
                              "drivers": {}, "zero_ticks": 0, "ticks": 0, "throttle_sum": 0.0,
                              "ball_dist": round(((b.x - me.physics.location.x) ** 2 + (b.y - me.physics.location.y) ** 2) ** 0.5),
                              "replies_at_start": {r.name: h.replies for r, h in self.hosts.items()}}
            i = self._idle
            i["ticks"] += 1
            i["drivers"][driver] = i["drivers"].get(driver, 0) + 1
            i["zero_ticks"] += zero
            i["throttle_sum"] += out.throttle
            return
        i, self._idle = self._idle, None
        if i and i["ticks"] >= 90 and len(self._idle_events) < 100:
            i["throttle_avg"] = round(i.pop("throttle_sum") / i["ticks"], 2)
            i["replies_during"] = {r.name: h.replies - i["replies_at_start"].get(r.name, 0) for r, h in self.hosts.items()}
            del i["replies_at_start"]
            self._idle_events.append(i)

    def _boost_stats(self, packet, out, driver):
        """Per-driver boost habits (user 2026-12-09: 'terrible boost management' at D3): only in Active play."""
        if packet.match_info.match_phase != flat.MatchPhase.Active:
            return
        me = packet.players[self.index]
        v = me.physics.velocity
        speed = (v.x * v.x + v.y * v.y + v.z * v.z) ** 0.5
        b = self.__dict__.setdefault("_boost", {})
        st = b.setdefault(driver, {"ticks": 0, "boosting": 0, "boost_at_supersonic": 0, "empty": 0, "boost_sum": 0.0,
                                   "pickups": 0, "boost_used": 0.0})
        st["ticks"] += 1
        st["boost_sum"] += me.boost
        if out.boost and me.boost > 0:
            st["boosting"] += 1
            if speed >= 2200:
                st["boost_at_supersonic"] += 1
        if me.boost <= 0:
            st["empty"] += 1
        last = getattr(self, "_last_boost", None)
        if last is not None:
            if me.boost >= last + 10:
                st["pickups"] += 1
            elif me.boost < last:
                st["boost_used"] += last - me.boost
        self._last_boost = me.boost

    def _boost_summary(self):
        out = {}
        for d, st in getattr(self, "_boost", {}).items():
            t = max(1, st["ticks"])
            out[d] = {"ticks": st["ticks"], "boosting_pct": round(100 * st["boosting"] / t, 1),
                      "boost_at_supersonic_pct_of_boosting": round(100 * st["boost_at_supersonic"] / max(1, st["boosting"]), 1),
                      "empty_pct": round(100 * st["empty"] / t, 1), "avg_boost": round(st["boost_sum"] / t, 1),
                      "pickups_per_min": round(st["pickups"] / (t / 7200), 1),
                      "boost_used_per_min": round(st["boost_used"] / (t / 7200), 1)}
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
               "p99": q(.99), "max": ms[-1], "roles": self._roles, "drivers": getattr(self, "_drivers", {}),
               "boost_by_driver": self._boost_summary(),
               "idle_events": getattr(self, "_idle_events", []),
               "rotation_mistakes": getattr(getattr(getattr(self, "mux", None), "router", None), "mistakes", 0),
               "boost_sense": dict(getattr(getattr(self, "boost_sense", None), "stats", {})),
               "kickoff": dict(getattr(getattr(self, "kickoff", None), "stats", {})),
               "demo": dict(getattr(getattr(self, "demo", None), "stats", {})),
               "limits": {"boost_strength": round(self.limits.strength, 2), "cancel_prob": self.limits.cancel_prob,
                          "delay_ticks": self.limits.delay_range, "reaction_ticks": self.limits.reaction, **self.limits.stats},
               "overhead_ms": _quant(getattr(self, "_over_ms", [])),
               "archetype": getattr(self, "_archetype", None), "team": self.team, "index": self.index,
               "obs_delay_ticks": self.mux.cfg.obs_delay_ticks,
               "children": [r.name for r in self.hosts],
               "wants_ball_predictions": {r.name: h.wants_ball_predictions for r, h in self.hosts.items()},
               "children_alive": {r.name: bool(h.process and h.process.poll() is None and h._alive) for r, h in self.hosts.items()},
               "child_replies": {r.name: h.replies for r, h in self.hosts.items()},
               "passthrough": self.mux.passthrough, "router_switches": self.mux.router.switches,
               "quirks": {k: v for k, v in vars(self.mux.cfg.quirks).items() if v}, "quirk_edits": self.mux.quirk_edits,
               "same_tick_hits": self.mux.same_tick_hits,
               "live_wait_timeouts": self.mux.live_wait_timeouts,
               "stale_events": self.mux.stale_events, "fallback_ticks": self.mux.fallback_ticks,
               "driver": self.mux.driver.name, "bot": self.name,
               "seen_players": getattr(self, "_seen_players", None),}
        if os.environ.get("META_STATS"):
            Path(os.environ["META_STATS"]).write_text(json.dumps(out))
        else:
            (RUNTIME / f"meta_stats_{_safe(self.name)}.json").write_text(json.dumps(out))
            (RUNTIME / "meta_stats.json").write_text(json.dumps(out))

    def retire(self):
        if getattr(self, "_step_ms", None) and hasattr(self, "mux"):
            self._write_stats(live=False)
        for h in getattr(self, "hosts", {}).values():
            h.stop()


if __name__ == "__main__":
    MetaBot("meta/ranked").run(wants_match_communications=False, wants_ball_predictions=True)