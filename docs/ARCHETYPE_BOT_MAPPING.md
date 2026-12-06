# Archetype -> bot mapping (Phase 5A)

Source of truth: `config/archetype_bots.json` (hand-editable; regenerate with `.venv/Scripts/python.exe -I scripts/gen_archetype_bots.py`).
BASE = Kilobyte `--skill <tier 1..22>` (author: rank labels are provisional estimates). Necto D1-C3 / Nexto GC1+ for ground. ChronosV2 / SeerV6 / Rain only at GC1+ (their skill level is UNVERIFIED). 2v2 = max 2 children per bot, no ChronosV2 (2v2 support not documented). Party Cannon V2 is not used anywhere (allowed only inside a Platinum slot if you add it).

| ID | Archetype | Tier | 1v1 children (max 3) | 2v2 children (max 2) |
|---|---|---|---|---|
| A01 | Bronze demo-happy | B1 | BASE=Kilobyte B1 | BASE=Kilobyte B1 |
| A02 | Bronze backboard-reader | B2 | BASE=Kilobyte B2 | BASE=Kilobyte B2 |
| A03 | Bronze wall-hugger | B3 | BASE=Kilobyte B3 | BASE=Kilobyte B3 |
| A04 | Bronze power-shooter | B3 | BASE=Kilobyte B3 | BASE=Kilobyte B3 |
| A05 | Silver boost-starver | S1 | BASE=Kilobyte S1 | BASE=Kilobyte S1 |
| A06 | Silver fast-aerial-hopeful | S1 | BASE=Kilobyte S1 | BASE=Kilobyte S1 |
| A07 | Silver greedy-challenger | S2 | BASE=Kilobyte S2 | BASE=Kilobyte S2 |
| A08 | Silver kickoff-gambler | S3 | BASE=Kilobyte S3 | BASE=Kilobyte S3 |
| A09 | Silver dribbler | S3 | BASE=Kilobyte S3 | BASE=Kilobyte S3 |
| A10 | Gold passive-rotator | G1 | BASE=Kilobyte G1 | BASE=Kilobyte G1 |
| A11 | Gold shadow-defender | G1 | BASE=Kilobyte G1 | BASE=Kilobyte G1 |
| A12 | Gold ball-chaser | G2 | BASE=Kilobyte G2 | BASE=Kilobyte G2 |
| A13 | Gold demo-happy | G2 | BASE=Kilobyte G2 | BASE=Kilobyte G2 |
| A14 | Gold backboard-reader | G3 | BASE=Kilobyte G3 | BASE=Kilobyte G3 |
| A15 | Gold wall-hugger | G3 | BASE=Kilobyte G3 | BASE=Kilobyte G3 |
| A16 | Platinum power-shooter | P1 | BASE=Kilobyte P1 | BASE=Kilobyte P1 |
| A17 | Platinum boost-starver | P1 | BASE=Kilobyte P1 | BASE=Kilobyte P1 |
| A18 | Platinum fast-aerial-hopeful | P2 | BASE=Kilobyte P2 | BASE=Kilobyte P2 |
| A19 | Platinum greedy-challenger | P2 | BASE=Kilobyte P2 | BASE=Kilobyte P2 |
| A20 | Platinum kickoff-gambler | P3 | BASE=Kilobyte P3 | BASE=Kilobyte P3 |
| A21 | Platinum dribbler | P3 | BASE=Kilobyte P3 | BASE=Kilobyte P3 |
| A22 | Platinum passive-rotator | P3 | BASE=Kilobyte P3 | BASE=Kilobyte P3 |
| A23 | Diamond shadow-defender | D1 | BASE=Kilobyte D1 + GROUND=Necto | BASE=Kilobyte D1 + GROUND=Necto |
| A24 | Diamond ball-chaser | D1 | BASE=Kilobyte D1 + GROUND=Necto | BASE=Kilobyte D1 + GROUND=Necto |
| A25 | Diamond demo-happy | D1 | BASE=Kilobyte D1 + GROUND=Necto | BASE=Kilobyte D1 + GROUND=Necto |
| A26 | Diamond backboard-reader | D2 | BASE=Kilobyte D2 + GROUND=Necto | BASE=Kilobyte D2 + GROUND=Necto |
| A27 | Diamond wall-hugger | D2 | BASE=Kilobyte D2 + GROUND=Necto | BASE=Kilobyte D2 + GROUND=Necto |
| A28 | Diamond power-shooter | D3 | BASE=Kilobyte D3 + GROUND=Necto | BASE=Kilobyte D3 + GROUND=Necto |
| A29 | Diamond boost-starver | D3 | BASE=Kilobyte D3 + GROUND=Necto | BASE=Kilobyte D3 + GROUND=Necto |
| A30 | Diamond fast-aerial-hopeful | D3 | BASE=Kilobyte D3 + GROUND=Necto | BASE=Kilobyte D3 + GROUND=Necto |
| A31 | Champion greedy-challenger | C1 | BASE=Kilobyte C1 + GROUND=Necto | BASE=Kilobyte C1 + GROUND=Necto |
| A32 | Champion kickoff-gambler | C1 | BASE=Kilobyte C1 + GROUND=Necto | BASE=Kilobyte C1 + GROUND=Necto |
| A33 | Champion dribbler | C1 | BASE=Kilobyte C1 + GROUND=Necto | BASE=Kilobyte C1 + GROUND=Necto |
| A34 | Champion passive-rotator | C2 | BASE=Kilobyte C2 + GROUND=Necto | BASE=Kilobyte C2 + GROUND=Necto |
| A35 | Champion shadow-defender | C2 | BASE=Kilobyte C2 + GROUND=Necto | BASE=Kilobyte C2 + GROUND=Necto |
| A36 | Champion ball-chaser | C2 | BASE=Kilobyte C2 + GROUND=Necto | BASE=Kilobyte C2 + GROUND=Necto |
| A37 | Champion demo-happy | C3 | BASE=Kilobyte C3 + GROUND=Necto | BASE=Kilobyte C3 + GROUND=Necto |
| A38 | Champion backboard-reader | C3 | BASE=Kilobyte C3 + GROUND=Necto | BASE=Kilobyte C3 + GROUND=Necto |
| A39 | Champion wall-hugger | C3 | BASE=Kilobyte C3 + GROUND=Necto | BASE=Kilobyte C3 + GROUND=Necto |
| A40 | Grand Champion power-shooter | GC1 | BASE=Kilobyte GC1 + AERIAL=ChronosV2 + GROUND=Nexto | BASE=Kilobyte GC1 + AERIAL=SeerV6 |
| A41 | Grand Champion boost-starver | GC1 | BASE=Kilobyte GC1 + AERIAL=ChronosV2 + GROUND=Nexto | BASE=Kilobyte GC1 + AERIAL=SeerV6 |
| A42 | Grand Champion fast-aerial-hopeful | GC1 | BASE=Kilobyte GC1 + GROUND=Nexto + DEFENSE=Rain | BASE=Kilobyte GC1 + GROUND=Nexto |
| A43 | Grand Champion greedy-challenger | GC2 | BASE=Kilobyte GC2 + AERIAL=ChronosV2 + GROUND=Nexto | BASE=Kilobyte GC2 + AERIAL=SeerV6 |
| A44 | Grand Champion kickoff-gambler | GC2 | BASE=Kilobyte GC2 + DEFENSE=Rain + GROUND=Nexto | BASE=Kilobyte GC2 + DEFENSE=Rain |
| A45 | Grand Champion dribbler | GC3 | BASE=Kilobyte GC3 + AERIAL=SeerV6 + DEFENSE=Rain | BASE=Kilobyte GC3 + AERIAL=SeerV6 |
| A46 | Grand Champion passive-rotator | GC3 | BASE=Kilobyte GC3 + AERIAL=SeerV6 + DEFENSE=Rain | BASE=Kilobyte GC3 + AERIAL=SeerV6 |
| A47 | SSL shadow-defender | SSL | BASE=Kilobyte SSL + AERIAL=SeerV6 + DEFENSE=Rain | BASE=Kilobyte SSL + AERIAL=SeerV6 |
| A48 | SSL ball-chaser | SSL | BASE=Kilobyte SSL + GROUND=Nexto + AERIAL=SeerV6 | BASE=Kilobyte SSL + GROUND=Nexto |
| A49 | SSL demo-happy | SSL | BASE=Kilobyte SSL + GROUND=Nexto + AERIAL=ChronosV2 | BASE=Kilobyte SSL + GROUND=Nexto |
| A50 | SSL backboard-reader | SSL | BASE=Kilobyte SSL + AERIAL=SeerV6 + GROUND=Nexto | BASE=Kilobyte SSL + AERIAL=SeerV6 |
