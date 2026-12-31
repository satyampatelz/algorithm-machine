# n=17 record attack — 2026-12-31 (chaudahva round, ~2 ghante, batch-wise)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71,
hum round 10 me 71 tak pahunch chuke hain — world best matched).
Result: **70 abhi nahi mila, record nahi toota.** Lekin size-70
errors=3 ab **paanch alag basin** me hai: fresh B errors 5 → **3**
aaya aur chautha naya basin C (deletion seed) errors 12 → **3**
aaya. Naya method tabu repair aur depth-11 region dono try hue,
dono me sudhaar nahi — drop. Dusra sahi 71 nahi mila (D2
errors=1). Seed source har jagah own construction. Kul
**1,85,80,946 exact evals** sirf completed cycle gine, tests
17/17 OK, saare 9 incumbent plain simulation se dobara verify —
claimed errors = plain check. Wall: launch 21:48 IST, khoj
21:48–22:57 IST (phase 1 ~32 minute, service restart se worker
band; phase 2 poora 35 minute), report samet ~2 ghante ke andar.
Kaam 9 genuine batch me baanta gaya taaki har batch apna GitHub
commit bane (kul ~11 commit, root/results alag).

## Batch 1 — Fresh A errors=3, long cold reheat
Depth-12, thi0.5/pert4, 8 completed cycle, 24,78,583 evals.
**errors=3 hi raha**, incumbent seed jaisa. A basin ab E/H ki
tarah thaka lagta hai.
Files: `n17_layer_fresh70_round14_a_d12.json/.log`

## Batch 2 — Fresh B errors=5 → 3
Depth-13, thi0.5/pert4, 7 cycle, 23,43,691 evals. **errors 5 → 3.**
Overlap: E se 36/70, H se 37/70, A se 39/70 pair — sach me alag
basin, aur sabse kam overlap wala.
Files: `n17_layer_fresh70_round14_b_d13.json/.log`

## Batch 3 — D2 dusra 71 hunt
Depth-13 size-71, thi0.4/pert3, 10 cycle, 22,31,563 evals.
**errors=1 hi raha**, dusra sahi 71 nahi mila.
Files: `n17_layer_reheat71_round14_d2_d13.json/.log`

## Batch 4 — Chautha basin C (naya deletion seed)
Sahi 71 se step 11 (6,10) delete karke seed (errors=12; step 47
= E basin, step 12 = fresh A, ye alag entry). Depth-12,
thi0.8/pert6, 7 cycle, 23,72,393 evals. **errors 12 → 3.**
Overlap: E/H se 46/70, A se 44/70, B se 41/70 — alag basin.
Files: `n17_size70_del71step11_seed_round14_c.json`,
`n17_layer_fresh70_round14_c_d12.json/.log`

## Batch 5 — Naya method: tabu repair
`tabu_repair.c` naya — list-space tabu walk, har iteration 40
compound move (2-3 comparator ek saath badlav) exact judge,
tabu tenure 60, aspiration, stagnation par kick-restart. Beam
(round 8-12) aur layer reheat dono se alag. Fresh A errors=3
seed par 2100s, 5,45,441 evals, 13,636 iteration, 3 restart.
**Best errors=3 hi raha** (incumbent seed jaisa), walk hazaaron
errors tak bhatka. Faisla: **drop** — is budget me koi gradient
nahi; layer reheat ke evals isse ~5 guna tez bhi hain.
Files: root `tabu_repair.c`, `.gitignore`;
`n17_tabu70_round14_a.json/.log`

## Batch 6 — Depth-11 layer region (pehli baar size 70 par)
Fresh A seed ko depth-11 me, thi0.5/pert4, 2100s, 30,44,927
evals. **errors=3 hi raha**, incumbent seed se 70/70 pair
common. Faisla: **drop** — depth-12/13 hi zinda ilaaka hai
(depth-14 round 13 me drop ho chuka tha).
Files: `n17_layer70_round14_d11.json/.log`

## Batch 7 — Fresh B colder phase
Depth-13, thi0.35/pert3, 2100s, 27,28,356 evals.
**errors=3 hi raha.**
Files: `n17_layer_fresh70_round14_b2_d13.json/.log`

## Batch 8 — Basin C cold phase
Depth-12, thi0.5/pert4, 2100s, 28,35,992 evals.
**errors=3 hi raha.**
Files: `n17_layer_fresh70_round14_c2_d12.json/.log`

## Batch 9 — Report + README
Ye report, JSON summary, README honest-limits update, tests 17/17.

## Daud ki sach wali baatein
- Launch par wahi shell `&` galti: sirf 1 worker sahi directory
  me chala, baaki 3 pehle minute me verify karke absolute path
  wali script se relaunch (~1 minute nuksan).
- Phase 1 ke beech service restart se chaaro worker ~22:20 IST
  band hue; incumbent save se sab bache, evals completed cycle
  se gine, JSON me note joda. Phase 2 incumbent se relaunch hua
  aur poora chala.
- Errors=3 ki deewaar ab paanch basin (E, H, A, B, C) me dikhi —
  ye deewaar ke sach hone ka saboot hai, progress ka daava nahi.
  Har basin alag hai (overlap 36-46/70), phir bhi sab 3 par rukte
  hain.

## Sach wali baat
Sabse chhota sahi formula ab bhi **71** hai (duniya ke best ke
barabar), record **70 abhi nahi mila**. Size-70 best errors=3
hai, ab paanch basin me. 70 hai bhi ya nahi, ye abhi bhi kisi
ko nahi pata; ho sakta hai 71 hi sabse kam ho. Agla kadam:
sabse kam overlap wale B basin par bahut lambi cold reheat, ya
koi bilkul naya representation; tabu/depth-11/depth-14/CP-SAT
drop rahenge.

Resume:
`./layer_reheat2 7200 150001 13 70 results/n17_layer_fresh70_next_b.json results/n17_layer_fresh70_round14_b2_d13.json 0.5 4 240 0.05`
`./layer_reheat2 7200 150002 12 70 results/n17_layer_fresh70_next_c.json results/n17_layer_fresh70_round14_c2_d12.json 0.5 4 240 0.05`
