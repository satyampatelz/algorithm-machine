#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <stdint.h>
#define N 17
#define WORDS 2048
#define L 72
static uint64_t INITM[N][WORDS];
static int base[L][2]={{13,14},{0,2},{13,15},{10,11},{14,16},{6,7},{4,5},{1,3},{8,9},{0,1},{12,14},{12,13},{8,10},{5,7},{4,6},{0,4},{14,15},{8,12},{9,11},{11,15},{15,16},{11,15},{9,10},{9,13},{10,14},{10,12},{2,3},{5,6},{9,10},{1,2},{14,15},{2,6},{11,13},{1,5},{3,7},{2,4},{1,2},{3,6},{11,12},{3,5},{10,11},{13,14},{1,9},{3,4},{12,13},{0,8},{3,11},{6,14},{2,10},{5,13},{7,15},{4,12},{5,9},{3,5},{7,11},{12,16},{4,8},{6,10},{6,8},{11,13},{10,12},{7,9},{5,6},{1,4},{14,16},{2,4},{9,10},{11,12},{3,4},{7,8},{15,16},{13,14}};
static uint64_t rngstate;
static uint64_t xr(){uint64_t x=rngstate;x^=x<<13;x^=x>>7;x^=x<<17;rngstate=x;return x;}
static int rnd(int n){return xr()%n;}
static double rndd(){return (xr()>>11)*(1.0/9007199254740992.0);}
static struct timespec TS0; static double TIMEBUDGET;
static double elapsed(){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);return (ts.tv_sec-TS0.tv_sec)+(ts.tv_nsec-TS0.tv_nsec)/1e9;}
static int evalnet(int net[][2]){
    static uint64_t m[N][WORDS];
    memcpy(m,INITM,sizeof(m));
    for(int c=0;c<L;c++){int i=net[c][0],j=net[c][1];
        for(int w=0;w<WORDS;w++){uint64_t a=m[i][w],b=m[j][w];m[i][w]=a&b;m[j][w]=a|b;}}
    int e=0;
    for(int k=0;k<N-1;k++) for(int w=0;w<WORDS;w++) e+=__builtin_popcountll(m[k][w]&~m[k+1][w]);
    return e;
}
static void random_pair(int *i,int *j){
    if(rnd(100)<55){*i=rnd(N); int d=1+rnd(5); *j=*i+d; if(*j>=N){*j=*i-1;*i=*j-d; if(*i<0)*i=0;}}
    else {*i=rnd(N); *j=rnd(N); if(*i==*j)*j=(*j+1)%N; if(*i>*j){int t=*i;*i=*j;*j=t;}}
}
static void mutate(int cand[][2]){
    int op=rnd(100);
    if(op<60){int p=rnd(L); random_pair(&cand[p][0],&cand[p][1]);}
    else if(op<85){int p=rnd(L);int e=rnd(2);int d=(rnd(2)?1:-1)*(1+(rnd(100)<25?rnd(3):0));
        cand[p][e]+=d; if(cand[p][e]<0)cand[p][e]=0; if(cand[p][e]>=N)cand[p][e]=N-1;
        if(cand[p][0]==cand[p][1]) cand[p][e]=(cand[p][e]+1)%N;
        if(cand[p][0]>cand[p][1]){int t=cand[p][0];cand[p][0]=cand[p][1];cand[p][1]=t;}}
    else if(op<95){int a=rnd(L),b=rnd(L);int t0=cand[a][0],t1=cand[a][1];cand[a][0]=cand[b][0];cand[a][1]=cand[b][1];cand[b][0]=t0;cand[b][1]=t1;}
    else {int a=rnd(L),b=rnd(L);int t0=cand[a][0],t1=cand[a][1];
        if(a<b)memmove(&cand[a],&cand[a+1],(b-a)*sizeof(cand[0]));else memmove(&cand[b+1],&cand[b],(a-b)*sizeof(cand[0]));
        cand[b][0]=t0;cand[b][1]=t1;}
}
static long long TOTAL=0;
static int anneal(int net[][2],long long iters,double T0,double T1,int bestnet[][2]){
    int cur=evalnet(net); int best=cur; memcpy(bestnet,net,sizeof(int)*L*2);
    for(long long it=0;it<iters;it++){
        if((it&4095)==0 && elapsed()>=TIMEBUDGET) break;
        double frac=(double)it/iters;
        double T=exp(log(T0)*(1-frac)+log(T1)*frac);
        int cand[L][2]; memcpy(cand,net,sizeof(cand));
        mutate(cand);
        if(rnd(100)<35) mutate(cand);
        if(rnd(100)<10) mutate(cand);
        int e=evalnet(cand); TOTAL++;
        int delta=e-cur;
        if(delta<=0 || rndd()<exp(-delta/T)){
            memcpy(net,cand,sizeof(cand)); cur=e;
            if(e<best){best=e;memcpy(bestnet,net,sizeof(cand)); if(e==0)break;}
        }
    }
    return best;
}
static void printnet(int net[][2]){for(int c=0;c<L;c++)printf("%d-%d%s",net[c][0]+1,net[c][1]+1,c+1<L?",":"\n");fflush(stdout);}
int main(int argc,char**argv){
    TIMEBUDGET=atof(argv[1]); rngstate=strtoull(argv[2],0,10);
    if(!rngstate)rngstate=88172645463325252ULL;
    for(int wire=0;wire<N;wire++)for(int x=0;x<(1<<N);x++)if((x>>(N-1-wire))&1)INITM[wire][x/64]|=1ULL<<(x%64);
    clock_gettime(CLOCK_MONOTONIC,&TS0);
    printf("base72 errors=%d\n",evalnet(base)); fflush(stdout);
    int globalbest=evalnet(base); int globalnet[L][2]; memcpy(globalnet,base,sizeof(base));
    int round=0;
    while(elapsed()<TIMEBUDGET && globalbest>0){
        round++;
        int net[L][2]; memcpy(net,base,sizeof(net));
        int pert=1+(round%10);
        if(round>1) for(int q=0;q<pert;q++) mutate(net);
        int bestnet[L][2];
        int best=anneal(net,60000,3.0,0.02,bestnet);
        // ILS cycles around best
        for(int cycle=0;cycle<16 && elapsed()<TIMEBUDGET && best>0;cycle++){
            int start[L][2]; memcpy(start,bestnet,sizeof(start));
            int p=1+(cycle%6); for(int q=0;q<p;q++) mutate(start);
            int candbest[L][2];
            int b=anneal(start,30000,1.5,0.01,candbest);
            if(b<best){best=b;memcpy(bestnet,candbest,sizeof(bestnet));}
        }
        printf("[%.1fs] round %d pert=%d best=%d global=%d evals=%lld\n",elapsed(),round,pert,best,globalbest,TOTAL);fflush(stdout);
        if(best<globalbest){globalbest=best;memcpy(globalnet,bestnet,sizeof(globalnet));
            printf("NEW GLOBAL errors=%d net=",globalbest);printnet(globalnet);}
    }
    printf("FINAL L=%d best_errors=%d rounds=%d evals=%lld time=%.1f\n",L,globalbest,round,TOTAL,elapsed());
    printf("NET ");printnet(globalnet);
    return 0;
}
