# n=17 record attack — 2026-12-27 (dusra round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **72 abhi bhi nahi mila.** Sabse chhota sahi formula **73 step**
hai (do alag basin, dono proof PASS), 72 step par sabse achha
**errors=1** hi hai. Record claim bilkul nahi hai.

## Kya-kya try kiya

1. **Fresh basin shrink** (Batcher 79 se, exact judge):
   - seed 303: sahi 74, 72 par errors=33 (86.9 lakh evals)
   - seed 404: sahi 75, 72 par errors=51 (73.4 lakh evals)
   - seed 505: sahi 74, 72 par errors=9 (78.6 lakh evals)
   Naya 73 basin is baar nahi mila.
2. **Crossover** (`crossover_search.py`): dono errors=1 basin ko mila
   kar + mutation, 200 second, 1.3 lakh evals — best errors=1 hi raha.
3. **Z3 SAT repair** (`sat_repair.py`, `.venv-sat` me install hua):
   encoding sahi hai lekin model banana hi bahut slow hai (92 input par
   90 second se zyada). Chhote input set par candidate ke exact
   errors=18283 aaye, dusri iteration timeout. Koi conclusion nahi.
4. **CP-SAT repair** (`cpsat_repair.py`, linear encoding, pehle
   max_changes=0 par sahi INFEASIBLE dekar encoding validate ki):
   - Purana basin, max 6 badlav, 4 worker: candidate errors
     5876 → 888, teesri iteration me memory khatm (OOM kill).
   - Naya basin, sirf aakhri 36 position badal sakte hain, max 8
     badlav, 2 worker: candidate errors 13692 → 72, phir timeout.
   Koi infeasibility proof nahi mila, sahi 72 bhi nahi.

## Sach wali baat

Solver wala rasta ban gaya hai aur encoding pakki hai, lekin CEGIS ka
test-input set kamzor hai: candidate subset sort kar deta hai, asal
errors hazaaron rehte hain, aur har iteration minuteon leti hai.
Agli solver khoj me shuru se hi sainkadon random input
(`--extra-random-inputs 300`), mutable-from window aur 2 worker
chahiye, lambi budget ke saath. 73→72 ki deewaar abhi bhi khadi hai;
72 impossible hai, ye claim nahi hai.

Resume:
`./.venv-sat/bin/python cpsat_repair.py --basin old_basin_seed7
--max-changes 8 --mutable-from 36 --extra-random-inputs 300
--seconds 1800 --workers 2`
