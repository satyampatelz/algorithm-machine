# n=17 record attack — 2026-12-27 (teesra round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **72 abhi bhi nahi mila.** Sabse chhota sahi formula **73 step**
hai — is round me **teesra alag sahi 73 basin** mila (seed 707, proof
PASS saare 131,072 binary inputs par; purane basinon se sirf 44–46/73
pair common). 72 step par sabse achha **errors=1** hi hai (ab teen alag
basin me). Record claim bilkul nahi hai.

## Kya-kya try kiya (~60 minute, 4-core VM shared)

1. **CP-SAT repair, tuned** (`--extra-random-inputs 300`,
   `--mutable-from 36`, `--max-changes 8`, 2 worker, 1500s/basin):
   - Purana basin (seed7): pehli iteration hi 392 test input par
     **UNKNOWN timeout** (1523s) — koi candidate nahi, koi conclusion
     nahi. 300 extra input model ko itna bhaari kar dete hain ki
     shared CPU par feasible candidate hi nahi milta.
   - Naya basin (seed202): candidate errors **13692 → 304** (2
     iteration, 449s), phir teesri iteration me **OOM kill** (456 test
     input). Candidate save nahi hua — agli baar har iteration ke baad
     result save karna hai aur test-input growth/memory cap lagana hai.
2. **Fresh basin shrink** (Batcher 79 se, 2 worker, 1200s/seed):
   - seed 606: sahi 74, 72 par **errors=4** naya near-miss
     (2.19 crore evals).
   - seed 707: **sahi 73** (teesra basin) aur 72 par **errors=1**
     (2.75 crore evals). Deletion diagnostic: step 3 (1-8), 4 (1-2)
     ya 12 (1-6) hatane se 72 formula errors=1 par aata hai.
3. **Beam repair** naye near-miss par: seed707 errors=1 par level-1
   ke 9,720 single badlav me best errors=1 hi raha (7 badlav errors=1
   par, koi 0 nahi); chaudi beam (400) 480s me level-2 pura nahi kar
   payi, sankri beam (120) chalayi gayi. Seed606 errors=4 par bhi
   sankri beam chalayi gayi.

## Sach wali baat

Teen alag basin, teeno 73 sahi aur 72 par errors=1 — deewaar har jagah
ek jaisi hai. CP-SAT wala rasta is VM par memory/CPU se haar raha hai:
392+ input ka model ya toh timeout, ya OOM. Agli baar ya toh chhota
input set + har iteration save + zyada counterexample per iteration,
ya beam/annealing ko naye basin par lambi budget. 72 impossible hai,
ye claim nahi hai; 71/70 abhi door hain.

Resume (chhota model):
`./.venv-sat/bin/python cpsat_repair.py --basin fresh_basin_seed202
--max-changes 8 --mutable-from 36 --extra-random-inputs 100
--seconds 1800 --workers 2`
