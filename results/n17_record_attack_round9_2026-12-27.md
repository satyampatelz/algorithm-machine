# n=17 record attack — 2026-12-27 (nauva round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **71 abhi nahi mila.** Sabse chhota sahi formula **72** hi hai
(round 7, do basin, proof PASS). Size-71 best **errors=1** hi hai.
Record claim bilkul nahi hai. Seed source har jagah own construction
(round-7 correct-72 deletion basin + round-8 perturbed fresh net; koi
published network nahi). Kul reheat evals **>=3.01 crore exact**
(har candidate saare 131,072 input par) + CP-SAT 1678s.
Budget ~2 ghante wall, 4 core.

Note: pehle phase ke worker 5400s ki jagah ~4282s par bahar se
SIGTERM se band hue (fresh-cool worker 2700s ki jagah ~1809s par);
per-incumbent save ki wajah se best net bache rahe. Phir 1200s ka
dusra phase chaar worker par pura chala. Evals ginati completed
cycle tak ki hai, adhoore cycle ke evals isme nahi hain.

## Phase 1+2 — layer reheat size-71 (`layer_reheat2.c`)

| Daud | Seed / Depth / Schedule | Evals | Best exact errors |
|---|---|---|---|
| A seed5555 thi0.8 pert8 | delA / 12 | 8,046,570 | 1 |
| B seed6666 thi1.3 pert10 | delB / 13 | 7,366,696 | 1 |
| C seed9999 thi2.0 pert14 | fresh perturbed (errors13) / 12 | 7,805,211 | **2** |
| D seed12121 thi0.7 pert6 | C incumbent (errors7) / 12 | 3,100,215 | 2 |
| A2 seed31313 thi0.6 pert5 | A / 12, 1200s | 963,358 | 1 |
| B2 seed41414 thi1.0 pert12 | B / 13, 1200s | 926,037 | 1 |
| C2 seed51515 thi0.9 pert7 | C / 12, 1200s | 939,576 | 2 |
| D2 seed61616 thi0.5 pert4 | D / 12, 1200s | 973,010 | 2 |

Fresh region (C) errors 13 → 7 → **2** tak aaya: ye teesra alag
basin hai jo errors=1 wale dono basin se alag hai, lekin 0 tak
nahi gaya. Saare incumbent `diag8.py` se alag exact judge me
dobara verify hue. Tests 17/17 OK.

## Phase 3 — CP-SAT exact-objective, chhota window

`cpsat_minimize2.py`, full 131,072 input pool (prefix-state dedupe
se objective exact), width 14, max-changes 14, workers=1,
memory cap 1100MB, hint/decision-strategy base se:

- Window [20,34) delA basin: 2282 distinct state, 872s,
  objective **1000** (base ke barabar) kabhi toota nahi, ek hi
  incumbent (base khud, changed=0).
- Window [40,54) delB basin: 209 distinct state, 806s,
  objective **1000**, ek hi incumbent (base khud).

Matlab in do window ke andar 14 badlav tak me bhi errors=1 se
neeche ka koi candidate solver ko nahi mila (timeout par FEASIBLE,
optimality proof nahi hai).

## Chhoda kya aur kyun

- CP-SAT aur chauda window: round 6-7 me width-16/24 bhi objective
  1000 nahi tod paya; is round chhota window bhi wahi raha, isliye
  solver par aur budget nahi lagaya.
- Shaped fitness: round 8 me gradient kamzor nikla, dobara nahi.

## Sach wali baat

71 ki deewaar ab teen basin par dikh rahi hai: do basin errors=1,
fresh basin errors=2. ~3 crore aur exact evals ke baad bhi 0 nahi
aaya. Duniya ka best 71 hai, hum 72 par hain, record 70 hai.
Agla kadam: fresh errors=2 basin par bahut lambi reheat (ye basin
abhi sabse "zinda" hai), ya dono errors=1 basin par ghanton ki
daud zyada cycle ke saath, ya CP-SAT ko ek hi window par bahut
lambi budget dekar optimality ke paas jana.

Resume:
`./layer_reheat2 7200 71717 12 71 results/n17_layer_reheat71_next_fresh.json results/n17_layer_reheat71_round9_c_fresh_d12.json 0.9 7 300 0.08`
`./layer_reheat2 7200 81818 12 71 results/n17_layer_reheat71_next_a.json results/n17_size71_from72del1_errors1_round7.json 0.8 8 300 0.1`
