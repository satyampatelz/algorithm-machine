# n=17 record attack — 2026-12-27 (saatva round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **72 MIL GAYA — do alag sahi 72 formula, dono proof PASS.**
Sabse chhota sahi formula ab **72 step** hai (pehle 73 tha). 71 abhi
nahi mila (best errors=1, do basin), 70 record abhi door hai — record
claim bilkul nahi hai. Seed source har jagah own construction (round-6
layer net / Batcher-shrink basin; koi published network nahi).
Budget ~75 minute wall, 4 core (layer reheat 2 process + CP-SAT 2 worker).

## 1. Layer reheat (`layer_reheat.c`, naya) — yahi jeeta

Round-6 ke depth-12 errors=11 net se shuru. Purani layer khoj temp
3000 se shuru karke net tod deti thi; reheat me cycle-wise temp
6–12 → 0.15, har cycle global best se 1–8 random perturbation,
layer-preserving moves + kabhi-kabhi layer-breaking pair change +
kabhi 2-move compound. Fitness exact errors, saare 131,072 input,
bit-parallel. Har incumbent turant save.

| Daud | Depth | Evals | Seconds | Best exact errors |
|---|---|---|---|---|
| seed111 | 12 | 2,026,639 | 1928 | **0 — sahi 72** |
| seed222 | 13 | 4,191,961 | 3221 | **0 — sahi 72 (dusra basin)** |

Rasta: 11 → 8 (123s) → 7 → 2 (1119s) → 1 (1776s) → **0 (1928s)**.
Dono formula `proof.py` se alag plain simulation me verify:
**PASS, saare 131,072 binary input sahi sort** (0-1 principle).
Files: `n17_correct_size72_layer12_round7.json`,
`n17_correct_size72_layer13_round7.json`.

Deletion diagnostic (72 se ek step hatao, 71 banta hai):
- Depth-12 net: step 45 (1-3) hatao → 71 errors=**1**; dusra best 27.
- Depth-13 net: step 66 (1-2) hatao → 71 errors=**1**; dusra best 15.
Matlab 71 se bhi sirf 1 galti door hain, do alag basin me.

## 2. CP-SAT exact-objective, width-16 rotated windows

`cpsat_minimize2.py` me `--fixed-search` joda (decision strategy
comparator wires par + FIXED_SEARCH, hint base net se). Saare input
(131,072), prefix-state dedupe, objective exact, max 16 badlav.

| Basin | Window | States | Seconds | Objective |
|---|---|---|---|---|
| seed202 | [56,72) fixed | 55 | 452 | 1000 nahi toota |
| seed202 | [40,56) | 199 | 659 | 1000 nahi toota |
| seed707 | [48,64) fixed | 140 | 558 | 1000 nahi toota |
| seed202 | [32,48) | 396 | ~420 (72 milne par roka) | 1000 nahi toota |

Chhota window bhi solver ko fix nahi de paya; koi window OPTIMAL
prove bhi nahi hua (status FEASIBLE). CP-SAT is problem par abhi
layer reheat se peeche hai.

## 3. 71 par hamla (72 milne ke baad bacha budget)

- Layer reheat size-71, depth-12, errors=1 wale deletion net se:
  3,470,062 evals, 1500s — best errors=**1** hi raha.
- CP-SAT size-71 base par window [24,40) fixed (1538 state, 648s) aur
  [40,56) (281 state, 512s): objective 1000 nahi toota.
- Window [8,24) (13,122 state) OOM kill — early window state bahut
  zyada, model phat gaya. Ye rasta band.

## Chhoda kya aur kyun

- CP-SAT purane errors=1 basin par aur lambi daud: 72 layer se mil
  gaya, wahi budget 71 par lagaya.
- Early-window CP-SAT: state explosion, OOM.

## Sach wali baat

72 milna asli progress hai: paanch basin 73 par atke the, shallow
layer ilaaka (depth 12–13) sahi rasta nikla. Lekin duniya ka best
71 hai — hum abhi bhi 1 step peeche hain, record 70 hai. 71 ke liye
errors=1 wale do naye shallow basin haath me hain; agli daud layer
reheat size-71 dono basin + depth 11/12/13 ghuma kar, zyada cycle.
Tests 17/17 OK.

Resume:
`gcc -O3 -march=native -o layer_reheat layer_reheat.c -lm && ./layer_reheat 3600 555 12 71 results/n17_layer_reheat71_next.json results/n17_size71_from72del1_errors1_round7.json`
`./layer_reheat 3600 666 13 71 results/n17_layer_reheat71_next13.json results/n17_size71_from72layer13del_errors1_round7.json`
