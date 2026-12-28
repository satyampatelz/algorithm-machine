# n=17 record attack — 2026-12-28 (gyarahva round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71,
hum round 10 me 71 tak pahunch chuke hain — world best matched).
Result: **70 abhi nahi mila, record nahi toota.** Best size-70 ab
**do alag basin me errors=3** hai. Dusra sahi 71 bhi nahi mila
(D2 basin errors=1 hi raha). Seed source har jagah own construction
(round-10 correct-71 deletion basin, perturbed-71 basin, round-9
fresh basin; koi published network nahi). Kul **~5.36 crore exact
evals** (sirf completed cycle gine), tests 17/17 OK, saare incumbent
plain simulation se dobara verify (claimed errors = plain check).

## Phase 1 — cold layer reheat (`layer_reheat2.c`)

Pehli koshish me launch galti: shell `&` ki wajah se sirf E1 worker
chala (baaki teen galat directory me fail), aur wo bhi 55 minute par
bahar se SIGTERM se band hua — 13 completed cycle, 1.53 crore evals,
best errors=3. Phir sahi tareeke se 4 worker, 5400s poora chala:

| Daud | Seed / Depth / Schedule | Evals | Best exact errors |
|---|---|---|---|
| E1 seed212121 thi0.5 pert4 | E deletion basin / 12 | 15,269,177 (13 cycle, SIGTERM) | 3 |
| E3 seed252525 thi0.8 pert6 | E deletion basin / 12 | 9,166,801 | 3 |
| E2 seed232323 thi0.35 pert3 | E deletion basin / 12 | 9,380,623 | 3 |
| D2 seed222222 thi0.6 pert5 | fresh size-71 basin / 13 | 8,870,815 | 1 (size 71) |
| H seed242424 thi0.8 pert7 | perturbed-71 basin errors9 / 13 | 8,874,543 | **5** |

## Phase 2 — schedule badal kar, 2700s budget (445s par SIGTERM)

| Daud | Seed / Depth / Schedule | Evals (completed cycle) | Best exact errors |
|---|---|---|---|
| E4 seed262626 thi0.5 pert4 | E3 incumbent / 12 | 414,210 | 3 |
| E5 seed272727 thi0.25 pert2 | E2 incumbent / 12 | 625,726 | 3 |
| D3 seed282828 thi0.4 pert3 | D2 incumbent / 13 | 574,547 | 1 (size 71) |
| H2 seed292929 thi0.5 pert4 | H incumbent errors5 / 13 | 390,411 | **3** (91s me) |

Phase 2 bahar se SIGTERM se 445 second par band hua; incumbent save
se sab bache. H2 ne H basin ko errors 9 → 5 → **3** kar diya — ye
dusra size-70 errors=3 basin hai (depth 13, E basin se 47/70 pair
common, alag structure). E basin har schedule par errors=3 par atka:
thi0.25 se thi0.8 tak, pert2 se pert6 tak — is basin me gradient
nahi dikh raha.

## Chhoda kya aur kyun

- CP-SAT: round 6-9 me objective 1000 kabhi toota nahi, dropped raha.
- Perturbed seed errors36/133: cores E/D2/H par lage, budget nahi mila.
- E basin par aur wahi schedule: paanch schedule errors=3 par atke,
  aur time dena bekaar lagta hai — H basin ab zyada zinda hai.

## Sach wali baat

Sabse chhota sahi formula ab bhi **71** hai (duniya ke best ke
barabar), record **70 abhi nahi mila**. Size-70 best errors=3 hai,
ab do basin me. 70 hai bhi ya nahi, ye abhi bhi kisi ko nahi pata;
ho sakta hai 71 hi sabse kam ho. Agla kadam: H2 basin (errors=3,
depth 13, abhi bhi gir raha tha) par bahut lambi cold reheat
thi0.5 pert4, E basin ko chhod kar; ya D2 se dusra 71 phir uska
deletion basin.

Resume:
`./layer_reheat2 7200 303030 13 70 results/n17_layer_reheat70_next_h.json results/n17_layer_reheat70_round11_h2_d13.json 0.5 4 240 0.05`
`./layer_reheat2 7200 313131 13 71 results/n17_layer_reheat71_next_d.json results/n17_layer_reheat71_round11_d3_d13.json 0.4 3 180 0.04`
