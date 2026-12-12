"""user 2026-12-11: boost management rising from Gold 2, fewer / less accurate challenge jumps from Plat 1."""
import json
from pathlib import Path

import pytest
from rlbot import flat

from meta_agent.meta_bot import build_limits
from meta_agent.router import Role
from meta_agent.skill_limits import TIERS, SkillLimits, boost_strength
from meta_agent.synth import make_field_info, make_game_packet

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "config" / "skill_limits.json").read_text(encoding="utf-8"))
FIELD = make_field_info()
NO_REACTION = {**CFG, "reaction": {}}       # jump / boost tests look at single ticks; the equalizer is tested apart


def lim(tier="D3", kilobyte=("BASE",), cfg=NO_REACTION):
    return SkillLimits(cfg, tier, 0, FIELD, kilobyte, seed=1)


def cs(**kw):
    kw.setdefault("throttle", 1.0)
    return flat.ControllerState(**kw)


def test_boost_strength_rises_from_gold_2():
    values = [boost_strength(t, CFG) for t in TIERS]
    assert values[:TIERS.index("G2")] == [0.0] * TIERS.index("G2")
    rising = values[TIERS.index("G2"):]
    assert all(b > a for a, b in zip(rising, rising[1:])) and rising[-1] == pytest.approx(1.0)
    assert boost_strength("D3", CFG) == pytest.approx(0.65)


def test_challenge_nerf_starts_at_plat():
    assert lim("G3").cancel_prob == 0 and lim("G3").delay_range is None
    for t in ("P1", "D3", "SSL"):
        jd = CFG["jump_delay"]
        assert lim(t).cancel_prob == CFG["challenge"]["cancel_prob"] and lim(t).delay_range == (jd["min_ticks"], jd["max_ticks"])


def challenge_packet(frame=1, airborne=False, ball=(0, 600, 93), vel=(0, 0, 0), opp=(0, 900, 17), **kw):
    return make_game_packet(frame, car_pos=(0, 0, 17), ball_pos=ball, ball_vel=vel, opp_pos=opp, airborne=airborne, **kw)


def count_cancelled(l, n=400, **kw):
    cancelled = 0
    for i in range(n):
        l.apply(cs(), challenge_packet(**kw), "GROUND")
        cancelled += not l.apply(cs(jump=True), challenge_packet(**kw), "GROUND").jump
        for _ in range(61):
            l.apply(cs(), challenge_packet(**kw), "GROUND")
    return cancelled


def test_configured_share_of_challenge_jumps_is_cancelled():
    p = CFG["challenge"]["cancel_prob"]
    assert abs(count_cancelled(lim()) - 400 * p) <= 4 * (400 * p * (1 - p)) ** 0.5 + 1


@pytest.mark.parametrize("kw", [
    {"opp": (3000, 3000, 17)},                              # nobody on the ball: not a challenge
    {"ball": (0, -1500, 93), "vel": (0, -1200, 0), "opp": (0, -1700, 17)},   # shot at the own net: a save
    {"match_phase": flat.MatchPhase.Kickoff},
])
def test_other_jumps_are_never_cancelled(kw):
    assert count_cancelled(lim(), n=100, **kw) == 0


def test_cancelled_jump_stays_released_then_works_again():
    l = lim(cfg={**NO_REACTION, "challenge": {"from_tier": "P1", "cancel_prob": 1.0}})
    held = [l.apply(cs(jump=True), challenge_packet(), "GROUND").jump for _ in range(40)]
    assert held == [False] * 40
    for _ in range(30):
        l.apply(cs(), challenge_packet(), "GROUND")
    assert l.apply(cs(jump=True), challenge_packet(opp=(3000, 3000, 17)), "GROUND").jump is True


def test_kilobyte_challenge_jump_arrives_late_and_whole():
    cfg = {**NO_REACTION, "challenge": {"cancel_prob": 0.0}, "jump_delay": {"from_tier": "P1", "min_ticks": 4, "max_ticks": 4},
           "boost": {}}
    l = lim(cfg=cfg)
    for _ in range(10):
        l.apply(cs(), challenge_packet(), "BASE")
    out = [l.apply(cs(jump=True, pitch=-0.5), challenge_packet(), "BASE") for _ in range(8)]
    assert [o.jump for o in out] == [False] * 4 + [True] * 4
    assert [o.pitch for o in out[:4]] == [0.0] * 4 and out[4].pitch == -0.5      # inputs shift together


def test_other_children_are_not_delayed():
    cfg = {**NO_REACTION, "challenge": {"cancel_prob": 0.0}, "boost": {}}
    assert lim(cfg=cfg).apply(cs(jump=True), challenge_packet(), "GROUND").jump is True


def full_strength():
    return lim("SSL", cfg={**NO_REACTION, "challenge": {}, "jump_delay": {}})


def test_no_boost_wasted_at_supersonic():
    p = make_game_packet(1, car_pos=(0, -2000, 17), car_vel=(0, 2250, 0), ball_pos=(0, -1000, 93), boost=80)
    assert full_strength().apply(cs(boost=True), p, "BASE").boost is False
    slow = make_game_packet(1, car_pos=(0, -2000, 17), car_vel=(0, 900, 0), ball_pos=(0, -1000, 93), boost=80)
    assert full_strength().apply(cs(boost=True), slow, "BASE").boost is True
    assert full_strength().apply(cs(boost=True), make_game_packet(1, car_vel=(0, 2250, 0), airborne=True), "BASE").boost is True


def pad_packet(boost=10.0, ball=(0, 3000, 93), **kw):
    """Car 600 uu short of the small pad at (0, -2816), heading 12 degrees off it."""
    kw.setdefault("car_yaw", 1.5708 + 0.2)
    return make_game_packet(1, car_pos=(0, -3416, 17), car_vel=(0, 1200, 0), ball_pos=ball, boost=boost, **kw)


def test_low_tank_steers_onto_a_pad_on_the_way():
    out = full_strength().apply(cs(), pad_packet(), "BASE")
    assert out.steer < -0.3 and out.throttle == 1.0        # car yaw is past the pad -> steer left


@pytest.mark.parametrize("kw,controls", [
    ({"boost": 90.0}, {}),                                  # enough boost
    ({"ball": (0, -2800, 93)}, {}),                         # ball right there: play it
    ({}, {"jump": True}),
    ({}, {"steer": 0.9}),                                   # bot is turning hard: leave it
    ({"ball": (0, -3000, 93), "ball_vel": (0, -1500, 0)}, {}),   # defending
])
def test_no_pad_detour(kw, controls):
    c = cs(**controls)
    assert full_strength().apply(c, pad_packet(**kw), "BASE").steer == c.steer


def test_below_gold_2_and_ladder_untouched():
    c = cs(jump=True, boost=True)
    for l in (lim("G1"), lim(None)):
        assert l.apply(c, challenge_packet(), "BASE") is c and not l.active()
    roster = {Role.BASE: type("S", (), {"command": ["x/KilobyteReduced/GGLBot.exe"], "cwd": "x"})()}
    assert not build_limits({"archetype": "L03", "tier": "SSL"}, roster, 0, FIELD).active()
    on = build_limits({"archetype": "A28", "tier": "D3"}, roster, 0, FIELD)
    assert on.active() and on.kilobyte_roles == {"BASE"}


def test_equalizer_reaction_delay_rises_from_gold_2():
    from meta_agent.skill_limits import reaction_ticks
    ticks = [reaction_ticks(t, CFG) for t in TIERS]
    assert ticks[:TIERS.index("G2")] == [0] * TIERS.index("G2")
    assert ticks[TIERS.index("G2")] == CFG["reaction"]["start_ticks"] and ticks[-1] == CFG["reaction"]["ssl_ticks"]
    assert all(b >= a for a, b in zip(ticks, ticks[1:]))


def test_equalizer_delays_every_control_by_n_ticks():
    cfg = {**CFG, "boost": {}, "challenge": {}, "jump_delay": {}, "reaction": {"from_tier": "G2", "start_ticks": 3,
                                                                              "ssl_ticks": 3}}
    l = lim(cfg=cfg)
    far = challenge_packet(opp=(3000, 3000, 17))
    out = [l.apply(cs(steer=i / 10), far, "GROUND").steer for i in range(8)]
    assert out == pytest.approx([0.0, 0.0, 0.0, 0.0, 0.1, 0.2, 0.3, 0.4])


def test_equalizer_off_outside_active_play():
    cfg = {**CFG, "reaction": {"from_tier": "G2", "start_ticks": 3, "ssl_ticks": 3}}
    l = lim(cfg=cfg)
    kick = challenge_packet(match_phase=flat.MatchPhase.Kickoff)
    assert l.apply(cs(steer=0.7), kick, "GROUND").steer == 0.7
