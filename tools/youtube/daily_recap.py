# -*- coding: utf-8 -*-
"""경주가 모두 끝난 뒤 그날의 복기 자료를 만든다(2027-01-01 대표 「매일 경주 복기와 적중경기수 등 회원들이 원하는 자료」).

사용  python tools/youtube/daily_recap.py [YYYY_MM_DD]    그날(생략하면 오늘) 자료. 아직 안 끝난 날은 지금까지의 초안
      python tools/youtube/daily_recap.py --auto          그날 경주가 다 끝났고 아직 안 만들었을 때만(broadcast_watch 가 5분마다 부른다)
      python tools/youtube/daily_recap.py --data 파일     collect() 가 남긴 자료.json 으로 그림만 다시
출력  <운영 폴더>/youtube_out/daily/<날짜>/ 1_결과.png · 2_오늘의경주.png · 3_놓친경주.png · 4_배당.png · 5_다시볼말.png · 글.txt · 자료.json

왜    2027-01-01 조사: 적중 수만 적은 자료는 거의 안 본다. 보는 것은 ① 경주 하나의 이야기 ② 그날 크게 터진 배당
      ③ 다음에 다시 볼 말 ④ 놓친 경주를 숨기지 않는 것. 그래서 표 한 장(옛 daily_ledger) 대신 이야기 다섯 장으로 나눴다.
원칙
 · 기록   발주 시각까지 남은 두 마리 조합만 센다. 맞은 경주와 빗나간 경주를 모두 싣고, 기록이 없던 경주는 세지 않고 따로 적는다
 · 말     「발주 전 메모」는 그때 화면에 실제로 띄운 문장(youtube_out/comments)만 쓴다. 결과를 보고 이유를 지어내지 않는다
 · 배당   주최 측 확정 배당만. 없으면 그 경주는 배당 자리에서 뺀다
 · 금지   회수율·금액·권유 문구는 싣지 않는다(live_board.BANNED 에 걸리면 만들기를 멈춘다)
 · 한국   우리 저장값이 마사회와 다른 날이 있었다(12/27 17경주 중 3경주) — result_chapters.py 의 공식 결과가 있을 때만 싣는다
"""
import collections, glob, gzip, html, io, json, os, re, shutil, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_board as LB          # noqa: E402
import waiting_content as WC     # noqa: E402

OUT = os.path.join(LB.BASE, "youtube_out", "daily")
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
W, H = 1080, 1350                # 유튜브 게시물 그림(4:5)
READY, GIVE_UP = 30 * 60, 120 * 60     # 마지막 발주 뒤 이만큼 지나고 결과가 다 오면 만든다 · 이 시간이 지나면 빠진 채로 만든다
UNDERDOG = 5                     # 「다음에 다시 볼 말」은 인기 이 순위부터
FOOT = "정보·데이터 관찰용 | 베팅 권유 아님 | 19세 미만 시청 금지"
KOREA = ("서울", "부산", "제주", "영천")
DAYS = "월화수목금토일"
HAN = {"小松島": "고마쓰시마", "大宮": "오미야"}        # 저장 이름이 한자로 남은 경륜장


# ── 자료 모으기 ───────────────────────────────────────────────────────────────
def _odds(name):
    """배당 기록 한 경주 — 며칠 지난 것은 서버가 .gz 로 줄여 둔다."""
    p = os.path.join(LB.ODDS_DIR, name)
    if os.path.exists(p):
        return LB._read_json(p) or {}
    try:
        with gzip.open(p + ".gz", "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _win_ok(w):
    """단승 배당이 맞나 — 1/배당 합이 단승다운 값인지 본다(12/24 소노다 1·5경주 마지막 기록에 모든 말이 52~57 인 다른 숫자가 들어와 인기 1·2위가 10위로 나왔다)."""
    return 1.0 <= sum(1 / float(v) for v in (w or {}).values() if WC._num(v)) <= 2.0


def _race(rk, ymd, kind, order, pay, q, post):
    """경주 하나 — order 는 공식 1~3착, q 는 발주 전 기록한 두 마리 조합(없으면 [])."""
    key = "%s_%s.json" % (ymd, rk.replace(" ", "_"))
    d = _odds(key)
    T = {s["t"]: s for k in ("archive_snapshots", "snapshots") for s in d.get(k) or []
         if s.get("src") in LB.SRC_ALLOW and s.get("t") and s.get("quinella") and (not post or s["t"] <= post + 30)}
    T = [T[t] for t in sorted(T)]
    win = next((s["win"] for s in reversed(T) if _win_ok(s.get("win"))), None)
    rank = WC._pop_rank(win, LB._support(T[-1]["quinella"]) if T else None)
    al = LB._read_json(os.path.join(LB.ALOG_DIR, key)) or {}
    name = {str(h.get("no")): h.get("name") for h in al.get("horses") or [] if h.get("name")}
    said = (LB._said(ymd).get(rk) or {}).get("rows") or {}
    top = sorted(order[:2])
    line = [[round(s["t"] - post), float(s["quinella"]["%d+%d" % tuple(top)])] for s in T
            if post and s["t"] >= post - 900 and WC._num(s["quinella"].get("%d+%d" % tuple(top)))]
    v, no = rk.rsplit(" ", 1)
    v = LB._venue_name(v)
    return {"rk": rk, "venue": HAN.get(v, v), "no": int(re.sub(r"\D", "", no)), "kind": kind, "post": post, "order": order, "pay": pay, "q": q,
            "state": ("hit" if top in q else "miss") if q else "none", "runners": len(rank),
            "pop": {str(n): rank.get(n) for n in order}, "name": {str(n): name.get(str(n)) for n in order},
            "said": {str(n): said.get(str(n)) for n in order}, "line": line}


def _first(rk, ymd, combo, post):
    """그 조합을 처음 기록한 시각이 발주 몇 초 전인가."""
    c = "-".join(str(x) for x in combo)
    return next((round(post - e["t"]) for e in LB._kakao_events(rk, ymd) if c in e["qAdd"] and e["t"] < post), None) if post else None


def _korea(ymd, now):
    """한국 경주 — 마사회 성적표로 확인된 것만. 확인 도구가 없으면 싣지 않고 이유를 남긴다."""
    try:
        import result_chapters as RC
    except ImportError:
        return [], ["한국 경마는 공식 결과 확인 도구(result_chapters.py)가 아직 없어 뺐습니다."]
    rs = [r for r in RC.races(ymd) if r["kind"] == "k" and r["post"] + 300 < now]
    if not rs:
        return [], []
    off, fail = RC.official(rs, ymd, now)
    RC.delay(rs, off, ymd)
    odds = LB._read_json(os.path.join(LB.BASE, "youtube_out", "kra_quinella_cache.json")) or {}
    out, wait = [], []
    for r in rs:
        o = off.get("%s %d" % (r["venue"], r["no"]))
        if isinstance(o, list):
            pay = (odds.get("%s|%s|%d" % (ymd, r["venue"], r["no"])) or {}).get("%d+%d" % tuple(sorted(o[:2])))
            out.append(_race("%s %d경주" % (r["venue"], r["no"]), ymd, "k", o, pay, [sorted(c) for c in RC.picks(r, ymd)], r["post"]))
        elif o != "취소":
            wait.append("%s %d" % (r["venue"], r["no"]))
    return out, (["한국 공식 결과 확인 중이라 뺀 경주: " + ", ".join(wait)] if wait else []) + ["공식 사이트 확인 실패 " + f for f in fail]


def collect(ymd, now=None):
    now = now or time.time()
    R, note = [], []
    for p in sorted(glob.glob(os.path.join(LB.RES_DIR, ymd + "_*_*경주.json"))):
        rk = " ".join(os.path.basename(p)[len(ymd) + 1:-5].rsplit("_", 1))
        al = LB._read_json(os.path.join(LB.ALOG_DIR, os.path.basename(p))) or {}
        if al.get("category") == "japan_central" or rk.split(" ")[0] in KOREA:     # 한국은 경마장 이름으로만 가린다 — 1/1 카와사키 5경주의 종목이 「한국」으로 잘못 저장돼 빗나간 경주가 빠졌다
            continue
        kind = "c" if al.get("sport") == "cycle" else "h"
        e = LB._member_eval(rk, ymd, kind)
        if not e or not all(e["order"]):
            continue
        post = _odds(os.path.basename(p)).get("deadline_epoch")
        ms = LB._member_set(rk, ymd, until=post) if post else None      # 발주 뒤에 바뀐 명단으로 「맞았다」고 하지 않는다(발주 시각을 모르면 세지 않는다)
        r = _race(rk, ymd, kind, [int(x) for x in e["order"]], e["resPay"], [sorted(c) for c in (ms or {}).get("q") or []], post)
        if r["state"] == "hit":
            r["first"] = _first(rk, ymd, sorted(r["order"][:2]), post)
        R.append(r)
    have, wait = {r["rk"] for r in R}, []              # 카톡으로 기록은 남겼는데 결과를 못 받은 경주 — 조용히 빠지지 않게 세어 둔다
    for p in sorted(glob.glob(os.path.join(LB.ODDS_DIR, ymd + "_*_*경주.json"))):
        rk = " ".join(os.path.basename(p)[len(ymd) + 1:-5].rsplit("_", 1))
        if rk in have or rk.split(" ")[0] in KOREA:
            continue
        post = (LB._read_json(p) or {}).get("deadline_epoch")
        if post and post < now and (LB._member_set(rk, ymd, until=post) or {}).get("q"):
            wait.append(rk)
    if wait:
        note.append("결과를 못 받아 세지 않은 경주: " + ", ".join(wait))
    k, n = _korea(ymd, now)
    R += k
    note += n
    no = [r["rk"] for r in R if r["state"] == "none"]
    if no:
        note.append("발주 전 기록이 없어 세지 않은 경주: " + ", ".join(no))
    nop = [r["rk"] for r in R if not r["pay"]]
    if nop:
        note.append("공식 확정 배당이 없어 배당 자리에서 뺀 경주: " + ", ".join(nop))
    R.sort(key=lambda r: (r["post"] or 0, r["rk"]))
    return {"ymd": ymd, "races": R, "wait": wait, "note": note}


# ── 고르기 ────────────────────────────────────────────────────────────────────
GOOD = re.compile(r"막판 스피드 [1-3]위|3착 안|2착 안|인기보다|최근 최고")


def good_bits(said):
    """발주 전 메모에서 좋게 적은 조각만. 「경험 없음」「밖」은 뺀다."""
    return [b for b in (said or "").split(" · ") if GOOD.search(b) and "없음" not in b and "밖" not in b]


def pick(D):
    """그날의 이야기 → {"hit", "miss", "top", "again"}."""
    R = D["races"]
    paid = [r for r in R if r["pay"]]
    hit = max((r for r in paid if r["state"] == "hit"), key=lambda r: r["pay"], default=None)
    best = None
    for r in paid:
        if r["state"] != "miss":
            continue
        noted = {x for c in r["q"] for x in c}
        both = sum(x in noted for x in r["order"][:2])
        # 둘 다 적어 두고 짝으로 안 묶은 경주가 가장 아깝다. 배당 50배가 넘으면 더 커도 같은 값으로 본다(한 방만 찾지 않는다)
        s = (both, min(r["pay"], 50), r["pay"])
        if best is None or s > best[0]:
            best = (s, r)
    miss = best[1] if best and best[0][0] else None
    top = sorted(paid, key=lambda r: -r["pay"])[:5]
    again = []
    for r in R:
        for i, n in enumerate(r["order"]):
            p, g = r["pop"].get(str(n)), good_bits(r["said"].get(str(n)))
            if r["kind"] != "c" and p and p >= UNDERDOG and g and (r["name"].get(str(n)) or r["kind"] == "k"):
                again.append({"r": r, "no": n, "pos": i + 1, "pop": p, "why": g[:2], "name": r["name"].get(str(n))})
    again.sort(key=lambda a: (-len(a["why"]), a["pos"] > 2, -a["pop"]))
    seen, out = set(), []
    for a in again:                                    # 한 경주에서 한 마리만
        if a["r"]["rk"] not in seen:
            seen.add(a["r"]["rk"])
            out.append(a)
    return {"hit": hit, "miss": miss, "top": top, "again": out[:3]}


# ── 글자 ──────────────────────────────────────────────────────────────────────
_K = dict(zip("アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ",
              "아이우에오카키쿠케코사시스세소타치츠테토나니누네노하히후헤호마미무메모야유요라리루레로와오가기구게고자지즈제조다지즈데도바비부베보파피푸페포부"))
_Y = {"キ": "캬큐쿄", "ギ": "갸규교", "シ": "샤슈쇼", "ジ": "자주조", "チ": "차추초", "ニ": "냐뉴뇨", "ヒ": "햐휴효", "ビ": "뱌뷰뵤", "ピ": "퍄퓨표", "ミ": "먀뮤묘", "リ": "랴류료"}
_V = {"ファ": "파", "フィ": "피", "フェ": "페", "フォ": "포", "ティ": "티", "ディ": "디", "デュ": "듀", "トゥ": "투", "ドゥ": "두", "ウィ": "위", "ウェ": "웨", "ウォ": "워",
      "ヴァ": "바", "ヴィ": "비", "ヴェ": "베", "ヴォ": "보", "シェ": "셰", "ジェ": "제", "チェ": "체", "ツァ": "차", "イェ": "예"}


def kana(s):
    """말 이름 가타카나 → 한글 소리. 가타카나가 아닌 이름은 그대로."""
    if not re.fullmatch(r"[ァ-ヴー・]+", s or ""):
        return s or ""
    out, i = "", 0
    tail = lambda o, n: o[:-1] + chr(ord(o[-1]) + n) if o and "가" <= o[-1] <= "힣" and (ord(o[-1]) - 0xAC00) % 28 == 0 else o
    while i < len(s):
        a, b = s[i], s[i:i + 2]
        if b in _V:
            out, i = out + _V[b], i + 2
        elif len(b) == 2 and a in _Y and b[1] in "ャュョ":
            out, i = out + _Y[a]["ャュョ".index(b[1])], i + 2
        else:
            out = tail(out, 4) if a == "ン" else tail(out, 19) if a == "ッ" else out + _K.get(a, _K.get({"ァ": "ア", "ィ": "イ", "ゥ": "ウ", "ェ": "エ", "ォ": "オ", "ャ": "ヤ", "ュ": "ユ", "ョ": "ヨ"}.get(a, ""), ""))
            i += 1
    return out


def jo(word, pair):
    """받침에 맞는 조사 — jo("3번", "이/가"). 숫자·배로 끝나면 읽는 소리로 본다."""
    a, b = pair.split("/")
    ch = str(word)[-1]
    fin = (ord(ch) - 0xAC00) % 28 if "가" <= ch <= "힣" else {"0": 1, "1": 1, "3": 1, "6": 1, "7": 1, "8": 1}.get(ch, 0)
    return str(word) + (a if fin else b)


def odds(v):
    return "%.1f배" % v


def when(sec):
    return "%d분 전" % (sec // 60) if sec >= 60 else "%d초 전" % sec


def ttl(r):
    return "%s %d경주" % (r["venue"], r["no"])


def count(D):
    g = [r for r in D["races"] if r["state"] != "none"]
    return sum(r["state"] == "hit" for r in g), len(g)


def scope(D):
    """무엇을 셌나 — 빠진 종목이 있는데 「전부」로 읽히지 않게 종목 이름을 적는다."""
    k = {r["kind"] for r in D["races"] if r["state"] != "none"}
    return "·".join(v for x, v in (("k", "한국 경마"), ("h", "일본 지방경마"), ("c", "일본 경륜")) if x in k)


def combos(r):
    return ["%d-%d" % tuple(c) for c in r["q"]]


def miss_story(r):
    """놓친 경주를 있는 그대로 — (제목, 설명). 발주 전 기록과 결과만으로 쓴다."""
    a, b = r["order"][:2]
    noted = {x for c in r["q"] for x in c}
    if a in noted and b in noted:
        mate = lambda n: "·".join(str(x) for x in sorted({y for c in r["q"] if n in c for y in c if y != n}))
        return ("%s 다 적어 놓고\n짝을 못 맞췄습니다" % ("두 선수" if r["kind"] == "c" else "두 마리"),
                "%d번은 %s번과, %d번은 %s번과 묶어 두었습니다. 정작 %d-%d 조합은 기록에 없었습니다." % (a, mate(a), b, mate(b), *sorted((a, b))))
    n, o = (a, b) if a in noted else (b, a)
    p = r["pop"].get(str(o))
    return ("%d번은 봤고\n%d번은 못 봤습니다" % (n, o),
            "%s들어온 %s번은 기록한 조합에 한 번도 없었습니다." % ("인기 %d위로 " % p if p else "", o))


# ── 그림 ──────────────────────────────────────────────────────────────────────
E = lambda s: html.escape(str(s))
CSS = """
@font-face{font-family:BH;src:url('%(f)s/BlackHanSans-Regular.ttf')}
@font-face{font-family:PX;font-weight:500;src:url('%(f)s/IBMPlexSansKR-Medium.ttf')}
@font-face{font-family:PX;font-weight:700;src:url('%(f)s/IBMPlexSansKR-Bold.ttf')}
*{box-sizing:border-box;margin:0;padding:0}html,body{width:1080px;height:1350px;overflow:hidden}
body{font:500 34px/1.45 PX,'Malgun Gothic',sans-serif;color:#111;word-break:keep-all;text-wrap:pretty;position:relative;padding:64px 64px 0}
h1{font:400 92px/1.1 BH,PX;letter-spacing:-.01em;white-space:pre-line}
.top{display:flex;justify-content:space-between;font-weight:700;font-size:30px;margin-bottom:34px}
.ft{position:absolute;left:64px;right:64px;bottom:40px;font-size:24px;opacity:.75}
b,.b{font-weight:700}.n{display:inline-flex;align-items:center;justify-content:center;width:84px;height:84px;border-radius:50%%;background:#111;color:#fff;font:400 48px/1 BH;flex:none}
""" % {"f": "file:///" + FONTS.replace("\\", "/").lstrip("/")}


PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos")


def photo(name, h, gray=False, pos="50% 30%"):
    """위쪽에 까는 실제 경주 사진. 파일이 없으면 검은 바탕만 남는다."""
    f = os.path.join(PHOTOS, name)
    img = ",url('file:///%s')" % f.replace("\\", "/").lstrip("/") if os.path.isfile(f) else ""
    return ("<div style=\"position:absolute;z-index:-1;left:0;top:0;width:1080px;height:%dpx;background:#111;%s\"></div>"
            % (h, "background-image:linear-gradient(rgba(0,0,0,.5),rgba(0,0,0,.28) 45%%,rgba(0,0,0,.8))%s;background-size:cover;background-position:%s%s"
               % (img, pos, ";filter:grayscale(1)" if gray else "")))


def credit(names):
    """쓴 사진의 저작자 표시(CC BY 2.0 조건) — 게시물 글에 함께 붙인다."""
    try:
        L = open(os.path.join(PHOTOS, "출처.txt"), encoding="utf-8").read().splitlines()
    except OSError:
        return []
    return [x.split("|", 1)[1].strip() for n in names for x in L if x.startswith(n + " |") and os.path.isfile(os.path.join(PHOTOS, n))]


def cover(D):
    return "keirin.jpg" if {r["kind"] for r in D["races"]} == {"c"} else "pack.jpg"


def page(css, body, D, no):
    y, m, d = (int(x) for x in D["ymd"].split("_"))
    day = DAYS[time.strptime(D["ymd"], "%Y_%m_%d").tm_wday]
    return ("<!doctype html><meta charset=utf-8><style>%s%s</style><div class=top><span>%d월 %d일 %s요일</span><span>%s</span></div>%s<div class=ft>%s</div>"
            % (CSS, css, m, d, day, E(no), body, FOOT))


def card_result(D, best):
    hit, tot = count(D)
    by = collections.OrderedDict()
    for r in D["races"]:
        by.setdefault(r["venue"], []).append(r)
    cols = max(len(v) for v in by.values())
    cell = min(66, (1080 - 128 - 190) // max(cols, 1) - 6)
    fh = min(66, (480 // len(by)) - 10)
    rows = "".join("<div class=r><span class=v>%s</span>%s<em>%d/%d</em></div>" % (
        E(v), "".join("<i class=%s>%d</i>" % (r["state"], r["no"]) for r in sorted(rs, key=lambda r: r["no"])),
        sum(r["state"] == "hit" for r in rs), sum(r["state"] != "none" for r in rs)) for v, rs in by.items())
    css = """body{background:#fff}.top,.say{color:#fff}.big{font:400 400px/.84 BH;letter-spacing:-.03em;margin:0 0 0 -10px}
.say{display:flex;align-items:flex-end;gap:34px;margin-bottom:84px}.say p{font:400 58px/1.18 BH;padding-bottom:6px}
.r{display:flex;align-items:center;gap:6px;margin-bottom:10px}.v{width:150px;font-weight:700;font-size:30px;white-space:nowrap}
.r i{font:700 %dpx/1 PX;width:%dpx;height:%dpx;display:flex;align-items:center;justify-content:center;border-radius:6px;font-style:normal}
.r em{display:none}.hit{background:#E0241B;color:#fff}.miss{box-shadow:inset 0 0 0 3px #111}.none{opacity:.3}.key .none{opacity:.6}
.key{margin-top:26px;font-size:30px;display:flex;gap:36px;align-items:center}.key i{display:inline-block;width:30px;height:30px;border-radius:5px;vertical-align:-5px;margin-right:10px}
.st{position:absolute;left:64px;right:64px;bottom:112px;display:flex;align-items:center;gap:36px;font-weight:700;font-size:38px;line-height:1.3}
.st span{font:400 96px/1 BH;color:#E0241B;border:9px solid #E0241B;border-radius:16px;padding:18px 28px;transform:rotate(-3deg);white-space:nowrap}
""" % (int(cell * .46), cell, fh)
    body = photo(cover(D), 500) + ("<div class=say><div class=big>%d</div><p>경주 맞고<br>%d경주<br>빗나갔습니다</p></div>%s"
            "<div class=key><span><i class=hit></i>맞은 경주</span><span><i class=miss></i>빗나간 경주</span>%s</div>%s"
            % (hit, tot - hit, rows, "<span class=none>흐린 칸은 기록 없음</span>" if len(D["races"]) > tot else "", "<div class=st><span>%s</span><p>맞은 경주 가운데<br>가장 큰 배당, %s</p></div>" % (odds(best["pay"]), ttl(best)) if best else ""))
    return page(css, body, D, "%s %d경주" % (scope(D), tot))


def _chart(r):
    """정답 두 마리 조합의 배당 — 발주 15분 전부터. 마지막 점은 확정 배당."""
    L = r["line"] + ([[40, r["pay"]]] if r["pay"] else [])
    if len(L) < 6:
        return ""
    import math
    x0, x1, y0, y1, a = 20, 860, 40, 300, min(p[0] for p in L)
    lo, hi = min(p[1] for p in L), max(p[1] for p in L)
    lo, hi = math.log(lo) - .05, math.log(hi) + .05
    X = lambda t: x0 + (t - a) / (40 - a) * (x1 - x0)
    Y = lambda v: y1 - (math.log(v) - lo) / (hi - lo) * (y1 - y0)
    pts = " ".join("%.1f,%.1f" % (X(t), Y(v)) for t, v in L)
    f = r.get("first")
    mark = ""
    if f and -f >= a:
        v = min(L, key=lambda p: abs(p[0] + f))[1]
        up = Y(v) > 110
        mark = ("<circle cx=%.1f cy=%.1f r=15 fill=#E0241B /><text x=%.1f y=%.1f font-size=30 font-weight=700 fill=#E0241B text-anchor=%s>여기서 기록</text>"
                % (X(-f), Y(v), X(-f), Y(v) + (-30 if up else 54), "end" if X(-f) > 700 else "middle"))
    return ("<svg viewBox='0 0 952 372' width=952 height=372><line x1=%d x2=%d y1=%d y2=%d stroke=#111 stroke-width=3 />"
            "<polyline points='%s' fill=none stroke=#111 stroke-width=7 stroke-linejoin=round />%s<circle cx=%.1f cy=%.1f r=15 fill=#111 />"
            "<text x=%d y=352 font-size=28>%d분 전 %s</text><text x=%d y=352 font-size=28 font-weight=700 text-anchor=end>확정 %s</text></svg>"
            % (x0, x1, y1 + 8, y1 + 8, pts, mark, X(L[-1][0]), Y(L[-1][1]), x0, round(-a / 60), odds(L[0][1]), 952, odds(r["pay"])))


def _horse(r, i):
    n = str(r["order"][i])
    p, s = r["pop"].get(n), r["said"].get(n)
    nm = kana(r["name"].get(n)) if r["kind"] != "c" else ""
    return ("<div class=h><span class=n>%s</span><div><p class=b>%d착%s%s</p><p>%s</p></div></div>"
            % (n, i + 1, " · " + E(nm) if nm else "", " · 인기 %d위" % p if p else "", "발주 전 메모: " + E(s) if s else "발주 전 메모 없음"))


HCSS = ".h{display:flex;gap:26px;align-items:center;margin-top:26px}.h p{line-height:1.35}.sub{font-size:38px;margin-top:22px}"


def card_hit(D, r):
    f = r.get("first")
    head = "%s,\n%s" % (odds(r["pay"]), "발주 %s에 적었습니다" % when(f) if f else "발주 전에 적었습니다")
    c = "%d-%d" % tuple(sorted(r["order"][:2]))
    body = ("<h1>%s</h1><p class=sub><b>%s</b> 결과 %s. 기록한 %d개 조합 가운데 %s%s 1·2착이었습니다.</p><div class=c>%s</div>%s%s"
            % (E(head), ttl(r), "-".join(map(str, r["order"])), len(r["q"]), c, "이" if jo(c, "이/가").endswith("이") else "가", _chart(r), _horse(r, 0), _horse(r, 1)))
    return page("body{background:#fff}.c{margin-top:24px}" + HCSS, body, D, "오늘의 한 경주")


def card_miss(D, r):
    head, why = miss_story(r)
    chips = "".join("<span>%s</span>" % c for c in combos(r))
    body = photo("keirin.jpg" if r["kind"] == "c" else "corner.jpg", 356, gray=True) + ("<h1>%s</h1><div style='height:36px'></div><p class=sub><b>%s</b> 결과 %s, 배당 %s.</p><p class=sub>%s</p><p class='b k'>발주 전에 적은 조합</p><div class=q>%s</div>%s%s"
            % (E(head), ttl(r), "-".join(map(str, r["order"])), odds(r["pay"]), E(why), chips, _horse(r, 0), _horse(r, 1)))
    css = ("body{background:#111;color:#fff}.n{background:#fff;color:#111}.k{margin-top:40px}.q{display:flex;flex-wrap:wrap;gap:14px;margin:14px 0 38px}"
           ".q span{font:400 46px/1 BH;padding:16px 24px;border:3px solid #fff;border-radius:8px}")
    return page(css + HCSS, body, D, "놓친 경주")


def day_facts(D):
    """그날의 숫자 몇 줄 — 공식 결과만 센다."""
    R = [r for r in D["races"] if r["pop"].get(str(r["order"][0]))]
    out = []
    if len(R) >= 10:
        fav = sum(r["pop"][str(r["order"][0])] == 1 for r in R)
        out.append("인기 1위가 우승한 경주는 %d경주 중 %d경주" % (len(R), fav))
    P = [r for r in D["races"] if r["pay"]]
    if len(P) >= 10:
        out.append("10배를 넘긴 경주는 %d경주 중 %d경주" % (len(P), sum(r["pay"] > 10 for r in P)))
    c = collections.Counter(n for r in D["races"] for n in r["order"][:2])
    if len(D["races"]) >= 10:
        (n, k), (_n, k2) = c.most_common(2)
        if k > k2:
            out.append("1·2착에 가장 자주 온 번호는 %d번, %d번 들어왔습니다" % (n, k))
    return out


def card_top(D, top):
    rows = "".join("<div class=r><span class=o>%s</span><div><p class=b>%s</p><p>%s%s</p></div><span class='t %s'>%s</span></div>" % (
        odds(r["pay"]), ttl(r), "%d-%d" % tuple(r["order"][:2]),
        " · 인기 %s위" % "·".join(str(r["pop"][str(n)]) for n in r["order"][:2]) if all(r["pop"].get(str(n)) for n in r["order"][:2]) else "",
        r["state"], {"hit": "맞음", "miss": "빗나감", "none": "기록 없음"}[r["state"]]) for r in top)
    css = """body{background:#fff}.top,h1{color:#fff}.r{display:flex;align-items:center;gap:34px;border-top:4px solid #111;padding:20px 0}.r:first-of-type{margin-top:40px}
.o{font:400 74px/1 BH;width:400px;white-space:nowrap}.r p{line-height:1.3}.t{margin-left:auto;font-weight:700;font-size:30px;padding:8px 18px;border-radius:6px;white-space:nowrap}
.hit{background:#E0241B;color:#fff}.miss,.none{box-shadow:inset 0 0 0 3px #111}.f{border-top:4px solid #111;padding-top:26px}.f p{font-size:36px}"""
    return page(css, photo("keirin.jpg" if top[0]["kind"] == "c" else "dirt.jpg", 356) + "<h1>%s가\n터진 날</h1><div style='height:36px'></div>%s<div class=f>%s</div>" % (
        odds(top[0]["pay"]), rows, "".join("<p>%s</p>" % E(x) for x in day_facts(D))), D, "배당이 큰 다섯 경주")


def card_again(D, A):
    rows = "".join("<div class=h><span class=n>%d</span><div><p class=m>%s</p><p>%s · 인기 %d위로 %d착</p><p>발주 전 메모: %s</p></div></div>"
                   % (a["no"], E(kana(a["name"]) or "%d번" % a["no"]), ttl(a["r"]), a["pop"], a["pos"], E(" · ".join(a["why"]))) for a in A)
    css = HCSS + "body{background:#fff}.m{font:400 52px/1.2 BH}.h{margin-top:0;padding:26px 0;border-top:4px solid #111}.s{margin:24px 0 40px;font-size:36px}"
    return page(css, "<h1>다음에 나오면\n다시 볼 말</h1><p class=s>인기가 낮았는데 3착 안에 들어온 말입니다. 적어 두었던 장점이 있는 말만 골랐습니다.</p>%s" % rows, D, "이름을 기억해 둘 말")


# ── 붙여 넣을 글 ──────────────────────────────────────────────────────────────
def text(D, P):
    y, m, d = (int(x) for x in D["ymd"].split("_"))
    hit, tot = count(D)
    L = ["[게시물 글]", "%d월 %d일, 발주 전에 기록한 %s %d경주 중 %d경주를 맞히고 %d경주는 빗나갔습니다." % (m, d, scope(D), tot, hit, tot - hit)]
    if D.get("wait"):
        L.append("결과가 아직 확인되지 않은 %d경주는 세지 않았습니다." % len(D["wait"]))
    L.append("")
    if P["hit"]:
        r = P["hit"]
        L += ["가장 크게 맞은 경주는 %s입니다. %d번과 %d번이 들어왔고 확정 배당은 %s였습니다.%s" % (
            ttl(r), *r["order"][:2], odds(r["pay"]), " 이 조합은 발주 %s에 적어 두었습니다." % when(r["first"]) if r.get("first") else ""), ""]
    if P["miss"]:
        r = P["miss"]
        L += ["아쉬운 경주는 %s입니다. %s" % (ttl(r), miss_story(r)[1]), ""]
    if P["top"] and P["top"][0]["state"] != "hit":
        r = P["top"][0]
        L += ["오늘 가장 큰 배당은 %s의 %s였는데, 저희 기록에는 없던 조합입니다." % (ttl(r), odds(r["pay"])), ""]
    if P["again"]:
        L += ["다음에 다시 볼 말: " + ", ".join("%s(%s %d번)" % (kana(a["name"]) or "이름 확인 중", ttl(a["r"]), a["no"]) for a in P["again"]), ""]
    L += ["오늘 기억에 남는 경주가 있었다면 댓글로 알려 주세요.", "", "맞은 경주도 틀린 경주도 그대로 보여 드립니다. 적중이나 수익을 약속하지 않습니다.", FOOT, ""]
    used = [cover(D)] + (["keirin.jpg" if P["miss"]["kind"] == "c" else "corner.jpg"] if P["miss"] else []) + (["keirin.jpg" if P["top"][0]["kind"] == "c" else "dirt.jpg"] if len(P["top"]) >= 3 else [])
    cr = credit(dict.fromkeys(used))
    if cr:
        L += ["그림에 쓴 사진은 이날 경주를 찍은 것이 아닙니다. 자르고 색을 바꿔 썼습니다.", *cr, ""]
    tag = lambda r: {"k": "한국경마", "c": "일본경륜"}.get(r["kind"], "일본경마")
    L += ["[영상·쇼츠 제목 후보]"]
    if P["hit"]:
        L.append("%s, 발주 전에 적어 둔 조합이었습니다 | %s 예상 복기 %s" % (odds(P["hit"]["pay"]), tag(P["hit"]), ttl(P["hit"])))
    if P["top"]:
        L.append("%s가 터졌다, 들어온 %s 누구였나 | %s 결과 %d월 %d일" % (odds(P["top"][0]["pay"]), "선수는" if P["top"][0]["kind"] == "c" else "말은", tag(P["top"][0]), m, d))
    if P["miss"]:
        L.append("%s, 왜 놓쳤나 | %s 예상 복기 %s" % (odds(P["miss"]["pay"]), tag(P["miss"]), ttl(P["miss"])))
    vs = list(dict.fromkeys(r["venue"] for r in D["races"]))
    if P["top"] and len(vs) >= 2:
        v = P["top"][0]["venue"]
        L += ["", "[투표 글]", "오늘 가장 큰 배당 %s, 어느 경기장에서 나왔을까요?" % odds(P["top"][0]["pay"]),
              "보기: " + " / ".join(sorted([v] + [x for x in vs if x != v][:3])), "정답: %s %d경주" % (v, P["top"][0]["no"])]
    return "\n".join(L)


OKWORD = "적중이나 수익을 약속하지 않습니다"          # 대표가 쓰라고 한 고정 문장


def check(s):
    """화면·글에 금칙어가 있으면 그 말을 돌려준다."""
    s = re.sub(r"<style>.*?</style>|<[^>]+>", " ", s, flags=re.S).replace(OKWORD, "")
    for x in credit(f for f in os.listdir(PHOTOS) if f.endswith(".jpg")) if os.path.isdir(PHOTOS) else []:
        s = s.replace(x, "")                          # 사진 출처 줄의 주소만 예외로 둔다
    s = s.lower()
    return [w for w in LB.BANNED + ["추천", "축마"] if w in s]


def build(D):
    """→ ([(파일 이름, html)], 글). 금칙어가 있으면 그 장을 만들지 않고 D["note"] 에 남긴다."""
    P = pick(D)
    C = [("1_결과", card_result(D, P["hit"]))]
    if P["hit"]:
        C.append(("2_오늘의경주", card_hit(D, P["hit"])))
    if P["miss"]:
        C.append(("3_놓친경주", card_miss(D, P["miss"])))
    if len(P["top"]) >= 3:
        C.append(("4_배당", card_top(D, P["top"])))
    if len(P["again"]) >= 2:
        C.append(("5_다시볼말", card_again(D, P["again"])))
    ok = []
    for n, h in C:
        w = check(h)
        if w:
            D["note"].append("%s 장은 쓰면 안 되는 말(%s)이 있어 만들지 않았습니다." % (n, ", ".join(w)))
        else:
            ok.append((n, h))
    t = text(D, P)
    if check(t):
        raise SystemExit("글에 쓰면 안 되는 말이 있다: %s" % check(t))
    return ok, t


def shot(page_html, out, size=(W, H)):
    """크롬으로 html → png. 글자 크기와 상관없이 같은 크기(1080×1350)로 나온다."""
    import money_flow as MF
    exe = os.environ.get("RECAP_BROWSER") or MF._browser()
    if not exe:
        return False
    tmp = tempfile.mkdtemp(prefix="recap_")
    try:
        hp, png = os.path.join(tmp, "p.html"), os.path.join(tmp, "p.png")
        with io.open(hp, "w", encoding="utf-8") as f:
            f.write(page_html)
        subprocess.run([exe, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--allow-file-access-from-files",
                        "--user-data-dir=" + os.path.join(tmp, "prof"), "--force-device-scale-factor=1", "--virtual-time-budget=3000",
                        "--window-size=%d,%d" % size, "--screenshot=" + png, "file:///" + hp.replace("\\", "/").lstrip("/")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        if not os.path.exists(png):
            return False
        shutil.copyfile(png, out)
        return True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _write(p, s):
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(s)
    os.replace(tmp, p)


def make(D):
    """한 날치를 만들어 폴더에 둔다. 글.txt 를 마지막에 써서, 이 파일이 있으면 다 된 것으로 본다."""
    if not count(D)[1]:
        print("세어 볼 경주가 없다:", D["ymd"])
        return None
    d = os.path.join(OUT, D["ymd"])
    os.makedirs(d, exist_ok=True)
    cards, t = build(D)
    for n, h in cards:
        if not shot(h, os.path.join(d, n + ".png")):
            D["note"].append(n + " 그림을 만들지 못했습니다(크롬 확인).")
    _write(os.path.join(d, "자료.json"), json.dumps(D, ensure_ascii=False))
    _write(os.path.join(d, "글.txt"), t + ("\n\n[확인할 것 · 올리지 마세요]\n" + "\n".join(D["note"]) if D["note"] else ""))
    return d


def ready(ymd, now):
    """그날 경주가 다 끝났나 — 배당을 모은 경주의 마지막 발주 뒤 READY 가 지나고 결과가 다 왔거나 GIVE_UP 이 지났을 때."""
    posts, miss = [], 0
    for p in glob.glob(os.path.join(LB.ODDS_DIR, ymd + "_*_*경주.json")):
        t = (LB._read_json(p) or {}).get("deadline_epoch")
        if t:
            posts.append(t)
            miss += not os.path.exists(os.path.join(LB.RES_DIR, os.path.basename(p)))
    if ymd == time.strftime("%Y_%m_%d", time.localtime(now)):        # 아직 배당을 안 모은 늦은 경주까지 기다린다
        s = LB._read_json(LB.SCHED_FILE) or {}
        if str(s.get("ymd")) == ymd.replace("_", ""):
            posts += [r["postEpoch"] for t in s.get("tracks") or [] for r in t.get("races") or [] if r.get("postEpoch")]
    return bool(posts) and now > max(posts) + (GIVE_UP if miss else READY)


def auto(now=None):
    """오늘과 어제(자정을 넘긴 날) 가운데 끝났는데 아직 안 만든 날을 만든다."""
    now = now or time.time()
    for t in (now, now - 86400):
        ymd = time.strftime("%Y_%m_%d", time.localtime(t))
        if not os.path.exists(os.path.join(OUT, ymd, "글.txt")) and ready(ymd, now):
            d = make(collect(ymd, now))
            if d:
                print("DONE", ymd)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = sys.argv[1:]
    if a[:1] == ["--auto"]:
        auto()
    elif a[:1] == ["--data"]:
        with io.open(a[1], encoding="utf-8") as f:
            print(make(json.load(f)))
    else:
        print(make(collect(a[0] if a else time.strftime("%Y_%m_%d"))))
