# -*- coding: utf-8 -*-
"""오늘의 장부 — 세로 카드 1080×1920(쇼츠·커뮤니티 게시용).

대표 2026-12-07 「회원들이 많이 보고 계속 찾아올 수 있는 콘텐츠 · 돈은 그 이후」
⇒ 매일 같은 시간 같은 모양으로 올라오는 「하루 장부」. 적중만 모으지 않고 **그날 경주 전부**(빗나감 포함)를 칩으로 깐다.
   국내 경마 유튜브 중 분모를 공개하는 곳이 0곳이라는 조사 결과(reports/유튜브 채널 조사 종합)의 「우리 자리」.

채점은 방송 화면(live_board._member_eval)과 **같은 함수**를 쓴다 — 방송 카드와 장부 숫자가 어긋나지 않게.
  · 적중은 「수익 적중 / 본전권」으로 나눈다(대표 2026-12-25 · live_board._profit — 카톡에 금액이 있으면 그 금액대로)
  · 명단 = 회원 추천 판정 명단(displayedCombos) · 배당 = 공식 확정(payout_source=official)만 · 회수율은 싣지 않는다(대표 12/06)
사용:
  python tools/youtube/daily_ledger.py [YYYY_MM_DD]         # 기본 오늘
  LIVE_BOARD_BASE=<운영 폴더>  로 원본 폴더 코드를 운영 데이터에 돌린다
출력: <BASE>/youtube_out/daily/<YYYY_MM_DD>_ledger.png (+ .html)
"""
import os, sys, io, re, json, glob, time, html

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_board as LB      # noqa: E402
import money_flow as MF      # noqa: E402  (_browser)

W, H = 1080, 1920
KIND_NAME = {"c": "경륜", "h": "지방경마"}


def _kind_of(ymd, rk):
    d = LB._read_json(os.path.join(LB.ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
    sp, cat = d.get("sport"), d.get("category")
    if sp == "cycle":
        return "c"
    if sp == "horse" and cat == "japan_local":
        return "h"
    return None


def _post_of(ymd, rk):
    d = LB._read_json(os.path.join(LB.ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
    for k in ("postEpoch", "deadline_epoch", "postTime"):
        v = d.get(k)
        if isinstance(v, (int, float)) and v > 1e9:
            return float(v)
    return None


def collect(ymd):
    rows = []
    for p in sorted(glob.glob(os.path.join(LB.RES_DIR, ymd + "_*.json"))):
        rk = os.path.basename(p)[len(ymd) + 1:-5].replace("_", " ")
        kind = _kind_of(ymd, rk)
        if not kind:
            continue
        ev = LB._member_eval(rk, ymd, kind)
        if not ev or not ev.get("hasPicks"):
            continue      # 추천이 없던 경주는 장부에 안 싣는다(분모에서 빼는 이유를 카드에 적는다)
        ev = dict(ev)
        ev["post"] = _post_of(ymd, rk) or ev.get("confirmedAt") or 0
        rows.append(ev)
    rows.sort(key=lambda e: e["post"])
    return rows


def _sum(rows):
    hit = [e for e in rows if e["hit"]]
    wide = [e for e in rows if e.get("wHit")]
    pays = sorted([e for e in hit if e.get("pay")], key=lambda e: -e["pay"])
    return dict(LB._hit_split(rows), n=len(rows), hit=len(hit), wide=len(wide), top=pays[:3])


def _chip(e):
    name = "%s %s" % (html.escape(e["venue"]), e["no"])
    if e["hit"]:
        combo = e.get("qHit") or e.get("tHit")
        pay = ("%.1f" % e["pay"]) if e.get("pay") else "집계중"
        cls = "even" if e.get("profit") is False else ("big" if e.get("tier") == "big" else "hit")
        nt = len(e.get("q") or []) + len(e.get("t") or [])      # 회원이 받은 장수(복승+삼복승) — 「몇 장 중 1장」
        return '<div class="ch %s"><b>%s</b><i>✓%s <u>%s · 1/%d장</u></i></div>' % (cls, name, combo, pay, nt)
    if e.get("wHit"):
        return '<div class="ch wd"><b>%s</b><i>△%s <u>%s</u></i></div>' % (name, e["wHit"], e.get("wPos") or "")
    o = "-".join(str(x) for x in e.get("order") or [] if x)
    return '<div class="ch ms"><b>%s</b><i>✗ <u>%s</u></i></div>' % (name, o)


def build_html(ymd, rows, channel=""):
    y, m, d = ymd.split("_")
    secs = []
    for k in ("c", "h"):
        rs = [e for e in rows if e["kind"] == k]
        if not rs:
            continue
        s = _sum(rs)
        top = " · ".join("%s %s %.1f배" % (html.escape(e["venue"]), e["no"], e["pay"]) for e in s["top"]) or "공식 배당 집계 중"
        # 하루 100경주가 넘으면 7칸·작은 글씨 — 6칸이면 아래(지방경마 끝줄·읽는 법)가 카드 밖으로 잘렸다(12/23 138경주)
        cols = 7 if len(rows) > 100 else (6 if len(rs) > 30 else (5 if len(rs) > 20 else 4))
        secs.append(
            '<section><h2>%s <span>추천 %d경주</span></h2>'
            '<div class="big3"><div><em>%d</em><small>적중 / %d</small></div>'
            '<div class="pf"><em>%d</em><small>수익</small></div><div class="ev"><em>%d</em><small>본전권</small></div>'
            '<div><em>%d</em><small>포착</small></div>'
            '<div><em>%d</em><small>빗나감</small></div></div>'
            '<p class="tp">최고 배당 · %s%s</p>'
            '<div class="grid c%d">%s</div></section>'
            % (KIND_NAME[k], s["n"], s["hit"], s["n"], s["profit"], s["even"], s["wide"], s["n"] - s["hit"] - s["wide"],
               top, (" · 배당 집계 중 %d" % s["pend"]) if s["pend"] else "", cols,
               "".join(_chip(e) for e in rs)))
    tot = len(rows)
    tight = "body{padding:26px 32px;gap:12px}header h1{font-size:52px}header p{font-size:24px;margin-top:2px}section{padding:12px 18px;gap:8px}h2{font-size:32px}.big3 em{font-size:40px}.big3 div{padding:4px 12px}.tp{font-size:22px}footer{font-size:18px}" if tot > 100 else ""
    css = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:%dpx;height:%dpx;background:#0d1117;color:#e6edf3;font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;
 padding:44px 40px;display:flex;flex-direction:column;gap:20px;overflow:hidden}
header h1{font-size:64px;font-weight:800;letter-spacing:-1px}
header p{font-size:28px;color:#8b949e;margin-top:6px}
section{background:#161b22;border-radius:20px;padding:20px 22px;display:flex;flex-direction:column;gap:12px}
h2{font-size:38px}h2 span{font-size:26px;color:#8b949e;margin-left:12px;font-weight:400}
.big3{display:flex;gap:12px}.big3 div{flex:1 1 auto;background:#0d1117;border-radius:14px;padding:8px 12px;display:flex;align-items:baseline;gap:8px;white-space:nowrap}
.big3 em{font-style:normal;font-size:48px;font-weight:800;color:#e6edf3}
.big3 .pf em{color:#3fb950}.big3 .ev em{color:#d29922}
.big3 div:nth-child(4) em{color:#58a6ff}.big3 div:nth-child(5) em{color:#8b949e}
.big3 small{font-size:22px;color:#8b949e}
.tp{font-size:25px;color:#e3b341}
.grid{display:grid;gap:6px}.grid.c4{grid-template-columns:repeat(4,1fr)}.grid.c5{grid-template-columns:repeat(5,1fr)}.grid.c6{grid-template-columns:repeat(6,1fr)}
.ch{border-radius:8px;padding:4px 8px;display:flex;flex-direction:column;line-height:1.18;background:#21262d;white-space:nowrap;overflow:hidden}
.ch b{font-size:20px;font-weight:600}.ch i{font-style:normal;font-size:20px}.ch u{text-decoration:none;font-size:17px;color:#8b949e}
.c4 .ch b,.c4 .ch i{font-size:24px}.c4 .ch u{font-size:20px}.c5 .ch b,.c5 .ch i{font-size:22px}.c5 .ch u{font-size:18px}
.grid.c7{grid-template-columns:repeat(7,1fr);gap:4px}.c7 .ch{padding:2px 6px;line-height:1.12}
.c7 .ch b,.c7 .ch i{font-size:17px}.c7 .ch u{font-size:14px}
.ch.hit{background:#12361f}.ch.hit i{color:#3fb950}.ch.hit u{color:#7ee787}
.ch.even{background:#2b2411}.ch.even i{color:#d29922}.ch.even u{color:#c9a65a}
.ch.big{background:#3b2a05;box-shadow:inset 0 0 0 3px #e3b341}.ch.big i,.ch.big u{color:#ffd33d}
.ch.wd{background:#0f2747}.ch.wd i{color:#58a6ff}
.ch.ms i{color:#6e7681}
footer{margin-top:auto;font-size:21px;color:#8b949e;line-height:1.45}
footer b{color:#e6edf3}
""" % (W, H)
    ch = (" · " + html.escape(channel)) if channel else ""
    return ("<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><style>%s%s</style></head><body>"
            "<header><h1>오늘의 장부 %s.%s.%s</h1><p>회원 추천 %d경주 — 맞힌 것도 빗나간 것도 전부%s</p></header>%s"
            "<footer><b>읽는 법</b> ✓ 추천 복승·삼복승 적중(1/4장 = 받은 4장 중 1장) · <b>수익</b>(초록) = 산 돈 이상 돌아온 적중 · "
            "<b>본전권</b>(노랑) = 맞았지만 산 돈보다 적게 돌아옴<br>한 장씩 같은 금액 기준 · 카톡에 1만원 금액이 있던 경주는 그 금액대로 · △ 포착 = 추천 두 말이 3착 안(적중 수에 안 섞음) · ✗ 빗나감<br>"
            "배당 = 주최 측 공식 확정만 · 집계중 = 착순 확정·배당 대기 · 추천 안 낸 경주는 제외 · 매일 같은 형식</footer>"
            "</body></html>") % (css, tight, y, m, d, tot, ch, "".join(secs))


# ── 빗나감 복기 카드(대표 2026-12-08 「회원 입장 · 설명 없는 연패가 이탈 1순위」) ─────────────────
#   ✗·△ 경주마다 한 줄: 결과 · 우리 축이 몇 착 · 1착 말을 우리가 어떻게 봤나(뺀 말·요주의마·시장 몇 위)
#   🔴 저장값만(preview7 = 예상평 7줄과 같은 판단) · 사후 해석을 지어내지 않는다
def _pv7():
    os.environ.setdefault("PREVIEW_BASE", LB.BASE)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import preview7
    return preview7


def miss_line(ymd, e, P):
    base = "%s_%s" % (ymd, e["rk"].replace(" ", "_")) if e.get("rk") else None
    order = [int(x) for x in (e.get("order") or []) if str(x or "").isdigit()]
    if not base or len(order) < 3:
        return None
    r = P.build(base) or {}
    L = dict(r.get("lines") or [])
    ax, cut, watch = P._no(L.get("축")), P._no(L.get("뺀 말")), P._no(L.get("요주의마"))
    od = P.E._load(os.path.join(P.ROOT, "data", "odds_history", base + ".json"))
    mr = P.E._market_rank(P.E._qmap(P.E._last_pre_close(od) or {})) or {}
    bits = ["-".join(map(str, order))]
    if ax:
        bits.append("축 %d번 %s" % (ax, ("%d착" % (order.index(ax) + 1)) if ax in order else "착외"))
    # 축이 1착이면 2착 말을, 아니면 1착 말을 「우리가 어떻게 봤나」로 설명한다
    k, w = (2, order[1]) if order[0] == ax else (1, order[0])
    if w == cut:
        bits.append("%d착 %d번 = 우리가 뺀 말" % (k, w))
    elif w == watch:
        bits.append("%d착 %d번 = 요주의마로 짚은 말" % (k, w))
    else:
        bits.append("%d착 %d번%s" % (k, w, (" 시장 %d위" % mr[w]) if mr.get(w) else ""))
    if e.get("wHit"):
        bits.append("추천 %s 은 %s" % (e["wHit"], e.get("wPos") or ""))
    return bits


def build_miss_html(ymd, rows, channel=""):
    P = _pv7()
    y, m, d = ymd.split("_")
    secs = []
    for k in ("c", "h"):
        rs = [e for e in rows if e["kind"] == k and not e["hit"]]
        items = []
        for e in rs:
            b = miss_line(ymd, e, P)
            if not b:
                continue
            mark = "△" if e.get("wHit") else "✗"
            items.append('<li><b>%s %s %s</b> <span>%s</span></li>' % (
                mark, html.escape(e["venue"]), e["no"], html.escape(" · ".join(b))))
        if items:
            secs.append('<section><h2>%s <span>못 맞힌 %d경주</span></h2><ul>%s</ul></section>' % (KIND_NAME[k], len(items), "".join(items)))
    n = sum(1 for e in rows if not e["hit"])
    fs = 25 if n <= 30 else (21 if n <= 44 else 18)
    css = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:%dpx;height:%dpx;background:#0d1117;color:#e6edf3;font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;
 padding:44px 40px;display:flex;flex-direction:column;gap:18px;overflow:hidden}
header h1{font-size:60px;font-weight:800;letter-spacing:-1px}header p{font-size:27px;color:#8b949e;margin-top:6px}
section{background:#161b22;border-radius:20px;padding:18px 22px}
h2{font-size:34px;margin-bottom:8px}h2 span{font-size:24px;color:#8b949e;margin-left:12px;font-weight:400}
ul{list-style:none;display:flex;flex-direction:column;gap:5px}
li{font-size:%dpx;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
li b{font-weight:600;color:#e6edf3}li span{color:#8b949e}
footer{margin-top:auto;font-size:21px;color:#8b949e;line-height:1.45}
""" % (W, H, fs)
    ch = (" · " + html.escape(channel)) if channel else ""
    return ("<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><style>%s</style></head><body>"
            "<header><h1>빗나간 경주 복기 %s.%s.%s</h1><p>왜 못 맞혔나 — 경주 전 우리 판단 그대로%s</p></header>%s"
            "<footer>결과 1-2-3착 · 축 = 경주 전 우리 축 · 「뺀 말」·「요주의마」 = 경주 전 예상평 그대로 · 시장 n위 = 마감 전 배당 순위<br>"
            "△ = 추천 두 말이 3착 안(복승은 못 맞힘) · 매일 같은 형식</footer></body></html>") % (css, y, m, d, ch, "".join(secs))


def render(page, out_png):
    import subprocess, tempfile
    exe = MF._browser()
    if not exe:
        return None
    dd = tempfile.mkdtemp(prefix="ledger_")
    hp = os.path.join(dd, "ledger.html")
    io.open(hp, "w", encoding="utf-8").write(page)
    subprocess.run([exe, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                    "--user-data-dir=" + os.path.join(dd, "prof"), "--force-device-scale-factor=1",
                    "--window-size=%d,%d" % (W, H), "--screenshot=" + os.path.abspath(out_png),
                    "file:///" + hp.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    return out_png if os.path.exists(out_png) else None


def main():
    ymd = sys.argv[1] if len(sys.argv) > 1 else time.strftime("%Y_%m_%d")
    rows = collect(ymd)
    out_dir = os.path.join(LB.BASE, "youtube_out", "daily")
    os.makedirs(out_dir, exist_ok=True)
    page = build_html(ymd, rows, LB.CHANNEL)
    io.open(os.path.join(out_dir, ymd + "_ledger.html"), "w", encoding="utf-8").write(page)
    png = render(page, os.path.join(out_dir, ymd + "_ledger.png"))
    try:
        mp = build_miss_html(ymd, rows, LB.CHANNEL)
        io.open(os.path.join(out_dir, ymd + "_misses.html"), "w", encoding="utf-8").write(mp)
        print(render(mp, os.path.join(out_dir, ymd + "_misses.png")) or "복기 카드 렌더 실패")
    except Exception as ex:
        print("복기 카드 생략:", repr(ex)[:160])
    for k in ("c", "h"):
        s = _sum([e for e in rows if e["kind"] == k])
        print("%s 추천 %d · 적중 %d(수익 %d · 본전권 %d · 배당 집계 중 %d) · 포착 %d"
              % (KIND_NAME[k], s["n"], s["hit"], s["profit"], s["even"], s["pend"], s["wide"]))
    print(png or "렌더 실패(크롬 없음)")


if __name__ == "__main__":
    main()
