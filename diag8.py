import json, sys
def load(p): return [tuple(x) for x in json.load(open(p))['network_1_based']]
n=17;N=1<<n;MASKS=[]
for w in range(n):
    block=1<<(n-1-w);pat=(1<<block)-1;chunk=pat<<block;size=block*2
    while size<=N: chunk|=chunk<<size;size*=2
    MASKS.append(chunk&((1<<N)-1))
def errors(net):
    st=MASKS[:]
    for i,j in net:
        i-=1;j-=1;a,b=st[i],st[j];st[i]=a&b;st[j]=a|b
    return sum(bin(st[k]&~st[k+1]).count('1') for k in range(n-1))
if __name__=='__main__':
    src=sys.argv[1]; net=load(src)
    print(src,'size',len(net),'errors',errors(net))
    res=[]
    for idx in range(len(net)):
        sub=net[:idx]+net[idx+1:]; e=errors(sub); res.append((e,idx+1,net[idx],sub))
    res.sort(key=lambda t:t[0])
    for e,idx,c,_ in res[:5]: print(' delete step',idx,c,'-> errors',e)
    if len(sys.argv)>2:
        e,idx,c,sub=res[0]
        json.dump({"method":f"deletion diagnostic round 8: {src} minus step {idx} {list(c)}",
        "seed_source":"own construction (no published network)","n":17,"size":len(sub),
        "exact_errors":e,"network_1_based":[list(x) for x in sub]},open(sys.argv[2],'w'),indent=1)
        print('saved best deletion ->',sys.argv[2],'errors',e)
