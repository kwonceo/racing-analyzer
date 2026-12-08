# 카톡 시안 v2 — 매 경주: 결론 1줄 · 역할 기호 · 본선(왜) · 🐎 복병 1두(왜·실측) · ✕ 깎는 인기마 · 고배당 한 장
import sys,os,json,gzip,glob
sys.path.insert(0,"C:/Users/Administrator/racing-analyzer/tools")
import preview7 as P
ROOT="C:/Users/Administrator/Desktop/경마분석서버"
def jl(p):
    for q in (p,p+".gz"):
        if os.path.exists(q): return json.load(gzip.open(q,"rt",encoding="utf-8") if q.endswith(".gz") else open(q,encoding="utf-8"))
def t5(oh):
    best=None
    for s in (oh.get("archive_snapshots") or [])+(oh.get("snapshots") or []):
        if isinstance(s,dict) and s.get("quinella") and not (s.get("odds_suspect") or s.get("baseline_reset") or s.get("next_race_blocked")):
            mb=s.get("minutes_before")
            if isinstance(mb,(int,float)) and 4<=mb<=6: best=s
    return best
def qmap(q):
    m={}
    it=q.items() if isinstance(q,dict) else [("+".join(map(str,e["combo"])),e["odds"]) for e in q]
    for k,v in it:
        ns=tuple(sorted(int(x) for x in str(k).split("+"))); m[ns]=float(v)
    return m
def card(base):
    d=jl(ROOT+"/data/analysis_log/%s.json"%base); oh=jl(ROOT+"/data/odds_history/%s.json"%base)
    s=t5(oh); qm=qmap(s["quinella"]); rk=d["raceKey"]; sp=d.get("sport"); cp=d["corePicks"]
    doc=P.build_doc(d,rk,qm,head=False) or {"lines":[]}
    L=dict(doc["lines"])
    mr=P.E._market_rank(qm)
    sb=cp.get("summaryBox") or {}; axis=int(sb["axis"]); partners=[int(x) for x in (sb.get("partners") or [])][:3]
    dc=cp.get("displayedCombos") or {}; qs=[tuple(sorted(c)) for c in (dc.get("quinellas") or [])]
    inl={x for c in qs for x in c}|{axis,*partners}
    # 복병: 확신1위(명단 밖) → 신호 있는 복병
    dark=None; why=None
    try:
        ct=int(cp.get("confTop1") if not isinstance(cp.get("confTop1"),dict) else cp["confTop1"].get("no"))
        if ct not in inl: dark=ct; why="종합확신 1위인데 추천 밖"
    except Exception: pass
    if dark is None:
        for e in cp.get("darkHorsePicks") or []:
            n=int(e["no"])
            if n in inl: continue
            sig=[]
            if e.get("smartMoney"): sig.append("조용한 큰돈(스마트머니)")
            if (e.get("anomCount") or 0)>=1: sig.append("배당 이상 %d회"%e["anomCount"])
            if sig: dark=n; why=" · ".join(sig); break
    cut=L.get("뺀 말")
    out=[]
    out.append("[적중왕] %s — 마감 5분 전"%rk)
    _ax=(L.get("축","").split("  ",1)+[""])[1].replace(" [전적표]","")
    out.append("▶ %d번 축%s"%(axis,(" · "+_ax) if _ax and "부족" not in _ax else " · 시장 신뢰(전적 자료 부족)"))
    role="◎%d  ○%s"%(axis,"·".join(map(str,partners)))
    if dark: role+="  ▲%d"%dark
    if cut: role+="  ✕%s"%cut.split("번")[0]
    out.append(role)
    if L.get("판 읽기"): out.append("판  "+L["판 읽기"])
    out.append("━ 본선 · 복승 %d장"%len(qs))
    for i,c in enumerate(qs):
        o=qm.get(c); out.append("%s %s (%s배)"%("①②③④⑤⑥"[i],"+".join(map(str,c)),("%.1f"%o) if o else "?"))
    if L.get("축"): out.append("  왜 %s"%L["축"])
    if L.get("상대"): out.append("  짝 %s"%L["상대"])
    if dark:
        pr=tuple(sorted((axis,dark))); o=qm.get(pr)
        out.append("━ 🐎 복병 %d번 (시장 %s위) — %s"%(dark,mr.get(dark,"?"),why))
        if sp=="horse": out.append("  이런 말 3착 안 20~25% · 같은 순위 말 16~20% (9/26~12/07)")
        else: out.append("  볼거리 — 경륜에선 아직 근거 약함")
        if o: out.append("  한 장: %d+%d (%.1f배) · 소액"%(pr[0],pr[1],o))
    if not dark:
        _alt=[]
        for k,lab in (("dropKeyRef","급락×유력 짝"),("keyPairsRef","유력마끼리 빠진 짝"),("quinellaRef","명단에서 밀린 짝")):
            for x in (cp.get(k) or []):
                if isinstance(x,dict) and x.get("combo"):
                    c=tuple(sorted(int(y) for y in x["combo"])); o=qm.get(c)
                    if o and o>=10 and c not in qs: _alt.append((o,c,lab))
        if _alt:
            o,c,lab=min(_alt); out.append("━ 💥 고배당 한 장  %d+%d (%.1f배) · %s · 소액 · 볼거리"%(c[0],c[1],o,lab))
    if cut:
        try: _cr=mr.get(int(cut.split("번")[0]))
        except Exception: _cr=None
        out.append(("━ ✕ 깎는 인기마  " if _cr and _cr<=3 else "━ ✕ 뺀 말  ")+cut)
    if L.get("요주의마"): out.append("👀 "+L["요주의마"])
    if L.get("주의"): out.append("⚠ "+L["주의"])
    res=d.get("result") or {}
    tail="결과 %s-%s-%s"%(res.get("1st"),res.get("2nd"),res.get("3rd"))
    return "\n".join(out), tail
if __name__=="__main__":
    for b in sys.argv[1:]:
        try:
            c,t=card(b); print("```\n"+c+"\n```\n("+t+")\n")
        except Exception as e: print(b,"ERR",e)
