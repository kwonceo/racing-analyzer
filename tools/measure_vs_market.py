# -*- coding: utf-8 -*-
"""우리 판정 명단 ↔ 같은 장수 시장 최저(T-5) ↔ 무작위 — 종목별 · 재료 보유율 (읽기 전용 · 2026-12-08)
사용: python tools/measure_vs_market.py 2026_11_08 2026_12_07
배당 = analysis_log.result.payouts(결과표 공식) 우선 — race_results.payout_source 는 적중 여부 표식이라 쓰지 않는다."""
import json,glob,os,sys,collections,random,statistics as st
ROOT="C:/Users/Administrator/Desktop/경마분석서버"
import gzip
def jload(p):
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
def t5(oh):
    best=None
    for s in (oh.get("archive_snapshots") or [])+(oh.get("snapshots") or []):
        if not isinstance(s,dict) or not s.get("quinella"): continue
        if s.get("odds_suspect") or s.get("baseline_reset") or s.get("next_race_blocked"): continue
        mb=s.get("minutes_before")
        if isinstance(mb,(int,float)) and 4<=mb<=6: best=s
    return best
D0,D1=sys.argv[1],sys.argv[2]
cov=collections.defaultdict(collections.Counter); rows=[]; fcov=collections.defaultdict(collections.Counter)
for f in sorted(glob.glob(ROOT+"/data/analysis_log/2026_*.json")):
    b=os.path.basename(f)[:-5]
    if not (D0<=b[:10]<=D1): continue
    a=jload(f)
    if not a: continue
    sp,cat=a.get("sport"),str(a.get("category") or "")
    if sp=="cycle": kind="경륜"
    elif "korea" in cat: kind="한국"
    elif sp=="horse" and cat=="japan_local": kind="지방"
    elif sp=="horse" and ("central" in cat or "jra" in cat): kind="중앙"
    else: kind="기타:"+str(sp)+"/"+cat
    C=cov[kind]; C["분석"]+=1
    # 재료 보유율
    for h in (a.get("horses") or []):
        if not isinstance(h,dict): continue
        F=fcov[kind]; F["말"]+=1
        g=str(h.get("gait") or "")
        F["각질"]+=any(x in g for x in ("선행","선입","추입","도주","마크","젖히기"))
        rp=h.get("recentPlacings"); F["최근착순3+"]+=isinstance(rp,list) and len([x for x in rp if str(x).isdigit()])>=3
        F["상3F"]+=bool(h.get("last3fList"))
        F["마체중"]+=bool(h.get("bodyWeight"))
        F["기수승률"]+=h.get("jockeyRate") not in (None,0,"")
        F["혈통"]+=bool(h.get("lineageNb"))
        F["경륜착순"]+=bool(h.get("keirinPlacings"))
        F["라인"]+=h.get("linePos") not in (None,"")
    res=a.get("result") or {}
    try: top=[int(res["1st"]),int(res["2nd"])]
    except Exception: continue
    C["결과"]+=1
    rr=jload(ROOT+"/data/race_results/"+b+".json") or {}
    # 공식 = analysis_log result.payouts(keirin.jp·keiba.go.jp 결과표) 우선 · 없으면 race_results(적중만 공식)
    try: qp=float(((res.get("payouts") or {}).get("quinella")))
    except (TypeError,ValueError): qp=None
    src="official" if qp else None
    if not qp:
        try: qp=float((rr.get("payouts") or {}).get("quinella"))
        except (TypeError,ValueError): qp=None
        src=rr.get("payout_source")
    if not qp or qp<=0: continue
    C["배당(공식+추정)"]+=1
    C["  그중 공식"]+=src in ("official","input")
    oh=jload(ROOT+"/data/odds_history/"+b+".json"); s=t5(oh) if oh else None
    if not s: continue
    qm=qmap(s["quinella"])
    if len(qm)<3: continue
    C["T-5배당"]+=1
    dc=((a.get("corePicks") or {}).get("displayedCombos") or {})
    lst=[tuple(sorted(int(x) for x in c)) for c in (dc.get("quinellas") or []) if len(c)==2]
    if not lst: continue
    C["판정명단"]+=1
    rows.append(dict(kind=kind,date=b[:10],w=tuple(sorted(top)),qp=qp,lst=lst,qm=qm,off=src in ("official","input")))
print("== 표본 흐름(", D0, "~", D1, ")")
for k,C in sorted(cov.items(), key=lambda kv:-kv[1]["분석"]):
    print("  %-6s 분석 %5d → 결과 %5d → 배당 %5d(공식 %5d) → T-5배당 %5d → 판정명단 %5d"%(k,C["분석"],C["결과"],C["배당(공식+추정)"],C["  그중 공식"],C["T-5배당"],C["판정명단"]))
print("\n== 재료 보유율(말·선수 단위)")
for k,F in sorted(fcov.items(), key=lambda kv:-kv[1]["말"]):
    n=F["말"] or 1
    print("  %-6s %6d두 · "%(k,n)+" · ".join("%s %.0f%%"%(x,100*F[x]/n) for x in ("각질","최근착순3+","상3F","마체중","기수승률","혈통","경륜착순","라인")))
APX=[0]
def ev(R,pick):
    stake=ret=0; hits=[]; rh=0
    for r in R:
        bs=pick(r)
        if not bs: continue
        stake+=len(bs); h=r["w"] in bs
        if h: ret+=r["qp"]; hits.append(r["qp"]); rh+=1; APX[0]+=(not r["off"])
    hs=sorted(hits,reverse=True)
    return dict(n=len(R),stake=stake,hit=rh,rec=100*ret/max(1,stake),rec3=100*(ret-sum(hs[:3]))/max(1,stake),med=st.median(hits) if hits else 0,big=sum(1 for x in hits if x>=10))
print("\n== 우리 판정 명단 ↔ 같은 장수 시장 최저배당 ↔ 같은 장수 무작위(30회 평균) · 구좌=조합1 · 확정배당 · 정제 없음")
for kind in ("경륜","지방","중앙","한국"):
    R=[r for r in rows if r["kind"]==kind]
    if len(R)<20: print("  ",kind,"표본",len(R),"— 판정 불가"); continue
    T=sorted({r["date"] for r in R}); cut=[T[len(T)//3],T[2*len(T)//3]]
    ours=lambda r:set(r["lst"])
    mkt=lambda r:set(sorted(r["qm"],key=r["qm"].get)[:len(r["lst"])])
    APX[0]=0; A=ev(R,ours); ax=APX[0]; APX[0]=0; M=ev(R,mkt); mx=APX[0]
    rs=[]
    for i in range(30):
        rnd=random.Random(i)
        rs.append(ev(R,lambda r:set(rnd.sample(sorted(r["qm"]),min(len(r["lst"]),len(r["qm"]))))))
    print("  %s %d경주 · 경주당 %.1f장 · 적중 중 추정배당 사용 우리 %d / 시장 %d"%(kind,len(R),A["stake"]/len(R),ax,mx))
    for nm,E in (("우리 명단",A),("시장 최저",M)):
        segs=[]
        for i in range(3):
            S=[r for r in R if (0 if r["date"]<cut[0] else (1 if r["date"]<cut[1] else 2))==i]
            segs.append(ev(S,ours if nm=="우리 명단" else mkt)["rec3"])
        print("     %-8s 경주적중 %4.1f%% · 회수 %5.1f · 대박3뺀 %5.1f · 적중배당중앙 %4.1f · 10배+ 적중 %3d · 3분할(3뺀) %s"%(nm,100*E["hit"]/len(R),E["rec"],E["rec3"],E["med"],E["big"]," / ".join("%.0f"%x for x in segs)))
    print("     %-8s 경주적중 %4.1f%% · 회수 %5.1f · 대박3뺀 %5.1f"%("무작위",100*st.mean(x["hit"] for x in rs)/len(R),st.mean(x["rec"] for x in rs),st.mean(x["rec3"] for x in rs)))
