# n=17 record attack — 2026-12-29 (barahva round, 1 ghanta)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71,
hum round 10 me 71 tak pahunch chuke hain — world best matched).
Result: **70 abhi nahi mila, record nahi toota.** Size-70 best
**errors=3** hi raha (H aur E, dono basin), dusra sahi 71 bhi nahi
mila (D2 errors=1 hi raha). Seed source har jagah own construction
(round-11 H2/D3 incumbent; koi published network nahi). Kul
**62,64,234 exact evals** (sirf completed cycle gine), tests 17/17
OK, chaaro incumbent plain simulation se dobara verify (claimed
errors = plain check). Wall: launch 23:00 IST, khoj 45 minute
(2700/2650s worker), report samet ~1 ghante ke andar wrap.

## Cold layer reheat (`layer_reheat2.c`, 4 worker parallel)

Launch par wahi purani shell `&` galti hui: sirf H_a worker sahi
directory me chala, baaki teen galat directory me fail hue. Pehle
minute ke andar verify karke teenon ko sahi directory se relaunch
kiya (~30 second ka nuksan, isliye unka budget 2650s rakha).

| Daud | Seed / Depth / Schedule | Completed cycle | Evals (completed cycle) | Best exact errors |
|---|---|---|---|---|
| H_a seed303030 thi0.5 pert4 slice240 tlo0.05 | H2 basin / 13 / size 70 | 12 | 16,28,792 | 3 |
| H_b seed313131 thi0.35 pert3 slice180 tlo0.04 | H2 basin / 13 / size 70 | 15 | 15,69,175 | 3 |
| H_c seed323232 thi0.8 pert6 slice300 tlo0.08 | H2 basin / 13 / size 70 | 9 | 15,55,755 | 3 |
| D2 seed333333 thi0.4 pert3 slice180 tlo0.04 | D3 basin / 13 / size 71 | 15 | 15,10,512 | 1 (size 71) |

Teeno H worker ka incumbent seed H2 se **70/70 pair common** hai —
matlab is round me H basin me koi sudhaar nahi hua, best net wahi
purana errors=3 wala hai. H aur E basin ke beech overlap 47/70 pair
hai (round 11 wala hi number), isliye do basin sach me alag hain,
lekin dono errors=3 par atke hain. H basin round 11 me gir raha tha
(9 → 5 → 3), is round teen schedule (thi0.35/0.5/0.8) par woh
gradient nahi dikha — ho sakta hai H bhi E ki tarah errors=3 ki
deewaar par pahunch gaya ho.

## Chhoda kya aur kyun

- Fresh depth-12/13 restart: 1-ghante budget me cores H/D2 par
  lage, fresh restart drop kiya.
- CP-SAT: round 6-9 me objective 1000 kabhi toota nahi, dropped raha.
- E basin: round 11 me paanch schedule errors=3 par atke, is round
  budget H ko diya.

## Sach wali baat

Sabse chhota sahi formula ab bhi **71** hai (duniya ke best ke
barabar), record **70 abhi nahi mila**. Size-70 best errors=3 hai,
do basin me. 70 hai bhi ya nahi, ye abhi bhi kisi ko nahi pata;
ho sakta hai 71 hi sabse kam ho. Agla kadam: ya toh H/E se alag
teesra basin (fresh depth restart lambi budget me), ya D2 se dusra
71 phir uska deletion basin, ya errors=3 net par coordinated
multi-change / solver repair ek naye tareeke se.

Resume:
`./layer_reheat2 7200 343434 13 70 results/n17_layer_reheat70_next_h.json results/n17_layer_reheat70_round12_h_a_d13.json 0.5 4 240 0.05`
`./layer_reheat2 7200 353535 13 71 results/n17_layer_reheat71_next_d.json results/n17_layer_reheat71_round12_d2_d13.json 0.4 3 180 0.04`
