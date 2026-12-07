# -*- coding: utf-8 -*-
"""오늘의 장부 — 세로 카드 1080×1920(쇼츠·커뮤니티 게시용).

대표 2026-12-07 「회원들이 많이 보고 계속 찾아올 수 있는 콘텐츠 · 돈은 그 이후」
⇒ 매일 같은 시간 같은 모양으로 올라오는 「하루 장부」. 적중만 모으지 않고 **그날 경주 전부**(빗나감 포함)를 칩으로 깐다.
   국내 경마 유튜브 중 분모를 공개하는 곳이 0곳이라는 조사 결과(reports/유튜브 채널 조사 종합)의 「우리 자리」.

채점은 방송 화면(live_board._member_eval)과 **같은 함수**를 쓴다 — 방송 카드와 장부 숫자가 어긋나지 않게.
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
    return {"n": len(rows), "hit": len(hit), "wide": len(wide), "top": pays[:3],
            "pend": sum(1 for e in hit if not e.get("pay"))}


def _chip(e):
    name = "%s %s" % (html.escape(e["venue"]), e["no"])
    if e["hit"]:
        combo = e.get("qHit") or e.get("tHit")
        pay = ("%.1f" % e["pay"]) if e.get("pay") else "집계중"
        cls = "big" if e.get("tier") == "big" else "hit"
        return '<div class="ch %s"><b>%s</b><i>✓%s <u>%s</u></i></div>' % (cls, name, combo, pay)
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
        cols = 6 if len(rs) > 48 else (5 if len(rs) > 30 else 4)
        secs.append(
            '<section><h2>%s <span>추천 %d경주</span></h2>'
            '<div class="big3"><div><em>%d</em><small>적중 / %d</small></div>'
            '<div><em>%d</em><small>포착(추천 두 말 3착 안)</small></div>'
            '<div><em>%d</em><small>빗나감</small></div></div>'
            '<p class="tp">최고 배당 · %s</p>'
            '<div class="grid c%d">%s</div></section>'
            % (KIND_NAME[k], s["n"], s["hit"], s["n"], s["wide"], s["n"] - s["hit"] - s["wide"], top, cols,
               "".join(_chip(e) for e in rs)))
    tot = len(rows)
    css = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:%dpx;height:%dpx;background:#0d1117;color:#e6edf3;font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;
 padding:44px 40px;display:flex;flex-direction:column;gap:20px;overflow:hidden}
header h1{font-size:64px;font-weight:800;letter-spacing:-1px}
header p{font-size:28px;color:#8b949e;margin-top:6px}
section{background:#161b22;border-radius:20px;padding:20px 22px;display:flex;flex-direction:column;gap:12px}
h2{font-size:38px}h2 span{font-size:26px;color:#8b949e;margin-left:12px;font-weight:400}
.big3{display:flex;gap:12px}.big3 div{flex:1;background:#0d1117;border-radius:14px;padding:8px 16px;display:flex;align-items:baseline;gap:10px}
.big3 em{font-style:normal;font-size:52px;font-weight:800;color:#3fb950}
.big3 div:nth-child(2) em{color:#58a6ff}.big3 div:nth-child(3) em{color:#8b949e}
.big3 small{font-size:22px;color:#8b949e}
.tp{font-size:25px;color:#e3b341}
.grid{display:grid;gap:6px}.grid.c4{grid-template-columns:repeat(4,1fr)}.grid.c5{grid-template-columns:repeat(5,1fr)}.grid.c6{grid-template-columns:repeat(6,1fr)}
.ch{border-radius:8px;padding:4px 8px;display:flex;flex-direction:column;line-height:1.18;background:#21262d;white-space:nowrap;overflow:hidden}
.ch b{font-size:20px;font-weight:600}.ch i{font-style:normal;font-size:20px}.ch u{text-decoration:none;font-size:17px;color:#8b949e}
.c4 .ch b,.c4 .ch i{font-size:24px}.c4 .ch u{font-size:20px}.c5 .ch b,.c5 .ch i{font-size:22px}.c5 .ch u{font-size:18px}
.ch.hit{background:#12361f}.ch.hit i{color:#3fb950}.ch.hit u{color:#7ee787}
.ch.big{background:#3b2a05;box-shadow:inset 0 0 0 3px #e3b341}.ch.big i,.ch.big u{color:#ffd33d}
.ch.wd{background:#0f2747}.ch.wd i{color:#58a6ff}
.ch.ms i{color:#6e7681}
footer{margin-top:auto;font-size:21px;color:#8b949e;line-height:1.45}
footer b{color:#e6edf3}
""" % (W, H)
    ch = (" · " + html.escape(channel)) if channel else ""
    return ("<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><style>%s</style></head><body>"
            "<header><h1>오늘의 장부 %s.%s.%s</h1><p>회원 추천 %d경주 — 맞힌 것도 빗나간 것도 전부%s</p></header>%s"
            "<footer><b>읽는 법</b> ✓ 추천 복승·삼복승 적중 · △ 포착 = 추천 두 말이 3착 안(적중 수에 안 섞음) · ✗ 빗나감<br>"
            "배당 = 주최 측 공식 확정만 · 집계중 = 착순 확정·배당 대기 · 추천 안 낸 경주는 제외 · 매일 같은 형식</footer>"
            "</body></html>") % (css, y, m, d, tot, ch, "".join(secs))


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
    for k in ("c", "h"):
        s = _sum([e for e in rows if e["kind"] == k])
        print("%s 추천 %d · 적중 %d · 포착 %d · 배당 집계 중 %d" % (KIND_NAME[k], s["n"], s["hit"], s["wide"], s["pend"]))
    print(png or "렌더 실패(크롬 없음)")


if __name__ == "__main__":
    main()
