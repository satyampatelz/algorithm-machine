# n=17 record attack — 2026-12-27 (dasva round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **71 MIL GAYA — duniya ke best ke barabar.** Sahi 71 formula
proof PASS saare 131,072 binary input par (independent `proof.py`).
Ye **record nahi hai** — record correct 70 hai, wo abhi nahi mila.
Size-70 best **errors=3** hai (correct-71 deletion basin).
Seed source har jagah own construction (round-7 correct-72 deletion
basin, round-9 fresh basin, perturbed correct-72/71; koi published
network nahi). Kul **~3.50 crore exact evals**, 4 worker, wall
~3 ghante 20 minute (setup + 70 hamla samet).

## Phase 1 — lambi layer reheat size-71, 7200s x 4 (`layer_reheat2.c`)

| Daud | Seed / Depth / Schedule | Evals | Best exact errors |
|---|---|---|---|
| A seed81818 thi1.1 pert9 | delA incumbent / 12 | 5,766,040 | 1 |
| B seed91919 thi0.7 pert6 | delB incumbent / 13 | 5,447,190 | 1 |
| C seed71717 thi0.9 pert7 | fresh errors=2 basin / 12 | 5,713,876 | 2 |
| D seed111213 thi2.2 pert12 | fresh perturbed-72 (errors190) / 13 | 5,382,574 | **2** |

Fresh D basin errors 190 se 15 second me 2 tak aaya — chautha alag
basin jo 71 ki deewaar par errors=2 par ruka.

## Phase 2 — schedule badal kar reheat, 2400s budget x 4

| Daud | Seed / Depth / Schedule | Evals (completed cycle) | Best exact errors |
|---|---|---|---|
| A2 seed121212 thi0.5 pert4 slice240 | A incumbent / 12 | 87,965 | **0 — 114s me sahi 71** |
| B2 seed131313 thi1.6 pert12 | B incumbent / 13 | 1,649,841 | 1 |
| C2 seed141414 thi1.4 pert10 | C incumbent / 12 | 1,958,243 | 2 |
| D2 seed151515 thi0.6 pert5 | D incumbent / 13 | 1,838,815 | **1** |

71 milte hi B2/C2/D2 band karke budget 70 par lagaya; unke evals
sirf completed cycle tak gine hain. D2 fresh basin errors 2 → 1 bhi
aa gaya tha. Sahi 71 file: `results/n17_correct_size71_round10.json`,
`python3 cli.py verify` PASS (131,072/131,072). Tests 17/17 OK.
Saare incumbent `diag8.py` exact judge me dobara verify hue.

## Phase 3 — 70 par hamla, 2400s x 4

Deletion diagnostic sahi 71 par: sabse achha deletion step 47
(16-17) → size-70 errors=11 (`n17_size70_from71del_round10.json`).
Perturbed-71 seed p3/p1/p2 errors 47/289/699.

| Daud | Seed / Depth / Schedule | Evals | Best exact errors |
|---|---|---|---|
| E seed171717 thi0.8 pert7 | deletion errors11 / 12 | 1,862,964 | **3** |
| F seed181818 thi1.2 pert8 | p3 errors47 / 12 | 1,849,048 | 133 |
| G seed191919 thi1.8 pert10 | p1 errors289 / 13 | 1,753,142 | 36 |
| H seed202020 thi2.5 pert12 | p2 errors699 / 13 | 1,732,125 | 9 |

70 abhi nahi mila. Deletion basin sabse zinda hai (errors=3, pehle
hi cycle me 7). Perturbed seed garam schedule par peeche rahe.

## Chhoda kya aur kyun

- CP-SAT: round 6-9 me objective 1000 kabhi toota nahi, budget
  pehle hi dropped tha, is round nahi chalaya.
- B2/C2/D2 phase-2 daud: 71 milne par band, budget 70 ko diya.

## Sach wali baat

Sabse chhota sahi formula ab **71** hai — duniya ke best ke barabar,
record (70) se 1 step peeche. 70 wala best formula errors=3 par
hai, matlab 1,31,072 test me sirf 3 jagah galti. 70 hai bhi ya
nahi, ye abhi bhi kisi ko nahi pata; ho sakta hai 71 hi sabse kam
ho. Agla kadam: E basin (errors=3) par bahut lambi thandi reheat
(thi0.5 pert4, jaise A2 ne 71 toda), D2 fresh errors=1 basin se
dusra sahi 71 dhundh kar uska deletion basin, aur sahi 71 ke
mirror/perturbation se naye 70 seed.

Resume:
`./layer_reheat2 7200 212121 12 70 results/n17_layer_reheat70_next_e.json results/n17_layer_reheat70_round10_e_del_d12.json 0.5 4 240 0.05`
`./layer_reheat2 7200 222222 13 71 results/n17_layer_reheat71_next_d2.json results/n17_layer_reheat71_round10_d2_fresh_d13.json 0.6 5 240 0.06`
