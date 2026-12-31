/* Tabu repair (round 14): new method for errors=3 size-70 nets.
 *
 * Different from beam repair (rounds 8-12, breadth search over
 * coordinated changes) and from layer reheat (layer-constrained
 * annealing): this walks in plain comparator-list space. Each
 * iteration samples K compound moves (2 or 3 single-comparator
 * changes at once), exact-judges every candidate over all 131072
 * binary inputs (bit-parallel, prefix checkpoints so only the tail
 * from the earliest changed position is recomputed), and takes the
 * best move that is not tabu -- even if it is worse than the
 * current net. Recently changed (position, pair) values are tabu
 * for a tenure of iterations, unless the move beats the global
 * best (aspiration). After long stagnation it restarts from the
 * global best with a random kick. Incumbent is saved every cycle.
 *
 * Usage: ./tabu_repair <seconds> <seed> <out.json> <seedfile>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#define N 17
#define MAXSIZE 72
#define WORDS 2048
#define K_SAMPLE 40
#define TENURE 60
#define STAGNATE 4000

static uint64_t init_mask[N][WORDS];
static uint64_t ckpt[MAXSIZE + 1][N][WORDS]; /* state before comparator p */
static uint64_t work[N][WORDS];
static int g_size = 70;
static uint64_t rng_state;
static uint64_t rnd64(void) {
    uint64_t x = rng_state;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    rng_state = x;
    return x * 0x2545F4914F6CDD1DULL;
}
static int rndint(int n) { return (int)(rnd64() % (uint64_t)n); }

typedef struct { int a[MAXSIZE], b[MAXSIZE]; } Net;

static long eval_from(const Net *net, int from) {
    memcpy(work, ckpt[from], sizeof(work));
    for (int p = from; p < g_size; p++) {
        memcpy(ckpt[p], work, sizeof(work));
        int i = net->a[p], j = net->b[p];
        for (int w = 0; w < WORDS; w++) {
            uint64_t x = work[i][w], y = work[j][w];
            work[i][w] = x & y;
            work[j][w] = x | y;
        }
    }
    memcpy(ckpt[g_size], work, sizeof(work));
    long err = 0;
    for (int k = 0; k < N - 1; k++)
        for (int w = 0; w < WORDS; w++)
            err += __builtin_popcountll(work[k][w] & ~work[k + 1][w]);
    return err;
}
static long eval_full(const Net *net) {
    memcpy(ckpt[0], init_mask, sizeof(init_mask));
    return eval_from(net, 0);
}
/* eval candidate that differs from base (whose ckpt is loaded) at
 * positions >= from; restores ckpt by re-evaluating base after. */
static long eval_candidate(const Net *cand, const Net *base, int from) {
    long e = eval_from(cand, from);
    eval_from(base, from); /* restore checkpoints for base */
    return e;
}

static int read_seed(const char *path, Net *net) {
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    static char buf[262144];
    size_t n = fread(buf, 1, sizeof(buf) - 1, f);
    fclose(f); buf[n] = 0;
    char *p = strstr(buf, "\"network_1_based\"");
    if (!p) return 0;
    int cnt = 0;
    while (cnt < MAXSIZE && (p = strchr(p, '[')) != NULL) {
        int x, y;
        if (sscanf(p, "[%d, %d]", &x, &y) == 2) {
            net->a[cnt] = x - 1; net->b[cnt] = y - 1; cnt++;
            p += 2;
        } else p++;
        if (cnt > 0 && p[0] == ']' && p[1] == '\n') break;
        if (cnt > 0 && strstr(p, "]\n}") == p) break;
    }
    return cnt;
}

static void write_out(const char *path, const Net *best, long best_err,
                      long long evals, double seconds, long iters,
                      long restarts) {
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "{\n \"method\": \"tabu repair (round 14): list-space tabu walk, "
               "compound 2-3 comparator moves sampled per iteration, exact "
               "bit-parallel fitness over all 131072 inputs, tabu tenure %d, "
               "aspiration on global best, kick-restart on stagnation\",\n",
            TENURE);
    fprintf(f, " \"seed_source\": \"own construction (errors=3 basin net from "
               "earlier rounds; no published network)\",\n");
    fprintf(f, " \"n\": 17, \"size\": %d, \"exact_errors\": %ld,\n", g_size, best_err);
    fprintf(f, " \"evals\": %lld, \"seconds\": %.1f, \"iterations\": %ld, "
               "\"restarts\": %ld,\n", evals, seconds, iters, restarts);
    fprintf(f, " \"network_1_based\": [");
    for (int p = 0; p < g_size; p++)
        fprintf(f, "%s[%d, %d]", p ? ", " : "", best->a[p] + 1, best->b[p] + 1);
    fprintf(f, "]\n}\n");
    fclose(f);
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: %s <seconds> <seed> <out.json> <seedfile>\n", argv[0]);
        return 1;
    }
    double budget = atof(argv[1]);
    rng_state = strtoull(argv[2], NULL, 10) * 0x9E3779B97F4A7C15ULL + 777;
    const char *out_path = argv[3];
    Net cur, best;
    int cnt = read_seed(argv[4], &cur);
    if (cnt == 0) { fprintf(stderr, "seed read failed\n"); return 1; }
    g_size = cnt;
    for (int wire = 0; wire < N; wire++) {
        int block = 1 << (N - 1 - wire);
        for (int x = 0; x < (1 << N); x++)
            if ((x >> (N - 1 - wire)) & 1)
                init_mask[wire][x / 64] |= 1ULL << (x % 64);
        (void)block;
    }
    long cur_err = eval_full(&cur);
    best = cur;
    long best_err = cur_err;
    printf("[tabu] seed size=%d errors=%ld budget=%.0fs\n", g_size, cur_err, budget);
    fflush(stdout);
    /* tabu[pos][pair_index] = iteration until which tabu */
    static long tabu_until[MAXSIZE][N * N];
    memset(tabu_until, 0, sizeof(tabu_until));
    long long evals = 1;
    long iter = 0, restarts = 0, since_best = 0;
    struct timespec t0, tn;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    double last_save = 0;
    while (1) {
        clock_gettime(CLOCK_MONOTONIC, &tn);
        double el = (tn.tv_sec - t0.tv_sec) + (tn.tv_nsec - t0.tv_nsec) / 1e9;
        if (el >= budget) break;
        if (el - last_save >= 240) {
            write_out(out_path, &best, best_err, evals, el, iter, restarts);
            printf("[tabu] t=%.0f iter=%ld evals=%lld best=%ld cur=%ld\n",
                   el, iter, evals, best_err, cur_err);
            fflush(stdout);
            last_save = el;
        }
        iter++;
        Net cand_best = cur;
        long cand_best_err = -1;
        int cand_pos[3], cand_pair[3], cand_nch = 0;
        for (int s = 0; s < K_SAMPLE; s++) {
            Net cand = cur;
            int nch = 2 + rndint(2); /* 2 or 3 changes */
            int pos[3], pair[3], from = g_size;
            for (int c = 0; c < nch; c++) {
                int p = rndint(g_size);
                int i = rndint(N), j = rndint(N);
                if (i == j) j = (j + 1) % N;
                if (i > j) { int t = i; i = j; j = t; }
                cand.a[p] = i; cand.b[p] = j;
                pos[c] = p; pair[c] = i * N + j;
                if (p < from) from = p;
            }
            long e = eval_candidate(&cand, &cur, from);
            evals++;
            int is_tabu = 0;
            for (int c = 0; c < nch; c++)
                if (tabu_until[pos[c]][pair[c]] > iter) is_tabu = 1;
            if (is_tabu && e >= best_err) continue; /* aspiration */
            if (cand_best_err < 0 || e < cand_best_err) {
                cand_best = cand; cand_best_err = e; cand_nch = nch;
                memcpy(cand_pos, pos, sizeof(pos));
                memcpy(cand_pair, pair, sizeof(pair));
            }
        }
        if (cand_best_err < 0) { /* all tabu: clear and continue */
            memset(tabu_until, 0, sizeof(tabu_until));
            continue;
        }
        cur = cand_best;
        cur_err = cand_best_err;
        eval_full(&cur); /* refresh checkpoints for new current */
        for (int c = 0; c < cand_nch; c++)
            tabu_until[cand_pos[c]][cand_pair[c]] = iter + TENURE + rndint(20);
        if (cur_err < best_err) {
            best = cur; best_err = cur_err; since_best = 0;
            clock_gettime(CLOCK_MONOTONIC, &tn);
            double el2 = (tn.tv_sec - t0.tv_sec) + (tn.tv_nsec - t0.tv_nsec) / 1e9;
            printf("[tabu] NEW BEST errors=%ld iter=%ld t=%.0f\n", best_err, iter, el2);
            fflush(stdout);
            write_out(out_path, &best, best_err, evals, el2, iter, restarts);
            if (best_err == 0) break;
        } else if (++since_best > STAGNATE) {
            cur = best;
            for (int c = 0; c < 6; c++) { /* kick */
                int p = rndint(g_size);
                int i = rndint(N), j = rndint(N);
                if (i == j) j = (j + 1) % N;
                if (i > j) { int t = i; i = j; j = t; }
                cur.a[p] = i; cur.b[p] = j;
            }
            cur_err = eval_full(&cur);
            memset(tabu_until, 0, sizeof(tabu_until));
            since_best = 0; restarts++;
        }
    }
    clock_gettime(CLOCK_MONOTONIC, &tn);
    double el = (tn.tv_sec - t0.tv_sec) + (tn.tv_nsec - t0.tv_nsec) / 1e9;
    write_out(out_path, &best, best_err, evals, el, iter, restarts);
    printf("[tabu] done best=%ld evals=%lld iter=%ld restarts=%ld seconds=%.1f\n",
           best_err, evals, iter, restarts, el);
    return 0;
}
