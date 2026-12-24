# -*- coding: utf-8 -*-
"""경륜 「말 집중급락」 그림자 기록 채점 (2026-12-24 · 읽기 전용).

입력  logs/conc_drop/<YYYYMMDD>.jsonl — app._conc_drop_shadow 가 대상 말이 바뀔 때마다 적은 줄
      경주마다 **발주 전(left>0) 마지막 줄**을 최종 상태로 쓴다(원칙 27). 그 줄이 pick=None 이면 발동 아님.
결과  data/analysis_log/<날짜>_<경주>.json 의 result(1st·2nd·3rd) · result.payouts(확정 · 정제 없음)
대조  같은 날 같은 시장순위 말의 3착내 비율(기록에 시장순위가 있으므로 analysis_log 전 경주로 기대치를 못 낸다 →
      소급 기대치 26.4% 를 함께 적는다) · 조합은 X+시장1·2위 복승(구좌=조합1)
판정  30일 뒤 · 말 3착내 우위 + 복승 3제외 · 🔴 경륜 3제외는 8,000구좌 미만 판정 불가(9/22 규칙) — 문턱은 안 옮긴다

사용  python tools/measure_conc_drop_shadow.py [시작YYYYMMDD] [끝YYYYMMDD]
"""
import glob
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _rk_file(day, rk):
    d = "%s_%s_%s" % (day[:4], day[4:6], day[6:])
    return os.path.join(ROOT, "data", "analysis_log", "%s_%s.json" % (d, str(rk).replace(" ", "_")))


def _q_pay(res, combo):
    p = (res.get("payouts") or {}).get("quinella")
    a, b = sorted(int(x) for x in combo)
    if isinstance(p, dict):
        for k, v in p.items():
            try:
                if sorted(int(x) for x in str(k).replace("-", "+").split("+")) == [a, b]:
                    return float(v)
            except (TypeError, ValueError):
                pass
        return None
    try:
        top2 = sorted([int(res["1st"]), int(res["2nd"])])
        return float(p) if p and top2 == [a, b] else None
    except (TypeError, ValueError, KeyError):
        return None


def main(lo="00000000", hi="99999999"):
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "logs", "conc_drop", "*.jsonl"))):
        day = os.path.basename(f)[:8]
        if not (lo <= day <= hi):
            continue
        last = {}
        for ln in io.open(f, encoding="utf-8"):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("left") is not None and r["left"] <= 0:
                continue                      # 발주 뒤 줄은 버린다
            last[r["rk"]] = r
        for rk, r in last.items():
            if not r.get("pick"):
                continue
            try:
                d = json.load(io.open(_rk_file(day, rk), encoding="utf-8"))
                res = d.get("result") or {}
                top = [int(res["1st"]), int(res["2nd"]), int(res["3rd"])]
            except Exception:
                rows.append((day, rk, r["pick"], None, None))
                continue
            rows.append((day, rk, r["pick"], top, res))
    graded = [x for x in rows if x[3]]
    print("발동 경주 %d · 결과 있음 %d" % (len(rows), len(graded)))
    if not graded:
        return
    h3 = sum(1 for _, _, p, top, _ in graded if p["no"] in top)
    print("말 3착내 %d/%d = %.1f%%  (소급 기대 같은 시장순위 26.4%%)" % (h3, len(graded), 100.0 * h3 / len(graded)))
    pays = []
    for day, rk, p, top, res in graded:
        for pr in p.get("pairs") or []:
            pays.append((day, rk, pr["combo"], _q_pay(res, pr["combo"]) or 0.0))
    n = len(pays)
    hit = [x for x in pays if x[3] > 0]
    tot = sum(x[3] for x in pays)
    srt = sorted((x[3] for x in hit), reverse=True)
    ex3 = tot - sum(srt[:3])
    print("복승 X+시장1·2위 %d구좌 적중 %d 회수 %.1f%% 3제외 %.1f%%  (⚠ 정제 없음 · 경륜 8,000구좌 미만 판정 불가)"
          % (n, len(hit), 100.0 * tot / n, 100.0 * ex3 / n))
    for x in sorted(hit, key=lambda x: -x[3])[:5]:
        print("  적중", x[0], x[1], "+".join(map(str, x[2])), x[3])


if __name__ == "__main__":
    main(*(sys.argv[1:3]))
