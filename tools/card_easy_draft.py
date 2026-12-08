# 카톡 시안 v3 — 「처음 보는 사람도 이해하는 말」 판 (읽기 전용 · 서버 무연결 · 2026-12-08)
#   전문용어(축·선행·추입·막판3F·연대율·스마트머니·시장순위)를 쉬운 말로 바꾼다.
import sys, os, re
sys.path.insert(0, "C:/Users/Administrator/racing-analyzer/tools")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview7 as P
from card_v2_draft import jl, t5, qmap, ROOT

GAIT_H = {"선행": "앞에서 달리는 말", "선입": "앞쪽에서 기회를 보는 말", "추입": "뒤에서 따라붙는 말", "자유": "자리를 가리지 않는 말"}
GAIT_C = {"선행": "앞에서 끄는 선수", "추입": "뒤에서 따라붙는 선수", "자유": "자리를 가리지 않는 선수"}
KIM = {"도주": "처음부터 앞에서 버텨 이기는", "젖히기": "중간에 바깥으로 치고 나가 이기는",
       "차입": "마지막에 앞 선수를 제치고 이기는", "마크": "앞 선수 바로 뒤에 붙어 가는"}

def easy_frag(t, sport):
    m = re.match(r"(선행|추입|자유|선입)?\s*(도주|젖히기|차입|마크) (\d+)%", t)
    if m:
        return "%s 경기가 %s%%" % (KIM[m.group(2)], m.group(3))
    m = re.match(r"막판 3F 상위\((\d+)/(\d+)\)", t)
    if m:
        return "마지막 600m 속도가 %s마리 중 %s번째" % (m.group(2), m.group(1))
    if t == "막판 3F 경주 1위":
        return "마지막 600m 속도가 이 경주 1등"
    if t == "코너에서 순위를 끌어올림":
        return "코너에서 순위를 끌어올리는 말"
    m = re.match(r"연대율 (\d+)%", t)
    if m:
        return "2등 안에 든 비율 %s%%" % m.group(1)
    m = re.match(r"최근 ([\d-]+)", t)
    if m:
        return "최근 성적 " + "·".join(x + "등" for x in m.group(1).split("-")[:4])
    m = re.match(r"직전 (\d+)착", t)
    if m:
        return "지난 경주 %s등" % m.group(1)
    m = re.match(r"(\d+)m 첫 출전", t)
    if m:
        return "이 거리(%sm)는 처음" % m.group(1)
    m = re.match(r"(S\d|A\d|S|A)급", t)
    if m:
        return "%s급(상위 등급)" % m.group(1)
    if t in ("선행", "추입", "선입", "자유"):
        return (GAIT_C if sport == "cycle" else GAIT_H)[t]
    return None

def why(no, F, sport, k=2):
    out = []
    for t, src, w in sorted(F.get(no, []), key=lambda x: -x[2]):
        if w < 1 or t.startswith("시장"):
            continue
        e = easy_frag(t, sport)
        if e and e not in out:
            out.append(e)
        if len(out) >= k:
            break
    return " · ".join(out)

def team_note(no, lp):
    """경륜 라인에서 이 선수의 자리 — 「N번 바로 뒤에 붙는 같은 팀」 / 「같은 팀 N번을 앞에서 끄는」."""
    for q in lp or []:
        c = [int(x) for x in (q.get("combo") or [])]
        if no in c and len(c) >= 2:
            i = c.index(no)
            if i == 0:
                return "같은 팀 %s번을 앞에서 끄는 선수" % "·".join(map(str, c[1:]))
            return "같은 팀 %d번 바로 뒤에 붙어 달리는 선수" % c[i - 1]
    return ""

def card(base):
    d = jl(ROOT + "/data/analysis_log/%s.json" % base); oh = jl(ROOT + "/data/odds_history/%s.json" % base)
    qm = qmap(t5(oh)["quinella"]); rk = d["raceKey"]; sp = d.get("sport"); cp = d["corePicks"]
    hs = d.get("horses") or []; H = {h.get("no"): h for h in hs}
    ents = {int(e["no"]): e for e in ((d.get("raw_profile") or {}).get("entries") or []) if e.get("no") is not None}
    dist = (d.get("raw_profile") or {}).get("distance")
    mr = P.E._market_rank(qm) or {}
    F = {no: P.frags(H[no], ents.get(no), dist, P._l3rank(hs), sp, mr) for no in H}
    sb = cp.get("summaryBox") or {}; axis = int(sb["axis"]); partners = [int(x) for x in (sb.get("partners") or [])][:2]
    dc = cp.get("displayedCombos") or {}; qs = [tuple(sorted(c)) for c in (dc.get("quinellas") or [])]
    inl = {x for c in qs for x in c} | {axis, *partners}
    unit = "선수" if sp == "cycle" else "말"
    G = GAIT_C if sp == "cycle" else GAIT_H
    g = lambda n: (H.get(n, {}).get("gait") or "")
    # 한 줄 요약(그림)
    front = [n for n in [axis] + partners if g(n) == "선행"]
    back = [n for n in [axis] + partners if g(n) in ("추입", "선입")]
    if front and back:
        pic = "%s번이 앞에서 끌고 %s번이 뒤에서 따라붙는 그림" % ("·".join(map(str, front)), "·".join(map(str, back)))
    elif front:
        pic = "%s번이 앞에서 끝까지 버티는 그림" % "·".join(map(str, front))
    elif back:
        pic = "앞이 무너지면 %s번이 뒤에서 치고 올라오는 그림" % "·".join(map(str, back))
    else:
        pic = "%s번 중심 · 상대는 %s번" % (axis, "·".join(map(str, partners)))
    pa = (cp.get("paceAnalysis") or {}).get("counts") or {}
    if sp != "cycle" and pa.get("선행", 0) >= 4:
        pic += " (앞에서 달리려는 말이 %d마리라 초반부터 빠를 듯)" % pa["선행"]
    out = []
    rec = ["[적중왕] %s · 5분 전 추천" % rk]
    out.append("━ 왜 이렇게 골랐나")
    out.append("📌 " + pic)
    if sp == "cycle":
        lp = cp.get("keirinLinePairs") or []
        if lp:
            teams = " / ".join("-".join(map(str, q.get("combo") or [])) for q in lp)
            out.append("🚴 같이 달리는 팀: %s (팀끼리 앞뒤로 붙어 달립니다)" % teams)
    _lp = cp.get("keirinLinePairs") or []
    _wa = why(axis, F, sp)
    if sp == "cycle" and team_note(axis, _lp):
        _wa = " · ".join(x for x in (team_note(axis, _lp), _wa) if x)
    _pop = ("인기 %d번째" % mr[axis]) if mr.get(axis) else ""
    out.append("✅ 가장 믿는 %s  %d번 — %s" % (unit, axis, " · ".join(x for x in (_wa, _pop) if x) or "배당판에서 많이 사는 %s" % unit))
    if partners:
        out.append("🤝 같이 들어올 %s  " % unit + "  /  ".join(
            "%d번%s" % (n, (" — " + w) if w else "") for n, w in
            ((n, " · ".join(x for x in ((team_note(n, cp.get("keirinLinePairs")) if sp == "cycle" else ""), why(n, F, sp, 1)) if x)) for n in partners)))
    (fa, fb), lo = min(qm.items(), key=lambda kv: kv[1])
    locked = lo < 2.5
    if locked:
        rec.append("🔒 굳은 경주 — %d·%d번에 돈이 몰렸습니다(복승 %.1f배)" % (fa, fb, lo))
    if locked and sp == "cycle":
        # 굳은 경륜: 복승 1장(금액 집중) + 3등 노림 삼복승 3장(인기 둘 고정 + 나머지 중 인기 3번째 이하 3명)
        _inv = [n for n, _ in sorted(mr.items(), key=lambda kv: kv[1])]
        _oth = [n for n in _inv if n not in (fa, fb)][2:5]
        rec.append("✅ 복승 1장  %d+%d %.1f배  ← 금액은 여기에" % (fa, fb, lo))
        if _oth:
            rec.append("🎯 3등 노림 삼복승 %d장  %s" % (len(_oth), " · ".join("%d+%d+%d" % (fa, fb, x) for x in _oth)))
            rec.append("   %d·%d번이 들어오고 3등에 의외의 선수가 오는 자리 (소액)" % (fa, fb))
        qs = [tuple(sorted((fa, fb)))]
    else:
        rec.append("✅ 추천 복승 %d장" % len(qs))
        rec.append("   " + " · ".join("%s+%s %s배" % (c[0], c[1], ("%.1f" % qm[c]) if qm.get(c) else "?") for c in qs))
    # 숨은 복병
    dark = None; dwhy = None
    try:
        ct = cp.get("confTop1"); ct = int(ct.get("no") if isinstance(ct, dict) else ct)
        if ct not in inl:
            dark, dwhy = ct, "우리 분석 점수는 1등인데, 배당판 인기는 %s번째인 %s" % (mr.get(ct, "?"), unit)
    except Exception:
        pass
    if dark is None:
        for e in cp.get("darkHorsePicks") or []:
            n = int(e["no"])
            if n in inl:
                continue
            s = []
            if e.get("smartMoney"):
                s.append("경주 직전에 큰돈이 조용히 들어온 %s" % unit)
            elif (e.get("anomCount") or 0) >= 1:
                s.append("배당이 이상하게 %d번 움직인 %s" % (e["anomCount"], unit))
            if s:
                dark, dwhy = n, s[0]; break
    if dark:
        pr = tuple(sorted((axis, dark))); o = qm.get(pr)
        if o:
            rec.append("🐎 복병 한 장  %d+%d %.1f배 (소액만)" % (pr[0], pr[1], o))
        out.append("🐎 복병 %d번 (인기 %s번째) — %s" % (dark, mr.get(dark, "?"), dwhy))
    else:
        alt = []
        for k in ("dropKeyRef", "keyPairsRef", "quinellaRef"):
            for x in (cp.get(k) or []):
                if isinstance(x, dict) and x.get("combo"):
                    c = tuple(sorted(int(y) for y in x["combo"])); o = qm.get(c)
                    if o and o >= 10 and c not in qs:
                        alt.append((o, c))
        if alt:
            o, c = min(alt)
            rec.append("💥 고배당 한 장  %d+%d %.1f배 (소액만 · 이변 노림)" % (c[0], c[1], o))
    # 뺀 인기마
    inv = [n for n, _ in sorted(mr.items(), key=lambda kv: kv[1])][:3]
    cut = [n for n in inv if n not in inl and n != dark]
    if cut:
        n = cut[0]; rp = P._placings(H.get(n, {}))
        r = []
        if rp and rp[0] >= 5:
            r.append("지난 경주 %d등" % rp[0])
        if sp != "cycle" and pa.get("선행", 0) >= 4 and g(n) == "선행":
            r.append("앞에서 달리는 %s가 많아 버티기 어려움" % unit)
        out.append("❌ 뺀 인기%s  %d번 (인기 %d번째) — %s" % (unit, n, mr.get(n), " · ".join(r) or "우리 분석에서 점수가 낮음"))
    risk = []
    for n in [axis] + partners:
        for t, src, w in F.get(n, []):
            if w < 0 and easy_frag(t, sp):
                risk.append("%d번 %s" % (n, easy_frag(t, sp)))
    if risk:
        out.append("⚠ 조심: " + " · ".join(risk[:2]))
    # ━ 더 자세히 — 지금 카톡의 쓸 만한 내용을 쉬운 말로(대표 「이런 것도 디테일하고 좋다」)
    det = []
    _lp2 = cp.get("keirinLinePairs") or []
    for n in [n for n, _ in sorted(mr.items(), key=lambda kv: kv[1])][:4]:
        if n in (axis, *partners) or n == dark:
            continue
        w = " · ".join(x for x in ((team_note(n, _lp2) if sp == "cycle" else ""), why(n, F, sp, 1)) if x)
        if locked and sp == "cycle":
            det.append("인기 %d번째 %d번%s — 3등에 와도 배당이 작아 삼복승에서는 뺐습니다" % (mr[n], n, (" (" + w + ")") if w else ""))
        else:
            det.append("3등 후보 %d번 (인기 %d번째)%s" % (n, mr[n], (" — " + w) if w else ""))
        break
    _recd = set(qs)
    kp = [x for x in (cp.get("keyPairsRef") or []) if isinstance(x, dict) and x.get("combo")
          and tuple(sorted(int(y) for y in x["combo"])) not in _recd]
    for x in kp:
        _o = qm.get(tuple(sorted(int(y) for y in x["combo"])))
        if _o: x = x.update({"odds": "%.1f" % _o}) or x
    if kp:
        det.append("인기 선수끼리인데 추천에서 뺀 짝(참고): " + " · ".join(
            "%s %s배" % ("+".join(map(str, x["combo"])), x.get("odds")) for x in kp[:2]) if sp == "cycle" else
            "인기 말끼리인데 추천에서 뺀 짝(참고): " + " · ".join(
            "%s %s배" % ("+".join(map(str, x["combo"])), x.get("odds")) for x in kp[:2]))
    nsig = len(d.get("strong_signals") or [])
    det.append("배당판에 특별한 돈의 움직임 없음 — 인기 그대로 갈 가능성이 큰 판" if nsig == 0
               else "배당판에 돈이 크게 몰린 신호 %d개" % nsig)
    if sp == "cycle" and lo < 2.0:
        det.append("이런 경주(가장 싼 복승 2배 미만 경륜)는 9~11월 우리 추천이 10번 중 7번 맞았습니다 · 대신 배당은 낮습니다")
    if det:
        out.append("━ 더 자세히")
        out += ["· " + x for x in det]
    rec.append("※ 복승 = 고른 두 %s가 1·2등 안에 들면 적중(순서 상관없음)" % ("마리" if unit == "말" else "선수"))
    res = d.get("result") or {}
    return "\n".join(rec + out),"결과 %s-%s-%s" % (res.get("1st"), res.get("2nd"), res.get("3rd"))

if __name__ == "__main__":
    for b in sys.argv[1:]:
        try:
            c, t = card(b); print("```\n" + c + "\n```\n(" + t + ")\n")
        except Exception as e:
            print(b, "ERR", e)
