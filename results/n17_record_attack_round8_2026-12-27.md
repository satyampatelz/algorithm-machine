# n=17 record attack — 2026-12-27 (aathva round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **71 abhi nahi mila.** Sabse chhota sahi formula **72** hi hai
(round 7, do basin, proof PASS). Size-71 best **errors=1** — kai alag
net me, lekin 0 nahi hua. Record claim bilkul nahi hai.
Seed source har jagah own construction (round-7 correct-72 deletion
basin; koi published network nahi). Budget ~85 minute wall, 4 core.
Kul evals: reheat/shaped **2.82 crore** + beam **1.50 crore** =
**~4.32 crore exact evals** (har candidate saare 131,072 input par).

## Phase 1 — layer reheat size-71 (`layer_reheat2.c`, naya)

Round-7 `layer_reheat.c` me temp/perturbation/slice bahar se badalne
ke parameter jode. Dono errors=1 basin, depth 11/12/13 ghumaya,
schedules round 7 se alag (thanda/garam, chhota/bada perturbation).

| Daud | Seed / Depth | Evals | Seconds | Best exact errors |
|---|---|---|---|---|
| A seed555 thi0.7 pert6 | delA / 12 | 3,324,096 | 2400 | 1 |
| B seed666 thi1.6 pert12 | delB / 13 | 3,293,248 | 2400 | 1 |
| C seed777 thi300 (fresh) | delA squeeze / 11 | 3,579,053 | 2400 | 29 |
| D seed888 thi0.5 pert4 | delB / 12 | 3,378,253 | 2400 | 1 |
| D-pert seed888 thi2.5 | perturbed72 seed / 12 | 3,006,862 | 2400 | 13 |

C fresh depth-11 ilaaka errors 18,534 se 29 tak aaya — naya region
hai lekin 71 ke liye abhi door. Crossover seed pehle exact check me
errors=58,833 aaya, isliye drop kiya (splice formula tod deta hai);
uski jagah perturbed-72 seed (errors=107) chalaya, 13 tak aaya.

## Phase 2 — shaped fitness + beam repair

- Shaped reheat (`layer_reheat3.c`): fitness = errors*100 +
  pair-inversions/10000, exact errors alag track. E (d12, thi100)
  3,131,303 evals, F (d13, thi60) 3,041,546 evals, dono 2400s —
  best errors=**1** hi raha. Gradient errors=1 ke paas kamzor hai
  (inversions < 10,000), isliye shaped ne plain reheat ko nahi haraya.
- Beam repair size-71 (`beam_repair71.c`, beam 300, 4 level
  coordinated changes, exact judge): delA par 7,380,585 evals/817s,
  delB par 7,626,285 evals/846s — dono global_best errors=**1**,
  level-4 beam ke saare net errors=1. Matlab 4 coordinated badlav
  ke andar bhi 0 nahi hai (is beam ke andar; proof nahi hai).
- Extra reheat: I (d11, C incumbent se) 2,825,357 evals errors=64
  (seed re-layering ne incumbent bigada — ye rasta kamzor), J (d13,
  delA) 2,628,299 evals errors=1.

Saare errors=1 incumbent `diag8.py` se alag exact judge me dobara
verify hue. Tests 17/17 OK.

## Chhoda kya aur kyun

- Crossover of correct-72 nets: seed errors 58,833, bekaar.
- Shaped fitness is scale par: gradient nahi mila, aage nahi badhaya.
- Depth-11 fresh: 29 tak aaya, lekin errors=1 basin se bahut peeche;
  budget wahi lagaya jahan 1 galti bachi hai.

## Sach wali baat

71 ki deewaar 72 wali se sakht hai: do basin, reheat ke kai schedule,
shaped fitness aur 4-level beam — sab errors=1 par rukte hain.
Duniya ka best 71 hai, hum 72 par hain, record 70 hai. Agla kadam:
bahut lambi reheat daud (ghanton, zyada cycle) dono basin par, ya
CP-SAT exact-objective shallow basin ke chhote window par, ya fresh
depth-12/13 region ko errors<10 tak laakar naya basin banana.

Resume:
`gcc -O3 -march=native -o layer_reheat2 layer_reheat2.c -lm && ./layer_reheat2 7200 5555 12 71 results/n17_layer_reheat71_next.json results/n17_size71_from72del1_errors1_round7.json 0.8 8 300 0.1`
`./layer_reheat2 7200 6666 13 71 results/n17_layer_reheat71_next13.json results/n17_size71_from72layer13del_errors1_round7.json 1.3 10 360 0.2`
