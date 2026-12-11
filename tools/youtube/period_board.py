# -*- coding: utf-8 -*-
"""기간 성적표 — 회원이 받은 추천 ↔ 「같은 장수로 시장 최저를 샀다면」 (1080×1920 · 장부·방송·쇼츠용)

대표 2026-12-11 「진행해」(reports/쌓인 데이터로 할 수 있는 것 2026-12-08.md #4)
⇒ 적중만 모으는 곳과 다르게 **기간 전체 · 빗나감 포함 · 시장 기준선까지** 한 장에 낸다.

정의(원칙 26 — 표본·정제·구좌·명단)
  표본 : analysis_log 중 결과(1·2착)+공식 복승 배당(result.payouts.quinella)이 있는 경주 · 회원 추천이 있는 경주만
  정제 : 없음(원칙 29 — 화면 수치에 정제를 걸지 않는다)
  구좌 : 조합 1개 = 1장 = 100원
  명단 : 회원 카톡 수신분(T-5 + 즉시변경 추가·제외를 시각순으로 접은 것 · live_board._member_set)
         발송 기록이 없으면 판정 명단(displayedCombos) — 그 경주 수를 따로 적는다
  기준선: 같은 경주 · 회원이 받은 복승 장수만큼 **5분 전 배당판 최저 조합**(odds_history · 공식 출처만)
         ⚠ 5분 전 틱 = minutes_before 4~6 구간의 마지막 틱(≈ 4분 전) — 시장 쪽이 약간 유리하다
  배당 : analysis_log.result.payouts(결과표 공식) — race_results.payout_source 는 적중 표식이라 안 쓴다
사용:
  python tools/youtube/period_board.py [--from YYYY_MM_DD] [--to YYYY_MM_DD]   # 기본 어제까지 7일
  LIVE_BOARD_BASE=<운영 폴더>
출력: <BASE>/youtube_out/period/board_<from>_<to>.png (+ .html · .json)
"""
import os, sys, io, re, json, glob, gzip, html, argparse, statistics as st
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_board as LB      # noqa: E402
import money_flow as MF      # noqa: E402

W, H = 1080, 1920
KINDS = [("c", "경륜"), ("h", "지방경마"), ("j", "중앙경마"), ("k", "한국경마")]
OFFICIAL_SRC = {"oddspark", "netkeiba", "keirinjp", "keirin.jp", "keiba.go.jp", "keiba", "kra_api"}


def _jload(p):
    for q in (p, p + ".gz"):
        if os.path.exists(q):
            try:
                if q.endswith(".gz"):
                    return json.load(gzip.open(q, "rt", encoding="utf-8"))
                return json.load(io.open(q, encoding="utf-8"))
            except Exception:
                return None
    return None


def _kind(a):
    sp, cat = a.get("sport"), str(a.get("category") or "")
    if sp == "cycle":
        return "c"
    if "korea" in cat:
        return "k"
    if sp == "horse" and cat == "japan_local":
        return "h"
    if sp == "horse" and ("central" in cat or "jra" in cat):
        return "j"
    return None


def _qmap(q):
    m = {}
    try:
        it = q.items() if isinstance(q, dict) else [("+".join(map(str, e["combo"])), e["odds"]) for e in q]
        for k, v in it:
            ns = tuple(sorted(int(x) for x in str(k).replace("-", "+").split("+")))
            o = float(v)
            if o > 0 and len(ns) == 2:
                m[ns] = min(o, m.get(ns, o))
    except Exception:
        pass
    return m


def _t5(oh):
    best = None
    for s in (oh.get("archive_snapshots") or []) + (oh.get("snapshots") or []):
        if not isinstance(s, dict) or not s.get("quinella"):
            continue
        if s.get("odds_suspect") or s.get("baseline_reset") or s.get("next_race_blocked"):
            continue
        src = str(s.get("source") or s.get("src") or "")
        if src and src not in OFFICIAL_SRC:
            continue
        mb = s.get("minutes_before")
        if isinstance(mb, (int, float)) and 4 <= mb <= 6:
            best = s
    return best


def _pay(v):
    try:
        v = float(v)
        return v if v > 0 else None
    except Exception:
        return None


def collect(d_from, d_to):
    rows, skip = [], {"결과없음": 0, "공식배당없음": 0, "추천없음": 0, "종목밖": 0}
    for f in sorted(glob.glob(os.path.join(LB.ALOG_DIR, "2026_*.json*"))):
        b = os.path.basename(f).replace(".gz", "")[:-5]
        ymd = b[:10]
        if not (d_from <= ymd <= d_to):
            continue
        a = _jload(f.replace(".gz", ""))
        if not a:
            continue
        k = _kind(a)
        if not k:
            skip["종목밖"] += 1
            continue
        res = a.get("result") or {}
        try:
            top2 = tuple(sorted((int(res["1st"]), int(res["2nd"]))))
        except Exception:
            skip["결과없음"] += 1
            continue
        top3 = None
        try:
            top3 = tuple(sorted((int(res["1st"]), int(res["2nd"]), int(res["3rd"]))))
        except Exception:
            pass
        pays = res.get("payouts") or {}
        qpay = _pay(pays.get("quinella"))
        if qpay is None:
            skip["공식배당없음"] += 1
            continue
        tpay = _pay(pays.get("trifecta") if k == "c" else (pays.get("trio") or (pays.get("trifecta") if k == "h" else None)))
        rk = b[11:].replace("_", " ")
        ms = LB._member_set(rk, ymd)
        src = "member"
        if ms is None:
            dc = ((a.get("corePicks") or {}).get("displayedCombos") or {})
            ms = {"q": LB._combos(dc.get("quinellas"), 2), "t": LB._combos(dc.get("trifectas"), 3)}
            src = "judge"
        qs = [tuple(sorted(c)) for c in ms["q"]]
        ts = [tuple(sorted(c)) for c in ms["t"]]
        if not qs and not ts:
            skip["추천없음"] += 1
            continue
        mk = None
        oh = _jload(os.path.join(LB.ODDS_DIR, b + ".json"))
        s5 = _t5(oh) if oh else None
        if s5 and qs:
            qm = _qmap(s5.get("quinella"))
            if len(qm) >= len(qs):
                mk = [c for c, _ in sorted(qm.items(), key=lambda x: x[1])[:len(qs)]]
        rows.append({"ymd": ymd, "rk": rk, "kind": k, "src": src, "top2": top2, "top3": top3,
                     "qpay": qpay, "tpay": tpay, "qs": qs, "ts": ts, "mk": mk})
    return rows, skip


def score(rows):
    out = {}
    for k, nm in KINDS:
        R = [r for r in rows if r["kind"] == k]
        if not R:
            continue
        qrets, trets, mrets = [], [], []
        hit_races = qhit_races = big = 0
        hit_pays = []
        for r in R:
            q_ok = r["top2"] in r["qs"]
            t_ok = bool(r["top3"] and r["top3"] in r["ts"])
            hit_races += (q_ok or t_ok)
            qhit_races += q_ok
            for c in r["qs"]:
                qrets.append(r["qpay"] if c == r["top2"] else 0.0)
            for c in r["ts"]:
                trets.append((r["tpay"] or 0.0) if (r["top3"] and c == r["top3"]) else 0.0)
            if q_ok:
                hit_pays.append(r["qpay"])
                big += r["qpay"] >= 10
        M = [r for r in R if r["mk"]]
        m_hit = sum(1 for r in M if r["top2"] in r["mk"])
        mq_hit = sum(1 for r in M if r["top2"] in r["qs"])
        for r in M:
            for c in r["mk"]:
                mrets.append(r["qpay"] if c == r["top2"] else 0.0)
        mq = [x for r in M for x in [(r["qpay"] if c == r["top2"] else 0.0) for c in r["qs"]]]

        def rec(xs, drop=0):
            if not xs:
                return None
            # 큰 것 drop 건을 빼고 분모는 그대로(원칙 2 — 극단값 병기)
            return 100.0 * sum(sorted(xs, reverse=True)[drop:]) / len(xs)
        out[k] = {"name": nm, "n": len(R), "member": sum(1 for r in R if r["src"] == "member"),
                  "hit": hit_races, "qhit": qhit_races, "qtick": len(qrets), "qrec": rec(qrets), "qrec1": rec(qrets, 1),
                  "qrec3": rec(qrets, 3), "big": big, "med": (st.median(hit_pays) if hit_pays else None),
                  "best": max(hit_pays) if hit_pays else None,
                  "ttick": len(trets), "thit": sum(1 for x in trets if x > 0), "trec": rec(trets),
                  "mn": len(M), "mhit": m_hit, "mqhit": mq_hit, "mrec": rec(mrets), "mrec3": rec(mrets, 3),
                  "mqrec": rec(mq), "mqrec3": rec(mq, 3)}
    return out


def _f(v, fmt="%.0f%%"):
    return (fmt % v) if v is not None else "—"


def build_html(S, d_from, d_to, n_skip):
    cards = []
    for k, nm in KINDS[:2]:      # 화면엔 회원 카톡이 나가는 두 종목만(중앙은 관측 전용 · 한국은 배당 확정 미수집)
        s = S.get(k)
        if not s or s["n"] < 5:
            continue
        rate = 100.0 * s["hit"] / s["n"]
        mrate = (100.0 * s["mhit"] / s["mn"]) if s["mn"] else None
        qrate = (100.0 * s["mqhit"] / s["mn"]) if s["mn"] else None
        cards.append(
            '<div class="card"><div class="nm">%s</div>'
            '<div class="big">%d<span>/%d 경주</span></div><div class="sub">추천 경주 중 적중 %.0f%%</div>'
            '<div class="row"><b>복승</b> %d장 중 %d장 적중 · 적중 배당 중앙 %s · 10배+ %d건 · 최고 %s</div>'
            '<div class="row"><b>100원씩 샀다면</b> 회수 %s · 가장 큰 1건 빼면 %s</div>'
            '%s'
            '<div class="cmp"><div class="ch">복승만 · 같은 경주 같은 장수로 「시장 최저」를 샀다면 (%d경주)</div>'
            '<div class="cg"><div><i>우리 추천</i><em>%s</em><s>복승 적중 경주 · 회수 %s</s></div>'
            '<div><i>시장 최저</i><em>%s</em><s>복승 적중 경주 · 회수 %s</s></div></div></div></div>'
            % (nm, s["hit"], s["n"], rate, s["qtick"], s["qhit"],
               _f(s["med"], "%.1f배"), s["big"], _f(s["best"], "%.1f배"),
               _f(s["qrec"]), _f(s["qrec1"]),
               ('<div class="row"><b>삼복승</b> %d장 중 %d장 적중 · 회수 %s</div>' % (s["ttick"], s["thit"], _f(s["trec"]))) if s["ttick"] else "",
               s["mn"], _f(qrate), _f(s["mqrec"]), _f(mrate), _f(s["mrec"])))
    period = "%s ~ %s" % (d_from.replace("_", "."), d_to[5:].replace("_", "."))
    css = """
    *{box-sizing:border-box} html,body{margin:0;background:#0f1115;color:#f2f2f2;font-family:'Malgun Gothic',sans-serif}
    .wrap{width:1080px;height:1920px;padding:64px 56px 0;position:relative}
    h1{margin:0;text-align:center;font-size:76px;color:#f5c542;font-weight:800;letter-spacing:-2px}
    .per{text-align:center;color:#8b93a1;font-size:34px;margin:12px 0 34px}
    .card{background:#1b1f27;border:3px solid #2c3340;border-radius:26px;padding:26px 30px;margin-bottom:26px}
    .nm{font-size:42px;font-weight:800;color:#7aa2ff} .big{font-size:92px;font-weight:800;line-height:1.05}
    .big span{font-size:38px;color:#8b93a1;font-weight:400;margin-left:8px} .sub{font-size:28px;color:#aab2bf;margin-bottom:12px}
    .row{font-size:28px;color:#d6dbe3;margin:6px 0} .row b{color:#f5c542;font-weight:700;margin-right:8px}
    .cmp{margin-top:16px;border-top:2px solid #2c3340;padding-top:14px}
    .ch{font-size:25px;color:#8b93a1;margin-bottom:8px} .cg{display:flex;gap:18px}
    .cg div{flex:1;background:#141820;border-radius:16px;padding:12px 16px}
    .cg i{display:block;font-style:normal;font-size:26px;color:#aab2bf} .cg em{display:block;font-style:normal;font-size:56px;font-weight:800}
    .cg s{display:block;text-decoration:none;font-size:23px;color:#8b93a1}
    .foot{position:absolute;bottom:36px;left:40px;right:40px;text-align:center;color:#8b93a1;font-size:23px;line-height:1.55}
    """
    body = ('<div class="wrap"><h1>회원 추천 성적표</h1><div class="per">%s · 빗나간 경주까지 전부</div>%s'
            '<div class="foot">회원이 카톡으로 받은 조합 전부(발주 5분 전 + 막판 변경 반영) · 공식 확정 배당 · 한 장 100원<br>'
            '시장 최저 = 발주 약 5분 전 공식 배당판에서 가장 싼 조합을 같은 장수만큼<br>'
            '분석·기록 콘텐츠이며 베팅 권유가 아닙니다 · 과거 성적은 앞으로를 보장하지 않습니다</div></div>'
            % (period, "".join(cards)))
    return '<!doctype html><html><head><meta charset="utf-8"><style>%s</style></head><body>%s</body></html>' % (css, body)


def render_page(page, out_png):
    import subprocess, tempfile
    exe = MF._browser()
    d = tempfile.mkdtemp(prefix="ytp_")
    hp = os.path.join(d, "board.html")
    io.open(hp, "w", encoding="utf-8").write(page)
    if not exe:
        return None
    subprocess.run([exe, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                    "--user-data-dir=" + os.path.join(d, "prof"), "--force-device-scale-factor=1",
                    "--window-size=%d,%d" % (W, H), "--screenshot=" + os.path.abspath(out_png),
                    "file:///" + hp.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    return out_png if os.path.exists(out_png) else None


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="d_from")
    ap.add_argument("--to", dest="d_to")
    ap.add_argument("--no-png", action="store_true")
    a = ap.parse_args()
    d_to = a.d_to or (datetime.now() - timedelta(days=1)).strftime("%Y_%m_%d")
    d_from = a.d_from or (datetime.strptime(d_to, "%Y_%m_%d") - timedelta(days=6)).strftime("%Y_%m_%d")
    rows, skip = collect(d_from, d_to)
    S = score(rows)
    out_dir = os.path.join(LB.BASE, "youtube_out", "period")
    os.makedirs(out_dir, exist_ok=True)
    base = "board_%s_%s" % (d_from, d_to)
    io.open(os.path.join(out_dir, base + ".json"), "w", encoding="utf-8").write(
        json.dumps({"from": d_from, "to": d_to, "skip": skip, "score": S}, ensure_ascii=False, indent=1))
    print("기간 %s ~ %s · 제외 %s" % (d_from, d_to, skip))
    for k, s in S.items():
        print("%s 경주 %d(회원명단 %d) 적중 %d 복승 %d장 적중 %d 회수 %s 1뺀 %s 3뺀 %s 10배+ %d 중앙 %s | 삼복 %d장 %d적중 회수 %s"
              % (s["name"], s["n"], s["member"], s["hit"], s["qtick"], s["qhit"], _f(s["qrec"], "%.1f"), _f(s["qrec1"], "%.1f"),
                 _f(s["qrec3"], "%.1f"), s["big"], _f(s["med"], "%.1f"), s["ttick"], s["thit"], _f(s["trec"], "%.1f")))
        print("   기준선 %d경주: 우리 적중 %d 회수 %s 3뺀 %s ↔ 시장최저 적중 %d 회수 %s 3뺀 %s"
              % (s["mn"], s["mqhit"], _f(s["mqrec"], "%.1f"), _f(s["mqrec3"], "%.1f"), s["mhit"], _f(s["mrec"], "%.1f"), _f(s["mrec3"], "%.1f")))
    if not a.no_png:
        page = build_html(S, d_from, d_to, skip)
        io.open(os.path.join(out_dir, base + ".html"), "w", encoding="utf-8").write(page)
        print(render_page(page, os.path.join(out_dir, base + ".png")) or os.path.join(out_dir, base + ".html"))


if __name__ == "__main__":
    main()
