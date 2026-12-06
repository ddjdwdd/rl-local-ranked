"""RLBot v5 bot: one car driven by a Mux over several child bot processes."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rlbot import flat
from rlbot.managers import Bot

from meta_agent.child_host import ChildHost
from meta_agent.mux import Mux, MuxConfig
from meta_agent.roster import load_roster

DEFAULT_ROSTER = Path(__file__).resolve().parent.parent / "config" / "roster_phase1.toml"


class MetaBot(Bot):
    def initialize(self):
        roster = load_roster(os.environ.get("META_ROSTER", DEFAULT_ROSTER))
        self.hosts = {
            role: ChildHost(spec.agent_id, spec.command, spec.cwd, self.match_config, self.field_info,
                            self.team, self.index, self.player_id, spec.env)
            for role, spec in roster.items()
        }
        with ThreadPoolExecutor(len(self.hosts)) as ex:  # children take 1-25 s to boot; do it in parallel
            list(ex.map(lambda h: h.start(timeout=180), self.hosts.values()))
        self.mux = Mux(self.hosts, MuxConfig(), self.index)
        self._step_ms = []
        self._roles = {}
        self.logger.info("MetaBot ready with roles: %s", [r.name for r in self.hosts])

    def get_output(self, packet: flat.GamePacket) -> flat.ControllerState:
        t0 = time.perf_counter()
        out = self.mux.step(packet)
        self._step_ms.append((time.perf_counter() - t0) * 1000)
        r = self.mux.active_role.name
        self._roles[r] = self._roles.get(r, 0) + 1
        return out

    def retire(self):
        ms = sorted(getattr(self, "_step_ms", []))
        if ms:
            q = lambda p: ms[min(len(ms) - 1, int(p * len(ms)))]
            out = {"ticks": len(ms), "p50": q(.5), "p95": q(.95), "p99": q(.99), "max": ms[-1], "roles": self._roles}
            Path(os.environ.get("META_STATS", DEFAULT_ROSTER.parent.parent / "runtime" / "meta_stats.json")).write_text(json.dumps(out))
        for h in getattr(self, "hosts", {}).values():
            h.stop()


if __name__ == "__main__":
    MetaBot("meta/ranked").run(wants_match_communications=False, wants_ball_predictions=False)
