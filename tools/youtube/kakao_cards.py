# -*- coding: utf-8 -*-
"""회원이 실제로 받은 카톡 원문으로 공개용 카드를 만든다(2027-01-01 대표 「우리 카톡 내용 공개부터 적중한 내역들 다 보여주자고」).

사용  python tools/youtube/kakao_cards.py 2026_12_15 "미즈사와 2경주"     경주 하나
      python tools/youtube/kakao_cards.py 2026_12_15                      그날 가장 크게 맞은 경주 하나 + 가장 아까운 빗나간 경주 하나
출력  <운영 폴더>/youtube_out/kakao_cards/<날짜>_<경주>.png (1080x1350)

원칙
 · 끝난 경주만 만든다. 공식 착순과 공식 확정 배당이 없으면 만들지 않는다
 · 카톡 글은 고치지 않는다. 링크와 금액 안내 줄만 빼고, 뺐다는 말을 카드에 적는다
 · 5분 전 카톡 뒤에 명단이 바뀌었으면 몇 번 바뀌었는지 함께 적는다
 · 채점은 발주 시각까지 회원이 받은 두 마리(복승) 조합만 본다. 빗나간 경주도 같은 틀로 만든다
 · 회수율과 금액은 싣지 않는다
"""
import html, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FOOT = "정보·데이터 관찰용 | 베팅 권유 아님 | 19세 미만 시청 금지"
ROOM, BLK, RED = "#B4C8D8", "#111111", "#E0241B"
E = lambda s: html.escape(str(s))
HAN = {"小松島": "고마쓰시마", "大宮": "오미야"}

BASE = """
@font-face{font-family:BH;src:url('%(f)s/BlackHanSans-Regular.ttf')}
@font-face{font-family:PX;font-weight:500;src:url('%(f)s/IBMPlexSansKR-Medium.ttf')}
@font-face{font-family:PX;font-weight:700;src:url('%(f)s/IBMPlexSansKR-Bold.ttf')}
*{box-sizing:border-box;margin:0;padding:0}html,body{width:%%dpx;height:%%dpx;overflow:hidden}
body{font:500 30px/1.45 PX,'Malgun Gothic','Noto Color Emoji',sans-serif;color:#111;word-break:keep-all;position:relative}
h1{font:400 90px/1.1 BH,PX;letter-spacing:-.01em;white-space:pre-line}
.bub{position:relative;background:#fff;border-radius:30px}
.bub:before{content:'';position:absolute;left:-26px;top:26px;border:20px solid transparent;border-right-color:#fff;border-left-width:8px;border-top-width:6px}
.stamp{font:400 60px/1 BH,PX;color:%(r)s;border:8px solid %(r)s;border-radius:14px;padding:16px 24px 12px;display:inline-block;transform:rotate(-7deg);background:#fff;white-space:nowrap}
.stamp.no{color:#111;border-color:#111}
""" % {"f": "file:///" + os.path.join(HERE, "fonts").replace("\\", "/").lstrip("/"), "r": RED}


def page(w, h, css, body):
    return "<!doctype html><meta charset=utf-8><style>%s%s</style>%s" % (BASE % (w, h), css, body)


def clean(text):
    """카톡 원문 → (보여 줄 줄 목록, 뺀 줄이 있는가). 링크 줄과 금액 안내 묶음, 낱말 풀이만 뺀다."""
    out, cut, money = [], False, False
    for l in text.split("\n"):
        s = l.strip()
        if s.startswith("💰"):
            money = cut = True
            continue
        if money:
            if s and not s.startswith("━"):
                continue
            money = False
        if "http" in s or s.startswith("※") or s.startswith("🔁 마감 전에 바뀌면"):
            cut = True
            continue
        if not s and out and not out[-1]:
            continue
        out.append(s)
    while out and not out[-1]:
        out.pop()
    return out[1:] if out and out[0].startswith("[적중왕]") else out, cut


def ampm(hms):
    h, m = int(hms[:2]), hms[3:5]
    return "%s %d:%s" % ("오전" if h < 12 else "오후", h if h <= 12 else h - 12, m)


def is_hit(c):
    return sorted(c["order"][:2]) in [sorted(p) for p in c["picks"]]


def rk_name(c):
    v, n = c["rk"].split(" ", 1)
    return "%s %s" % (HAN.get(v, v), n)


def mark(line, combo):
    """맞은 조합만 빨갛게 칠한다."""
    s = E(line)
    return re.sub(r"(?<![\d+])(%s(?![\d+])\s*(?:[\d.]+배)?)" % re.escape(combo), r"<mark>\1</mark>", s) if combo else s


def in_first(c):
    """맞은 조합이 5분 전 카톡의 사는 줄에 그대로 있었는가(「참고」 줄은 세지 않는다)."""
    k = "+".join(str(x) for x in sorted(c["order"][:2]))
    return any(re.search(r"(?<![\d+])%s(?![\d+])" % re.escape(k), l) for l in clean(c["text"])[0] if "참고" not in l)


def bubble(c, size=28):
    k = "+".join(str(x) for x in sorted(c["order"][:2])) if is_hit(c) else None
    lines, cut = clean(c["text"])
    return "".join("<p%s>%s</p>" % ("" if l else " class=gap", mark(l, k if "참고" not in l else None) or "") for l in lines), cut


def changes(c):
    n = len(c["later"])
    return "이 카톡 뒤 마감 전까지 명단이 %d번 바뀌었고, 바뀔 때마다 다시 보냈습니다." % n if n else "이 카톡 뒤로 명단은 바뀌지 않았습니다."


def card(c):
    hit = is_hit(c)
    y, m, d = (int(x) for x in c["ymd"].split("_"))
    body, cut = bubble(c)
    hh, mm = int(c["sent"][:2]), int(c["sent"][3:5])
    L = clean(c["text"])[0]
    n = len(L)
    vis = sum((1 + (len(l) > 38)) if l else .5 for l in L)                     # 긴 줄은 두 줄로 접힌다
    fs = min(29 if n <= 15 else 27 if n <= 18 else 24, int((615 if hit else 575) / (vis * 1.44)))      # 아래 결과 칸에 가려지지 않게
    css = """body{background:%s;padding:54px 60px 0}.top{display:flex;justify-content:space-between;font-weight:700;font-size:30px;margin-bottom:22px}
h1{font-size:82px;margin-bottom:30px}.row{display:flex;align-items:flex-end;gap:16px;margin-left:22px}.bub{padding:26px 32px;font-size:%dpx;line-height:1.44;width:790px}
.bub .gap{height:14px}.who{font-weight:700;font-size:26px;margin:0 0 8px 24px}.t{font-size:24px;white-space:nowrap}
mark{background:%s;color:#fff;border-radius:8px;padding:2px 10px;font-weight:700;white-space:nowrap}
.res{position:absolute;left:0;right:0;bottom:0;background:#111;color:#fff;padding:30px 60px 26px;min-height:292px}
.res .a{display:flex;align-items:center;justify-content:space-between;gap:20px}.res .o{font:400 76px/1.05 BH;white-space:nowrap}.res .l{font-size:28px;font-weight:700;opacity:.85}
.stamp{font-size:66px}.sm{font-size:23px;line-height:1.42;opacity:.85;margin-top:14px}
""" % (ROOM if hit else "#D9D9D6", fs, RED)
    note = changes(c) + ("\n링크와 금액 안내 줄은 뺐습니다." if cut else "")
    st = "<span class=stamp>%.1f배 적중</span>" % c["pay"] if hit else "<span class='stamp no'>빗나감</span>"
    b = ("<div class=top><span>%d월 %d일 %s</span><span>발주 %s</span></div><h1>%s</h1><div class=who>적중왕</div>"
         "<div class=row><div class=bub>%s</div><span class=t>%s</span></div>"
         "<div class=res><div class=a><div><p class=l>%s 공식 결과</p><p class=o>%s</p></div>%s</div><p class=sm>%s%s<br>%s</p></div>"
         % (m, d, E(rk_name(c)), ampm(c["post"]),
            E("%d시 %d분,\n%s" % (hh if hh <= 12 else hh - 12, mm, "이렇게 보냈습니다" if hit else "이건 빗나갔습니다")),
            body, ampm(c["sent"]), E(rk_name(c)), " - ".join(str(x) for x in c["order"]), st,
            "" if hit else "1·2착 조합 %s (%.1f배)은 카톡에 없었습니다. " % ("+".join(str(x) for x in sorted(c["order"][:2])), c["pay"]), E(note).replace("\n", "<br>"), FOOT))
    return page(1080, 1350, css, b)


# ── 운영 자료 모으기 ──────────────────────────────────────────────────────────
def collect(ymd, rk):
    """→ 카드 자료 dict. 결과·공식 배당·5분 전 카톡 중 하나라도 없으면 None."""
    import live_board as LB
    import gzip
    al = LB._read_json(os.path.join(LB.ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
    if al.get("category") in ("korea", "japan_central"):
        return None                                   # 한국은 저장값이 공식과 다른 날이 있다 — 공식 확인 도구가 붙기 전에는 만들지 않는다
    e = LB._member_eval(rk, ymd, "c" if al.get("sport") == "cycle" else "h")
    if not e or not all(e["order"]) or not e["resPay"] or e["src"] != "member":
        return None
    od = os.path.join(LB.ODDS_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))
    o = LB._read_json(od) or (json.load(gzip.open(od + ".gz", "rt", encoding="utf-8")) if os.path.exists(od + ".gz") else {})
    post = o.get("deadline_epoch")
    if not post or post > time.time():
        return None
    ms = [x for x in LB._read_json(os.path.join(LB.KAKAO_DIR, ymd.replace("_", "") + ".json")) or []
          if x.get("raceKey") == rk and x.get("kakaoOk") is not False and x.get("sentEpoch") and x["sentEpoch"] < post]
    ms.sort(key=lambda x: x["sentEpoch"])
    first = next((x for x in ms if x.get("phase") == "T-5"), None)
    if not first:
        return None
    hms = lambda t: time.strftime("%H:%M:%S", time.localtime(t))
    return {"ymd": ymd, "rk": rk, "order": [int(x) for x in e["order"]], "pay": e["resPay"], "post": hms(post), "sent": hms(first["sentEpoch"]),
            "gap": round(post - first["sentEpoch"]), "text": first["text"],
            "picks": [sorted(int(x) for x in p) for p in (LB._member_set(rk, ymd, until=post) or {}).get("q") or []],
            "later": [{"at": hms(x["sentEpoch"]), "text": x["text"]} for x in ms if x["sentEpoch"] > first["sentEpoch"]]}


def choose(ymd):
    """그날 카드로 만들 경주 — 5분 전 카톡에 그대로 있던 가장 큰 적중 하나와, 가장 배당이 컸던 빗나간 경주 가운데 한 마리는 짚은 경주 하나."""
    import live_board as LB
    rks = sorted({x.get("raceKey") for x in LB._read_json(os.path.join(LB.KAKAO_DIR, ymd.replace("_", "") + ".json")) or [] if x.get("raceKey")})
    C = [c for c in (collect(ymd, rk) for rk in rks) if c and c["picks"]]
    hit = max((c for c in C if is_hit(c) and in_first(c)), key=lambda c: c["pay"], default=None)
    near = [c for c in C if not is_hit(c) and {x for p in c["picks"] for x in p} & set(c["order"][:2])]
    both = [c for c in near if set(c["order"][:2]) <= {x for p in c["picks"] for x in p}]
    return [c for c in (hit, max(both or near, key=lambda c: c["pay"], default=None)) if c]


def shoot(src, png, w, h, scale=1):
    """html → png. 크롬은 launch_kit 과 같은 방법으로 찾고, 클라우드에서는 KAKAO_CHROME 으로 지정한다."""
    exe = os.environ.get("KAKAO_CHROME")
    if not exe:
        import money_flow as MF
        exe = MF._browser()
    if not exe:
        raise SystemExit("크롬을 찾지 못했습니다")
    t = tempfile.mkdtemp(prefix="kakao_card_")
    try:
        p = os.path.join(t, "a.html")
        with open(p, "w", encoding="utf-8") as f:
            f.write(src)
        os.makedirs(os.path.dirname(os.path.abspath(png)), exist_ok=True)
        subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        "--user-data-dir=" + os.path.join(t, "u"), "--force-device-scale-factor=%s" % scale, "--window-size=%d,%d" % (w, h),
                        "--virtual-time-budget=4000", "--screenshot=" + os.path.abspath(png), "file:///" + p.replace("\\", "/").lstrip("/")],
                       check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        shutil.rmtree(t, ignore_errors=True)
    return png


def main(a):
    if not a:
        raise SystemExit(__doc__)
    import live_board as LB
    C = [collect(a[0], a[1])] if len(a) > 1 else choose(a[0])
    if not C or not C[0]:
        raise SystemExit("만들 수 있는 경주가 없습니다(끝나지 않았거나 공식 배당 또는 5분 전 카톡이 없습니다)")
    for c in C:
        print(shoot(card(c), os.path.join(LB.BASE, "youtube_out", "kakao_cards", "%s_%s.png" % (c["ymd"], c["rk"].replace(" ", "_"))), 1080, 1350))


if __name__ == "__main__":
    main(sys.argv[1:])
