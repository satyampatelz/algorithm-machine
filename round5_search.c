/* Round 5: shaped-fitness annealing + basin crossover for n=17, size 72.
 *
 * Why different from beam/annealing before: errors alone is a plateau
 * (errors=1 everywhere). Fitness here is shaped:
 *   F = 1000 * adjacent_inversions + pair_inversions
 * where pair_inversions = sum over wire pairs i<j of inputs where
 * wire i has 1 and wire j has 0. That gives a gradient inside the
 * plateau: a network can get "closer to sorted" without errors moving.
 *
 * Annealing runs on a structured subset of ~4096 binary inputs
 * (all weight <=2 / >=15, intervals, known failing inputs + flips,
 * biased random) for speed; every promising candidate is rechecked
 * with the EXACT judge over all 131072 inputs. Only exact numbers
 * are reported. Crossover children are subset-screened, exact-checked
 * at the top, then polished by the same annealing.
 *
 * Usage:
 *   ./round5_search anneal <seconds> <seed> <startfile> <outfile>
 *   ./round5_search cross  <seconds> <seed> <outfile> <file1> <file2> ...
 * Start files: JSON result files; the network_1_based array is parsed.
 * Outfile: text, best exact network (1-based pairs) + stats lines.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>

#define N 17
#define SIZE 72
#define EXACT_WORDS 2048          /* 131072 / 64 */
#define SUB_WORDS 64              /* 4096 / 64   */
#define SUB_INPUTS (SUB_WORDS * 64)

static uint64_t rng_state;
static uint64_t rnd(void) {
    uint64_t x = rng_state;
    x ^= x << 13; x ^= x >> 7; x ^= x << 17;
    return rng_state = x;
}
static int rndint(int m) { return (int)(rnd() % (uint64_t)m); }
static double rndd(void) { return (rnd() >> 11) * (1.0 / 9007199254740992.0); }

typedef struct { uint8_t a, b; } Comp;

/* ---------- exact judge (all 131072 inputs) ---------- */
static uint64_t exact_init[N][EXACT_WORDS];
static void build_exact_init(void) {
    for (int x = 0; x < 131072; x++)
        for (int w = 0; w < N; w++)
            if ((x >> (N - 1 - w)) & 1)
                exact_init[w][x >> 6] |= 1ULL << (x & 63);
}
/* returns adjacent errors; *pair_inv gets shaped secondary measure */
static long exact_eval(const Comp *net, int size, long *pair_inv) {
    static uint64_t m[N][EXACT_WORDS];
    memcpy(m, exact_init, sizeof(m));
    for (int p = 0; p < size; p++) {
        uint64_t *A = m[net[p].a], *B = m[net[p].b];
        for (int w = 0; w < EXACT_WORDS; w++) {
            uint64_t a = A[w], b = B[w];
            A[w] = a & b; B[w] = a | b;
        }
    }
    long err = 0, pinv = 0;
    for (int i = 0; i + 1 < N; i++)
        for (int w = 0; w < EXACT_WORDS; w++)
            err += __builtin_popcountll(m[i][w] & ~m[i + 1][w]);
    if (err <= 1)   /* pair_inv only matters near the plateau */
        for (int i = 0; i < N; i++)
            for (int j = i + 1; j < N; j++)
                for (int w = 0; w < EXACT_WORDS; w++)
                    pinv += __builtin_popcountll(m[i][w] & ~m[j][w]);
    else pinv = err;
    if (pair_inv) *pair_inv = pinv;
    return err;
}

/* ---------- structured subset judge ---------- */
static uint64_t sub_init[N][SUB_WORDS];
static int sub_count = 0;
static void sub_add(uint32_t input) {   /* input bit (N-1-w) = wire w */
    if (sub_count >= SUB_INPUTS) return;
    for (int w = 0; w < N; w++)
        if ((input >> (N - 1 - w)) & 1)
            sub_init[w][sub_count >> 6] |= 1ULL << (sub_count & 63);
    sub_count++;
}
static void build_subset(uint64_t seed) {
    memset(sub_init, 0, sizeof(sub_init)); sub_count = 0;
    /* all weight 0,1,2 and complements 15,16,17 */
    sub_add(0); sub_add((1u << N) - 1);
    for (int i = 0; i < N; i++) {
        sub_add(1u << i); sub_add(((1u << N) - 1) ^ (1u << i));
        for (int j = i + 1; j < N; j++) {
            sub_add((1u << i) | (1u << j));
            sub_add(((1u << N) - 1) ^ ((1u << i) | (1u << j)));
        }
    }
    /* intervals of 1s and of 0s, both orientations */
    for (int s = 0; s < N; s++)
        for (int len = 1; len <= N - s; len++) {
            uint32_t v = ((1u << len) - 1) << s;
            sub_add(v); sub_add(((1u << N) - 1) ^ v);
        }
    /* known failing inputs of the five basins + all 1-bit flips */
    const char *fails[] = {"11111111000000000", "11111111100000000",
                           "11111110111111111", "10000000011111111"};
    for (int f = 0; f < 4; f++) {
        uint32_t v = 0;
        for (int w = 0; w < N; w++) if (fails[f][w] == '1') v |= 1u << (N - 1 - w);
        sub_add(v);
        for (int i = 0; i < N; i++) sub_add(v ^ (1u << i));
    }
    /* biased random fill: weights skewed to extremes and middle */
    uint64_t save = rng_state; rng_state = seed ? seed : 88172645463325252ULL;
    while (sub_count < SUB_INPUTS) {
        int mode = rndint(3); uint32_t v = 0;
        if (mode == 0) { int k = 3 + rndint(4);
            for (int t = 0; t < k; t++) v |= 1u << rndint(N);
            if (rndint(2)) v ^= (1u << N) - 1;
        } else if (mode == 1) { int k = 6 + rndint(6);
            for (int t = 0; t < k; t++) v |= 1u << rndint(N);
        } else { v = (uint32_t)rnd() & ((1u << N) - 1); }
        sub_add(v);
    }
    rng_state = save;
}
/* shaped subset fitness; also returns subset adjacent errors */
static long sub_fitness(const Comp *net, int size, long *sub_err) {
    uint64_t m[N][SUB_WORDS];
    memcpy(m, sub_init, sizeof(m));
    for (int p = 0; p < size; p++) {
        uint64_t *A = m[net[p].a], *B = m[net[p].b];
        for (int w = 0; w < SUB_WORDS; w++) {
            uint64_t a = A[w], b = B[w];
            A[w] = a & b; B[w] = a | b;
        }
    }
    long err = 0, pinv = 0;
    for (int i = 0; i < N; i++)
        for (int j = i + 1; j < N; j++) {
            long c = 0;
            for (int w = 0; w < SUB_WORDS; w++)
                c += __builtin_popcountll(m[i][w] & ~m[j][w]);
            pinv += c;
            if (j == i + 1) err += c;
        }
    if (sub_err) *sub_err = err;
    return 1000 * err + pinv;
}

/* ---------- IO ---------- */
static int load_net(const char *path, Comp *net) {
    FILE *f = fopen(path, "r");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    fseek(f, 0, SEEK_END); long len = ftell(f); fseek(f, 0, SEEK_SET);
    char *buf = malloc(len + 1);
    if (fread(buf, 1, len, f) != (size_t)len) { fprintf(stderr, "read fail\n"); exit(1); }
    buf[len] = 0; fclose(f);
    char *p = strstr(buf, "network_1_based");
    if (!p) { fprintf(stderr, "no network in %s\n", path); exit(1); }
    int count = 0;
    while (*p && count < SIZE) {
        if (*p == '[' && p[1] != '[') {
            int a, b;
            if (sscanf(p, "[%d, %d]", &a, &b) == 2) {
                net[count].a = a - 1; net[count].b = b - 1; count++;
                p += 4; continue;
            }
        }
        p++;
    }
    free(buf);
    if (count != SIZE) { fprintf(stderr, "%s: parsed %d comps\n", path, count); exit(1); }
    return count;
}
static void save_out(const char *path, const Comp *net, long err, long pinv,
                     long evals, long exact_checks, double secs, const char *mode) {
    FILE *f = fopen(path, "w");
    fprintf(f, "mode %s\nexact_errors %ld\nexact_pair_inv %ld\nevals %ld\n"
               "exact_checks %ld\nseconds %.1f\nnetwork_1_based [", mode, err, pinv,
            evals, exact_checks, secs);
    for (int p = 0; p < SIZE; p++)
        fprintf(f, "%s[%d, %d]", p ? ", " : "", net[p].a + 1, net[p].b + 1);
    fprintf(f, "]\n");
    fclose(f);
}

/* ---------- annealing with shaped fitness ---------- */
static Comp best_net[SIZE];
static long best_err, best_pinv, evals, exact_checks;

static void consider_exact(const Comp *net) {
    long pinv; long err = exact_eval(net, SIZE, &pinv); exact_checks++;
    if (err < best_err || (err == best_err && pinv < best_pinv)) {
        best_err = err; best_pinv = pinv;
        memcpy(best_net, net, sizeof(best_net));
        printf("[exact] new best errors=%ld pair_inv=%ld evals=%ld\n",
               err, pinv, evals); fflush(stdout);
    }
}

static long last_exact_at = 0;
static void anneal(const Comp *start, double seconds, double t0, double t1,
                   struct timespec t_begin) {
    Comp cur[SIZE], cand[SIZE];
    memcpy(cur, start, sizeof(cur));
    long cur_err; long cur_fit = sub_fitness(cur, SIZE, &cur_err); evals++;
    long best_sub_fit = cur_fit;
    consider_exact(cur);
    while (1) {
        struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
        double el = (now.tv_sec - t_begin.tv_sec) +
                    (now.tv_nsec - t_begin.tv_nsec) / 1e9;
        if (el >= seconds || best_err == 0) break;
        double frac = el / seconds;
        double temp = t0 * pow(t1 / t0, frac);
        /* batch of moves between clock checks */
        for (int batch = 0; batch < 2000; batch++) {
            memcpy(cand, cur, sizeof(cand));
            int move = rndint(10);
            if (move < 6) {            /* change one comparator pair */
                int p = rndint(SIZE);
                int a = rndint(N), b = rndint(N);
                if (a == b) continue;
                if (a > b) { int t = a; a = b; b = t; }
                cand[p].a = a; cand[p].b = b;
            } else if (move < 8) {     /* swap two positions */
                int p = rndint(SIZE), q = rndint(SIZE);
                Comp t = cand[p]; cand[p] = cand[q]; cand[q] = t;
            } else {                   /* move comparator to new position */
                int p = rndint(SIZE), q = rndint(SIZE);
                Comp t = cand[p];
                if (p < q) memmove(&cand[p], &cand[p + 1], (q - p) * sizeof(Comp));
                else if (p > q) memmove(&cand[q + 1], &cand[q], (p - q) * sizeof(Comp));
                cand[q] = t;
            }
            long cand_err; long cand_fit = sub_fitness(cand, SIZE, &cand_err);
            evals++;
            long d = cand_fit - cur_fit;
            if (d <= 0 || rndd() < exp(-(double)d / temp)) {
                memcpy(cur, cand, sizeof(cur));
                cur_fit = cand_fit; cur_err = cand_err;
                if (cand_fit < best_sub_fit) {
                    best_sub_fit = cand_fit;
                    if (cand_err <= 3) consider_exact(cur);
                } else if (cand_err == 0 && evals - last_exact_at > 500) {
                    last_exact_at = evals;
                    consider_exact(cur);
                }
            }
        }
        /* occasional exact check of current state if subset looks clean */
        if (cur_err <= 1) consider_exact(cur);
    }
}

int main(int argc, char **argv) {
    if (argc < 5) { fprintf(stderr, "usage: see header\n"); return 1; }
    const char *mode = argv[1];
    double seconds = atof(argv[2]);
    uint64_t seed = strtoull(argv[3], NULL, 10);
    rng_state = seed * 2685821657736338717ULL + 1;
    build_exact_init();
    build_subset(seed ^ 0x9e3779b97f4a7c15ULL);
    best_err = 1L << 40; best_pinv = 1L << 40; evals = 0; exact_checks = 0;
    struct timespec t_begin; clock_gettime(CLOCK_MONOTONIC, &t_begin);

    if (!strcmp(mode, "anneal")) {
        Comp start[SIZE]; load_net(argv[4], start);
        const char *out = argv[5];
        /* three temperature cycles, restart from best exact each cycle */
        double cyc = seconds / 3.0;
        for (int c = 0; c < 3 && best_err > 0; c++) {
            struct timespec cb; clock_gettime(CLOCK_MONOTONIC, &cb);
            const Comp *from = (c == 0) ? start : best_net;
            Comp from_copy[SIZE]; memcpy(from_copy, from, sizeof(from_copy));
            double t0 = (c == 0) ? 60.0 : (c == 1 ? 25.0 : 120.0);
            build_subset(seed * 31 + c * 7919);  /* fresh subset, no overfit */
            anneal(from_copy, cyc, t0, 0.5, cb);
            printf("[cycle %d] best errors=%ld pair_inv=%ld evals=%ld\n",
                   c, best_err, best_pinv, evals); fflush(stdout);
        }
        struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
        double el = (now.tv_sec - t_begin.tv_sec) + (now.tv_nsec - t_begin.tv_nsec) / 1e9;
        save_out(out, best_net, best_err, best_pinv, evals, exact_checks, el, "anneal");
        printf("[done] anneal errors=%ld pair_inv=%ld evals=%ld exact=%ld %.1fs\n",
               best_err, best_pinv, evals, exact_checks, el);
    } else if (!strcmp(mode, "cross")) {
        const char *out = argv[4];
        int nparents = argc - 5;
        static Comp parents[8][SIZE];
        for (int i = 0; i < nparents; i++) {
            load_net(argv[5 + i], parents[i]);
            consider_exact(parents[i]);
        }
        /* Phase 1 (60% budget): generate children, subset-screen.
           Keep top-K by subset fitness, exact-check them. */
        enum { TOPK = 64 };
        static Comp top[TOPK][SIZE]; long top_fit[TOPK];
        for (int i = 0; i < TOPK; i++) top_fit[i] = 1L << 40;
        double phase1 = seconds * 0.55;
        while (1) {
            struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
            double el = (now.tv_sec - t_begin.tv_sec) +
                        (now.tv_nsec - t_begin.tv_nsec) / 1e9;
            if (el >= phase1 || best_err == 0) break;
            for (int batch = 0; batch < 500; batch++) {
                int pa = rndint(nparents), pb = rndint(nparents);
                if (pa == pb) continue;
                Comp child[SIZE];
                int kind = rndint(3);
                if (kind == 0) {       /* segment crossover, 1-3 cuts */
                    int cuts[4] = {0, 0, 0, SIZE};
                    cuts[1] = rndint(SIZE); cuts[2] = rndint(SIZE);
                    if (cuts[1] > cuts[2]) { int t = cuts[1]; cuts[1] = cuts[2]; cuts[2] = t; }
                    for (int s = 0; s < 3; s++) {
                        const Comp *src = (s % 2 == 0) ? parents[pa] : parents[pb];
                        for (int p = cuts[s]; p < cuts[s + 1]; p++) child[p] = src[p];
                    }
                } else if (kind == 1) { /* position-wise pick */
                    for (int p = 0; p < SIZE; p++)
                        child[p] = rndint(2) ? parents[pa][p] : parents[pb][p];
                } else {               /* multiset merge: order by avg position */
                    /* take union multiset sample: each slot from either parent
                       at a jittered position */
                    for (int p = 0; p < SIZE; p++) {
                        int src = rndint(2) ? pa : pb;
                        int q = p + rndint(11) - 5;
                        if (q < 0) q = 0; if (q >= SIZE) q = SIZE - 1;
                        child[p] = parents[src][q];
                    }
                }
                /* light mutation */
                int muts = rndint(4);
                for (int mm = 0; mm < muts; mm++) {
                    int p = rndint(SIZE), a = rndint(N), b = rndint(N);
                    if (a != b) {
                        if (a > b) { int t = a; a = b; b = t; }
                        child[p].a = a; child[p].b = b;
                    }
                }
                long serr; long fit = sub_fitness(child, SIZE, &serr); evals++;
                if (serr <= 1) consider_exact(child);
                int worst = 0;
                for (int i = 1; i < TOPK; i++) if (top_fit[i] > top_fit[worst]) worst = i;
                if (fit < top_fit[worst]) {
                    top_fit[worst] = fit;
                    memcpy(top[worst], child, sizeof(child));
                }
            }
        }
        printf("[cross phase1] evals=%ld best exact errors=%ld pair_inv=%ld\n",
               evals, best_err, best_pinv); fflush(stdout);
        for (int i = 0; i < TOPK; i++) if (top_fit[i] < (1L << 40)) consider_exact(top[i]);
        /* Phase 2: polish best exact + best few children by annealing */
        double remain = seconds * 0.45;
        int order[TOPK]; for (int i = 0; i < TOPK; i++) order[i] = i;
        for (int i = 0; i < TOPK; i++)
            for (int j = i + 1; j < TOPK; j++)
                if (top_fit[order[j]] < top_fit[order[i]]) {
                    int t = order[i]; order[i] = order[j]; order[j] = t;
                }
        Comp starts[4][SIZE];
        memcpy(starts[0], best_net, sizeof(starts[0]));
        for (int i = 0; i < 3; i++) memcpy(starts[i + 1], top[order[i]], sizeof(starts[0]));
        for (int s = 0; s < 4 && best_err > 0; s++) {
            struct timespec cb; clock_gettime(CLOCK_MONOTONIC, &cb);
            anneal(starts[s], remain / 4.0, 40.0, 0.5, cb);
            printf("[cross polish %d] best errors=%ld pair_inv=%ld evals=%ld\n",
                   s, best_err, best_pinv, evals); fflush(stdout);
        }
        struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
        double el = (now.tv_sec - t_begin.tv_sec) + (now.tv_nsec - t_begin.tv_nsec) / 1e9;
        save_out(out, best_net, best_err, best_pinv, evals, exact_checks, el, "cross");
        printf("[done] cross errors=%ld pair_inv=%ld evals=%ld exact=%ld %.1fs\n",
               best_err, best_pinv, evals, exact_checks, el);
    } else {
        fprintf(stderr, "unknown mode %s\n", mode); return 1;
    }
    return 0;
}
