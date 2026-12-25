# -*- coding: utf-8 -*-
"""우리 장부를 코리아레이스 공식 평가(SMS 평가) 형식으로 다시 센다 — 현행 표기와 나란히.

대표 2026-12-25 「우리 장부를 공식 평가 기준으로 변경했을 때 어떻게 변동되는지 상세하게」
공식 평가 표 머리: 추천경주수 · 적중경주수 · 총마권수 · 베팅금액합 · 수득금액합 · 베팅환수(%)
  (reports/코리아레이스 전문가 적중 표기 조사 2026-12-25.md)

정의(원칙 26)
  표본 : period_board.collect 그대로 — analysis_log 결과(1·2착)+공식 복승 배당 보유 · 회원 추천 있는 경주
  정제 : 없음(원칙 29)
  구좌 : 조합 1개 = 마권 1장 = 100원 · 복승+삼복승 모두 마권으로 센다(공식 평가는 보낸 마권 전부)
  명단 : 회원 카톡 수신분(없으면 판정 명단 — 경주 수 따로)
  적중 : SMS식 = 한 장이라도 맞으면 · BEsT식 = 그 경주 수득 ≥ 베팅일 때만
  현행 : 방송·장부 「적중 n/m」(= SMS식과 같은 정의 · 본전권 포함) · 포착(와이드 · 적중 아님) · 장부 회수 = 복승만
사용: LIVE_BOARD_BASE=<운영> python tools/youtube/official_format.py [--from 2026_07_01] [--to 어제]
출력: <BASE>/youtube_out/period/official_<from>_<to>.json
"""
import os, sys, io, json, argparse, statistics as st
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import period_board as PB    # noqa: E402
import live_board as LB      # noqa: E402

# 공식 평가 2026 연간 누적 베팅환수(%) — 2026-12-25 화면에서 읽은 값(서울 탭 iframe 의 표 세 개 · 32·24·7명)
OFFICIAL_RETS = [103.16, 94.68, 91.97, 88.95, 87.72, 87.18, 83.19, 82.61, 81.76, 78.58, 77.87, 77.48, 77.39, 77.11, 76.18,
                 75.39, 75.37, 75.26, 74.94, 74.9, 74.86, 74.72, 73.37, 72.77, 69.69, 69.63, 69.22, 68.43, 68.2, 67.89,
                 66.95, 63.63, 105.53, 92.73, 85.89, 82.9, 81.28, 80.34, 79.95, 79.54, 77.09, 74.13, 74.03, 73.23, 73.16,
                 73.12, 72.58, 71.91, 71.64, 69.38, 67.05, 66.62, 64.55, 64.13, 60.83, 59.94, 92.83, 80.15, 65.83, 61.66,
                 58.12, 45.66, 41.8]


def race_calc(r):
    top3 = set(r["top3"]) if r["top3"] else None
    q_ok = r["top2"] in r["qs"]
    t_ok = bool(r["top3"] and r["top3"] in r["ts"])
    tick = len(r["qs"]) + len(r["ts"])
    pay = (r["qpay"] if q_ok else 0.0)
    t_unknown = False
    if t_ok:
        if r["tpay"]:
            pay += r["tpay"]
        else:
            t_unknown = True
    wide = (not (q_ok or t_ok)) and bool(top3) and any(set(c) <= top3 for c in r["qs"])
    return {"q_ok": q_ok, "t_ok": t_ok, "hit": q_ok or t_ok, "tick": tick, "qtick": len(r["qs"]),
            "pay": pay, "qpay_got": (r["qpay"] if q_ok else 0.0), "t_unknown": t_unknown, "wide": wide,
            "best": (q_ok or t_ok) and pay >= tick, "small": (q_ok or t_ok) and pay < tick}


def summarize(R):
    if not R:
        return None
    C = [race_calc(r) for r in R]
    n = len(R)
    tick = sum(c["tick"] for c in C)
    qtick = sum(c["qtick"] for c in C)
    pay = sum(c["pay"] for c in C)
    qpay = sum(c["qpay_got"] for c in C)
    race_pays = sorted((c["pay"] for c in C), reverse=True)
    qrets = sorted(((r["qpay"] if c == r["top2"] else 0.0) for r in R for c in r["qs"]), reverse=True)
    days = len({r["ymd"] for r in R})
    # 시장 최저 기준선(같은 장수 복승 · 5분 전) — 그 표본만
    M = [r for r in R if r["mk"]]
    mt = sum(len(r["mk"]) for r in M)
    mp = sum(r["qpay"] for r in M if r["top2"] in r["mk"])
    return {
        "races": n, "days": days, "member": sum(1 for r in R if r["src"] == "member"),
        # 공식 형식
        "hit_sms": sum(c["hit"] for c in C), "hit_best": sum(c["best"] for c in C),
        "tickets": tick, "bet": tick * 100, "payout": round(pay * 100), "ret": 100.0 * pay / tick if tick else None,
        "ret_x3": 100.0 * sum(race_pays[3:]) / tick if tick else None,
        "t_unknown": sum(c["t_unknown"] for c in C), "tickets_per_race": tick / n,
        # 현행 표기
        "cur_hit": sum(c["hit"] for c in C), "cur_small": sum(c["small"] for c in C), "cur_wide": sum(c["wide"] for c in C),
        "q_hit": sum(c["q_ok"] for c in C), "t_hit": sum(c["t_ok"] for c in C), "trio_tickets": tick - qtick,
        "q_tickets": qtick, "q_ret": 100.0 * qpay / qtick if qtick else None,
        "q_ret_x3": 100.0 * sum(qrets[3:]) / qtick if qtick else None,
        "mk_races": len(M), "mk_ret": 100.0 * mp / mt if mt else None,
        "mk_hit": sum(1 for r in M if r["top2"] in r["mk"]),
    }


def rank_in_official(ret):
    if ret is None:
        return None
    above = sum(1 for x in OFFICIAL_RETS if x > ret)
    return above + 1, len(OFFICIAL_RETS)


def periods(d_to):
    t = datetime.strptime(d_to, "%Y_%m_%d")
    f = lambda d: d.strftime("%Y_%m_%d")
    return [("주간(최근 7일)", f(t - timedelta(days=6)), d_to),
            ("월간(최근 1개월)", f(t - timedelta(days=29)), d_to),
            ("분기(최근 3개월)", f(t - timedelta(days=90)), d_to),
            ("연간(2026 전체)", "2026_01_01", d_to)]


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="d_from", default="2026_01_01")
    ap.add_argument("--to", dest="d_to")
    a = ap.parse_args()
    d_to = a.d_to or (datetime.now() - timedelta(days=1)).strftime("%Y_%m_%d")
    rows, skip = PB.collect(a.d_from, d_to)
    out = {"from": a.d_from, "to": d_to, "skip": skip, "periods": {}, "raceday": {}}
    for name, f, t in periods(d_to):
        sub = [r for r in rows if f <= r["ymd"] <= t]
        out["periods"][name] = {"from": f, "to": t,
                                "kinds": {nm: summarize([r for r in sub if r["kind"] == k]) for k, nm in PB.KINDS}}
    # 경주일 30일 · 10일(종목마다 그 종목이 열린 날 기준)
    for k, nm in PB.KINDS:
        ds = sorted({r["ymd"] for r in rows if r["kind"] == k})
        for nd in (30, 10):
            keep = set(ds[-nd:])
            out["raceday"]["%s 경주일%d일" % (nm, nd)] = summarize([r for r in rows if r["kind"] == k and r["ymd"] in keep])
    for name, P in out["periods"].items():
        for nm, s in P["kinds"].items():
            if s:
                s["official_rank"] = rank_in_official(s["ret"])
    od = os.path.join(LB.BASE, "youtube_out", "period")
    os.makedirs(od, exist_ok=True)
    p = os.path.join(od, "official_%s_%s.json" % (a.d_from, d_to))
    io.open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("저장", p, "· 제외", skip, "· 경주", len(rows))
    for name, P in out["periods"].items():
        print("==", name, P["from"], "~", P["to"])
        for nm, s in P["kinds"].items():
            if not s:
                continue
            print("  %s 추천 %d(회원 %d) · 적중 SMS %d(%.1f%%) BEsT %d(%.1f%%) · 마권 %d(경주당 %.1f · 삼복 %d) · 베팅 %s · 수득 %s · 환수 %.1f%% 3뺀 %.1f%% · 순위 %s"
                  % (nm, s["races"], s["member"], s["hit_sms"], 100 * s["hit_sms"] / s["races"], s["hit_best"],
                     100 * s["hit_best"] / s["races"], s["tickets"], s["tickets_per_race"], s["trio_tickets"],
                     format(s["bet"], ","), format(s["payout"], ","), s["ret"], s["ret_x3"], s["official_rank"]))
            print("     현행: 적중 %d/%d(본전권 %d 포함) · 포착 %d · 복승만 %d장 회수 %.1f%% 3뺀 %.1f%% · 시장최저 %s · 삼복 금액없는 적중 %d"
                  % (s["cur_hit"], s["races"], s["cur_small"], s["cur_wide"], s["q_tickets"], s["q_ret"] or 0,
                     s["q_ret_x3"] or 0, ("%.1f%%" % s["mk_ret"]) if s["mk_ret"] is not None else "—", s["t_unknown"]))
    for name, s in out["raceday"].items():
        if s:
            print("  [%s] 추천 %d 적중 %d BEsT %d 마권 %d 환수 %.1f%%" % (name, s["races"], s["hit_sms"], s["hit_best"], s["tickets"], s["ret"]))


if __name__ == "__main__":
    main()
