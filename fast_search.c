/* fast_search.c -- C accelerator for the algorithm-discovery machine.
 *
 * V2 changes over V1:
 *  - Incremental evaluation: annealing mutations usually change one
 *    comparator, so prefix-mask checkpoints (every 8 comparators) let
 *    us re-evaluate only the suffix from the earliest changed position
 *    instead of the whole network.
 *  - Deletion-potential shrink walk (MODE=shrink): starting from a
 *    CORRECT network, walk through correct networks of the same size,
 *    guided by deletion potential = how close the most-redundant
 *    comparator is to being removable (min errors after deleting one
 *    comparator). When a comparator becomes fully redundant, delete
 *    it and repeat. This is how a correct 79-comparator Batcher seed
 *    is shrunk toward 70 without destroying its structure.
 *  - Greedy least-damaging deletion when a start network must be cut
 *    to SIZE (instead of V1's random deletion).
 *  - Mirror restarts and prefix-frozen mutation phases.
 *
 * Usage:
 *   fast_search N SIZE SECONDS SEED [MODE]
 *   MODE = anneal (default) | shrink
 *   stdin: start network, one "i j" pair per line, 0-based.
 *   stdout: "RESULT errors=<e> evals=<count> rounds=<r>
 *            shrunk_size=<s> size=<SIZE>"
 *           then the best network, one "i j" pair per line, 0-based.
 *           In shrink mode, if a correct network was held, a line
 *           "CORRECT size=<s>" follows, then that smallest correct
 *           network (so callers can save/resume from it). Shrink
 *           progress lines go to stderr: "SHRINK seed=<s> t=<sec> size=<s>".
 *
 * Judge: bit-parallel exact error counting over all 2^n binary inputs
 * (0-1 principle). errors == 0 means the network sorts correctly.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <stdint.h>

#define MAXN 20
#define MAXSIZE 256
#define MAXWORDS 16384 /* 2^20 / 64 */
#define CKPT_EVERY 8
#define MAXCKPT (MAXSIZE / CKPT_EVERY + 1)

static int N, SIZE, WORDS;
static uint64_t INITM[MAXN][MAXWORDS];
static uint64_t M[MAXN][MAXWORDS];
static uint64_t CK[MAXCKPT][MAXN][MAXWORDS];
static uint64_t rngstate;
static struct timespec TS0;
static double TIMEBUDGET;
static double SEARCH_DEADLINE = 1e18;
static long long EVALS = 0;
static unsigned long long SEEDVAL = 0;
static int CORRECTNET[MAXSIZE][2];
static int CORRECTSIZE = -1;
static int LAST_UNSORTED = 0;

static uint64_t xr(void) {
    uint64_t x = rngstate;
    x ^= x << 13; x ^= x >> 7; x ^= x << 17;
    rngstate = x;
    return x;
}
static int rnd(int n) { return (int)(xr() % (uint64_t)n); }
static double rndd(void) { return (xr() >> 11) * (1.0 / 9007199254740992.0); }

static double elapsed(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (ts.tv_sec - TS0.tv_sec) + (ts.tv_nsec - TS0.tv_nsec) / 1e9;
}

/* Apply comparators [from, L) to mask state M in place; return errors. */
static int apply_from(int net[][2], int from, int L) {
    for (int c = from; c < L; c++) {
        int i = net[c][0], j = net[c][1];
        uint64_t *mi = M[i], *mj = M[j];
        for (int w = 0; w < WORDS; w++) {
            uint64_t a = mi[w], b = mj[w];
            mi[w] = a & b;
            mj[w] = a | b;
        }
    }
    int e = 0;
    static uint64_t unsorted[MAXWORDS];
    for (int w = 0; w < WORDS; w++) unsorted[w] = 0;
    for (int k = 0; k < N - 1; k++) {
        uint64_t *mk = M[k], *mk1 = M[k + 1];
        for (int w = 0; w < WORDS; w++) {
            uint64_t bad = mk[w] & ~mk1[w];
            e += __builtin_popcountll(bad);
            unsorted[w] |= bad;
        }
    }
    int u = 0;
    for (int w = 0; w < WORDS; w++) u += __builtin_popcountll(unsorted[w]);
    LAST_UNSORTED = u;
    return e;
}

static void load_init(void) {
    for (int wire = 0; wire < N; wire++)
        memcpy(M[wire], INITM[wire], sizeof(uint64_t) * WORDS);
}

/* Full evaluation of a length-L network. */
static int eval_len(int net[][2], int L) {
    load_init();
    EVALS++;
    return apply_from(net, 0, L);
}

/* Build prefix checkpoints for net[0..L): CK[b] = mask state after
 * the first b*CKPT_EVERY comparators. */
static void build_checkpoints(int net[][2], int L) {
    load_init();
    for (int wire = 0; wire < N; wire++)
        memcpy(CK[0][wire], M[wire], sizeof(uint64_t) * WORDS);
    for (int c = 0; c < L; c++) {
        int i = net[c][0], j = net[c][1];
        uint64_t *mi = M[i], *mj = M[j];
        for (int w = 0; w < WORDS; w++) {
            uint64_t a = mi[w], b = mj[w];
            mi[w] = a & b;
            mj[w] = a | b;
        }
        if ((c + 1) % CKPT_EVERY == 0) {
            int b = (c + 1) / CKPT_EVERY;
            for (int wire = 0; wire < N; wire++)
                memcpy(CK[b][wire], M[wire], sizeof(uint64_t) * WORDS);
        }
    }
}

/* Evaluate net assuming checkpoints match its prefix before `earliest`
 * (the first position that differs from the checkpointed network). */
static int eval_from_checkpoint(int net[][2], int L, int earliest) {
    int b = earliest / CKPT_EVERY;
    for (int wire = 0; wire < N; wire++)
        memcpy(M[wire], CK[b][wire], sizeof(uint64_t) * WORDS);
    EVALS++;
    return apply_from(net, b * CKPT_EVERY, L);
}

/* After accepting a candidate, refresh checkpoints from the block
 * containing `earliest` onward. */
static void rebuild_checkpoints_from(int net[][2], int L, int earliest) {
    int b = earliest / CKPT_EVERY;
    for (int wire = 0; wire < N; wire++)
        memcpy(M[wire], CK[b][wire], sizeof(uint64_t) * WORDS);
    for (int c = b * CKPT_EVERY; c < L; c++) {
        int i = net[c][0], j = net[c][1];
        uint64_t *mi = M[i], *mj = M[j];
        for (int w = 0; w < WORDS; w++) {
            uint64_t a = mi[w], b2 = mj[w];
            mi[w] = a & b2;
            mj[w] = a | b2;
        }
        if ((c + 1) % CKPT_EVERY == 0) {
            int bb = (c + 1) / CKPT_EVERY;
            for (int wire = 0; wire < N; wire++)
                memcpy(CK[bb][wire], M[wire], sizeof(uint64_t) * WORDS);
        }
    }
}

static void random_pair(int *i, int *j) {
    if (rnd(100) < 55) {
        *i = rnd(N);
        int d = 1 + rnd(4);
        *j = *i + d;
        if (*j >= N) { *j = *i - 1; *i = *j - d; if (*i < 0) *i = 0; }
    } else {
        *i = rnd(N); *j = rnd(N);
        if (*i == *j) *j = (*j + 1) % N;
        if (*i > *j) { int t = *i; *i = *j; *j = t; }
    }
}

static int pick_pos(int L, int freeze) {
    if (freeze > 0 && freeze < L && rnd(100) < 80)
        return freeze + rnd(L - freeze);
    return rnd(L);
}

/* One small random change; returns earliest changed position. */
static int mutate(int cand[][2], int L, int freeze) {
    int op = rnd(100);
    if (op < 55) {
        int p = pick_pos(L, freeze);
        random_pair(&cand[p][0], &cand[p][1]);
        return p;
    } else if (op < 80) {
        int p = pick_pos(L, freeze), e = rnd(2);
        int d = (rnd(2) ? 1 : -1) * (1 + (rnd(100) < 25 ? rnd(3) : 0));
        cand[p][e] += d;
        if (cand[p][e] < 0) cand[p][e] = 0;
        if (cand[p][e] >= N) cand[p][e] = N - 1;
        if (cand[p][0] == cand[p][1]) cand[p][e] = (cand[p][e] + 1) % N;
        if (cand[p][0] > cand[p][1]) {
            int t = cand[p][0]; cand[p][0] = cand[p][1]; cand[p][1] = t;
        }
        return p;
    } else if (op < 92) {
        int a = pick_pos(L, freeze), b = pick_pos(L, freeze);
        int t0 = cand[a][0], t1 = cand[a][1];
        cand[a][0] = cand[b][0]; cand[a][1] = cand[b][1];
        cand[b][0] = t0; cand[b][1] = t1;
        return a < b ? a : b;
    } else {
        int a = pick_pos(L, freeze), b = pick_pos(L, freeze);
        int t0 = cand[a][0], t1 = cand[a][1];
        if (a < b) memmove(&cand[a], &cand[a + 1], (b - a) * sizeof(cand[0]));
        else memmove(&cand[b + 1], &cand[b], (a - b) * sizeof(cand[0]));
        cand[b][0] = t0; cand[b][1] = t1;
        return a < b ? a : b;
    }
}

/* Mirror image of a network: same order, wire i -> N-1-i (dual).
 * The mirror of a sorting network is also a sorting network, so this
 * gives a free diverse restart with the same error count. */
static void mirror_net(int net[][2], int L, int out[][2]) {
    for (int c = 0; c < L; c++) {
        int i = net[c][0], j = net[c][1];
        out[c][0] = N - 1 - j;
        out[c][1] = N - 1 - i;
    }
}

/* Anneal net[0..L) in place for `iters` iterations; best into
 * bestnet. Returns best error count. Checkpoints maintained for net.
 * Iteration-based schedule (V1's schedule worked better than a
 * time-based one in direct comparison). */
static int anneal(int net[][2], int L, long long iters, double T0,
                  double T1, int bestnet[][2], int freeze) {
    build_checkpoints(net, L);
    int cur = eval_from_checkpoint(net, L, L);
    int best = cur;
    memcpy(bestnet, net, sizeof(int) * MAXSIZE * 2);
    for (long long it = 0; it < iters && best > 0; it++) {
        if ((it & 4095) == 0 && elapsed() >= SEARCH_DEADLINE) break;
        double frac = (double)it / (double)iters;
        double T = exp(log(T0) * (1 - frac) + log(T1) * frac);
        int cand[MAXSIZE][2];
        memcpy(cand, net, sizeof(int) * L * 2);
        int earliest = mutate(cand, L, freeze);
        if (rnd(100) < 8) {
            int e2 = mutate(cand, L, freeze);
            if (e2 < earliest) earliest = e2;
        }
        int e = eval_from_checkpoint(cand, L, earliest);
        int delta = e - cur;
        if (delta <= 0 || rndd() < exp(-delta / T)) {
            memcpy(net, cand, sizeof(int) * L * 2);
            cur = e;
            rebuild_checkpoints_from(net, L, earliest);
            if (e < best) {
                best = e;
                memcpy(bestnet, net, sizeof(int) * MAXSIZE * 2);
            }
        }
    }
    return best;
}


/* Exhaustive single-change neighborhood polish: try every single
 * comparator replacement and every position swap; apply the best
 * improvement and repeat until no single change helps or time ends.
 * Strong at near-miss error counts where random mutation is blind. */
static int polish(int net[][2], int L) {
    int cur = eval_len(net, L);
    int improved = 1;
    while (improved && cur > 0 && elapsed() < TIMEBUDGET) {
        improved = 0;
        build_checkpoints(net, L);
        int best_e = cur, best_p = -1, best_i = 0, best_j = 0;
        for (int p = 0; p < L && elapsed() < TIMEBUDGET; p++) {
            int oi = net[p][0], oj = net[p][1];
            for (int i = 0; i < N; i++) {
                for (int j = i + 1; j < N; j++) {
                    if (i == oi && j == oj) continue;
                    net[p][0] = i; net[p][1] = j;
                    int e = eval_from_checkpoint(net, L, p);
                    if (e < best_e) {
                        best_e = e; best_p = p; best_i = i; best_j = j;
                        if (e == 0) break;
                    }
                }
                if (best_e == 0) break;
            }
            net[p][0] = oi; net[p][1] = oj;
            if (best_e == 0) break;
        }
        if (best_p >= 0) {
            net[best_p][0] = best_i; net[best_p][1] = best_j;
            cur = best_e;
            improved = 1;
            continue;
        }
        /* position swaps */
        build_checkpoints(net, L);
        int best_a = -1, best_b = -1;
        for (int a = 0; a < L && elapsed() < TIMEBUDGET; a++) {
            for (int b = a + 1; b < L; b++) {
                int t0 = net[a][0], t1 = net[a][1];
                net[a][0] = net[b][0]; net[a][1] = net[b][1];
                net[b][0] = t0; net[b][1] = t1;
                int e = eval_from_checkpoint(net, L, a);
                t0 = net[a][0]; t1 = net[a][1];
                net[a][0] = net[b][0]; net[a][1] = net[b][1];
                net[b][0] = t0; net[b][1] = t1;
                if (e < best_e) {
                    best_e = e; best_a = a; best_b = b;
                    if (e == 0) break;
                }
            }
            if (best_e == 0) break;
        }
        if (best_a >= 0) {
            int t0 = net[best_a][0], t1 = net[best_a][1];
            net[best_a][0] = net[best_b][0]; net[best_a][1] = net[best_b][1];
            net[best_b][0] = t0; net[best_b][1] = t1;
            cur = best_e;
            improved = 1;
        }
    }
    return cur;
}

/* Deletion errors: del[d] = errors of net with comparator d removed.
 * Uses checkpoints so each deletion only re-runs its suffix. */
static void deletion_errors(int net[][2], int L, int *del) {
    build_checkpoints(net, L);
    for (int d = 0; d < L; d++) {
        int b = d / CKPT_EVERY;
        for (int wire = 0; wire < N; wire++)
            memcpy(M[wire], CK[b][wire], sizeof(uint64_t) * WORDS);
        /* apply [b*CKPT_EVERY, L) skipping d */
        int e;
        {
            int tmp[MAXSIZE][2], tl = 0;
            for (int c = b * CKPT_EVERY; c < L; c++)
                if (c != d) { tmp[tl][0] = net[c][0]; tmp[tl][1] = net[c][1]; tl++; }
            EVALS++;
            e = apply_from(tmp, 0, tl);
        }
        del[d] = e;
    }
}

/* Potential: lower = closer to having a redundant comparator. */
static int deletion_potential(int net[][2], int L, int *argmin) {
    int del[MAXSIZE];
    deletion_errors(net, L, del);
    int s0 = 1 << 30, s1 = 1 << 30, s2 = 1 << 30, am = 0;
    for (int d = 0; d < L; d++) {
        if (del[d] < s0) { s2 = s1; s1 = s0; s0 = del[d]; am = d; }
        else if (del[d] < s1) { s2 = s1; s1 = del[d]; }
        else if (del[d] < s2) { s2 = del[d]; }
    }
    if (argmin) *argmin = am;
    return s0 * 10 + s0 + s1 + s2;
}

static void delete_at(int net[][2], int L, int d) {
    memmove(&net[d], &net[d + 1], (L - d - 1) * sizeof(net[0]));
}

/* Greedily delete least-damaging comparators until length == target.
 * Returns error count of the resulting network. */
static int greedy_delete_to(int net[][2], int L, int target) {
    while (L > target) {
        int del[MAXSIZE];
        deletion_errors(net, L, del);
        int am = 0;
        for (int d = 1; d < L; d++) if (del[d] < del[am]) am = d;
        delete_at(net, L, am);
        L--;
    }
    return eval_len(net, L);
}

/* Shrink walk: from a correct network, delete comparators one at a
 * time, walking through correct same-size networks guided by deletion
 * potential between deletions. Output net has SIZE comparators
 * (greedy-deleted if the walk could not reach SIZE while correct).
 * *shrunk_size = smallest correct size reached. Returns errors. */
static int shrink_walk(int start[][2], int startlen, int out[][2],
                       int *shrunk_size) {
    int cur[MAXSIZE][2];
    memcpy(cur, start, sizeof(int) * MAXSIZE * 2);
    int L = startlen;
    if (eval_len(cur, L) != 0) {
        /* Not correct: nothing to shrink; greedy-cut and report. */
        *shrunk_size = L;
        int e = (L > SIZE) ? greedy_delete_to(cur, L, SIZE)
                           : eval_len(cur, L);
        memcpy(out, cur, sizeof(int) * MAXSIZE * 2);
        return e;
    }
    *shrunk_size = L;
    int fails = 0;
    while (L > SIZE && elapsed() < TIMEBUDGET && fails < 3) {
        int am = 0;
        int pot = deletion_potential(cur, L, &am);
        int del_min = pot / 11; /* approx; recompute exactly below */
        {
            int del[MAXSIZE];
            deletion_errors(cur, L, del);
            am = 0;
            for (int d = 1; d < L; d++) if (del[d] < del[am]) am = d;
            del_min = del[am];
        }
        if (del_min == 0) {
            delete_at(cur, L, am);
            L--;
            *shrunk_size = L;
            fprintf(stderr, "SHRINK seed=%llu t=%.1f size=%d\n",
                    SEEDVAL, elapsed(), L);
            fails = 0;
            continue;
        }
        /* First try delete-and-repair: delete a least-damaging
         * comparator, then repair the (few) errors at size L-1 with
         * polish + low-temperature annealing. */
        {
            int del[MAXSIZE], order[MAXSIZE];
            deletion_errors(cur, L, del);
            for (int d = 0; d < L; d++) order[d] = d;
            for (int a = 0; a < L; a++)
                for (int b = a + 1; b < L; b++)
                    if (del[order[b]] < del[order[a]]) {
                        int t = order[a]; order[a] = order[b]; order[b] = t;
                    }
            double remaining0 = TIMEBUDGET - elapsed();
            double stage0 = remaining0 / (L - SIZE + 1);
            int repaired = 0;
            for (int t = 0; t < 3 && !repaired &&
                 elapsed() < TIMEBUDGET; t++) {
                int cand[MAXSIZE][2];
                memcpy(cand, cur, sizeof(int) * MAXSIZE * 2);
                delete_at(cand, L, order[t]);
                int ce = eval_len(cand, L - 1);
                if (ce > 0) ce = polish(cand, L - 1);
                if (ce > 0) {
                    int bestnet2[MAXSIZE][2];
                    double save_budget = TIMEBUDGET;
                    double slice_end = elapsed() + stage0 / 3.0;
                    if (slice_end < TIMEBUDGET) TIMEBUDGET = slice_end;
                    ce = anneal(cand, L - 1, 60000, 25.0, 0.05,
                                bestnet2, 0);
                    TIMEBUDGET = save_budget;
                    memcpy(cand, bestnet2, sizeof(int) * MAXSIZE * 2);
                    if (ce > 0 && elapsed() < TIMEBUDGET)
                        ce = polish(cand, L - 1);
                }
                if (ce == 0) {
                    memcpy(cur, cand, sizeof(int) * MAXSIZE * 2);
                    L--;
                    *shrunk_size = L;
                    fprintf(stderr, "SHRINK seed=%llu t=%.1f size=%d\n",
                            SEEDVAL, elapsed(), L);
                    fails = 0;
                    repaired = 1;
                }
            }
            if (repaired) continue;
            if (elapsed() >= TIMEBUDGET) break;
        }
        /* Walk: mutate, keep only correct networks, anneal on
         * deletion potential. Stage budget shares remaining time. */
        double remaining = TIMEBUDGET - elapsed();
        double stage = remaining / (L - SIZE + 1);
        if (stage < 0.2) stage = remaining;
        double stage_end = elapsed() + stage;
        if (stage_end > TIMEBUDGET) stage_end = TIMEBUDGET;
        double stage_start = elapsed();
        int bestpot = pot;
        int bestnet[MAXSIZE][2];
        memcpy(bestnet, cur, sizeof(int) * MAXSIZE * 2);
        int shrunk = 0;
        long long it = 0;
        while (elapsed() < stage_end && !shrunk) {
            it++;
            int cand[MAXSIZE][2];
            memcpy(cand, cur, sizeof(int) * L * 2);
            /* Bias mutation near the most-redundant comparators. */
            mutate(cand, L, 0);
            if (rnd(100) < 20) mutate(cand, L, 0);
            if (eval_len(cand, L) != 0) continue;
            int cam = 0;
            int cpot = deletion_potential(cand, L, &cam);
            int del[MAXSIZE];
            deletion_errors(cand, L, del);
            if (del[cam] == 0) {
                delete_at(cand, L, cam);
                memcpy(cur, cand, sizeof(int) * MAXSIZE * 2);
                L--;
                *shrunk_size = L;
                fprintf(stderr, "SHRINK seed=%llu t=%.1f size=%d\n",
                        SEEDVAL, elapsed(), L);
                shrunk = 1;
                fails = 0;
                break;
            }
            double frac = (elapsed() - stage_start) /
                          (stage_end - stage_start + 1e-9);
            double T = 400.0 * (1 - frac) + 8.0;
            int delta = cpot - pot;
            if (delta <= 0 || rndd() < exp(-delta / T)) {
                memcpy(cur, cand, sizeof(int) * MAXSIZE * 2);
                pot = cpot;
                if (cpot < bestpot) {
                    bestpot = cpot;
                    memcpy(bestnet, cur, sizeof(int) * MAXSIZE * 2);
                }
            }
        }
        if (!shrunk) {
            fails++;
            /* Restart next stage from the lowest-potential correct
             * network seen, with a correctness-preserving shake. */
            memcpy(cur, bestnet, sizeof(int) * MAXSIZE * 2);
            for (int tries = 0; tries < 200; tries++) {
                int cand[MAXSIZE][2];
                memcpy(cand, cur, sizeof(int) * L * 2);
                for (int q = 0; q < 3; q++) mutate(cand, L, 0);
                if (eval_len(cand, L) == 0) {
                    memcpy(cur, cand, sizeof(int) * MAXSIZE * 2);
                    break;
                }
            }
        }
    }
    /* Preserve the smallest CORRECT network before cutting to SIZE
     * for the target-size near-miss output. */
    memcpy(CORRECTNET, cur, sizeof(int) * MAXSIZE * 2);
    CORRECTSIZE = L;
    int e;
    if (L > SIZE) e = greedy_delete_to(cur, L, SIZE);
    else e = eval_len(cur, L);
    memcpy(out, cur, sizeof(int) * MAXSIZE * 2);
    return e;
}


int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: fast_search N SIZE SECONDS SEED [anneal|shrink]\n");
        return 2;
    }
    N = atoi(argv[1]);
    SIZE = atoi(argv[2]);
    TIMEBUDGET = atof(argv[3]);
    rngstate = strtoull(argv[4], 0, 10);
    SEEDVAL = rngstate;
    if (!rngstate) rngstate = 88172645463325252ULL;
    const char *mode = argc >= 6 ? argv[5] : "anneal";
    if (N < 2 || N > MAXN || SIZE < 1 || SIZE > MAXSIZE) {
        fprintf(stderr, "N must be 2..%d, SIZE 1..%d\n", MAXN, MAXSIZE);
        return 2;
    }
    WORDS = (1 << N) / 64;
    if (WORDS < 1) WORDS = 1;
    for (int wire = 0; wire < N; wire++)
        for (int x = 0; x < (1 << N); x++)
            if ((x >> (N - 1 - wire)) & 1)
                INITM[wire][x / 64] |= 1ULL << (x % 64);

    int start[MAXSIZE][2], startlen = 0, a, b;
    while (startlen < MAXSIZE && scanf("%d %d", &a, &b) == 2) {
        if (a < 0 || a >= N || b < 0 || b >= N || a == b) continue;
        if (a > b) { int t = a; a = b; b = t; }
        start[startlen][0] = a;
        start[startlen][1] = b;
        startlen++;
    }

    clock_gettime(CLOCK_MONOTONIC, &TS0);
    int globalbest = 1 << 30;
    int globalnet[MAXSIZE][2];
    int shrunk_size = startlen;
    int round = 0;

    if (strcmp(mode, "shrink") == 0 && startlen > 0) {
        round = 1;
        globalbest = shrink_walk(start, startlen, globalnet, &shrunk_size);
    } else {
        /* Temperature scale: error deltas grow with sqrt(2^n). */
        double T0 = 70.0;
        if (N > 14) T0 = 70.0 * (1 << (N - 14)) / 2.0;
        SEARCH_DEADLINE = TIMEBUDGET * 0.90;
        while (elapsed() < SEARCH_DEADLINE && globalbest > 0) {
            round++;
            int net[MAXSIZE][2], L = 0;
            if (startlen > 0) {
                if (round % 4 == 3) mirror_net(start, startlen, net);
                else memcpy(net, start, sizeof(int) * MAXSIZE * 2);
                L = startlen;
                if (L > SIZE) {
                    greedy_delete_to(net, L, SIZE);
                    L = SIZE;
                }
                while (L < SIZE) {
                    random_pair(&net[L][0], &net[L][1]);
                    L++;
                }
                if (round > 1) {
                    int mut = 1 + rnd(12);
                    for (int q = 0; q < mut; q++) mutate(net, SIZE, 0);
                }
            } else {
                for (int q = 0; q < SIZE; q++)
                    random_pair(&net[q][0], &net[q][1]);
            }

            long long iters = 400000;
            if (N > 14) {
                iters = 400000 >> (N - 14);
                if (iters < 20000) iters = 20000;
            }
            int bestnet[MAXSIZE][2];
            int best = anneal(net, SIZE, iters, T0, T0 / 200.0, bestnet, 0);
            if (best < globalbest) {
                globalbest = best;
                memcpy(globalnet, bestnet, sizeof(globalnet));
            }
            /* Iterated local search with reheating + prefix freezing. */
            for (int cycle = 0; cycle < 8 && elapsed() < SEARCH_DEADLINE &&
                 globalbest > 0; cycle++) {
                int s[MAXSIZE][2];
                if (cycle % 3 == 2) memcpy(s, globalnet, sizeof(s));
                else if (cycle % 5 == 4) mirror_net(bestnet, SIZE, s);
                else memcpy(s, bestnet, sizeof(s));
                int pert = 1 + (cycle % 7);
                for (int q = 0; q < pert; q++) mutate(s, SIZE, 0);
                int freeze = (cycle % 4) * SIZE / 8;
                int candbest[MAXSIZE][2];
                int bb = anneal(s, SIZE, iters / 3, T0 / 4.0, T0 / 800.0,
                                candbest, freeze);
                if (bb < best) {
                    best = bb;
                    memcpy(bestnet, candbest, sizeof(bestnet));
                }
                if (bb < globalbest) {
                    globalbest = bb;
                    memcpy(globalnet, candbest, sizeof(globalnet));
                }
            }
        }
        shrunk_size = SIZE;
    }
    if (strcmp(mode, "anneal") == 0 && globalbest > 0 &&
        elapsed() < TIMEBUDGET) {
        int pnet[MAXSIZE][2];
        memcpy(pnet, globalnet, sizeof(pnet));
        int pe = polish(pnet, SIZE);
        if (pe < globalbest) {
            globalbest = pe;
            memcpy(globalnet, pnet, sizeof(globalnet));
        }
    }

    printf("RESULT errors=%d evals=%lld rounds=%d shrunk_size=%d size=%d\n",
           globalbest, EVALS, round, shrunk_size, SIZE);
    for (int c = 0; c < SIZE; c++)
        printf("%d %d\n", globalnet[c][0], globalnet[c][1]);
    if (CORRECTSIZE > 0) {
        printf("CORRECT size=%d\n", CORRECTSIZE);
        for (int c = 0; c < CORRECTSIZE; c++)
            printf("%d %d\n", CORRECTNET[c][0], CORRECTNET[c][1]);
    }
    return 0;
}
