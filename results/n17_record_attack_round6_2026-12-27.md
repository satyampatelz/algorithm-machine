# n=17 record attack — 2026-12-27 (chhatha round)

Target: 17 number ka sahi formula **70 step** me (duniya ka best 71).
Result: **72 abhi bhi nahi mila.** Sabse chhota sahi formula **73 step**
hai (paanch basin, pehle se), 72 par sabse achha **errors=1** hi hai.
Record claim bilkul nahi hai. Seed source har jagah own construction
(Batcher shrink basin / random shallow; koi published network nahi).
Budget ~85 minute wall (VM restart + OOM kill se do daud beech me
kati, per-incumbent save se result bache).

## 1. Long CEGIS-minimize, hazaaron input (`cpsat_minimize2.py`, naya)

Round 5 ka signal tha: input 160 → 256 par subset-optimal candidate
ke exact errors 102808 → 7680. Is round encoding badli taaki input
hazaaron me ja sake:

- **Prefix-state dedupe**: window shuru (step 24) par saare 131,072
  input seed202 basin me sirf **1073 alag state** me simat jaate
  hain. Har state ka weight = kitne raw input us par aaye.
- Objective = 1000 × weighted violations + badlav — pool pura ho toh
  ye **exact errors × 1000** hi hai, subset andaz nahi.
- Linear encoding (element constraint hataya): model build ~13s,
  pehla incumbent (base) ~69s par.
- Mid window [24,48), max 12 badlav, 2 worker, memory cap 1800MB.

Curve (best incumbent ke exact errors vs input):

| Basin | Raw input | Alag state | Objective | Exact errors |
|---|---|---|---|---|
| seed202 round 0 (1080s) | 32,768 | 1003 | 1000 | 1 (base) |
| seed202 round 1 (799s) | 79,326 | 1054 | 1000 | 1 (base) |
| seed707 round 0 (600s) | 32,768 | 898 | 1000 | 1 (base) |
| seed707 round 1 (858s) | 79,326 | 937 | 1000 | 1 (base) |

Sach: objective 1000 kabhi toota hi nahi — matlab mid window me
12 badlav ke andar pool ko pura sort karne wala candidate solver ko
~15 minute/round me mila hi nahi. Round 5 wale bhatke hue
hazaaron-errors candidate bhi nahi aaye (bada pool unhe pehle hi
kaat deta hai), lekin aage ka rasta bhi nahi mila. Mid window dono
basin me hard stall hai. CEGIS failing-input kabhi add hi nahi hue
(incumbent base hi raha, uski ek failing input pool me pehle se thi);
pool structured input se badha.

## 2. Depth/layer-structured khoj (`layer_search.c`, naya)

Humare paanch basin depth 14–15 ke hain; achhe network shallow hote
hain. Candidate ko D parallel layer (har layer matching) me bandha,
D = 10/11/12, size 72 pakka, layer-preserving moves (pair badlo,
endpoint swap, comparator dusri layer me, layer swap), fitness
**exact errors saare 131,072 input par** bit-parallel, layer
checkpoint se incremental. Restart 420s ke, seed-derived aur random
shallow init baari-baari. Kul ~58.7 lakh exact evals, do daud
(~21 + ~24.5 minute, dono beech me kati — VM restart / OOM).

| Depth | Init | Best exact errors |
|---|---|---|
| 11 | seed | 15 |
| 10 | random | 123 |
| 12 | seed | 12 |
| 11 | seed (errors-12 wale se) | 24 |
| 10 | random | 311 |
| 12 | seed | **11** |

Depth-12 par errors=11 aur depth-11 par errors=15 — shallow ilaaka
zinda hai, errors=1 wale plateau se alag jagah hai, lekin 0 se abhi
door hai. Depth-10 random init kamzor raha (123/311).

## Chhoda kya aur kyun

- Chhota-pool CEGIS (round 5 style): candidate bhatakte hain;
  dedupe+weight se bada pool sasta pad gaya, wahi chalaya.
- Fresh basin / beam / plain annealing: round 1–5 me khatam.

## Sach wali baat

72 abhi bhi nahi mila, best errors=1 hi hai, sabse chhota sahi 73
hi hai. 72 impossible hai ye claim nahi hai (71 exist karta hai).
Is round ka asal fayda: (1) CEGIS objective ab exact hai aur phir
bhi mid window dono basin me stall hai — solver ko ya toh bahut
lambi daud, ya chhota window, ya decision-strategy lagegi;
(2) shallow layer khoj depth-12 errors=11 tak gayi — lambi
reheat-wali daud errors-11 wale net se agla kadam ho sakta hai.
Tests 17/17 OK.

Resume:
`./.venv-sat/bin/python cpsat_minimize2.py --base-file results/n17_size72_seed202_errors1_fresh202.json --window-from 24 --window-to 48 --inputs 131072 --seconds 3600 --rounds 1 --workers 2 --out results/n17_cpsat_min2_seed202_all.json`
`gcc -O3 -march=native -o layer_search layer_search.c -lm && ./layer_search 2700 909 results/n17_layer_search_next.json results/n17_layer_search_round6b.json results/n17_size72_seed202_errors1_fresh202.json`
