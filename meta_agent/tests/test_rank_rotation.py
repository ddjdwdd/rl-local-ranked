import random

from meta_agent.rank_rotation import apply_rank_rotation, rank_values
from meta_agent.router import BallView, CarView, Role, Router, RouterConfig, RouterContext


def test_depth_rises_and_mistakes_fall_with_rank():
    d = [rank_values(t, "1v1") for t in ("B1", "S2", "G2", "P2", "D2", "C2", "GC2", "SSL")]
    assert [x[0] for x in d] == sorted(x[0] for x in d) and [x[1] for x in d] == sorted((x[1] for x in d), reverse=True)
    assert rank_values("D2", "1v1") == (2200, 0.16) and rank_values("D2", "2v2") == (2200, 0.17)
    assert rank_values("P2", "1v1")[0] < rank_values("P3", "1v1")[0] < rank_values("D1", "1v1")[0] < 2200
    assert rank_values(None, "1v1") is None


def test_rank_sets_depth_and_archetype_style_is_capped():
    c = apply_rank_rotation(RouterConfig(), "SSL", "1v1")
    assert c.defense_depth_y == 5120 - 3400 and c.rotation_mistake == 0.015
    deep = apply_rank_rotation(RouterConfig(defense_depth_y=0.0), "SSL", "1v1")
    assert deep.defense_depth_y == 5120 - 3400 * 1.15
    assert apply_rank_rotation(RouterConfig(), None, "1v1") == RouterConfig()


def test_mistake_delays_defense_once_per_situation():
    car = CarView(pos=(0.0, 0.0, 17.0), vel=(0.0, 0.0, 0.0), boost=0.0, has_wheel_contact=True, team=0)
    ball = BallView(pos=(0.0, -4500.0, 93.0), vel=(0.0, 0.0, 0.0))
    r = Router(RouterConfig(rotation_mistake=1.0, hysteresis_ticks=0), {Role.BASE, Role.DEFENSE}, rng=random.Random(1))
    roles = [r.step(car, ball, RouterContext()) for _ in range(90)]
    assert roles[0] == Role.BASE and roles[-1] == Role.DEFENSE and r.mistakes == 1
    ok = Router(RouterConfig(hysteresis_ticks=0), {Role.BASE, Role.DEFENSE})
    assert ok.step(car, ball, RouterContext()) == Role.DEFENSE and ok.mistakes == 0


def test_specialist_also_defends_when_there_is_no_defense_child():
    from meta_agent.mux import Mux, MuxConfig

    class Child:
        def send_packet(self, p): pass
        def poll_input(self): return None

    on = Mux({Role.BASE: Child(), Role.AERIAL: Child()}, MuxConfig(defense_alias=True), 0)
    assert on.aliases == {Role.DEFENSE: Role.AERIAL} and Role.DEFENSE in on.router.available
    g = Mux({Role.BASE: Child(), Role.GROUND: Child()}, MuxConfig(defense_alias=True), 0)
    assert g.aliases == {Role.DEFENSE: Role.GROUND}
    real = Mux({Role.BASE: Child(), Role.DEFENSE: Child(), Role.AERIAL: Child()}, MuxConfig(defense_alias=True), 0)
    assert real.aliases == {}
    assert Mux({Role.BASE: Child()}, MuxConfig(defense_alias=True), 0).aliases == {}
    assert Mux({Role.BASE: Child(), Role.AERIAL: Child()}, MuxConfig(), 0).aliases == {}
