# -*- coding: utf-8 -*-
"""실제로 나간 카톡 카드 기준 「1만원 나눠 사기」 효과(읽기 전용).

표본 : data/kakao_sent 의 새 카드(T-5 · kakaoOk) 가운데 공식 복승 배당(analysis_log.result.payouts)이 있는 경주
배당 : 카드에 적힌 그 순간 배당(실제 회원이 본 값) · 정제 없음 · 총액 1만원 고정 · 복승만
두 회원 : ① 첫 카드대로만 산 회원 ② 변경 알림까지 반영한 마지막 명단으로 산 회원(추가분 배당은 5분 전 공식 틱)
사용: LIVE_BOARD_BASE=<운영> python tools/measure_card_split.py [2026_12_11] [2026_12_24]
"""
import os, sys, io, re, glob
_H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_H, os.path.join(_H, "youtube")]
import live_board as LB      # noqa: E402
import period_board as PB    # noqa: E402
import bet_split as BS       # noqa: E402

TOTAL = 10000
PAIR = re.compile(r"(\d+)\+(\d+)(?!\+|\d)\s+([\d.]+)배")


def card_odds(text):
    """카드의 사는 복승 → {(a,b): 배당}. 사는 줄 판정은 방송 채점(live_board._card_buys)과 같다."""
    b = LB._card_buys(text)
    if b is None:
        return None
    want = {tuple(int(x) for x in c.split("-")) for c in b[0]}
    o = {}
    for m in PAIR.finditer(text.split(LB.CARD_V2_MARK)[0]):
        c = tuple(sorted((int(m.group(1)), int(m.group(2)))))
        if c in want and c not in o:
            o[c] = float(m.group(3))
    return {c: o.get(c) for c in want}


def main():
    a = sys.argv[1] if len(sys.argv) > 1 else "2026_12_11"
    z = sys.argv[2] if len(sys.argv) > 2 else "2026_12_24"
    T = {}
    skip = {"배당결측": 0, "결과없음": 0}
    for p in sorted(glob.glob(os.path.join(LB.KAKAO_DIR, "2026*.json"))):
        d = os.path.basename(p)[:8]
        ymd = "%s_%s_%s" % (d[:4], d[4:6], d[6:])
        if not a <= ymd <= z:
            continue
        seen = set()
        for x in LB._read_json(p) or []:
            rk = x.get("raceKey")
            if x.get("phase") != "T-5" or not x.get("kakaoOk") or rk in seen:
                continue
            o = card_odds(x.get("text") or "")
            if not o:
                continue
            seen.add(rk)
            al = PB._jload(os.path.join(LB.ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
            k, res = PB._kind(al), al.get("result") or {}
            try:
                top = tuple(sorted((int(res["1st"]), int(res["2nd"]))))
            except Exception:
                skip["결과없음"] += 1
                continue
            pay = PB._pay((res.get("payouts") or {}).get("quinella"))
            if pay is None:
                skip["결과없음"] += 1
                continue
            oh = PB._jload(os.path.join(LB.ODDS_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_"))))
            s5 = PB._t5(oh) if oh else None
            qm = PB._qmap(s5.get("quinella")) if s5 else {}
            fin = {}
            for c in (LB._member_set(rk, ymd) or {}).get("q") or []:
                c = tuple(c)
                fin[c] = o.get(c) or qm.get(c)
            for who, L in (("첫 카드", o), ("마지막 명단", fin)):
                s = BS.split(L, TOTAL) if L else None
                r = T.setdefault((k, who), dict(n=0, no=0, one=0, hit=0, fb=0, sb=0, F=0.0, S=0.0, chg=0, unc=0))
                if not s:
                    r["no"] += 1
                    continue
                f = TOTAL / len(L) * pay if top in L else 0
                g = s["amt"].get(top, 0) * pay
                r["n"] += 1; r["one"] += len(L) == 1; r["hit"] += top in L
                r["fb"] += f >= TOTAL; r["sb"] += g >= TOTAL; r["F"] += f; r["S"] += g
                r["chg"] += set(L) != set(o); r["unc"] += not s["cover"]
    for (k, who), r in sorted(T.items(), key=lambda x: (str(x[0][0]), x[0][1])):
        n = max(1, r["n"])
        print("%s · %s: %d경주(배당 없어 못 나눔 %d · 1장뿐 %d · 첫 카드와 다름 %d · 본전 안 되는 구성 %d) 적중 %.1f%% · 본전 이상 고르게 %.1f → 나눠 %.1f%% · 환수 %.1f → %.1f%%"
              % ({"c": "경륜", "h": "지방", "j": "중앙", "k": "한국"}.get(k, k), who, r["n"], r["no"], r["one"], r["chg"], r["unc"],
                 100*r["hit"]/n, 100*r["fb"]/n, 100*r["sb"]/n, 100*r["F"]/n/TOTAL, 100*r["S"]/n/TOTAL))
    print(skip)


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()
