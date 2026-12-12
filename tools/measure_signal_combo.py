# -*- coding: utf-8 -*-
"""경륜 「마감 급락 신호목록 조합」 그림자 측정 — 정의를 2026-12-12 에 고정한다(읽기 전용).

    python tools/measure_signal_combo.py 2026_12_13 2026_12_31      # 시작·끝 날짜(포함)
    python tools/measure_signal_combo.py 2026_10_16 2026_12_12 --reps 200

정의(바꾸지 않는다 — 바꾸면 이름을 바꿔 새로 잰다)
  대상   경륜(sport=cycle) · 결과+확정 복승(analysis_log result.payouts.quinella)
  조합   signals_detected 중 type=「마감급락」 · detail 의 a+b · 신호 시각이 발주 LEAD 초 전 이하
  배당   발주 30초 전 이하 마지막 틱의 복승 배당(odds_history) — 그 조합이 판에 없으면 제외
  구좌   조합 1개 = 1구좌 · 정제 없음
  대조   같은 경주 · 배당 ±30% 조합 무작위(--reps 회) · 판정 명단(displayedCombos)
  LEAD   30(신호목록 기준) · 60 · 120(카톡을 받고 살 수 있는 여유)
판정(2026-12-12 대표 승인 전 그림자) — 3제외가 무작위 95% 위 · 날짜 3분할 모두 74.5 위 · 경륜 8,000구좌 미만은 「판정 불가」
"""
import bisect, gzip, json, os, random, re, sys, time, glob

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIR = re.compile(r"(?<![\d+])(\d{1,2})\s*\+\s*(\d{1,2})(?![\d+])")
LEADS = (30, 60, 120)


def _odds_doc(f):
    p = os.path.join(BASE, "data", "odds_history", f + ".json")
    try:
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))
        if os.path.exists(p + ".gz"):
            return json.loads(gzip.open(p + ".gz").read())
    except Exception:
        return None
    return None


def _t_of(post, hms):
    try:
        hh, mm, ss = (int(v) for v in hms.split(":"))
        lt = time.localtime(post)
        return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, ss, 0, 0, -1))
    except Exception:
        return None


def load(d0, d1):
    out = []
    for f in sorted(glob.glob(os.path.join(BASE, "data", "analysis_log", "2026_*.json"))):
        b = os.path.basename(f)[:-5]
        day = b[:10]
        if day < d0 or day > d1:
            continue
        try:
            a = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if a.get("sport") != "cycle":
            continue
        r = a.get("result") or {}
        try:
            q = float((r.get("payouts") or {}).get("quinella"))
            w = "%d+%d" % tuple(sorted((int(r["1st"]), int(r["2nd"]))))
        except Exception:
            continue
        od = _odds_doc(b)
        if not od:
            continue
        post = od.get("deadline_epoch")
        if not post:
            continue
        post = post / 1000.0 if post > 1e12 else post
        best = None
        for s in list(od.get("archive_snapshots") or []) + list(od.get("snapshots") or []):
            t = s.get("t")
            if t and t <= post - 30 and s.get("quinella") and (best is None or t > best["t"]):
                best = s
        if not best:
            continue
        qm = {}
        for k, v in best["quinella"].items():
            try:
                x, y = sorted(int(z) for z in str(k).replace("-", "+").split("+"))
                qm["%d+%d" % (x, y)] = float(v)
            except Exception:
                pass
        sig = {}
        for s in a.get("signals_detected") or []:
            if s.get("type") != "마감급락":
                continue
            t = _t_of(post, s.get("time") or "")
            if t is None:
                continue
            for x, y in PAIR.findall(s.get("detail") or ""):
                k = "%d+%d" % tuple(sorted((int(x), int(y))))
                sig[k] = min(sig.get(k, 1e18), post - t)          # 발주 몇 초 전에 처음 떴나
        judge = ["%d+%d" % tuple(sorted(c)) for c in (a.get("corePicks") or {}).get("displayedCombos", {}).get("quinellas") or []
                 if isinstance(c, (list, tuple)) and len(c) == 2]
        out.append({"f": b, "day": day, "q": q, "w": w, "qm": qm, "sig": sig, "judge": judge, "post": post})
    out.sort(key=lambda x: x["post"])
    return out


def _ev(pays, n):
    if not n:
        return None
    p = sorted((v for v in pays if v > 0), reverse=True)
    return 100.0 * sum(p) / n, 100.0 * sum(p[3:]) / n, len(p)


def measure(rows, buy_fn, reps):
    buy = []
    for i, x in enumerate(rows):
        for k in buy_fn(x):
            o = x["qm"].get(k)
            if o is None:
                continue
            buy.append((i, k, o, x["q"] if k == x["w"] else 0.0))
    n = len(buy)
    if not n:
        return None
    rec, ex3, hits = _ev([b[3] for b in buy], n)
    L = len(rows)
    th = []
    for s in range(3):
        seg = [b[3] for b in buy if s * L // 3 <= b[0] < (s + 1) * L // 3]
        e = _ev(seg, len(seg))
        th.append(e[1] if e else float("nan"))
    big = sum(1 for b in buy if b[3] >= 20)
    tbl = [sorted((o, k) for k, o in x["qm"].items()) for x in rows]
    rng = random.Random(7)
    bx = []
    for _ in range(reps):
        pays = []
        for (i, k, o, p) in buy:
            lst = tbl[i]
            lo = bisect.bisect_left(lst, (o * 0.7, ""))
            hi = bisect.bisect_right(lst, (o * 1.3, "~"))
            cand = lst[lo:hi]
            if len(cand) <= 1:
                j = bisect.bisect_left(lst, (o, ""))
                cand = lst[max(0, j - 2):j + 3]
            kk = rng.choice(cand)[1]
            pays.append(rows[i]["q"] if kk == rows[i]["w"] else 0.0)
        bx.append(_ev(pays, n)[1])
    bx.sort()
    return {"n": n, "hits": hits, "rec": rec, "ex3": ex3, "big": big, "thirds": th,
            "rnd_med": bx[len(bx) // 2] if bx else None, "rnd95": bx[int(len(bx) * 0.95)] if bx else None,
            "rnd_ge": sum(1 for v in bx if v >= ex3), "reps": len(bx)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d0 = args[0] if args else "2026_12_13"
    d1 = args[1] if len(args) > 1 else time.strftime("%Y_%m_%d")
    reps = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 200
    rows = load(d0, d1)
    print("경륜 %s ~ %s · %d경주(결과+확정 복승+발주 30초 전 배당) · 1조합=1구좌 · 정제 없음" % (d0, d1, len(rows)))
    res = {}
    for lead in LEADS:
        res["마감급락 · 발주 %d초 전까지" % lead] = measure(rows, lambda x, L=lead: [k for k, s in x["sig"].items() if s >= L], reps)
    res["판정 명단(기준)"] = measure(rows, lambda x: x["judge"], reps)
    for name, m in res.items():
        if not m:
            print("  %-24s 없음" % name)
            continue
        print("  %-24s %6d구좌 적중 %4d(%4.1f%%) 회수 %5.1f · 3제외 %5.1f · 20배+적중 %3d | 3분할 %5.1f/%5.1f/%5.1f | 무작위 3제외 중앙 %5.1f · 95%% %5.1f · 무작위≥규칙 %d/%d%s" % (
            name, m["n"], m["hits"], 100.0 * m["hits"] / m["n"], m["rec"], m["ex3"], m["big"], *m["thirds"],
            m["rnd_med"], m["rnd95"], m["rnd_ge"], m["reps"], "  ⚠ 8,000구좌 미만 = 판정 불가" if m["n"] < 8000 else ""))
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
