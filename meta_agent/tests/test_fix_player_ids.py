from meta_agent.child_host import fix_player_ids
from meta_agent.synth import make_game_packet


def test_mismatched_human_id_is_replaced_by_config_id():
    p = make_game_packet(1)
    ids = [pl.player_id for pl in p.players]
    cfg = list(ids)
    cfg[1] = 424242
    q = fix_player_ids(p, cfg)
    assert [pl.player_id for pl in q.players] == cfg
    assert q.players[1].name == p.players[1].name and q.balls[0].physics.location.x == p.balls[0].physics.location.x


def test_matching_ids_return_same_packet():
    p = make_game_packet(1)
    assert fix_player_ids(p, [pl.player_id for pl in p.players]) is p
