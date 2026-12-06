"""Print skill fields of the Competitive GFxData_Playlist_TA rows (Id 10/11): python scripts/rows_dump.py"""
import sys; sys.path.insert(0, "scripts")
import ue3_inst as I
cls = [o for o in I.H if I.cn(o) == "Class" and I.nm(o) == "GFxData_Playlist_TA"][0]
m = I.members(cls); keys = ["PlayerCount","Id","KeyName","SkillTier","SkillDivision","SkillMatchesPlayed","SkillPlacementMatchesPlayed","SkillMMR","PrevSkillTier","PrevSkillDivision","bPlayerSkillsUpdated","bCompletedPlacementMatches"]
for o in [o for o in I.H if I.cn(o) == "GFxData_Playlist_TA"]:
    s = I.show(o, {k: m[k] for k in keys})
    if s["Id"] in (10, 11): print(hex(o), {k: s[k] for k in keys})
