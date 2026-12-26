# n=17 record attack — 2026-12-27 (paanchva round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **72 abhi bhi nahi mila.** Sabse chhota sahi formula **73 step**
hai (paanch basin, pehle se), 72 par sabse achha **errors=1** hi hai.
Record claim bilkul nahi hai. Seed source har jagah own construction
(Batcher shrink basin; koi published network nahi). Is round me
tareeka badla, wahi purani khoj lambi nahi chalayi.

## Kya-kya try kiya (~70 minute wall, 2 worker/job)

1. **Shaped-fitness annealing** (`round5_search.c`, naya): fitness =
   1000 × adjacent inversions + pair inversions, 4096 structured
   input ke subset par (subset har cycle ghumta hai), promising
   candidate exact judge (saare 131,072 input) se recheck. Seed808
   aur seed707 ke errors=1 formula se, 3 temperature cycle, 1200s
   har ek: kul **72.27 crore evals, 17.37 lakh exact checks**,
   best errors=1 hi raha.
   Ek sach pakda: errors=1 par pair_inv hamesha 1 hota hai, matlab
   plateau ke andar gradient nahi hai — gradient errors≥2 wale
   ilaake me milta hai jahan annealing ghoomta raha.
2. **Paanch basin ka crossover**: segment / position-wise / jittered
   multiset merge + halki mutation, subset screen, top-64 exact,
   phir annealing polish. Do seed (303/404), 900s har ek: kul
   **57.97 crore evals**, best errors=1.
3. **CP-SAT minimize-objective** (`cpsat_minimize.py`, naya):
   feasibility CEGIS ki jagah objective = 100 × subset violations +
   badlav ki ginti, mutable window ghumaya (late/mid/early third),
   structured input + CEGIS failing-input rounds, max 8 badlav,
   memory cap 1536MB, per-incumbent exact check + save.
   - Late window, seed909, 192 input, 426s: base objective 100 ko
     koi candidate hara nahi paya.
   - Mid window, seed202, 320s: subset-optimal 1-badlav candidate
     ke exact errors CEGIS input badhne par **102808 → 7680** gire
     (input 160 → 256), phir ruk gaya.
   - Early window, seed7, 128 input, 423s: base ko koi hara nahi
     paya.

Kul heuristic evals is round: **~1.30 arab**, exact checks ~21.6
lakh, CP-SAT ~1169s.

## Chhoda kya aur kyun

- Fresh-basin shrink: paanch basin pehle se hain, deewaar 73→72 hai,
  basin ki kami nahi (round 4 ka sabak).
- Beam level-4 / plain annealing: round 1–4 me khatam ho chuka.
- Pure feasibility CEGIS: candidate hazaaron errors par atke
  (round 2–4); minimize objective se badla.

## Sach wali baat

errors=1 wala plateau ~1.3 arab shaped/crossover evals aur teeno
window ke CP-SAT minimize ke baad bhi nahi toota. 72 impossible hai,
ye claim nahi hai (71 exist karta hai, ye pata hai). Ek ummeed ki
kiran: mid window me CEGIS input badhne se subset-optimal candidate
ke exact errors tezi se gire — bahut lambi CEGIS-minimize daud
(input hazaaron me) agla kadam ho sakta hai. Dusra rasta:
depth/layer-structured khoj, ya padosi size (n=18) par wahi machine.

Resume:
`./round5_search anneal 1200 <seed> results/n17_size72_seed808_errors1_fresh808.json out.txt`
`./.venv-sat/bin/python cpsat_minimize.py --base-file results/n17_size72_seed202_errors1_fresh202.json --window-from 24 --window-to 48 --inputs 256 --seconds 1800 --rounds 8 --workers 2 --out results/n17_cpsat_min_seed202_mid_long.json`
