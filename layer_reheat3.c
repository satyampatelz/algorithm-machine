/* Layer-structured annealing (round 6).
 *
 * Rounds 1-5 searched comparator lists; our five correct-73 basins
 * all have depth 14-15 (greedy layering). Known good sorting
 * networks are shallow, so this search constrains the candidate to
 * D parallel layers (each layer a matching: no wire used twice),
 * D in {10,11,12}, exactly 72 comparators, and anneals with moves
 * that preserve the layering:
 *   - change one comparator's pair to two wires free in its layer
 *   - swap endpoints between two comparators in one layer
 *   - move a comparator to another layer where both wires are free
 *   - swap comparators between two layers
 * Fitness is the EXACT error count over all 131072 binary inputs,
 * bit-parallel (2048 uint64 words per wire), recomputed from the
 * mutated layer onward using per-layer checkpoint states.
 * Starts: seed-derived (basin net compressed into D layers) and
 * random shallow nets, alternating across restarts.
 *
 * Usage: ./layer_search <seconds> <seed> <out.json> [seedfile ...]
 * Output JSON: best net found (1-based), exact errors, evals, and
 * per-restart stats. Only exact errors count.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>

#define N 17
#define SIZE 72
static int g_size = 72;
static double g_thi=1.0, g_tlo=0.15, g_slice=300;
static int g_pert=8;
#define WORDS 2048            /* 131072 / 64 */
#define MAXD 16
#define MAXPER 8              /* max matching size for 17 wires */

static uint64_t init_mask[N][WORDS];
static uint64_t ckpt[MAXD + 1][N][WORDS];   /* state before layer l */
static uint64_t work[N][WORDS];

static uint64_t rng_state;
static long g_last_exact = 0;
static uint64_t rnd64(void) {
    uint64_t x = rng_state;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    rng_state = x;
    return x * 0x2545F4914F6CDD1DULL;
}
static int rndint(int n) { return (int)(rnd64() % (uint64_t)n); }
static double rnd01(void) { return (rnd64() >> 11) * (1.0 / 9007199254740992.0); }

typedef struct {
    int D;
    int cnt[MAXD];
    int a[MAXD][MAXPER], b[MAXD][MAXPER];
} Net;

static void apply_layer(const Net *net, int l, uint64_t st[N][WORDS]) {
    for (int c = 0; c < net->cnt[l]; c++) {
        int i = net->a[l][c], j = net->b[l][c];
        for (int w = 0; w < WORDS; w++) {
            uint64_t x = st[i][w], y = st[j][w];
            st[i][w] = x & y;
            st[j][w] = x | y;
        }
    }
}

/* Exact errors of net, recomputing layers [from, D); ckpt[from] must
 * hold the state before layer `from` for this net. Refreshes ckpt. */
static long eval_from(const Net *net, int from) {
    memcpy(work, ckpt[from], sizeof(work));
    for (int l = from; l < net->D; l++) {
        memcpy(ckpt[l], work, sizeof(work));
        apply_layer(net, l, work);
    }
    memcpy(ckpt[net->D], work, sizeof(work));
    long err = 0;
    for (int k = 0; k < N - 1; k++)
        for (int w = 0; w < WORDS; w++)
            err += __builtin_popcountll(work[k][w] & ~work[k + 1][w]);
    long inv = 0;
    for (int i = 0; i < N; i++)
        for (int j = i + 1; j < N; j++)
            for (int w = 0; w < WORDS; w++)
                inv += __builtin_popcountll(work[i][w] & ~work[j][w]);
    g_last_exact = err;
    return err * 100 + inv / 10000;
}

static long eval_full(const Net *net) {
    memcpy(ckpt[0], init_mask, sizeof(init_mask));
    return eval_from(net, 0);
}

static int wire_free(const Net *net, int l, int wire, int skip) {
    for (int c = 0; c < net->cnt[l]; c++) {
        if (c == skip) continue;
        if (net->a[l][c] == wire || net->b[l][c] == wire) return 0;
    }
    return 1;
}

static int total_comparators(const Net *net) {
    int s = 0;
    for (int l = 0; l < net->D; l++) s += net->cnt[l];
    return s;
}

/* Random shallow net: balanced layer sizes, random matchings biased
 * toward short comparators. */
static void random_net(Net *net, int D) {
    memset(net, 0, sizeof(*net));
    net->D = D;
    int base = g_size / D, rem = g_size % D;
    for (int l = 0; l < D; l++) {
        int want = base + (l < rem ? 1 : 0);
        int used[N] = {0};
        int placed = 0, guard = 0;
        while (placed < want && guard++ < 10000) {
            int i = rndint(N);
            int span = 1 + rndint(rndint(8) + 1);
            int j = i + (rndint(2) ? span : -span);
            if (j < 0 || j >= N || j == i) continue;
            if (i > j) { int t = i; i = j; j = t; }
            if (used[i] || used[j]) continue;
            used[i] = used[j] = 1;
            net->a[l][placed] = i; net->b[l][placed] = j;
            placed++;
        }
        net->cnt[l] = placed;
    }
    /* top up if a layer underfilled */
    while (total_comparators(net) < g_size) {
        int l = rndint(D);
        if (net->cnt[l] >= MAXPER) continue;
        int i = rndint(N), j = rndint(N);
        if (i == j) continue;
        if (i > j) { int t = i; i = j; j = t; }
        if (!wire_free(net, l, i, -1) || !wire_free(net, l, j, -1)) continue;
        net->a[l][net->cnt[l]] = i; net->b[l][net->cnt[l]] = j;
        net->cnt[l]++;
    }
}

/* Seed-derived: greedy-layer the seed list, then squeeze into D
 * layers by moving overflow comparators to the earliest layer with
 * both wires free (semantics change; annealing repairs). */
static void seed_net(Net *net, int D, const int seed[][2], int seedn) {
    memset(net, 0, sizeof(*net));
    net->D = D;
    int last[N];
    for (int w = 0; w < N; w++) last[w] = -1;
    int overflow[SIZE][2], nov = 0;
    for (int c = 0; c < seedn && c < g_size; c++) {
        int i = seed[c][0], j = seed[c][1];
        int l = (last[i] > last[j] ? last[i] : last[j]) + 1;
        if (l < D && net->cnt[l] < MAXPER &&
            wire_free(net, l, i, -1) && wire_free(net, l, j, -1)) {
            net->a[l][net->cnt[l]] = i; net->b[l][net->cnt[l]] = j;
            net->cnt[l]++;
            last[i] = last[j] = l;
        } else {
            overflow[nov][0] = i; overflow[nov][1] = j; nov++;
        }
    }
    for (int c = 0; c < nov; c++) {
        int i = overflow[c][0], j = overflow[c][1], done = 0;
        for (int l = 0; l < D && !done; l++) {
            if (net->cnt[l] < MAXPER && wire_free(net, l, i, -1) &&
                wire_free(net, l, j, -1)) {
                net->a[l][net->cnt[l]] = i; net->b[l][net->cnt[l]] = j;
                net->cnt[l]++; done = 1;
            }
        }
        if (!done) { /* replace a random comparator to keep size */
            int l = rndint(D);
            if (net->cnt[l] == 0) { net->cnt[l] = 1; }
            int s = rndint(net->cnt[l]);
            net->a[l][s] = i; net->b[l][s] = j;
        }
    }
    while (total_comparators(net) < g_size) {
        int l = rndint(D);
        if (net->cnt[l] >= MAXPER) continue;
        int i = rndint(N), j = rndint(N);
        if (i == j) continue;
        if (i > j) { int t = i; i = j; j = t; }
        if (!wire_free(net, l, i, -1) || !wire_free(net, l, j, -1)) continue;
        net->a[l][net->cnt[l]] = i; net->b[l][net->cnt[l]] = j;
        net->cnt[l]++;
    }
}

/* One annealing move; returns earliest layer touched, or -1. */
static int mutate(Net *net) {
    int kind = rndint(20);
    if (kind < 8) {           /* change pair within layer */
        int l = rndint(net->D);
        if (net->cnt[l] == 0) return -1;
        int c = rndint(net->cnt[l]);
        int i = rndint(N), j = rndint(N);
        if (i == j) return -1;
        if (i > j) { int t = i; i = j; j = t; }
        if (!wire_free(net, l, i, c) || !wire_free(net, l, j, c)) return -1;
        net->a[l][c] = i; net->b[l][c] = j;
        return l;
    } else if (kind < 12) {    /* swap endpoints in layer */
        int l = rndint(net->D);
        if (net->cnt[l] < 2) return -1;
        int c1 = rndint(net->cnt[l]), c2 = rndint(net->cnt[l]);
        if (c1 == c2) return -1;
        int x1 = net->a[l][c1], y1 = net->b[l][c1];
        int x2 = net->a[l][c2], y2 = net->b[l][c2];
        int na1, nb1, na2, nb2;
        if (rndint(2)) { na1 = x1; nb1 = y2; na2 = x2; nb2 = y1; }
        else           { na1 = x1; nb1 = x2; na2 = y1; nb2 = y2; }
        if (na1 == nb1 || na2 == nb2) return -1;
        if (na1 > nb1) { int t = na1; na1 = nb1; nb1 = t; }
        if (na2 > nb2) { int t = na2; na2 = nb2; nb2 = t; }
        net->a[l][c1] = na1; net->b[l][c1] = nb1;
        net->a[l][c2] = na2; net->b[l][c2] = nb2;
        return l;
    } else if (kind < 16) {    /* move comparator to another layer */
        int l1 = rndint(net->D), l2 = rndint(net->D);
        if (l1 == l2 || net->cnt[l1] == 0 || net->cnt[l2] >= MAXPER)
            return -1;
        int c = rndint(net->cnt[l1]);
        int i = net->a[l1][c], j = net->b[l1][c];
        if (!wire_free(net, l2, i, -1) || !wire_free(net, l2, j, -1))
            return -1;
        net->a[l2][net->cnt[l2]] = i; net->b[l2][net->cnt[l2]] = j;
        net->cnt[l2]++;
        net->cnt[l1]--;
        net->a[l1][c] = net->a[l1][net->cnt[l1]];
        net->b[l1][c] = net->b[l1][net->cnt[l1]];
        return l1 < l2 ? l1 : l2;
    } else if (kind < 19) {   /* swap comparators between layers */
        int l1 = rndint(net->D), l2 = rndint(net->D);
        if (l1 == l2 || net->cnt[l1] == 0 || net->cnt[l2] == 0) return -1;
        int c1 = rndint(net->cnt[l1]), c2 = rndint(net->cnt[l2]);
        int i1 = net->a[l1][c1], j1 = net->b[l1][c1];
        int i2 = net->a[l2][c2], j2 = net->b[l2][c2];
        if (!wire_free(net, l1, i2, c1) || !wire_free(net, l1, j2, c1) ||
            !wire_free(net, l2, i1, c2) || !wire_free(net, l2, j1, c2))
            return -1;
        net->a[l1][c1] = i2; net->b[l1][c1] = j2;
        net->a[l2][c2] = i1; net->b[l2][c2] = j1;
        return l1 < l2 ? l1 : l2;
    } else {                  /* layer-breaking: pair change ignoring matching */
        int l = rndint(net->D);
        if (net->cnt[l] == 0) return -1;
        int c = rndint(net->cnt[l]);
        int i = rndint(N), j = rndint(N);
        if (i == j) return -1;
        if (i > j) { int t = i; i = j; j = t; }
        net->a[l][c] = i; net->b[l][c] = j;
        return l;
    }
}

static int read_seed(const char *path, int seed[][2]) {
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    char buf[65536];
    size_t n = fread(buf, 1, sizeof(buf) - 1, f);
    fclose(f);
    buf[n] = 0;
    char *p = strstr(buf, "\"network_1_based\"");
    if (!p) return 0;
    int cnt = 0;
    while (cnt < SIZE && (p = strchr(p, '[')) != NULL) {
        int x, y;
        if (sscanf(p, "[%d, %d]", &x, &y) == 2) {
            seed[cnt][0] = x - 1; seed[cnt][1] = y - 1; cnt++;
            p += 2;
        } else p++;
        if (cnt > 0 && strstr(p, "]") == p) break;
    }
    return cnt;
}

static void write_out(const char *path, const Net *best, long best_err,
                      long long evals, double seconds, int restarts,
                      const char *stats) {
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "{\n \"method\": \"layer reheat annealing (round 7): start from round-6 "
               "depth-12 errors=11 net, reheat cycles from global best + perturbation, "
               "layer-preserving + occasional layer-breaking moves, exact bit-parallel "
               "fitness over all 131072 inputs\",\n");
    fprintf(f, " \"seed_source\": \"own construction (round-6 layer net, itself seed-derived from Batcher-"
               "shrink basins and random shallow nets; no published network)\",\n");
    fprintf(f, " \"n\": 17, \"size\": %d, \"depth\": %d, \"exact_errors\": %ld,\n",
            total_comparators(best), best->D, best_err);
    fprintf(f, " \"evals\": %lld, \"seconds\": %.1f, \"restarts\": %d,\n",
            evals, seconds, restarts);
    fprintf(f, " \"restart_stats\": [%s],\n", stats);
    fprintf(f, " \"network_1_based\": [");
    int first = 1;
    for (int l = 0; l < best->D; l++)
        for (int c = 0; c < best->cnt[l]; c++) {
            fprintf(f, "%s[%d, %d]", first ? "" : ", ",
                    best->a[l][c] + 1, best->b[l][c] + 1);
            first = 0;
        }
    fprintf(f, "]\n}\n");
    fclose(f);
}

int main(int argc, char **argv) {
    if (argc < 7) {
        fprintf(stderr, "usage: %s <seconds> <seed> <depth> <size> <out.json> <seedfile> [thi_scale] [pert_max] [slice_s] [t_lo]\n", argv[0]);
        return 1;
    }
    double budget = atof(argv[1]);
    rng_state = strtoull(argv[2], NULL, 10) * 0x9E3779B97F4A7C15ULL + 99991;
    int D = atoi(argv[3]);
    g_size = atoi(argv[4]);
    const char *out_path = argv[5];
    if (argc > 7) g_thi = atof(argv[7]);
    if (argc > 8) g_pert = atoi(argv[8]);
    if (argc > 9) g_slice = atof(argv[9]);
    if (argc > 10) g_tlo = atof(argv[10]);
    static int seed[SIZE][2];
    int seedn = read_seed(argv[6], seed);
    if (seedn != g_size) { fprintf(stderr, "seed read %d want %d\n", seedn, g_size); return 1; }
    for (int wire = 0; wire < N; wire++)
        for (int x = 0; x < (1 << N); x++)
            if ((x >> (N - 1 - wire)) & 1)
                init_mask[wire][x >> 6] |= 1ULL << (x & 63);
    struct timespec t0; clock_gettime(CLOCK_MONOTONIC, &t0);
    Net best; seed_net(&best, D, seed, seedn);
    long best_fit = eval_full(&best);
    long best_err = g_last_exact;
    long long evals = 1;
    printf("[reheat] start D=%d exact_errors=%ld fitness=%ld size=%d\n", D, best_err, best_fit, total_comparators(&best));
    fflush(stdout);
    write_out(out_path, &best, best_err, evals, 0, 0, "");
    int cycle = 0;
    char stats[8192] = "";
    while (best_err > 0) {
        struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
        double elapsed = (now.tv_sec - t0.tv_sec) + (now.tv_nsec - t0.tv_nsec) / 1e9;
        if (elapsed >= budget) break;
        double slice = budget - elapsed; if (slice > g_slice) slice = g_slice;
        Net net = best;
        /* perturbation: k random moves, k cycles 1..8 */
        int k = 1 + (cycle % g_pert); if (cycle % 7 == 6) k = g_pert + 4 + (cycle % 9);
        if (cycle > 0) for (int m = 0; m < k; m++) mutate(&net);
        long cur = eval_full(&net); evals++;
        long local_best = g_last_exact;
        double cstart = elapsed;
        long long c_evals = 0;
        double t_hi = g_thi * (6.0 + 2.0 * (cycle % 4));
        while (1) {
            struct timespec n2; clock_gettime(CLOCK_MONOTONIC, &n2);
            double el = (n2.tv_sec - t0.tv_sec) + (n2.tv_nsec - t0.tv_nsec) / 1e9;
            if (el - cstart >= slice || el >= budget) break;
            double frac = (el - cstart) / slice;
            double temp = exp(log(t_hi) * (1.0 - frac) + log(g_tlo) * frac);
            Net cand = net;
            int from = mutate(&cand);
            if (rndint(10) == 0) { int f2 = mutate(&cand); if (f2 >= 0 && f2 < from) from = f2; }
            if (from < 0) continue;
            long e = eval_from(&cand, from);
            evals++; c_evals++;
            long delta = e - cur;
            if (delta <= 0 || rnd01() < exp(-delta / temp)) {
                net = cand; cur = e;
                if (g_last_exact < local_best) local_best = g_last_exact;
                if (g_last_exact < best_err || (g_last_exact == best_err && e < best_fit)) {
                    best_err = g_last_exact; best_fit = e; best = cand;
                    printf("[reheat] cycle %d D=%d new best exact_errors=%ld t=%.0fs evals=%lld\n",
                           cycle, D, best_err, el, evals);
                    fflush(stdout);
                    write_out(out_path, &best, best_err, evals, el, cycle + 1, stats);
                    if (best_err == 0) break;
                }
            } else eval_full(&net);
        }
        char line[256];
        snprintf(line, sizeof(line),
                 "%s{\"cycle\": %d, \"depth\": %d, \"perturb\": %d, \"local_best\": %ld, \"evals\": %lld}",
                 cycle ? ", " : "", cycle, D, cycle ? k : 0, local_best, c_evals);
        strncat(stats, line, sizeof(stats) - strlen(stats) - 1);
        printf("[reheat] cycle %d done local_best=%ld global_best=%ld evals=%lld\n",
               cycle, local_best, best_err, c_evals);
        fflush(stdout);
        cycle++;
    }
    struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
    double elapsed = (now.tv_sec - t0.tv_sec) + (now.tv_nsec - t0.tv_nsec) / 1e9;
    write_out(out_path, &best, best_err, evals, elapsed, cycle, stats);
    printf("[reheat done] best exact_errors=%ld depth=%d evals=%lld %.0fs\n",
           best_err, best.D, evals, elapsed);
    return 0;
}
