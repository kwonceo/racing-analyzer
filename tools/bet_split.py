# -*- coding: utf-8 -*-
"""금액 나눠 사기 — 추천 조합은 그대로, 어느 조합이 맞아도 비슷한 금액을 받게 총액을 나눈다(순수 함수 · 발송·판정 무개입).

배당은 5분 전 값이라 마감 때 달라진다 ⇒ 보장이 아니라 「예상 수령액」이다.
효과(2026-07-01~12-24 · tools/measure_ledger_loss.py · 5분 전 공식 배당 · 총액 같음):
  환수율은 그대로(경륜 74.8→74.7 · 지방 71.3→72.1) · 본전 이상 경주만 는다(경륜 23.6→42.7% · 지방 27.7→37.2%)
사용: python tools/bet_split.py test | replay <measure_ledger_loss dump.jsonl>
"""
import sys, io, os


def split(odds, total=10000, unit=100):
    """odds = {조합: 배당} → {"amt": {조합: 원}, "back": {조합: 예상 수령액}, "cover": 모두 본전 이상인가} · 못 나누면 None"""
    o = {c: float(v) for c, v in odds.items() if v and float(v) > 1.0}
    n = total // unit
    if not o or len(o) != len(odds) or n < len(o):
        return None                                   # 배당 하나라도 없으면 나누지 않는다(정액으로 둔다)
    inv = sum(1 / v for v in o.values())
    raw = {c: n / v / inv for c, v in o.items()}
    k = {c: max(1, int(x)) for c, x in raw.items()}   # 어떤 조합도 0원으로 만들지 않는다(추천을 빼는 도구가 아니다)
    while sum(k.values()) > n:
        c = max((c for c in k if k[c] > 1), key=lambda c: k[c] - raw[c]); k[c] -= 1
    while sum(k.values()) < n:                        # 남은 단위는 예상 수령액이 가장 작은 조합에
        c = min(k, key=lambda c: k[c] * o[c]); k[c] += 1
    amt = {c: x * unit for c, x in k.items()}
    back = {c: int(round(amt[c] * o[c])) for c in o}
    return {"amt": amt, "back": back, "cover": min(back.values()) >= total}


def _test():
    r = split({"a": 2.0, "b": 6.0, "c": 12.0})
    assert sum(r["amt"].values()) == 10000 and r["cover"] and r["amt"]["a"] > r["amt"]["b"] > r["amt"]["c"], r
    r = split({"a": 1.5, "b": 2.5, "c": 4.0}); assert not r["cover"] and sum(r["amt"].values()) == 10000, r
    r = split({"a": 1.2, "b": 900.0}, 1000); assert min(r["amt"].values()) >= 100 and sum(r["amt"].values()) == 1000, r
    assert split({"a": 2.0, "b": None}) is None and split({}) is None and split({"a": 3, "b": 4}, 100) is None
    print("자기검증 6/6")


def _replay(p):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import measure_ledger_loss as M
    R = [r for r in M._load(p) if r["qs"] and all(r["o"].get(c) for c in r["qs"])]
    for k, nm in (("c", "경륜"), ("h", "지방경마")):
        K = [r for r in R if r["k"] == k]
        for total in (1000, 5000, 10000):
            n = hit = be = fbe = S = G = F = 0; cov = [0, 0, 0]; unc = [0, 0, 0]
            for r in K:
                s = split({c: r["o"][c] for c in r["qs"]}, total)
                if not s:
                    continue
                g = s["amt"].get(r["top2"], 0) * r["qpay"]; f = (total / len(r["qs"]) * r["qpay"]) if r["top2"] in r["qs"] else 0
                n += 1; hit += g > 0; be += g >= total; fbe += f >= total; S += total; G += g; F += f
                b = cov if s["cover"] else unc; b[0] += 1; b[1] += g > 0; b[2] += g >= total
            print("%s 총 %5d원 %d경주 적중 %.1f%% · 본전이상 정액 %.1f → 나눔 %.1f%% · 환수 %.1f → %.1f | 본전 가능 경주 %d(적중 중 본전 %.0f%%) · 불가 경주 %d(적중 중 본전 %.0f%%)"
                  % (nm, total, n, 100*hit/n, 100*fbe/n, 100*be/n, 100*F/S, 100*G/S, cov[0], 100*cov[2]/max(1, cov[1]), unc[0], 100*unc[2]/max(1, unc[1])))


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    _test() if sys.argv[1:] in ([], ["test"]) else _replay(sys.argv[2])
