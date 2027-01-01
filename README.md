# Algorithm-Discovery Machine — V2

Bro, ye wo machine hai jo khud formula khojti hai.

## Target kya hai?

**17 number ko 70 step me sort karne wala formula khojna.**
Duniya ka best abhi **71 step** ka hai. 70 mil gaya toh world record.

Training ke liye chhote target bhi hain:

| Problem | Target | Duniya ka best |
|---|---|---|
| 8 number sort | 19 step | 19 (known best) |
| 14 number sort | 51 step | 51 (known best) |
| **17 number sort** | **70 step** | **71 — yahi record todna hai** |

## Formula matlab kya?

Ek formula = steps ki list. Har step me do jagah ke number compare
karo, bada pehle hai toh badal do. Example (4 number, 5 step):

```text
1-2, 3-4, 1-3, 2-4, 2-3
```

Machine aisi sabse chhoti list khojti hai jo har number ko sort kar de.

## Machine kaise kaam karti hai?

1. **Judge** (`judge.py`) — har formula ko check karke batata hai kitni
   galti hai. Saare 0/1 case check hote hain (0-1 principle), isliye
   galti 0 matlab formula pakka sahi hai.
2. **Khoj** (`search.py` + `fast_search.c`) — V2 me khoj aisi hai:
   - **Shrink walk**: sahi (correct) bade formula ko ek-ek step kam
     karne ki koshish — pehle sabse kam nuksan wala step hata kar
     repair karo, phir deletion-potential (kaun sa step hatane ke
     sabse paas hai) ke hisaab se sahi formulaon ke beech ghumo.
   - **Diverse annealing**: 4 worker alag-alag jagah se shuru karte
     hain (random, seed, seed ka mirror, shrunk seed). Annealing matlab
     chhota badlav karo, behtar rakho, kabhi-kabhi thoda bura bhi
     accept karo taaki atak na jao.
   - **Crossover rounds**: pehle round ke best formula mila kar dusra
     round chalata hai.
   - **Polish**: har worker ke aakhir me har single step badal kar aur
     har jodi swap karke exhaustive check — near-miss par ye random
     khoj se zyada taqatwar hai.
   - **Speed**: checkpoint wala incremental judge — ek step badla toh
     sirf uske baad wala hissa dobara check hota hai, pura formula nahi.
3. **Speed** (`fast_search.c`) — khoj wala hissa C me hai, 4 worker
   ek saath chalte hain. C compiler na ho toh Python wala slow version
   apne aap chal jata hai.
4. **Proof** (`proof.py`) — final formula ko alag tareeke se, ek-ek
   case karke, dobara check karta hai. Judge se alag code hai, taaki
   ek ki galti dusra pakad le.

## Kaise chalaye? (isi folder me reh kar)

Pehle check karo sab sahi hai:

```bash
python3 cli.py bench
python3 -m unittest test_machine -v
```

Training target — machine khud 8 number ka 19-step formula khoje
(`--scratch` matlab Batcher wala taiyaar formula nahi milega,
bubble sort se shuru karke khud khojna padega):

```bash
python3 cli.py search --n 8 --size 19 --seconds 30 --seed 1 --scratch
```

Benchmark target — 14 number, 51 step:

```bash
python3 cli.py search --n 14 --size 51 --seconds 120 --seed 1
```

Asli record target — 17 number, 70 step (zyada time do, raat bhar bhi
chala sakte ho):

```bash
python3 cli.py search --n 17 --size 70 --seconds 3600 --seed 1
```

Shrink par lambi khoj (sahi formula ko chhota karte jao, round-round
best correct se aage; smallest correct network save hota hai):

```bash
python3 cli.py shrink --n 17 --seconds 2160 --round-seconds 240 --seed 7
```

Pichhle best result se aage badho (resume) — lambi khoj ke liye:

```bash
python3 cli.py search --n 17 --size 70 --seconds 3600 --seed 2 \
    --seed-file results/n17_size70_seed1_errors42_v2.json --tag v2
```

Dhyaan do: agar kabhi koi published (kisi aur ka chhapa hua) formula
seed ke roop me use karo, toh use **published-seed** bolna hai —
machine ne khoja, ye claim nahi kar sakte. Result file me
`seed_source` field me ye likha aata hai.

Result check karo (proof):

```bash
python3 cli.py verify results/n17_size70_seed1_errors0.json
```

## Output ka matlab

```text
[seed] Batcher n=17: 85 comparators, pruned to 79, errors=0
[evolution] best errors=1234 after 5000 evals
[annealing] C accelerator, 4 workers, 55.0s
[result] n=17 size=70 errors=42 evals=1234567 seconds=60.1 -> results/...
```

- **errors** = kitni jagah output abhi bhi unsorted hai.
  `errors=0` matlab formula sahi hai.
- **evals** = machine ne kitne formula try kiye.
- Result `results/` folder me JSON file me save hota hai — formula
  1-based number me likha hota hai (jagah 1 se 17 tak).

Seed badal kar chalane se khoj dusri jagah se shuru hoti hai.
Doston ke laptop par alag seed chalao, best result baanto.

## Sach wali baat (honest limits)

- **Record tabhi mana jayega jab n=17, size=70, errors=0 aaye AUR
  `verify` PASS bole.** Usse pehle koi record claim nahi hai.
- 70-step formula hai bhi ya nahi, ye kisi ko nahi pata. Ho sakta hai
  71 hi sabse kam ho.
- V2 bhi sirf sorting network khojta hai. Dusre problem (calculation,
  circuit) baad me aayenge.
- Shrink walk Batcher seed (79 step) ko sahi rehte hue pehle 74,
  phir 36-minute lambi khoj (2026-12-25, seed 7, 12 round, 48
  worker-seed, 8.5 crore evals) me **73 step** tak le gaya, proof
  PASS (`results/n17_correct_size73_seed7_shrinklong.json`).
  Lekin 73 se 72 nahi hua — round 3 se 12 tak har worker 73 par
  atka. Yahi ab sabse badi rukawat hai: ek hi basin me phasna.
  Agla kadam diversity (fresh Batcher rounds / alag basin) ya
  2-comparator coordinated change / SAT repair hai.
- 2026-12-27 ko wahi agla kadam chalaya: beam repair se errors=1 wale
  72 formula ke aas-paas 4 coordinated badlav tak khoja, aur fresh
  seed 101/202 se alag basin me shrink kiya (seed 202 se dusra alag
  sahi 73 formula mila, proof PASS). Kul ~3.49 crore formula, ~16
  minute — **72 abhi bhi nahi mila**, sabse achha 72 formula errors=1
  par hai. Report: `results/n17_size72_repair_2026-12-27.md`.
  72 impossible hai ye claim nahi hai; aage SAT/solver repair ya
  bahut chaudi beam lagegi.
- Usi din dusra round: SAT/solver repair banaya (`sat_repair.py` Z3,
  `cpsat_repair.py` CP-SAT, `.venv-sat` me solver), fresh seed
  303/404/505 shrink (sahi 74/75/74) aur dono basin ka crossover
  chalaya — kul ~2.4 crore heuristic evals. **72 phir bhi nahi mila**,
  sabse achha 72 errors=1 hi hai. Solver encoding pakki hai lekin
  CEGIS input set kamzor padta hai; agli baar sainkadon random input
  ke saath lambi budget lagegi.
  Report: `results/n17_record_attack_2026-12-27.md`.
- Teesra round (usi din, ~60 minute): CP-SAT 300 extra input ke saath
  dono basin par — purana basin timeout (koi candidate nahi), naya
  basin errors 13692 → 304 ke baad OOM kill. Fresh seed 606/707 shrink
  (~4.94 crore evals) se **teesra alag sahi 73 formula** mila (seed
  707, proof PASS) aur 72 par phir errors=1. **72 abhi bhi nahi mila.**
  Report: `results/n17_record_attack_round3_2026-12-27.md`.
- Chautha round (usi din, ~60 minute): CP-SAT chhota model (100 extra
  input, per-iteration save + memory cap joda) seed707/202 basin par —
  OOM nahi hua lekin candidate errors hazaaron me atke (best 1852),
  dono timeout. Beam level-4 tak chaar basin par (~1.74 crore evals),
  sab errors=1 (seed606 errors=4) par hi ruke. Fresh seed 808/909
  shrink (~3.21 crore evals) se **chautha aur paanchva alag sahi 73
  basin** mila, dono proof PASS, 72 par phir errors=1. **72 abhi bhi
  nahi mila** — paanch basin, ek hi deewaar.
  Report: `results/n17_record_attack_round4_2026-12-27.md`.
- Paanchva round (usi din, ~70 minute): tareeka badla — shaped-fitness
  annealing (errors ke saath pair-inversion gradient, ghumta subset,
  exact recheck), paanch basin ka crossover, aur CP-SAT
  minimize-objective (window late/mid/early ghumaya). Kul ~1.30 arab
  heuristic evals + ~21.6 lakh exact checks + CP-SAT 1169s.
  **72 abhi bhi nahi mila**, best errors=1 hi hai. Mid window me
  CEGIS input badhne se subset-optimal candidate ke exact errors
  102808 → 7680 gire — lambi CEGIS-minimize daud agla kadam ho sakta
  hai. Report: `results/n17_record_attack_round5_2026-12-27.md`.
- Chhatha round (usi din, ~85 minute): CEGIS-minimize v2
  (`cpsat_minimize2.py`) — prefix-state dedupe se 79,326 raw input
  sirf ~1054 alag state bane, objective pool par exact ho gaya, phir
  bhi mid window dono basin (seed202/707) me objective 1000 (base)
  kabhi toota nahi. Saath me layer-structured khoj
  (`layer_search.c`, depth 10/11/12, exact fitness, ~58.7 lakh
  evals) depth-12 par errors=11, depth-11 par errors=15 tak gayi.
  **72 abhi bhi nahi mila**, best errors=1, sabse chhota sahi 73.
  Report: `results/n17_record_attack_round6_2026-12-27.md`.
- Saatva round (usi din, ~75 minute): **72 MIL GAYA.** Layer reheat
  (`layer_reheat.c`, round-6 ke errors=11 net se reheat cycle +
  perturbation) depth-12 par 1928s me aur depth-13 par 3221s me —
  **do alag sahi 72 formula, dono proof PASS** saare 131,072 input
  par. Sabse chhota sahi ab 72 hai. CP-SAT width-16 window
  (fixed-search ke saath bhi) objective 1000 kabhi nahi tod paya.
  71 par hamla: deletion se errors=1 wale do shallow basin mile,
  layer reheat size-71 (34.7 lakh evals) aur CP-SAT window phir bhi
  errors=1 par atke. Duniya ka best 71, record 70 — abhi 1 step
  peeche hain, record claim nahi hai.
  Report: `results/n17_record_attack_round7_2026-12-27.md`.
- Aathva round (usi din, ~85 minute): 71 par poora hamla — layer
  reheat dono errors=1 basin par depth 11/12/13 aur alag-alag
  temp/perturbation schedule (`layer_reheat2.c`), shaped-fitness
  reheat (`layer_reheat3.c`), aur 4-level beam repair size-71
  (`beam_repair71.c`). Kul ~4.32 crore exact evals. **71 abhi nahi
  mila**, best errors=1 hi hai; sabse chhota sahi 72 hai. Fresh
  depth-11 region errors=29 tak aaya, crossover seed bekaar nikla.
  Report: `results/n17_record_attack_round8_2026-12-27.md`.
- Nauva round (usi din, ~2 ghante): 71 par lambi layer reheat dono
  errors=1 basin par alag schedule se, fresh depth-12 region
  errors 13 → **2** (teesra alag basin), aur CP-SAT exact-objective
  width-14 window dono basin par (objective 1000, base, kabhi toota
  nahi). Kul >=3.01 crore exact evals. **71 abhi nahi mila**, best
  errors=1 hi hai; sabse chhota sahi 72 hai. Pehle phase ke worker
  bahar se SIGTERM se band hue, incumbent save se bache.
  Report: `results/n17_record_attack_round9_2026-12-27.md`.
- Dasva round (usi din, ~3 ghante 20 minute): **71 MIL GAYA —
  duniya ke best ke barabar.** Phase 1 me 2 ghante ki reheat chaar
  basin par (best errors 1, 1, 2, aur fresh perturbed basin bhi 2),
  phase 2 me schedule badalte hi delA basin thi0.5 pert4 par sirf
  114 second me **sahi 71 formula** mila, proof PASS saare 131,072
  input par (`results/n17_correct_size71_round10.json`). Ye record
  nahi hai — record 70 hai. Phir 70 par 40 minute hamla: deletion
  basin errors=3 tak aaya, baaki seed 9/36/133 par rahe. Kul
  ~3.50 crore exact evals. Sabse chhota sahi ab 71 hai, 70 abhi
  nahi mila.
  Report: `results/n17_record_attack_round10_2026-12-27.md`.
- Gyarahva round (2026-12-28, ~5.36 crore exact evals): 70 par cold
  layer reheat kai schedule se (thi0.25-0.8). E deletion basin har
  schedule par errors=3 par atka, lekin H perturbed basin errors
  9 → 5 → **3** aaya — ab size-70 errors=3 do alag basin me hai.
  Dusra sahi 71 nahi mila (fresh basin errors=1). **70 abhi nahi
  mila, record nahi toota**; sabse chhota sahi 71 hi hai. Do daud
  bahar se SIGTERM se kati, incumbent save se bache.
  Report: `results/n17_record_attack_round11_2026-12-28.md`.
- Barahva round (2026-12-29, 1 ghanta, ~62.6 lakh exact evals): 70
  par H basin me teen cold schedule (thi0.35/0.5/0.8) aur D2 basin
  par dusre 71 ki khoj. H basin is round errors=3 se neeche nahi
  gaya (incumbent seed se 70/70 pair common — koi sudhaar nahi),
  dusra 71 bhi nahi mila (errors=1). **70 abhi nahi mila, record
  nahi toota**; sabse chhota sahi 71 hi hai.
  Report: `results/n17_record_attack_round12_2026-12-29.md`.
- Terahva round (2026-12-30, 1.5 ghanta, ~1.32 crore completed-cycle
  exact evals): teesra basin hunt — pure random fresh restart
  errors 121/64 par atka (drop), phir deletion-seed fresh basin:
  sahi 71 se step 12 delete wala **fresh A errors=3** (depth-12,
  E/H se 43/70 pair overlap — sach me alag basin) aur sahi 72 se
  do step delete wala fresh B errors=5 (depth-13). Ab size-70
  errors=3 **teen basin** me hai. Naya try: depth-14 layer region
  (size 70 par pehli baar) — errors=3 se neeche nahi gaya, drop.
  Dusra 71 nahi mila (errors=1). **70 abhi nahi mila, record nahi
  toota**; sabse chhota sahi 71 hi hai.
  Report: `results/n17_record_attack_round13_2026-12-30.md`.
- Chaudahva round (2026-12-31, ~2 ghante, ~1.86 crore
  completed-cycle exact evals, 9 batch): fresh B errors 5 → **3**
  aur chautha naya basin C (sahi 71 se step 11 delete wala seed,
  errors 12 → **3**) — ab size-70 errors=3 **paanch basin** me
  hai (E, H, A, B, C; overlap 36-46/70 pair). Naya method tabu
  repair (`tabu_repair.c`, compound 2-3 badlav wali tabu walk)
  aur depth-11 region dono try hue, sudhaar nahi — drop. Dusra
  71 nahi mila (errors=1). **70 abhi nahi mila, record nahi
  toota**; sabse chhota sahi 71 hi hai.
  Report: `results/n17_record_attack_round14_2026-12-31.md`.
- V2 benchmark (seed 1): n=14 size51 errors=3 (V1: 2), n=17 size71
  errors=67 (V1: 70), n=17 size70 errors=107 (V1: 105), aur 5-minute
  long run me n=17 size70 errors=91. Matlab V2 ki machine tez aur
  zyada samajhdar hai, lekin record abhi door hai — errors 0 chahiye.
- Khoj me time lagta hai. 1 minute me record nahi tootega — ghanton
  chalana pad sakta hai, aur phir bhi guarantee nahi hai.

## Files

```text
judge.py        formula check karke score deta hai
formula.py      formula banana, badalna, Batcher seed
search.py       shrink walk + diverse annealing + crossover rounds
fast_search.c   tez khoj wala C program (apne aap compile hota hai)
repair_search.c errors=1 wale 72 formula par annealing repair
beam_repair.c   2-4 coordinated badlav ki beam khoj (exact judge)
sat_repair.py   Z3 solver se errors=1 formula ki repair (CEGIS)
cpsat_repair.py CP-SAT solver se wahi repair, tez encoding (CEGIS)
crossover_search.py dono errors=1 basin ko mila kar khoj
round5_search.c shaped-fitness annealing + 5-basin crossover (exact recheck)
cpsat_minimize.py CP-SAT minimize-violations repair, window ghuma kar
cpsat_minimize2.py wahi, prefix-state dedupe + weight ke saath (exact objective)
layer_search.c  depth-bandhi layer khoj, exact fitness (round 6)
layer_reheat.c  layer net se reheat cycle khoj, exact fitness (round 7, 72 mila)
layer_reheat2.c wahi, temp/perturbation/slice parameter ke saath (round 8)
layer_reheat3.c shaped-fitness (errors + inversion gradient) reheat (round 8)
beam_repair71.c size-71 beam repair, 4 coordinated badlav (round 8)
diag8.py        exact errors + deletion diagnostic (round 8)
layer_fresh70.c size-70 fresh random layer restart (round 13, drop hua)
tabu_repair.c  list-space tabu walk, compound badlav (round 14, drop hua)
proof.py        alag se pakka proof check
cli.py          chalane wale command
test_machine.py unit tests
results/        khoje hue formula (JSON)
```

## Core helpers (formula.py / proof.py)

- `is_valid_network(network, n)` — every comparator is a real wire
  pair `0 <= i < j < n`. Judge and proof now reject bad comparators
  with a clear error instead of silently miscounting.
- `network_depth(network, n)` — parallel layers: rounds needed when
  comparators on different wires run at the same time. Example:
  Batcher n=8 has size 19 and depth 6.
- `count_failing_inputs(network, n)` — how many of the `2**n` binary
  inputs come out unsorted. This is different from the judge's error
  count, which counts unsorted adjacent places across inputs.
- `from_1_based(pairs, n=...)` — converting a saved 1-based file
  checks the wire numbers, and with `n` given also rejects a file
  saved for the wrong problem size.
- `python3 cli.py verify <file>` prints a clean error and exits 2
  when the file is missing or corrupt, instead of a traceback.
