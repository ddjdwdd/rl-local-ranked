"""Bot cosmetics roll (user 2026-12-11): car preset, banner and title per bot, from config/cosmetics.json.

Car (RLBot loadout file per car, `loadout_file` in the match TOML):
  - random preset: random Octane-hitbox body + random items; 20% up to Plat 2, then falling linearly to SSL
  - pro Octane / pro Fennec (3 : 5 of the rest): TW/black/grey body, clean decal, painted wheels, plain boost,
    no topper / antenna, standard trail, accent colour from a colour scheme
Banner: 50% a rank banner of the bot's rank (75% free-to-play seasons, 25% pre-F2P), else any banner.
Title: 75% ranked / tournament: below Champion an F2P-season tournament-winner title of its rank; from Champion
  a Grand Champion title with 0-15% (rising per rank), else its rank's tournament title; 25% any other title.
Banner and title are written to runtime/current_match.json; showing them in game is the plugin's job.
"""
import colorsys
import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "rl_data"
TIERS = ["B1", "B2", "B3", "S1", "S2", "S3", "G1", "G2", "G3", "P1", "P2", "P3",
         "D1", "D2", "D3", "C1", "C2", "C3", "GC1", "GC2", "GC3", "SSL"]
FAMILY = {"B": "Bronze", "S": "Silver", "G": "Gold", "P": "Platinum", "D": "Diamond", "C": "Champion",
          "GC": "GrandChampion", "SSL": "SupersonicLegend"}
PAINTS = list(range(19))          # 0 none .. 18 Platinum (rlbotgui paint table)


def family(tier: str) -> str:
    return FAMILY["SSL" if tier == "SSL" else "GC" if tier.startswith("GC") else tier[0]]


def load_items(path=DATA / "items.csv") -> dict[str, list[dict]]:
    slots: dict[str, list[dict]] = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["id"] = int(r["id"])
            slots.setdefault(r["slot"], []).append(r)
    return slots


def load_titles(path=DATA / "titles.json") -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["Titles"]


def team_colors(path=DATA / "palettes.json") -> dict[str, list[int]]:
    """Clean primary colours per team: saturated blues (blue team) / oranges (orange team) from the palettes."""
    pal = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for team, (lo, hi) in (("blue", (195, 245)), ("orange", (12, 40))):
        out[team] = [i for i, (r, g, b) in enumerate(pal[team])
                     if lo <= colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0] * 360 <= hi]
    return out


def random_prob(tier: str, p: dict) -> float:
    i, i0 = TIERS.index(tier), TIERS.index(p["random_until"])
    if i <= i0:
        return p["random_prob"]
    return p["random_prob"] + (p["random_prob_ssl"] - p["random_prob"]) * (i - i0) / (len(TIERS) - 1 - i0)


class Cosmetics:
    def __init__(self, cfg: dict, items=None, titles=None, colors=None):
        self.cfg = cfg
        self.items = items if items is not None else load_items()
        self.titles = titles if titles is not None else load_titles()
        self.colors = colors if colors is not None else team_colors()
        self.body_name = {r["id"]: r["name"] for r in self.items.get("Body", [])}

    # ------------------------------------------------------------------ car
    def _ids(self, slot):
        return [r["id"] for r in self.items.get(slot, [])]

    def _random_decal(self, body_id, rng):
        name = self.body_name.get(body_id, "")
        own = [r["id"] for r in self.items.get("Skin", []) if r["name"].startswith(name + ":")]
        return rng.choice(own) if own and rng.random() < 0.8 else 0

    def _colors(self, team, scheme, rng):
        acc = self.cfg["accent_colors"]
        primary = rng.choice(self.colors[team])
        accent = {"black_accent": acc["black"], "white_accent": acc["white"], "grey_accent": acc["grey"],
                  "team_dark_accent": rng.choice(acc["team_dark"][team])}[scheme]
        return primary, accent

    def car(self, tier: str, team: str, rng: random.Random) -> dict:
        p = self.cfg["presets"]
        rp = random_prob(tier, p)
        u = rng.random()
        if u < rp:
            return self._random_car(team, rng)
        kind = "octane" if (u - rp) < (1 - rp) * p["octane_share"] / (p["octane_share"] + p["fennec_share"]) else "fennec"
        return self._pro_car(kind, team, rng)

    def _random_car(self, team, rng):
        body = rng.choice(self.cfg["octane_hitbox_bodies"]["ids"])
        primary = rng.choice(range(70))
        return {"preset": "random", "team_color_id": primary, "custom_color_id": rng.randrange(105),
                "car_id": body, "decal_id": self._random_decal(body, rng),
                "wheels_id": rng.choice(self._ids("Wheels")), "boost_id": rng.choice(self._ids("Boost")),
                "antenna_id": rng.choice([0] + self._ids("Antenna")), "hat_id": rng.choice([0] + self._ids("Hat")),
                "paint_finish_id": 0, "custom_finish_id": 0, "engine_audio_id": 0,
                "trails_id": rng.choice(self._ids("SupersonicTrail")),
                "goal_explosion_id": rng.choice(self._ids("GoalExplosion")),
                "paint": {k: rng.choice(PAINTS) for k in ("car_paint_id", "decal_paint_id", "wheels_paint_id",
                                                          "boost_paint_id", "antenna_paint_id", "hat_paint_id",
                                                          "trails_paint_id", "goal_explosion_paint_id")}}

    def _pro_car(self, kind, team, rng):
        pro = self.cfg["pro"]
        decal = (rng.choice(pro["decals"]["universal"]) if rng.random() < pro["universal_decal_prob"]
                 else rng.choice(pro["decals"][kind]))
        scheme = rng.choice(pro["schemes"])
        primary, accent = self._colors(team, scheme, rng)
        body_paint = rng.choice(pro["body_paints"])
        # wheels: same paint as the body, or the clean contrast (black / titanium white)
        wheel_paint = rng.choice([body_paint, 3 if scheme == "white_accent" or body_paint == 12 else 12, 3, 12])
        return {"preset": f"pro_{kind}", "scheme": scheme, "team_color_id": primary, "custom_color_id": accent,
                "car_id": pro["body"][kind], "decal_id": decal, "wheels_id": rng.choice(pro["wheels"]),
                "boost_id": rng.choice(pro["boosts"]), "antenna_id": 0, "hat_id": 0,
                "paint_finish_id": 0, "custom_finish_id": 0, "engine_audio_id": 0, "trails_id": 0,
                "goal_explosion_id": rng.choice(pro["explosions"]),
                "paint": {"car_paint_id": body_paint, "decal_paint_id": rng.choice([0, body_paint]),
                          "wheels_paint_id": wheel_paint, "boost_paint_id": rng.choice([0, 0, 12, 3]),
                          "antenna_paint_id": 0, "hat_paint_id": 0, "trails_paint_id": 0,
                          "goal_explosion_paint_id": 0}}

    # ------------------------------------------------------------------ banner / title
    def banner(self, tier: str, rng: random.Random) -> dict:
        b = self.cfg["banners"]
        fam = family(tier)
        if rng.random() < b["rank_prob"]:
            f2p = rng.random() < b["f2p_share"] or fam not in b["pre_f2p"]
            return {"banner_id": rng.choice(b["f2p" if f2p else "pre_f2p"][fam]), "kind": "f2p" if f2p else "pre_f2p"}
        return {"banner_id": rng.choice(self._ids("PlayerBanner")), "kind": "random"}

    def _tournament_titles(self, fam, seasons):
        key = {"SupersonicLegend": "SuperSonicLegend_[12]"}.get(fam, fam + "_2")
        pat = re.compile(rf"^AutoTour_(\d+)_{key}$")
        return [t for t in self.titles if (m := pat.match(t["ID"])) and seasons[0] <= int(m.group(1)) <= seasons[1]]

    def _gc_titles(self, seasons):
        # F2P Grand Champion titles: Season15GrandChampion = 'S1 Grand Champion' (season n = 14 + n)
        out = []
        for t in self.titles:
            m = re.match(r"^Season(\d+)GrandChampion$", t["ID"])
            if m and seasons[0] <= int(m.group(1)) - 14 <= seasons[1]:
                out.append(t)
        return out

    def title(self, tier: str, rng: random.Random, rule_tier: str | None = None) -> dict:
        c = self.cfg["titles"]
        seasons = c["f2p_seasons"]
        if rng.random() < c["ranked_prob"]:
            if rng.random() < c["gc_title_prob"].get(rule_tier or tier, 0.0):
                t = rng.choice(self._gc_titles(seasons))
                return {"title_id": t["ID"], "text": t["Text"], "kind": "gc"}
            t = rng.choice(self._tournament_titles(family(tier), seasons))
            return {"title_id": t["ID"], "text": t["Text"], "kind": "tournament"}
        bad = set(c["random_exclude_categories"])
        pool = [t for t in self.titles if t.get("Category") not in bad
                and not re.search(r"(?i)tournament|pentathlon|champion|winner|supersonic legend|world cup|free player|\{", t["Text"])]
        t = rng.choice(pool)
        return {"title_id": t["ID"], "text": t["Text"], "kind": "random"}

    def roll(self, tier: str, team: str, rng: random.Random, rule_tier: str | None = None) -> dict:
        """rule_tier (2s equivalent, user 2026-12-12) drives the probabilities; banner and tournament title show `tier`."""
        rt = rule_tier or tier
        return {"loadout": self.car(rt, team, rng), "banner": self.banner(tier, rng), "title": self.title(tier, rng, rt)}


def render_loadout_toml(lo: dict) -> str:
    """RLBot loadout file; the same loadout under both team tables (the server picks by team)."""
    keys = ("team_color_id", "custom_color_id", "car_id", "decal_id", "wheels_id", "boost_id", "antenna_id", "hat_id",
            "paint_finish_id", "custom_finish_id", "engine_audio_id", "trails_id", "goal_explosion_id")
    L = []
    for t in ("blue_loadout", "orange_loadout"):
        L.append(f"[{t}]")
        L += [f"{k} = {int(lo[k])}" for k in keys]
        L += ["", f"[{t}.paint]"] + [f"{k} = {int(v)}" for k, v in lo["paint"].items()] + [""]
    return "\n".join(L)
