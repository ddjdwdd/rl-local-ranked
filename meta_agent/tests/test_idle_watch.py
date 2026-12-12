"""user 2026-12-12 'bots randomly pause': MetaBot records stand-still stretches >= 0.75 s in Active play."""
from types import SimpleNamespace

from rlbot import flat

from meta_agent.meta_bot import MetaBot
from meta_agent.synth import make_game_packet


class Role:
    name = "BASE"


def bot():
    host = SimpleNamespace(replies=0)
    return SimpleNamespace(index=0, hosts={Role(): host}, _step_ms=[]), host


def feed(b, host, n, vel, out):
    for i in range(n):
        b._step_ms.append(1.0)
        host.replies += 1
        MetaBot._idle_watch(b, make_game_packet(i, car_pos=(0, 0, 17), car_vel=vel, match_phase=flat.MatchPhase.Active), out, "BASE")


def test_long_stand_still_is_recorded_with_zero_controls():
    b, host = bot()
    feed(b, host, 120, (0, 0, 0), flat.ControllerState())
    feed(b, host, 1, (1200, 0, 0), flat.ControllerState(throttle=1.0))
    (e,) = b._idle_events
    assert e["ticks"] == 120 and e["zero_ticks"] == 120 and e["drivers"] == {"BASE": 120}
    assert e["replies_during"]["BASE"] == 120          # child kept answering every tick


def test_short_stops_are_ignored():
    b, host = bot()
    feed(b, host, 60, (0, 0, 0), flat.ControllerState(throttle=1.0))
    feed(b, host, 1, (1200, 0, 0), flat.ControllerState(throttle=1.0))
    assert b._idle_events == []
