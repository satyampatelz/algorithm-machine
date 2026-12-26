# n=17 record attack — 2026-12-27 (chautha round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **72 abhi bhi nahi mila.** Sabse chhota sahi formula **73 step**
hai — is round me **chautha (seed 808) aur paanchva (seed 909) alag
sahi 73 basin** mila, dono proof PASS saare 131,072 binary inputs par.
72 step par sabse achha **errors=1** hi hai (ab paanch alag basin me).
Record claim bilkul nahi hai. Seed source har jagah own construction
(Batcher shrink walk; koi published network nahi).

## Kya-kya try kiya (~60 minute compute, 4-core VM shared, 2 worker/job)

1. **CP-SAT repair, chhota model** (round-3 lesson: 100 extra random
   input, kul 192 test input; `--mutable-from 36 --max-changes 8`,
   2 worker). Pehle `cpsat_repair.py` me joda: per-iteration candidate
   save, solver memory cap (`--max-memory-mb 2048`), test-input cap
   (`--max-inputs 300`), per-iteration time cap, aur `--base-file`
   (kisi bhi basin ka net72; CLI backward compatible). VM beech me
   restart hua aur pehli koshish mari — per-iteration save ne
   candidate bacha liya, wahi fix kaam aaya. OOM is baar nahi hua.
   - seed707 basin (765s): candidate exact errors 8212 → 5586 →
     6376, chauthi iteration timeout. Best ab bhi base errors=1.
   - seed202 basin (686s): candidate errors 13692 → 1852, teesri
     iteration timeout (382s). Best ab bhi base errors=1.
   Matlab chhota model feasible hai lekin CEGIS candidate hazaaron
   errors par rehta hai — subset sort karna exact-correct ke paas
   hona nahi hai. Is budget me convergence nahi dikha.
2. **Beam repair lambi** (beam 160, level 2–4 pure, exact judge):
   - seed707 errors=1: 46.1 lakh evals, 237s, best errors=1
     (round 3 me level-2 adhoora tha, ab level-4 tak pura).
   - seed606 errors=4: 43.2 lakh evals, 184s, best errors=4 hi raha.
   - seed808 errors=1 (naya basin): 46.1 lakh evals, 288s, best
     errors=1; level-1 me 23 single badlav errors=1 par rehte hain.
   - seed909 errors=1 (naya basin): 38.4 lakh evals, 108s, best
     errors=1.
3. **Fresh basin shrink** (Batcher 79 se, 2 worker, target 72):
   - seed808 (665s, 1.66 crore evals): **sahi 73** (chautha basin;
     purane basinon se 52–58/73 pair common). Deletion diagnostic:
     step 1, 2 ya 4 hatane se 72 formula errors=1.
   - seed909 (542s, 1.55 crore evals): **sahi 73** (paanchva basin;
     52–62/73 pair common). Deletion: step 3 hatane se errors=1.
   Kul heuristic evals is round: **~4.95 crore**, CP-SAT ~1451s.

4. **Shrink summary overwrite fix**: summary file ab
   `shrink_long_<date>_seed<seed>_<tag>.md/.json` naam se banti hai
   (pehle sirf date tha, usi din ki dusri session purani summary
   overwrite kar deti thi). Purani files waise ki waise hain.

## Sach wali baat

Paanch alag basin, paancho 73 sahi aur 72 par errors=1 — deewaar har
jagah ek jaisi hai, aur naya basin banana ab sasta hai (~10 minute).
Asli rukawat basin ki kami nahi, 73→72 ka kadam hai. CP-SAT chhota
model ab surakshit chalta hai (save + memory cap) lekin candidate
errors hazaaron me rehte hain; beam level-4 tak bhi errors=1 plateau
se bahar nahi nikla. 72 impossible hai, ye claim nahi hai; 71/70
abhi door hain. Agla round: CP-SAT me errors minimize karne wala
objective, ya alag basinon ke errors=1 formulaon ka crossover, ya
mutable window ghumana — wahi purani khoj lambi chalana kaam nahi
karega.

Resume (chhota model):
`./.venv-sat/bin/python cpsat_repair.py --base-file
results/n17_size72_seed808_errors1_fresh808.json --max-changes 8
--mutable-from 36 --extra-random-inputs 100 --seconds 900
--iter-seconds 420 --workers 2`
