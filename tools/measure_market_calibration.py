# -*- coding: utf-8 -*-
"""시장 보정 지도 — ① 배당대별 실제 적중 ÷ 배당이 말하는 확률·회수 ② 10분 전→5분 전 배당 변화의 정보량 (읽기 전용 · 2026-12-08)
사용: python tools/measure_market_calibration.py [시작 끝 반분할기준]  (기본 2026_08_15 2026_12_07 2026_10_15)"""
import json,glob,os,gzip,collections,math,sys
ROOT="C:/Users/Administrator/Desktop/경마분석서버"
def jl(p):
    for q in (p,p+".gz"):
        if os.path.exists(q):
            try: return json.load(gzip.open(q,"rt",encoding="utf-8") if q.endswith(".gz") else open(q,encoding="utf-8"))
            except Exception: return None
def qmap(q):
    m={}
    try:
        it=q.items() if isinstance(q,dict) else [("+".join(map(str,e["combo"])),e["odds"]) for e in q]
        for k,v in it:
            ns=tuple(sorted(int(x) for x in str(k).replace("-","+").split("+"))); o=float(v)
            if o>0 and len(ns)==2: m[ns]=min(o,m.get(ns,o))
    except Exception: pass
    return m
def snap(oh,lo,hi):
    best=None
    for s in (oh.get("archive_snapshots") or [])+(oh.get("snapshots") or []):
        if not isinstance(s,dict) or not s.get("quinella"): continue
        if s.get("odds_suspect") or s.get("baseline_reset") or s.get("next_race_blocked"): continue
        mb=s.get("minutes_before")
        if isinstance(mb,(int,float)) and lo<=mb<=hi: best=s
    return best
D0=sys.argv[1] if len(sys.argv)>1 else "2026_08_15"
D1=sys.argv[2] if len(sys.argv)>2 else "2026_12_07"
MID=sys.argv[3] if len(sys.argv)>3 else "2026_10_15"
BANDS=[(1,2),(2,3),(3,5),(5,10),(10,20),(20,50),(50,100),(100,1e9)]
DR=[(-1,-0.25),(-0.25,-0.1),(-0.1,-0.03),(-0.03,0.03),(0.03,0.1),(0.1,0.25),(0.25,9)]
cal=collections.defaultdict(lambda:[0,0.0,0,0.0]) # n, sum p, hits, sum payout
dri=collections.defaultdict(lambda:[0,0.0,0,0.0])
half=collections.defaultdict(lambda:[0,0.0,0,0.0])
nr=collections.Counter()
for f in sorted(glob.glob(ROOT+"/data/analysis_log/2026_*.json")):
    b=os.path.basename(f)[:-5]
    if not (D0<=b[:10]<=D1): continue
    a=jl(f)
    if not a: continue
    sp,cat=a.get("sport"),str(a.get("category") or "")
    kind="경륜" if sp=="cycle" else ("지방" if (sp=="horse" and cat=="japan_local") else None)
    if not kind: continue
    res=a.get("result") or {}
    try: w=tuple(sorted((int(res["1st"]),int(res["2nd"])))); qp=float((res.get("payouts") or {}).get("quinella"))
    except Exception: continue
    if not qp>0: continue
    oh=jl(ROOT+"/data/odds_history/"+b+".json")
    if not oh: continue
    s5=snap(oh,4,6); s10=snap(oh,9,12)
    if not s5: continue
    q5=qmap(s5["quinella"])
    if len(q5)<6 or w not in q5: continue
    nr[kind]+=1
    Z=sum(1/o for o in q5.values())
    q10=qmap(s10["quinella"]) if s10 else {}
    seg="전" if b[:10]<MID else "후"
    for c,o in q5.items():
        p=(1/o)/Z; hit=c==w; pay=qp if hit else 0
        for lo,hi in BANDS:
            if lo<=o<hi: band="%g~%g"%(lo,hi if hi<1e8 else 999); break
        for D,k in ((cal,(kind,band)),(half,(kind,band,seg))):
            r=D[k]; r[0]+=1; r[1]+=p; r[2]+=hit; r[3]+=pay
        if c in q10 and q10[c]>0:
            d=o/q10[c]-1
            for lo,hi in DR:
                if lo<=d<hi: k=(kind,"%+.0f~%+.0f%%"%(lo*100,hi*100)); break
            r=dri[k]; r[0]+=1; r[1]+=p; r[2]+=hit; r[3]+=pay
print("경주",dict(nr))
print("\n== ① 배당대별: 실제 적중 ÷ 배당이 말하는 확률(1.00=시장 정확) · 그 배당대 전부 1장씩 샀을 때 회수 · 전반(~10/14)/후반")
for kind in ("경륜","지방"):
    print(" ",kind)
    for lo,hi in BANDS:
        band="%g~%g"%(lo,hi if hi<1e8 else 999); r=cal[(kind,band)]
        if not r[0]: continue
        h1=half[(kind,band,"전")]; h2=half[(kind,band,"후")]
        print("    %-8s 조합 %6d · 적중 %5d · 실제/시장 %.2f · 회수 %5.1f%% · 전반 %5.1f / 후반 %5.1f"%(band,r[0],r[2],r[2]/r[1],100*r[3]/r[0],100*h1[3]/max(1,h1[0]),100*h2[3]/max(1,h2[0])))
print("\n== ② 10분 전→5분 전 배당 변화별: 5분 전 배당 대비 실제 적중(1.00=이미 반영) · 1장씩 회수")
for kind in ("경륜","지방"):
    print(" ",kind)
    for lo,hi in DR:
        k=(kind,"%+.0f~%+.0f%%"%(lo*100,hi*100)); r=dri[k]
        if not r[0]: continue
        print("    %-12s 조합 %6d · 적중 %5d · 실제/시장 %.2f · 회수 %5.1f%%"%(k[1],r[0],r[2],r[2]/r[1],100*r[3]/r[0]))
