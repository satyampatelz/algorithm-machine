# n=17 record attack — 2026-12-30 (terahva round, 1.5 ghanta)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71,
hum round 10 me 71 tak pahunch chuke hain — world best matched).
Result: **70 abhi nahi mila, record nahi toota.** Lekin **teesra
alag errors=3 basin mil gaya** (fresh A, depth-12), aur ek chautha
fresh basin errors=5 par hai (fresh B, depth-13). Dusra sahi 71
nahi mila (D2 errors=1 hi raha). Seed source har jagah own
construction (koi published network nahi). Kul **1,31,77,305 exact
evals** sirf completed cycle gine (fresh random restart adhoore
kate, unke evals nahi gine), tests 17/17 OK, saare 10 incumbent
plain simulation se dobara verify — claimed errors = plain check.
Wall: launch 22:15 IST, khoj ~22:16–23:13 IST, report samet
1.5 ghante ke andar.

## Teesra basin hunt (priority)

Pehle pure random fresh restart chalaya (`layer_fresh70.c` naya —
`layer_search.c` ka size-70 variant, depth 12/13, random matchings):
9 minute me errors sirf 121 (D12) / 64 (D13) tak aaya — random se
seedha errors<10 nahi aata, isliye use band karke deletion-seed
fresh basin par gaya (round 9 wala tareeka jo kaam kiya tha):

- **Fresh A (depth-12):** sahi 71 (round 10) se step 12 delete
  karke seed (errors=31; step 47 wala E basin nahi, alag entry),
  thi1.0/pert8 se errors=8, phir cold thi0.5/pert4 phase me
  **errors=3** (cycle 4, t=978s). Overlap: E se 43/70 pair,
  H se 43/70 — sach me alag basin hai.
- **Fresh B (depth-13):** sahi 72 layer-13 (round 7) se step
  44+66 delete karke seed (errors=16), thi0.8/pert6 se errors=8,
  cold thi0.5/pert4 me **errors=5**. Overlap: E se 40/70,
  H se 41/70, A se 42/70.

Ab size-70 errors=3 **teen alag basin** me hai (E, H, fresh A),
errors=5 chauthe me (fresh B).

## Naya try (user ne bola: "new bhi try kro")

**Depth-14 layer region** (size 70 par pehle kabhi nahi chalaya;
72 depth-12/13 par mila tha, 71 bhi wahi). H errors=3 seed ko
depth-14 me squeeze karke thi0.5/pert4, phir thi0.35/pert3 —
global best **errors=3** hi raha, incumbent seed jaisa hi raha,
koi sudhaar nahi. Faisla: **drop** — depth-14 ne is budget me
koi gradient nahi diya; depth-12/13 hi zinda ilaaka hai.

## Dusra 71 (secondary)

D2 errors=1 basin par thi0.4/pert3 dono phase — **errors=1** hi
raha, dusra sahi 71 nahi mila, isliye uska deletion basin bhi
nahi bana.

## Daud ki sach wali baatein

- Launch par wahi shell `&` galti: sirf 1 worker sahi directory
  me chala, baaki 3 pehle minute me verify karke absolute path se
  relaunch (~1 minute nuksan).
- Beech me service restart se chaaro worker ~23:07 IST par band
  hue; incumbent save se sab bache, chaaro ko incumbent se
  relaunch kiya (fresh A/B par cold phase wahi se chala).
- Pure random fresh restart aur zyada-perturb seed (errors
  24k-58k) drop kiye — deletion-seed hi sahi entry hai.
- Coordinated multi-change repair is round nahi chalaya (cores
  fresh/new/D2 par lage); CP-SAT dropped raha (round 6-9).

## Sach wali baat

Sabse chhota sahi formula ab bhi **71** hai (duniya ke best ke
barabar), record **70 abhi nahi mila**. Size-70 best errors=3 hai,
ab teen basin me. 70 hai bhi ya nahi, ye abhi bhi kisi ko nahi
pata; ho sakta hai 71 hi sabse kam ho. Agla kadam: fresh A
errors=3 basin par bahut lambi cold reheat (ye basin abhi gir
kar aaya hai, E/H ki tarah thaka nahi hai), fresh B errors=5 ko
3 tak lana, ya D2 se dusra 71.

Resume:
`./layer_reheat2 7200 230023 12 70 results/n17_layer_fresh70_next_a.json results/n17_layer_fresh70_round13_a3_d12.json 0.5 4 240 0.05`
`./layer_reheat2 7200 240024 13 70 results/n17_layer_fresh70_next_b.json results/n17_layer_fresh70_round13_b3_d13.json 0.5 4 240 0.05`
`./layer_reheat2 7200 250025 13 71 results/n17_layer_reheat71_next_d.json results/n17_layer_reheat71_round13_d2b_d13.json 0.4 3 180 0.04`
