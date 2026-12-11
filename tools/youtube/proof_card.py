"""「5분 전에 보냈습니다」 적중 증명 카드 — 경주 하나를 세로(1080×1920) 그림으로.

읽기 전용 도구다. 서버·추천 경로·카톡 발송을 건드리지 않는다.
보여 주는 것(전부 발주 전에 기록된 값 · 원칙 27):
  ① 회원에게 실제로 나간 첫 카톡(T-5)의 복승 장수·배당 — data/kakao_sent/<YYYYMMDD>.json
  ② 그 원문의 지문(sha256)을 공개 증거 저장소에 남긴 시각 — youtube_out/proof_repo/<날짜>/commits.txt
  ③ 그 뒤 나간 변경 통보(있으면 숨기지 않는다)
  ④ 정답 조합 배당 흐름 — 한 소스만 · 발주 30초 전까지(money_flow.load_race 재사용)
  ⑤ 결과 — analysis_log 확정값, 없으면 keiba.go.jp 성적표(지방경마만 · 요청 1회)

사용
  python tools/youtube/proof_card.py 2026_12_11 소노다 8
옵션  --root <운영 폴더>(기본 Desktop\\경마분석서버) · --out <출력 폴더>(기본 <root>\\youtube_out\\proof_card)
      --note "<맨 아래 한 줄>"(정직 표기 · 예: 화면 신호가 카톡 뒤에 떴다)

🔴 콘텐츠 원칙(2026-11-22 · 12-06 대표 결정)
  · 사설 배당판 이름·링크·「사세요」·수익 보장 문구를 넣지 않는다(카톡 원문의 배당판 링크 줄은 뺀다).
  · 변경 통보·빗나간 장수를 숨기지 않는다 — 「4장 중 1장」처럼 분모를 쓴다(원칙 26).
  · 한 경주 카드다. 「항상 맞는다」로 읽히지 않게 맨 아래에 그날 장부를 가리킨다.
"""
import argparse, html, io, json, math, os, re, sys, time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import money_flow as MF          # _load · load_race · horse_line · 색·글꼴
import weekly_board as WB        # _keiba_result · render_page

W, H = 1080, 1920
C_BG, C_FG, C_DIM, C_GRID = MF.C_BG, MF.C_FG, MF.C_DIM, MF.C_GRID
C_GOLD, C_RED, C_GREEN, C_BOX = MF.C_GOLD, MF.C_RED, "#3ddc84", "#181c24"
PAIR_RE = re.compile(r"(\d{1,2})\+(\d{1,2})\s+([\d.]+)배")


def _pair(a, b):
    return tuple(sorted((int(a), int(b))))


def kakao_rows(root, date, rk):
    p = os.path.join(root, "data", "kakao_sent", date.replace("_", "") + ".json")
    rows = MF._load(p) or []
    return [x for x in rows if x.get("raceKey") == rk]


def first_pick(rows):
    """첫 추천 카톡(T-5 우선 · 없으면 가장 이른 T-*) → (row, 복승 [(쌍, 배당)], 참고 줄들)."""
    picks = [x for x in rows if str(x.get("phase") or "").startswith("T-")]
    if not picks:
        return None, [], []
    t5 = [x for x in picks if x.get("phase") == "T-5"]
    row = sorted(t5 or picks, key=lambda x: x.get("sentEpoch") or 0)[0]
    lines = (row.get("text") or "").split("\n")
    qs, extra, why, mode = [], [], [], None
    for ln in lines:
        s = ln.strip()
        if not s or "http" in s:
            continue
        if s.startswith("✅ 복승"):
            mode = "q"; continue
        if s.startswith("━"):
            mode = "why"; continue
        if s.startswith("※") or s.startswith("🔁") or s.startswith("📊"):
            mode = None; continue
        if mode == "q" and PAIR_RE.search(s) and not s.startswith("·") and not s.startswith("💥"):
            for a, b, o in PAIR_RE.findall(s):
                qs.append((_pair(a, b), float(o)))
            continue
        if mode == "q" and (s.startswith("·") or s.startswith("💥") or s.startswith("🎯")):
            extra.append(s.lstrip("· ").strip()); continue
        if mode == "q" and extra and PAIR_RE.search(s):
            extra[-1] = extra[-1] + "  " + s; continue
        if mode == "why":
            why.append(s)
    return row, qs, {"extra": extra, "why": why}


def changes(rows, after_epoch):
    out = []
    for x in sorted(rows, key=lambda r: r.get("sentEpoch") or 0):
        if (x.get("sentEpoch") or 0) <= after_epoch or str(x.get("phase") or "").startswith("T-"):
            continue
        txt = (x.get("text") or "").split("\n")
        body = " · ".join(t.strip() for t in txt[1:] if t.strip() and "http" not in t)
        add = [_pair(a, b) for seg in re.findall(r"복승 추가:([^|·\n]*)", x.get("text") or "")
               for a, b in re.findall(r"(\d{1,2})\+(\d{1,2})", seg)]
        rem = [_pair(a, b) for seg in re.findall(r"복승 제외:([^|·\n]*)", x.get("text") or "")
               for a, b in re.findall(r"(\d{1,2})\+(\d{1,2})", seg)]
        out.append({"at": (x.get("sentAt") or "")[-8:], "epoch": x.get("sentEpoch"), "text": body,
                    "add": add, "rem": rem})
    return out


def proof_line(root, date, rk, epoch):
    d = date.replace("_", "-")
    p = os.path.join(root, "youtube_out", "proof_repo", d, "commits.txt")
    if not os.path.exists(p):
        return None
    best = None
    for ln in io.open(p, encoding="utf-8"):
        f = ln.rstrip("\n").split("\t")
        if len(f) >= 4 and f[1] == rk and f[2] == "T-5":
            best = {"at": f[0][-8:], "hash": f[3]}
            break
    return best


def result_of(R, date, rk):
    if len(R["order"]) >= 2:
        return {"order": R["order"], "quinella": R["pay"], "src": "서버 확정"}
    r = WB._keiba_result(date, rk)
    if r and r.get("order"):
        r["src"] = "keiba.go.jp 성적표"
        return r
    return None


def _t(x, y, s, size, color=C_FG, weight="400", anchor="start"):
    return MF._t(x, y, s, size, color, weight, anchor)


def chart_svg(R, win, send_epoch, y0, y1):
    ticks = R["ticks"]
    dl = R["deadline"]
    s_win = [(t, q.get(win)) for t, _s, q, _w in ticks if q.get(win)]
    lines = {h: MF.horse_line(ticks, h) for h in win}
    if len(s_win) < 2:
        return "", None
    t_end = dl if dl else ticks[-1][0]
    t_beg = max(min(t for t, *_ in ticks), t_end - 15 * 60)
    s_win = [p for p in s_win if p[0] >= t_beg]
    for h in lines:
        lines[h] = [p for p in lines[h] if p[0] >= t_beg]
    vals = [v for _, v in s_win] + [v for h in lines for _, v in lines[h]]
    lo, hi = math.log(max(1.0, min(vals) * 0.85)), math.log(max(vals) * 1.2)
    x0, x1 = 120, 990
    span = max(60.0, t_end - t_beg)

    def X(t):
        return x0 + (t - t_beg) / span * (x1 - x0)

    def Y(v):
        return y1 - (math.log(v) - lo) / (hi - lo) * (y1 - y0) if hi > lo else (y0 + y1) / 2

    def path(series, color, width, dash=""):
        if len(series) < 2:
            return ""
        d = " ".join(("M" if i == 0 else "L") + "%.1f,%.1f" % (X(t), Y(v)) for i, (t, v) in enumerate(series))
        return '<path d="%s" fill="none" stroke="%s" stroke-width="%d" %s/>' % (
            d, color, width, ('stroke-dasharray="%s"' % dash) if dash else "")

    g = []
    for v in MF._nice_ticks(math.exp(lo), math.exp(hi)):
        g.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="1"/>' % (x0, Y(v), x1, Y(v), C_GRID))
        g.append(_t(x0 - 12, Y(v) + 8, ("%g" % v) + "배", 22, C_DIM, anchor="end"))
    for m in (15, 10, 5, 2):
        t = t_end - m * 60
        if t >= t_beg:
            g.append(_t(X(t), y1 + 34, "%d분 전" % m, 22, C_DIM, anchor="middle"))
    g.append(_t(X(t_end), y1 + 34, "발주", 22, C_DIM, anchor="middle"))
    g.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="1"/>' % (X(t_end), y0, X(t_end), y1, C_DIM))
    if send_epoch and t_beg <= send_epoch <= t_end:
        xs = X(send_epoch)
        g.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="3" stroke-dasharray="10 8"/>'
                 % (xs, y0 - 10, xs, y1, C_GOLD))
        g.append(_t(xs, y0 - 22, "카톡 발송", 26, C_GOLD, "700", "middle"))
    a, b = win
    g.append(path(lines[a], "#6f87b8", 3, "6 6"))
    g.append(path(lines[b], "#b88f6f", 3, "6 6"))
    g.append(path(s_win, C_GREEN, 6))
    t_l, v_l = s_win[-1]
    g.append(_t(X(t_l) - 40, Y(v_l) + 46, "%.1f배" % v_l, 28, C_GREEN, "700", "end"))
    t_f, v_f = s_win[0]
    g.append(_t(X(t_f) + 8, Y(v_f) - 14, "%.1f배" % v_f, 26, C_GREEN, "400"))
    lg = y1 + 76
    g.append('<line x1="120" y1="%d" x2="170" y2="%d" stroke="%s" stroke-width="6"/>' % (lg - 8, lg - 8, C_GREEN))
    g.append(_t(182, lg, "%d+%d 복승" % win, 24, C_FG))
    mode = MF.horse_mode(R["ticks"], a)
    lbl = "단승" if mode == "win" else "가장 싼 복승"
    g.append('<line x1="420" y1="%d" x2="470" y2="%d" stroke="#6f87b8" stroke-width="3" stroke-dasharray="6 6"/>' % (lg - 8, lg - 8))
    g.append(_t(482, lg, "%d번 %s" % (a, lbl), 24, C_DIM))
    g.append('<line x1="700" y1="%d" x2="750" y2="%d" stroke="#b88f6f" stroke-width="3" stroke-dasharray="6 6"/>' % (lg - 8, lg - 8))
    g.append(_t(762, lg, "%d번 %s" % (b, lbl), 24, C_DIM))
    return "".join(g), (s_win[0][1], s_win[-1][1])


def build(root, date, venue, rno, note=None):
    rk = "%s %d경주" % (venue, int(rno))
    base = MF.race_base(date, venue, rno)
    R = MF.load_race(root, base)
    res = result_of(R, date, rk)
    if not res:
        raise SystemExit("결과가 아직 없다: %s" % rk)
    order = res["order"]
    win = _pair(order[0], order[1])
    rows = kakao_rows(root, date, rk)
    row, qs, ex = first_pick(rows)
    if not row:
        raise SystemExit("회원 카톡 기록이 없다: %s" % rk)
    send_ep = float(row.get("sentEpoch") or 0)
    dl = R["deadline"]
    chg = changes(rows, send_ep)
    held = [p for p, _ in qs]
    for c in chg:
        held = [p for p in held if p not in c["rem"]] + [p for p in c["add"] if p not in held]
    hit_first = win in [p for p, _ in qs]
    hit_final = win in held
    pf = proof_line(root, date, rk, send_ep)

    sv = []
    sv.append('<rect width="%d" height="%d" fill="%s"/>' % (W, H, C_BG))
    d = datetime.strptime(date, "%Y_%m_%d")
    post = time.strftime("%H:%M", time.localtime(dl)) if dl else "?"
    sv.append(_t(60, 92, "%d월 %d일 · %s %d경주 · 발주 %s" % (d.month, d.day, venue, int(rno), post), 34, C_DIM))
    sv.append(_t(60, 172, "5분 전에 보냈습니다", 76, C_FG, "800"))
    left = (dl - send_ep) if (dl and send_ep) else None
    sv.append(_t(60, 232, "회원 카톡 %s 발송 · 발주 %s 전" % ((row.get("sentAt") or "")[-8:-3], MF._fmt_sec(left)), 32, C_GOLD, "700"))

    # ① 카톡 원문(복승)
    y = 290
    box_h = 92 + 64 * len(qs) + (40 * min(2, len(ex["extra"])))
    sv.append('<rect x="40" y="%d" width="1000" height="%d" rx="22" fill="%s"/>' % (y, box_h, C_BOX))
    sv.append(_t(80, y + 60, "보낸 복승 %d장 (그때 배당)" % len(qs), 32, C_FG, "700"))
    yy = y + 124
    for p, o in qs:
        is_w = (p == win)
        if is_w:
            sv.append('<rect x="64" y="%d" width="952" height="56" rx="12" fill="#143a26"/>' % (yy - 42))
        sv.append(_t(100, yy, "%d + %d" % p, 40, C_GREEN if is_w else C_FG, "800" if is_w else "500"))
        sv.append(_t(360, yy, "%.1f배" % o, 36, C_GREEN if is_w else C_DIM, "700" if is_w else "400"))
        if is_w:
            sv.append(_t(990, yy, "← 1·2착", 34, C_GREEN, "800", "end"))
        yy += 64
    for e in ex["extra"][:2]:
        sv.append(_t(100, yy - 6, e[:44], 26, C_DIM))
        yy += 40
    y = y + box_h + 30

    # ② 지문
    if pf:
        sv.append(_t(60, y + 30, "🔒 보낸 순간 원문 지문 기록 %s · github.com/kwonceo/racing-proof" % pf["at"], 26, C_DIM))
        sv.append(_t(60, y + 66, "sha256 %s…" % pf["hash"][:24], 26, C_DIM))
        y += 96

    # ③ 변경 통보(숨기지 않는다)
    if chg:
        sv.append(_t(60, y + 36, "그 뒤 변경 알림 %d통" % len(chg), 30, C_FG, "700"))
        y += 50
        for c in chg[:3]:
            sv.append(_t(80, y + 34, "%s  %s" % (c["at"][:5], c["text"][:40]), 26, C_DIM))
            y += 42
        y += 10

    # ④ 배당 흐름
    cy0 = max(y + 90, 1010)
    cy1 = cy0 + 380
    sv.append(_t(60, cy0 - 50, "%d+%d 배당 흐름 (발주 30초 전까지)" % win, 32, C_FG, "700"))
    ch, fl = chart_svg(R, win, send_ep, cy0, cy1)
    sv.append(ch)

    # ⑤ 결과
    ry = cy1 + 130
    sv.append('<rect x="40" y="%d" width="1000" height="200" rx="22" fill="%s"/>' % (ry, "#143a26" if hit_final else C_BOX))
    o3 = ("-%d" % order[2]) if len(order) > 2 and order[2] else ""
    sv.append(_t(80, ry + 66, "결과 %d-%d%s" % (order[0], order[1], o3), 46, C_FG, "800"))
    pay = res.get("quinella")
    sv.append(_t(80, ry + 128, ("복승 %d+%d 확정 %.1f배" % (win[0], win[1], pay)) if pay else "복승 %d+%d" % win, 38, C_GREEN, "700"))
    n_hit = sum(1 for p in held if p == win)
    sv.append(_t(990, ry + 128, "%d장 중 %d장 적중" % (len(held), n_hit), 34, C_GOLD, "700", "end"))
    sv.append(_t(80, ry + 176, "결과 출처: %s" % res["src"], 22, C_DIM))

    # 맨 아래 — 정직 표기
    fy = ry + 250
    if note:
        sv.append(_t(60, fy, "※ " + note, 24, C_DIM)); fy += 36
    sv.append(_t(60, fy, "※ 한 경주 기록입니다. 빗나간 경주까지 그날 전체는 장부에서 공개합니다.", 24, C_DIM))
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s</svg>' % (W, H, W, H, "".join(sv))
    meta = {"rk": rk, "date": date, "sent": row.get("sentAt"), "secBefore": left, "quinellas": qs,
            "changes": [{"at": c["at"], "add": c["add"], "rem": c["rem"]} for c in chg], "held": held,
            "result": order, "pay": pay, "resultSrc": res["src"], "hitFirst": hit_first, "hitFinal": hit_final,
            "proof": pf, "flow": fl, "src": R["src"], "ticks": len(R["ticks"])}
    return svg, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date"); ap.add_argument("venue"); ap.add_argument("rno", type=int)
    ap.add_argument("--root", default=MF.DEF_ROOT)
    ap.add_argument("--out", default=None)
    ap.add_argument("--note", default=None)
    a = ap.parse_args()
    out = a.out or os.path.join(a.root, "youtube_out", "proof_card")
    os.makedirs(out, exist_ok=True)
    svg, meta = build(a.root, a.date, a.venue, a.rno, a.note)
    base = MF.race_base(a.date, a.venue, a.rno)
    page = ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;background:%s;}'
            'svg{display:block}</style></head><body>%s</body></html>' % (C_BG, svg))
    png = WB.render_page(page, os.path.join(out, base + ".png"))
    io.open(os.path.join(out, base + ".json"), "w", encoding="utf-8").write(json.dumps(meta, ensure_ascii=False, indent=1))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    print("PNG", png)


if __name__ == "__main__":
    main()
