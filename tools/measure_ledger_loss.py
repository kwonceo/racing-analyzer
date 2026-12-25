# -*- coding: utf-8 -*-
"""장부 손실 위치 — 회원 추천을 경주·장수·배당대별로 쪼개 어디서 잃는지 잰다(읽기 전용).

1단계 dump : 경주 1건 = 한 줄(회원/판정 명단 · 5분 전 공식 배당 · 결과 · 공식 배당) → scratch jsonl
2단계 report: 배당대 · 장수 · 본전 불가 경주 · 정액↔같은 금액 받기(더치) 배분 · 상위 N장만 · 3분할
사용: LIVE_BOARD_BASE=<운영> python tools/measure_ledger_loss.py dump <out.jsonl> [from] [to]
      python tools/measure_ledger_loss.py report <out.jsonl>
"""
import os, sys, io, json, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "youtube"))


def dump(out, d_from, d_to):
    import period_board as PB
    import live_board as LB
    n = 0
    with io.open(out, "w", encoding="utf-8") as fo:
        for f in sorted(glob.glob(os.path.join(LB.ALOG_DIR, "2026_*.json*"))):
            b = os.path.basename(f).replace(".gz", "")[:-5]
            ymd = b[:10]
            if not (d_from <= ymd <= d_to):
                continue
            a = PB._jload(f.replace(".gz", ""))
            if not a:
                continue
            k = PB._kind(a)
            if k not in ("c", "h", "j"):
                continue
            res = a.get("result") or {}
            try:
                top2 = sorted((int(res["1st"]), int(res["2nd"])))
            except Exception:
                continue
            try:
                top3 = sorted((int(res["1st"]), int(res["2nd"]), int(res["3rd"])))
            except Exception:
                top3 = None
            pays = res.get("payouts") or {}
            qpay = PB._pay(pays.get("quinella"))
            if qpay is None:
                continue
            tpay = PB._pay(pays.get("trifecta") if k == "c" else (pays.get("trio") or (pays.get("trifecta") if k == "h" else None)))
            rk = b[11:].replace("_", " ")
            ms = LB._member_set(rk, ymd)
            src = "member"
            cp = a.get("corePicks") or {}
            if ms is None:
                dc = cp.get("displayedCombos") or {}
                ms = {"q": LB._combos(dc.get("quinellas"), 2), "t": LB._combos(dc.get("trifectas"), 3)}
                src = "judge"
            if not ms["q"] and not ms["t"]:
                continue
            oh = PB._jload(os.path.join(LB.ODDS_DIR, b + ".json"))
            s5 = PB._t5(oh) if oh else None
            qm = PB._qmap(s5.get("quinella")) if s5 else {}
            inv = sorted((1.0 / v for v in qm.values() if v > 0), reverse=True)
            tot = sum(inv)
            fo.write(json.dumps({
                "ymd": ymd, "rk": rk, "k": k, "src": src, "top2": top2, "top3": top3, "qpay": qpay, "tpay": tpay,
                "qs": ms["q"], "ts": ms["t"], "o5": ["%d+%d:%.1f" % (x[0], x[1], v) for x, v in qm.items()],
                "conc3": round(sum(inv[:3]) / tot, 4) if tot else None, "nc": len(qm)}, ensure_ascii=False) + "\n")
            n += 1
    print("dump", n, out)


def _load(p):
    R = []
    for line in io.open(p, encoding="utf-8"):
        r = json.loads(line)
        r["o"] = {}
        for s in r["o5"]:
            c, v = s.split(":")
            a, b = c.split("+")
            r["o"][tuple(sorted((int(a), int(b))))] = float(v)
        r["qs"] = [tuple(c) for c in r["qs"]]
        r["ts"] = [tuple(c) for c in r["ts"]]
        r["top2"] = tuple(r["top2"])
        r["top3"] = tuple(r["top3"]) if r["top3"] else None
        R.append(r)
    return R


def _split(R):
    d = sorted({r["ymd"] for r in R})
    if len(d) < 3:
        return [R]
    a, b = d[len(d) // 3], d[2 * len(d) // 3]
    return [[r for r in R if r["ymd"] < a], [r for r in R if a <= r["ymd"] < b], [r for r in R if r["ymd"] >= b]]


def _ret(tix):
    """tix = [(stake, payout_multiple if hit else 0)] → 환수%, 3뺀%, 적중수"""
    st = sum(s for s, _ in tix)
    if not st:
        return None, None, 0
    pays = sorted((s * p for s, p in tix), reverse=True)
    return 100 * sum(pays) / st, 100 * sum(pays[3:]) / st, sum(1 for s, p in tix if p > 0)


def _fmt(t):
    r, r3, h = t
    return "—" if r is None else "%5.1f/%5.1f(%d적중)" % (r, r3, h)


BANDS = [(0, 2), (2, 3), (3, 5), (5, 10), (10, 20), (20, 50), (50, 999999)]


def report(p):
    R = [r for r in _load(p) if r["o"]]
    for k, nm in (("c", "경륜"), ("h", "지방"), ("j", "중앙")):
        K = [r for r in R if r["k"] == k and r["qs"]]
        if not K:
            continue
        S = _split(K)
        print("\n#### %s · 복승 추천 경주 %d (5분 전 배당 보유)" % (nm, len(K)))
        # 1) 배당대별 — 추천 조합의 5분 전 배당
        print("[배당대] 조합 5분전 배당 → 구좌 · 환수/3뺀 · 3분할 환수")
        for lo, hi in BANDS:
            T = [(1, r["qpay"] if c == r["top2"] else 0.0) for r in K for c in r["qs"] if r["o"].get(c) and lo <= r["o"][c] < hi]
            if len(T) < 100:
                continue
            sp = [_ret([(1, r["qpay"] if c == r["top2"] else 0.0) for r in s for c in r["qs"] if r["o"].get(c) and lo <= r["o"][c] < hi])[0] for s in S]
            print("  %3s~%-6s %6d %s | %s" % (lo, hi if hi < 9999 else "", len(T), _fmt(_ret(T)), " ".join("%5.1f" % x if x is not None else "  —  " for x in sp)))
        # 2) 본전 불가 경주 — 장수보다 싼 배당이 명단에 있는가
        def loss_free(r):   # 명단 어떤 조합이 맞아도(5분 전 배당 기준) 산 값 이상이 되는가
            n = len(r["qs"])
            return all(r["o"].get(c, 0) >= n for c in r["qs"])
        A = [r for r in K if loss_free(r)]; B = [r for r in K if not loss_free(r)]
        f = lambda X: [(1, r["qpay"] if c == r["top2"] else 0.0) for r in X for c in r["qs"]]
        print("[본전구조] 모든 조합 배당 ≥ 장수: %d경주 %s | 아닌 경주 %d %s" % (len(A), _fmt(_ret(f(A))), len(B), _fmt(_ret(f(B)))))
        for X, t in ((A, "≥장수"), (B, "아님")):
            print("     3분할 %s: %s" % (t, " ".join("%5.1f" % (_ret(f([r for r in s if loss_free(r) == (t == "≥장수")]))[0] or 0) for s in S)))
        # 3) 장수 줄이기 — 명단 앞 N장만
        for N in (1, 2, 3):
            T = [(1, r["qpay"] if c == r["top2"] else 0.0) for r in K for c in r["qs"][:N]]
            print("[앞 %d장만] %s | 3분할 %s" % (N, _fmt(_ret(T)), " ".join("%5.1f" % _ret([(1, r["qpay"] if c == r["top2"] else 0.0) for r in s for c in r["qs"][:N]])[0] for s in S)))
        # 4) 같은 금액 받기(더치) — 5분 전 배당으로 1/배당 비례 배분, 총액 = 장수(정액과 동일 투자)
        def dutch(X, cut=None):
            T = []
            for r in X:
                q = [c for c in r["qs"] if r["o"].get(c)]
                if cut:
                    q = [c for c in q if r["o"][c] >= cut]
                w = {c: 1 / r["o"][c] for c in q}
                tot = sum(w.values())
                if not tot:
                    continue
                n = len(q)
                for c in q:
                    T.append((n * w[c] / tot, r["qpay"] if c == r["top2"] else 0.0))
            return T
        print("[더치 배분] %s | 3분할 %s | 정액 %s" % (_fmt(_ret(dutch(K))), " ".join("%5.1f" % _ret(dutch(s))[0] for s in S), _fmt(_ret(f(K)))))
        # 5) 경주 선택 — 명단 암시확률 합(5분 전 배당 기준) 구간
        def isum(r):
            return sum(1 / r["o"][c] for c in r["qs"] if r["o"].get(c))
        for lo, hi in ((0, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 9)):
            X = [r for r in K if lo <= isum(r) < hi]
            if len(X) < 50:
                continue
            print("[암시합 %.1f~%.1f] %d경주 %s | 3분할 %s" % (lo, hi, len(X), _fmt(_ret(f(X))),
                  " ".join("%5.1f" % (_ret(f([r for r in s if lo <= isum(r) < hi]))[0] or 0) for s in S)))
        # 6) 시장 같은 장수 대조(같은 표본)
        def mk(r):
            return [c for c, _ in sorted(r["o"].items(), key=lambda x: x[1])[:len(r["qs"])]]
        T = [(1, r["qpay"] if c == r["top2"] else 0.0) for r in K for c in mk(r)]
        print("[시장 최저 같은 장수] %s" % _fmt(_ret(T)))
        # 8) 회원 체감 — 같은 명단·같은 총액, 사는 방식만 다를 때
        def feel(X, mode):
            be = pos = n = 0; day = {}; run = mx = 0
            for r in sorted(X, key=lambda r: (r["ymd"], r["rk"])):
                q = [c for c in r["qs"] if r["o"].get(c)]
                if not q:
                    continue
                w = {c: (1 / r["o"][c] if mode == "dutch" else 1.0) for c in q}
                tot = sum(w.values()); m = len(q)
                got = m * w.get(r["top2"], 0) / tot * r["qpay"]
                n += 1; be += got >= m; pos += got > 0
                run = 0 if got >= m else run + 1; mx = max(mx, run)
                d = day.setdefault(r["ymd"], [0, 0]); d[0] += m; d[1] += got
            win = sum(1 for a_, b_ in day.values() if b_ >= a_)
            return "경주 적중 %.1f%% · 본전이상 경주 %.1f%% · 이익난 날 %d/%d · 본전 못한 최장 연속 %d경주" % (100*pos/n, 100*be/n, win, len(day), mx)
        print("[체감 정액] " + feel(K, "flat"))
        print("[체감 더치] " + feel(K, "dutch"))
        # 7) 삼복승(경륜)
        if k == "c":
            KT = [r for r in K if r["ts"] and r["tpay"]]
            T = [(1, r["tpay"] if r["top3"] and c == r["top3"] else 0.0) for r in KT for c in r["ts"]]
            if T:
                print("[삼복승] %d경주 %d장 %s" % (len(KT), len(T), _fmt(_ret(T))))


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    if sys.argv[1] == "dump":
        dump(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "2026_07_01", sys.argv[4] if len(sys.argv) > 4 else "2026_12_24")
    else:
        report(sys.argv[2])
