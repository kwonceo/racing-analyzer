# -*- coding: utf-8 -*-
"""장부 개선 후보 리플레이 — 50배+ 뺌 · 암시합<0.3/0.5 쉼 · 금액 나눔(읽기 전용 · 정의 2026-12-25 고정).
사용: python -X utf8 tools/measure_ledger_cand.py <measure_ledger_loss dump.jsonl>"""
import os,sys,random,statistics as st
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import measure_ledger_loss as M
R=[r for r in M._load(sys.argv[1]) if r["o"] and r["qs"]]
pay=lambda r,c:(r["qpay"] if c==r["top2"] else 0.0)
def tix(X,keep=lambda r,c:True): return [(1,pay(r,c)) for r in X for c in r["qs"] if keep(r,c)]
def isum(r): return sum(1/r["o"][c] for c in r["qs"] if r["o"].get(c))
def full(r): return all(r["o"].get(c) for c in r["qs"])
def feel(X,dutch,keep=lambda r,c:True):
    n=be=hit=0;S=G=0;day={};pays=[]
    for r in X:
        q=[c for c in r["qs"] if r["o"].get(c) and keep(r,c)]
        if not q: continue
        w={c:(1/r["o"][c] if dutch else 1) for c in q};t=sum(w.values());m=len(q)
        g=m*w.get(r["top2"],0)/t*r["qpay"];n+=1;be+=g>=m;hit+=g>0;S+=m;G+=g;pays.append(g)
    p=sorted(pays,reverse=True)
    return "%d경주 %d장 적중%.1f 본전이상%.1f 환수%.1f 3뺀%.1f"%(n,S,100*hit/n,100*be/n,100*G/S,100*sum(p[3:])/S)
for k in "ch":
    K=[r for r in R if r["k"]==k]; S=M._split(K)
    print("\n##",k,len(K),"| 5분전 배당 없는 조합 비율 %.2f%%"%(100*sum(1 for r in K for c in r["qs"] if not r["o"].get(c))/sum(len(r["qs"]) for r in K)),"| isum<.3 중 배당 전부 있는 경주",sum(1 for r in K if isum(r)<.3 and full(r)),"/",sum(1 for r in K if isum(r)<.3))
    base=M._ret(tix(K))
    print("현행",base,[round(M._ret(tix(s))[0],1) for s in S])
    rules={"50배+ 뺌":lambda r,c:not(r["o"].get(c) and r["o"][c]>=50),
           "암시합<.3 쉼":lambda r,c:not(full(r) and isum(r)<.3),
           "암시합<.5 쉼":lambda r,c:not(full(r) and isum(r)<.5)}
    rules["50배+뺌&<.3쉼"]=lambda r,c:rules["50배+ 뺌"](r,c) and rules["암시합<.3 쉼"](r,c)
    rng=random.Random(7)
    for nm,f in rules.items():
        t=tix(K,f); a=M._ret(t); rem=[(1,pay(r,c)) for r in K for c in r["qs"] if not f(r,c)]
        allp=[p for _,p in tix(K)]
        if "쉼" in nm and "&" not in nm:
            ps=[[pay(r,c) for c in r["qs"]] for r in K]; nk=sum(1 for r in K if f(r,r["qs"][0]))
            rd=[]
            for _ in range(300):
                s=rng.sample(ps,nk); rd.append(100*sum(map(sum,s))/sum(map(len,s)))
        else: rd=[100*sum(rng.sample(allp,len(t)))/len(t) for _ in range(300)]
        print("%-14s 남은 %d장 %.1f/%.1f 3분할 %s | 뺀 %d장 %s | 무작위≥규칙 %d/300 중앙 %.1f"%(nm,len(t),a[0],a[1],[round(M._ret(tix(s,f))[0],1) for s in S],len(rem),[round(x,1) for x in M._ret(rem)],sum(x>=a[0] for x in rd),st.median(rd)))
        mk=[(1,r["qpay"] if c==r["top2"] else 0) for r in K if "쉼" in nm and not f(r,r["qs"][0]) for c,_ in sorted(r["o"].items(),key=lambda x:x[1])[:len(r["qs"])]]
        if mk: print("      쉰 경주의 시장 최저 같은 장수",[round(x,1) for x in M._ret(mk)])
    print("정액 ",feel(K,False)); print("더치 ",feel(K,True))
    print("더치 3분할",*[feel(s,True) for s in S],sep="\n   ")
    f=rules["50배+뺌&<.3쉼"]; print("더치+둘다",feel(K,True,f)); print("정액+둘다",feel(K,False,f))
    mem=[r for r in K if r["src"]=="member"]; print("회원 실수신만 정액",feel(mem,False)); print("회원 실수신만 더치",feel(mem,True))
