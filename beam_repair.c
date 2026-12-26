/* Beam repair: coordinated multi-change neighbourhood search.
 *
 * Seed: our own correct 73-comparator n=17 network
 * (results/n17_correct_size73_seed7_shrinklong.json, own construction,
 * no published network) with step 63 (9-11) removed -> 72 comparators,
 * errors=1 (only binary input 11111111000000000 fails).
 * Single changes were already exhausted with no correct network, so this
 * expands a beam of low-error single changes into second and third
 * changes. Every candidate is scored with the exact judge over all
 * 2^17 = 131072 binary inputs (bit-parallel masks); no subset screening.
 *
 * Build: gcc -O3 -march=native -fopenmp -o beam_repair beam_repair.c -lm
 * Run:   ./beam_repair [beam1] [beam2] [levels] [seed-net-1-based]
 *        seed-net example: "1-3,4-5,..." (72 comparators); default is
 *        the errors=1 network above.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <stdint.h>
#ifdef _OPENMP
#include <omp.h>
#endif
#define N 17
#define WORDS 2048
#define L 72
#define MAXBEAM 2000
#define TOPK 512

static uint64_t INITM[N][WORDS];
/* 0-based; 1-based list is in the result JSON / report. */
static int base[L][2]={{13,14},{0,2},{13,15},{10,11},{14,16},{6,7},{4,5},{1,3},{8,9},{0,1},{12,14},{12,13},{8,10},{5,7},{4,6},{0,4},{14,15},{8,12},{9,11},{11,15},{15,16},{11,15},{9,10},{9,13},{10,14},{10,12},{2,3},{5,6},{9,10},{1,2},{14,15},{2,6},{11,13},{1,5},{3,7},{2,4},{1,2},{3,6},{11,12},{3,5},{10,11},{13,14},{1,9},{3,4},{12,13},{0,8},{3,11},{6,14},{2,10},{5,13},{7,15},{4,12},{5,9},{3,5},{7,11},{12,16},{4,8},{6,10},{6,8},{11,13},{10,12},{7,9},{5,6},{1,4},{14,16},{2,4},{9,10},{11,12},{3,4},{7,8},{15,16},{13,14}};

typedef struct { int net[L][2]; int errors; int pos; } Cand;

static struct timespec TS0;
static double elapsed(void){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);
    return (ts.tv_sec-TS0.tv_sec)+(ts.tv_nsec-TS0.tv_nsec)/1e9;}

static int evalnet(const int net[][2]){
    static _Thread_local uint64_t m[N][WORDS];
    memcpy(m,INITM,sizeof(m));
    for(int c=0;c<L;c++){int i=net[c][0],j=net[c][1];
        for(int w=0;w<WORDS;w++){uint64_t a=m[i][w],b=m[j][w];m[i][w]=a&b;m[j][w]=a|b;}}
    int e=0;
    for(int k=0;k<N-1;k++) for(int w=0;w<WORDS;w++)
        e+=__builtin_popcountll(m[k][w]&~m[k+1][w]);
    return e;
}

static int cmp_cand(const void *a,const void *b){
    int ea=((const Cand*)a)->errors, eb=((const Cand*)b)->errors;
    return (ea>eb)-(ea<eb);
}
static void printnet(const int net[][2]){
    for(int c=0;c<L;c++) printf("%d-%d%s",net[c][0]+1,net[c][1]+1,c+1<L?",":"\n");
    fflush(stdout);
}
/* Insert into a small sorted top list (kept ascending by errors). */
static void top_insert(Cand *top,int *count,int cap,const Cand *cand){
    if(*count>=cap && cand->errors>=top[cap-1].errors) return;
    int idx=(*count<cap)?(*count)++:cap-1;
    while(idx>0 && top[idx-1].errors>cand->errors){top[idx]=top[idx-1];idx--;}
    top[idx]=*cand;
}

/* Expand every beam candidate by all single replacements at a position
 * different from its last changed position. Returns merged top list. */
static long long expand_level(Cand *beam,int beam_n,Cand *out,int *out_n,
                              int out_cap,int *global_best,Cand *best_cand){
    long long evals=0;
    int nthreads=1;
#ifdef _OPENMP
    nthreads=omp_get_max_threads();
#endif
    Cand *tops=malloc(sizeof(Cand)*TOPK*nthreads);
    int *counts=calloc(nthreads,sizeof(int));
    #pragma omp parallel reduction(+:evals)
    {
        int tid=0;
#ifdef _OPENMP
        tid=omp_get_thread_num();
#endif
        Cand *mytop=tops+(size_t)tid*TOPK;
        #pragma omp for schedule(dynamic,4)
        for(int b=0;b<beam_n;b++){
            for(int p=0;p<L;p++){
                if(p==beam[b].pos) continue;
                for(int i=0;i<N;i++) for(int j=i+1;j<N;j++){
                    if(i==beam[b].net[p][0] && j==beam[b].net[p][1]) continue;
                    Cand cand; memcpy(cand.net,beam[b].net,sizeof(cand.net));
                    cand.net[p][0]=i; cand.net[p][1]=j; cand.pos=p;
                    cand.errors=evalnet(cand.net); evals++;
                    if(cand.errors<*global_best){
                        #pragma omp critical
                        { if(cand.errors<*global_best){*global_best=cand.errors;*best_cand=cand;
                            printf("[%.1fs] NEW BEST errors=%d net=",elapsed(),*global_best);
                            printnet(best_cand->net);} }
                    }
                    top_insert(mytop,&counts[tid],TOPK,&cand);
                }
            }
        }
    }
    /* Merge thread tops, dedupe identical networks, cap per position. */
    int total=0; for(int t=0;t<nthreads;t++) total+=counts[t];
    Cand *all=malloc(sizeof(Cand)*(total>0?total:1));
    int idx=0;
    for(int t=0;t<nthreads;t++) for(int k=0;k<counts[t];k++) all[idx++]=tops[(size_t)t*TOPK+k];
    qsort(all,total,sizeof(Cand),cmp_cand);
    int per_pos[L]={0};
    int cap_per_pos=out_cap/8+2;
    *out_n=0;
    for(int k=0;k<total && *out_n<out_cap;k++){
        if(per_pos[all[k].pos]>=cap_per_pos) continue;
        int dup=0;
        for(int q=0;q<*out_n;q++) if(memcmp(out[q].net,all[k].net,sizeof(all[k].net))==0){dup=1;break;}
        if(dup) continue;
        out[(*out_n)++]=all[k]; per_pos[all[k].pos]++;
    }
    free(all); free(tops); free(counts);
    return evals;
}

int main(int argc,char**argv){
    int beam1_n=argc>1?atoi(argv[1]):400;
    int beam2_n=argc>2?atoi(argv[2]):400;
    int levels=argc>3?atoi(argv[3]):4;
    if(beam1_n>MAXBEAM)beam1_n=MAXBEAM;
    if(beam2_n>MAXBEAM)beam2_n=MAXBEAM;
    if(argc>4){ /* override seed network, 1-based "i-j,i-j,..." */
        char *s=argv[4]; int c=0;
        while(*s && c<L){int i=strtol(s,&s,10); if(*s=='-')s++;
            int j=strtol(s,&s,10); if(*s==',')s++;
            base[c][0]=i-1; base[c][1]=j-1; c++;}
        if(c!=L){fprintf(stderr,"seed net has %d comparators, need %d\n",c,L);return 2;}
    }
    for(int wire=0;wire<N;wire++)for(int x=0;x<(1<<N);x++)
        if((x>>(N-1-wire))&1)INITM[wire][x/64]|=1ULL<<(x%64);
    clock_gettime(CLOCK_MONOTONIC,&TS0);
    int base_err=evalnet(base);
    printf("base72 errors=%d (exact judge, %d binary inputs)\n",base_err,1<<N);
    fflush(stdout);

    /* Level 1: all single replacements. */
    Cand *level1=malloc(sizeof(Cand)*L*136);
    int n1=0; long long evals=0;
    int buckets[6]={0}; /* <=1, <=5, <=20, <=50, <=200, >200 */
    for(int p=0;p<L;p++) for(int i=0;i<N;i++) for(int j=i+1;j<N;j++){
        if(i==base[p][0]&&j==base[p][1]) continue;
        Cand cand; memcpy(cand.net,base,sizeof(cand.net));
        cand.net[p][0]=i;cand.net[p][1]=j;cand.pos=p;
        cand.errors=evalnet(cand.net); evals++;
        level1[n1++]=cand;
        int e=cand.errors;
        buckets[e<=1?0:e<=5?1:e<=20?2:e<=50?3:e<=200?4:5]++;
    }
    qsort(level1,n1,sizeof(Cand),cmp_cand);
    printf("[%.1fs] level1 single replacements=%lld best=%d buckets "
           "<=1:%d <=5:%d <=20:%d <=50:%d <=200:%d >200:%d\n",
           elapsed(),evals,level1[0].errors,buckets[0],buckets[1],buckets[2],
           buckets[3],buckets[4],buckets[5]); fflush(stdout);
    if(level1[0].errors==0){printf("FOUND72 level1 net=");printnet(level1[0].net);
        printf("FINAL best_errors=0 evals=%lld time=%.1f\n",evals,elapsed());return 0;}

    /* Beam 1: lowest errors, capped per changed position for diversity. */
    Cand *beam=malloc(sizeof(Cand)*MAXBEAM);
    int bn=0; int per_pos[L]={0}; int cap1=beam1_n/8+2;
    for(int k=0;k<n1&&bn<beam1_n;k++){
        if(per_pos[level1[k].pos]>=cap1) continue;
        beam[bn++]=level1[k]; per_pos[level1[k].pos]++;
    }
    printf("beam1=%d errors range %d..%d\n",bn,beam[0].errors,beam[bn-1].errors);
    fflush(stdout);
    free(level1);

    int global_best=base_err;
    Cand best_cand; memcpy(best_cand.net,base,sizeof(base));
    best_cand.errors=base_err; best_cand.pos=-1;

    /* Level 2: second coordinated change. */
    Cand *beam2=malloc(sizeof(Cand)*MAXBEAM); int bn2=0;
    long long ev2=expand_level(beam,bn,beam2,&bn2,beam2_n,&global_best,&best_cand);
    evals+=ev2;
    printf("[%.1fs] level2 evals=%lld beam2=%d errors range %d..%d global_best=%d\n",
           elapsed(),ev2,bn2,bn2?beam2[0].errors:-1,bn2?beam2[bn2-1].errors:-1,
           global_best); fflush(stdout);
    if(global_best==0){printf("FOUND72 level2 net=");printnet(best_cand.net);
        printf("FINAL best_errors=0 evals=%lld time=%.1f\n",evals,elapsed());return 0;}

    if(levels<3){printf("FINAL best_errors=%d evals=%lld time=%.1f\n",global_best,evals,elapsed());
        printf("BESTNET ");printnet(best_cand.net);return 0;}
    /* Level 3: third coordinated change from the level-2 beam. */
    Cand *beam3=malloc(sizeof(Cand)*MAXBEAM); int bn3=0;
    long long ev3=expand_level(beam2,bn2,beam3,&bn3,beam2_n,&global_best,&best_cand);
    evals+=ev3;
    printf("[%.1fs] level3 evals=%lld beam3=%d errors range %d..%d global_best=%d\n",
           elapsed(),ev3,bn3,bn3?beam3[0].errors:-1,bn3?beam3[bn3-1].errors:-1,
           global_best); fflush(stdout);
    if(global_best==0){printf("FOUND72 level3 net=");printnet(best_cand.net);
        printf("FINAL best_errors=0 evals=%lld time=%.1f\n",evals,elapsed());return 0;}

    if(levels<4){printf("FINAL best_errors=%d evals=%lld time=%.1f\n",global_best,evals,elapsed());
        printf("BESTNET ");printnet(best_cand.net);return 0;}
    /* Level 4: one more expansion, beam from level 3. */
    Cand *beam4=malloc(sizeof(Cand)*MAXBEAM); int bn4=0;
    long long ev4=expand_level(beam3,bn3,beam4,&bn4,beam2_n,&global_best,&best_cand);
    evals+=ev4;
    printf("[%.1fs] level4 evals=%lld beam4=%d errors range %d..%d global_best=%d\n",
           elapsed(),ev4,bn4,bn4?beam4[0].errors:-1,bn4?beam4[bn4-1].errors:-1,
           global_best); fflush(stdout);
    printf("FINAL best_errors=%d evals=%lld time=%.1f\n",global_best,evals,elapsed());
    printf("BESTNET "); printnet(best_cand.net);
    /* Print top few beam4 candidates for the report / resume. */
    for(int k=0;k<bn4&&k<5;k++){printf("TOP%d errors=%d net=",k+1,beam4[k].errors);
        printnet(beam4[k].net);}
    return 0;
}
