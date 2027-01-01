# -*- coding: utf-8 -*-
"""방송이 끝난 뒤 유튜브에 붙여 넣을 「결과」 제목과 경주별 시간표를 만든다(2026-12-27 대표 「이거 잘 만들어서 진행해봐」).

사용  python tools/youtube/result_chapters.py [YYYY_MM_DD]     그날(생략하면 오늘) 방송으로 만든다. 방송 중이면 지금까지의 초안
      python tools/youtube/result_chapters.py --auto           방송이 끝났고 아직 완성본이 없을 때만 만든다(broadcast_watch 가 5분마다 부른다)
출력  <운영 폴더>/youtube_out/results/<날짜>_제목과_시간표.txt (유튜브에는 대표가 직접 붙여 넣는다)

원칙
 · 시각   OBS 기록의 「방송 시작」과 장면 바꾼 시각을 쓴다. 그 경주가 실제로 화면에 있던 것만 시간표에 넣고, 나머지는 아래에 따로 적는다
 · 결과   주최 측 결과표(keiba.go.jp · race.kra.co.kr)만 쓴다. 우리 저장값과 다르면 공식 값을 쓰고 「확인할 것」에 남긴다
          (12/27 서울 6경주: 저장값 3착 10번 ↔ 마사회 11번) · 공식 결과가 아직이면 「확인 중」으로 두고 세지 않는다
 · 기록   발주 전에 남긴 조합만 센다. 맞은 경주와 빗나간 경주를 모두 싣고, 회수율·금액은 싣지 않는다
"""
import glob, html, io, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_board as LB      # noqa: E402

OUT_DIR = os.path.join(LB.BASE, "youtube_out", "results")
# 화면 지킴이가 다른 계정(SYSTEM)으로 떠 있으면 APPDATA 에 OBS 기록이 없어 사용자 폴더를 모두 본다
OBS_LOGS = [os.environ["OBS_LOG_DIR"]] if os.environ.get("OBS_LOG_DIR") else glob.glob(r"C:\Users\*\AppData\Roaming\obs-studio\logs")
SCENE = {"2 본방송": "h", "3 한국경마": "k"}      # OBS 장면 이름 → 화면(h 일본 지방경마 · k 한국경마)
START_LAG = 8           # OBS 가 방송을 시작하고 유튜브 다시보기가 시작되기까지(12/27 실측 10:18:12 → 10:18:20)
LEAD = 300              # 발주 5분 전부터 그 경주로 본다
HOLD = 300              # 발주 뒤 화면이 그 경주를 붙잡는 시간(live_board · korea_board 와 같다)
JP_ACTIVE = 600         # 일본 화면은 다음 경주가 발주 10분 안이면 그쪽으로 넘어간다(live_board.ACTIVE_BEFORE)
MIN_VIEW = 60           # 화면에 이보다 짧게 있던 경주는 시간표에 넣지 않는다
MIN_CHAPTER = 10        # 유튜브 시간표는 한 칸이 10초 이상이어야 한다
GIVE_UP = 3 * 3600      # 방송이 끝나고 이 시간이 지나면 공식 결과가 빠진 채로도 완성본으로 둔다
ASK_GAP = 1.5           # 주최 측 사이트에 묻는 간격(초)
JP_URL = "https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/"
KR_URL = "https://race.kra.co.kr/raceScore/ScoretableDetailList.do"
KR_MEET = {"서울": "1", "제주": "2", "부산": "3"}
FOOT = ("이 방송은 정보와 데이터 관찰용이며 베팅을 권하지 않습니다.\n적중이나 수익을 약속하지 않습니다.\n"
        "맞은 경주도 틀린 경주도 그대로 보여 드립니다.\n화면 배당은 실제보다 늦을 수 있습니다.\n만 19세 미만은 시청을 삼가 주세요.\n"
        "링크, 홍보, 사이트 안내는 삭제합니다.")


# ── OBS 기록 ────────────────────────────────────────────────────────────────
def parse_obs(text, day):
    """OBS 기록 한 개 → [(시각, "start"|"stop"|장면 이름)]. 기록에는 시각만 있어 시각이 되돌아가면 날짜를 하루 넘긴다."""
    out, prev = [], None
    base = time.mktime(time.strptime(day, "%Y-%m-%d"))
    for ln in text.splitlines():
        m = re.match(r"(\d\d):(\d\d):(\d\d)\.\d+: (.*)", ln)
        if not m:
            continue
        sec = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
        if prev is not None and sec < prev - 3600:
            base += 86400
        prev = sec
        body = m[4]
        s = re.search(r"witched to scene '(.+)'", body)
        if s:
            out.append((base + sec, s[1]))
        elif "Streaming Start" in body:
            out.append((base + sec, "start"))
        elif "Streaming Stop" in body:
            out.append((base + sec, "stop"))
    return out


def obs_events():
    ev = []
    for p in [q for d in OBS_LOGS for q in glob.glob(os.path.join(d, "*.txt"))]:
        d = os.path.basename(p)[:10]
        if re.fullmatch(r"\d{4}-\d\d-\d\d", d) and time.time() - os.path.getmtime(p) < 40 * 86400:
            with io.open(p, encoding="utf-8", errors="replace") as f:
                ev += parse_obs(f.read(), d)
    return sorted(ev, key=lambda e: e[0])


def broadcasts(ev):
    """방송마다 {"start", "stop"(방송 중이면 None), "scenes": [(시작, 끝 또는 None, 장면 이름)]}."""
    out, cur, scene = [], None, None
    for t, what in ev:
        if what == "start":
            cur = {"start": t, "stop": None, "scenes": [[t, None, scene]]}
            out.append(cur)
        elif what == "stop":
            if cur:
                cur["stop"] = cur["scenes"][-1][1] = t
            cur = None
        else:
            scene = what
            if cur:
                cur["scenes"][-1][1] = t
                cur["scenes"].append([t, None, what])
    return out


# ── 경주 일정과 발주 전 기록 ──────────────────────────────────────────────────
def races(ymd):
    d = LB._read_json(LB.SCHED_FILE) or {}
    if str(d.get("ymd")) != ymd.replace("_", ""):       # 지난 날은 처음 만들 때 저장해 둔 일정을 쓴다
        d = LB._read_json(os.path.join(OUT_DIR, ymd + "_schedule.json")) or {}
    else:
        _write(os.path.join(OUT_DIR, ymd + "_schedule.json"), json.dumps(d, ensure_ascii=False))
    out = []
    for t in d.get("tracks") or []:
        kind = "k" if t.get("category") == "korea" else ("h" if t.get("category") == "japan_local" and t.get("sport") == "horse" else None)
        for r in (t.get("races") or []) if kind else []:
            post = r.get("postEpoch") or r.get("planEpoch")
            if post:
                out.append({"kind": kind, "venue": t["venue"], "no": int(r["raceNo"]), "post": float(post), "baba": t.get("narBaba")})
    out.sort(key=lambda r: (r["post"], r["venue"]))
    return out


def picks(r, ymd):
    """발주 전에 남긴 두 마리 조합. 없으면 []."""
    rk = "%s %d경주" % (r["venue"], r["no"])
    if r["kind"] == "h":
        return (LB._member_set(rk, ymd, until=r["post"]) or {}).get("q") or []
    hm = time.strftime("%H:%M:%S", time.localtime(r["post"]))
    v = (LB._read_json(os.path.join(LB.BASE, "youtube_out", "korea_picks_%s.json" % ymd)) or {}).get(rk) or {}
    if v.get("q") and str(v.get("at") or "99") <= hm:
        return LB._combos(v["q"], 2)
    # 화면이 저장하지 못한 경주(12/27 서울 1)는 분석 기록의 발주 전 마지막 조합 — 빗나간 경주가 조용히 빠지지 않게
    a = LB._read_json(os.path.join(LB.ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
    h = [x for x in a.get("recommendation_history") or [] if not x.get("closed") and x.get("quinellas") and str(x.get("time") or "99") <= hm]
    return LB._combos(h[-1]["quinellas"], 2) if h else []


def saved_order(r, ymd):
    d = LB._read_json(os.path.join(LB.RES_DIR, "%s_%s_%d경주.json" % (ymd, r["venue"], r["no"]))) or {}
    o = [(d.get("result") or {}).get(k) for k in ("1st", "2nd", "3rd")]
    return [int(x) for x in o] if all(o) else None


# ── 주최 측 공식 결과 ─────────────────────────────────────────────────────────
def _rows(page):
    cells = lambda tr: [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()
                        for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)]
    return [cells(tr) for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page or "", re.S | re.I)]


def parse_order(page, rank, horse):
    """결과표 → [1착, 2착, 3착]. 순위·번호 칸은 표 머리 글자로 찾는다. 세 자리가 다 안 나왔거나
    1·2착이 동착이면 None — 순서를 지어내지 않고 「확인 중」으로 남겨 사람이 본다."""
    i = j = None
    got = {}
    for c in _rows(unicodedata.normalize("NFKC", page or "")):
        flat = [x.replace(" ", "") for x in c]
        if rank in flat and horse in flat:
            if got:
                break
            i, j = flat.index(rank), flat.index(horse)
        elif i is not None and len(c) > max(i, j) and c[i].isdigit() and c[j].isdigit():
            got.setdefault(int(c[i]), []).append(int(c[j]))
        elif got and len(c) <= max(i, j):
            break                       # 착순 표가 끝났다
    if len(got.get(1, [])) != 1 or len(got.get(2, [])) != 1:
        return None
    order = [n for k in sorted(got) for n in got[k]][:3]
    return order if len(order) == 3 else None


def parse_start(page):
    """마사회 성적표 머리의 실제 출발 시각 "13:13". 「제4경주」 줄 뒤 첫 시각. 없으면 None."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page or "")))
    m = re.search(r"제 ?\d+ ?경주.{0,60}?(?<!\d)(\d{1,2}:\d{2})(?!\d)", text)
    return m.group(1) if m else None


def delay(rs, got, ymd):
    """늦게 출발한 경주는 실제 출발 시각을 쓴다(12/27 서울 4 예정 13:10 → 13:13). 일정 시각으로 자르면
    출발 전에 바뀐 기록이 빠져 맞고 틀림이 달라진다. 당겨진 시각·한 시간 넘는 차이는 잘못 읽은 것으로 본다."""
    for r in rs:
        hm = got.get("@%s %d" % (r["venue"], r["no"]))
        if hm:
            t = time.mktime(time.strptime(ymd + " " + hm, "%Y_%m_%d %H:%M"))
            if 0 < t - r["post"] <= 3600:
                r["post"] = t
    rs.sort(key=lambda r: (r["post"], r["venue"]))


def parse_cancel(page, last):
    """경마장 공지 → 취소된 경주 번호. 「第1競走~第3競走は…取り止め」「第4競走以降…取り止め」."""
    out = set()
    text = unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", "\n", page or "")))
    for s in re.split(r"[。\n]", text):
        if "取り止め" not in s and "取止め" not in s:
            continue
        for a, b, on in re.findall(r"第?(\d+)競走(?:\s*[~〜～\-]\s*第?(\d+)競走)?(以降)?", s):
            out.update(range(int(a), (last if on else int(b or a)) + 1))
    return out


def _get(url, data=None, enc="utf-8"):
    time.sleep(ASK_GAP)
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=20) as f:
        return f.read().decode(enc, "replace")


def official(rs, ymd, now):
    """{"서울 1": [8,4,10] | "취소"}. 한 번 확인한 경주는 파일에 두고 다시 묻지 않는다."""
    p = os.path.join(OUT_DIR, ymd + "_official.json")
    got = LB._read_json(p) or {}
    day = urllib.parse.quote(ymd.replace("_", "/"), safe="")
    fail = []
    for v in dict.fromkeys(r["venue"] for r in rs):
        mine = [r for r in rs if r["venue"] == v]
        need = [r for r in mine if "%s %d" % (v, r["no"]) not in got and now > r["post"] + 300]
        try:
            for r in need:
                if r["kind"] == "h":
                    o = parse_order(_get("%sRaceMarkTable?k_raceDate=%s&k_raceNo=%d&k_babaCode=%s" % (JP_URL, day, r["no"], r["baba"])), "着順", "馬番")
                else:
                    page = _get(KR_URL, ("meet=%s&realRcDate=%s&realRcNo=%d" % (KR_MEET[v], ymd.replace("_", ""), r["no"])).encode(), "euc-kr")
                    o, hm = parse_order(page, "순위", "마번"), parse_start(page)
                    if o and hm:
                        got["@%s %d" % (v, r["no"])] = hm
                if o:
                    got["%s %d" % (v, r["no"])] = o
            left = [r for r in need if "%s %d" % (v, r["no"]) not in got]
            if left and left[0]["kind"] == "h":
                off = parse_cancel(_get("%sRaceList?k_raceDate=%s&k_babaCode=%s" % (JP_URL, day, left[0]["baba"])), max(r["no"] for r in mine))
                for r in left:
                    if r["no"] in off:
                        got["%s %d" % (v, r["no"])] = "취소"
        except Exception as e:          # 한 경마장이 안 열려도 나머지는 만든다. 못 받은 경주는 「확인 중」
            fail.append("%s: %s" % (v, str(e)[:80]))
    _write(p, json.dumps(got, ensure_ascii=False))
    return got, fail


# ── 화면에 나온 시각 ──────────────────────────────────────────────────────────
def on_air(rs, bc, now):
    """경주마다 r["at"] = 그 경주가 화면에 나온 시각(안 나왔으면 None)."""
    for kind in ("h", "k"):
        rk = [r for r in rs if r["kind"] == kind]
        for i, r in enumerate(rk):
            prev, nxt = (rk[i - 1] if i else None), (rk[i + 1] if i + 1 < len(rk) else None)
            a, b = r["post"] - LEAD, r["post"] + HOLD
            if kind == "h":             # 일본 화면은 다음 경주가 가까우면 발주 뒤 5분을 기다리지 않고 넘어간다
                a = max(a, prev["post"] if prev else 0)
                b = max(r["post"], min(b, nxt["post"] - JP_ACTIVE)) if nxt else b
            else:
                a = max(a, prev["post"] + HOLD if prev else 0)
            spans = [(max(a, s), min(b, e or now)) for s, e, name in bc["scenes"] if SCENE.get(name) == kind]
            spans = [(s, e) for s, e in spans if e > s]
            r["at"] = spans[0][0] if sum(e - s for s, e in spans) >= MIN_VIEW else None


def _hms(sec):
    return "%d:%02d:%02d" % (sec // 3600, sec // 60 % 60, sec % 60)


def _c(c):
    return "-".join(str(x) for x in c)


def judge(r, off):
    """state: 취소 · 확인 중 · 기록 없음 · 맞음 · 빗나감"""
    o = off.get("%s %d" % (r["venue"], r["no"]))
    r["order"] = o if isinstance(o, list) else None
    if o == "취소":
        r["state"] = "취소"
    elif not o:
        r["state"] = "확인 중"
    elif not r["q"]:
        r["state"] = "기록 없음"
    else:
        r["state"] = "맞음" if sorted(o[:2]) in [sorted(c) for c in r["q"]] else "빗나감"


def line(r):
    name = "%s %d경주" % (r["venue"], r["no"])
    if r["state"] == "취소":
        return name + " 취소"
    if r["state"] == "확인 중":
        return name + " 공식 결과 확인 중"
    s = "%s 결과 %s" % (name, _c(r["order"]))
    if r["state"] == "기록 없음":
        return s + " · 발주 전 기록 없음"
    return s + (" · 맞음(%s)" % _c(sorted(r["order"][:2])) if r["state"] == "맞음" else " · 빗나감")


def title_of(ymd, shown):
    """검색하는 말이 앞에 오게 — 한국 경주가 있으면 「토요경마」처럼 요일을 붙인다(한국은 금·토·일)."""
    _, m, d = ymd.split("_")
    ok = [r for r in shown if r["state"] != "취소"]
    day = "월화수목금토일"[time.strptime(ymd, "%Y_%m_%d").tm_wday] + "요경마"
    kinds = {r["kind"] for r in ok}
    return "[결과] %d월 %d일 %s | %s 배당 흐름 다시보기 | AI 관찰" % (
        int(m), int(d), " ".join(([day] if "k" in kinds else []) + (["일본경마"] if "h" in kinds else [])), "·".join(dict.fromkeys(r["venue"] for r in ok)))


def video(ymd, start, end, now):
    """다시보기 영상 하나(유튜브가 알려 준 실제 시작·끝)의 (제목, 설명, 확인할 것, 아직 결과를 못 받은 경주, 화면에 나온 경주 수)."""
    ev = obs_events()
    scene = next((w for t, w in reversed(ev) if t <= start and w not in ("start", "stop")), None)
    cuts = [[start, end, scene]]
    for t, w in ev:
        if start < t < end and w not in ("start", "stop"):
            cuts[-1][1] = t
            cuts.append([t, end, w])
    bc = {"start": start - START_LAG, "stop": end, "scenes": cuts}      # 유튜브 시각이라 OBS 와의 차이를 더하지 않는다
    return make(ymd, bc, now)


def make(ymd, bc, now):
    end = bc["stop"] or now
    rs = [r for r in races(ymd) if bc["start"] <= r["post"] <= end]
    if not rs:
        return None
    off, fail = official(rs, ymd, now)
    delay(rs, off, ymd)
    on_air(rs, bc, end)
    for r in rs:
        r["q"], r["saved"] = picks(r, ymd), saved_order(r, ymd)
        judge(r, off)
    return build(rs, bc, ymd, now, fail) + (sum(1 for r in rs if r["at"]),)


def build(rs, bc, ymd, now, fail=()):
    """붙여 넣을 글. rs 는 on_air·judge 를 거친 그날의 끝난 경주."""
    end = bc["stop"]
    zero = bc["start"] + START_LAG
    shown = sorted([r for r in rs if r["at"]], key=lambda r: r["at"])
    rest = [r for r in rs if not r["at"]]
    chap, last = [(0, "방송 시작")], 0
    for r in shown:
        t = max(int(r["at"] - zero), last + MIN_CHAPTER)
        chap.append((t, line(r)))
        last = t
    if end:
        while len(chap) > 1 and end - zero - chap[-1][0] < MIN_CHAPTER:
            chap.pop()
    n = lambda rr: (sum(r["state"] == "맞음" for r in rr), sum(r["state"] in ("맞음", "빗나감") for r in rr))
    g = [r for r in rs if r["state"] in ("맞음", "빗나감")]
    m, d = ymd.split("_")[1:]
    venues = list(dict.fromkeys(r["venue"] for r in shown if r["state"] != "취소"))
    title = title_of(ymd, shown)
    L = ["%s 경마의 공개 배당 변화를 실시간으로 관찰한 %d월 %d일 방송의 기록입니다." % ("·".join(venues), int(m), int(d)), ""]
    if g:
        sizes = [len(r["q"]) for r in g]
        lo, hi = min(sizes), max(sizes)
        L.append("발주 전에 기록한 %d경주 가운데 1·2착 조합이 기록 안에 있던 경주는 %d경주, 빗나간 경주는 %d경주입니다." % (len(g), n(g)[0], len(g) - n(g)[0]))
        L.append("경주마다 두 마리 조합을 %s개 기록했습니다." % (lo if lo == hi else "%d~%d" % (lo, hi)))
        for k, nm in (("k", "한국 경마"), ("h", "일본 지방경마")):
            hit, tot = n([r for r in g if r["kind"] == k])
            if tot:
                L.append("%s %d경주 중 %d경주" % (nm, tot, hit))
    off = [r for r in rs if r["state"] == "취소"]
    if off:
        L.append("취소: " + ", ".join("%s %s경주" % (v, "·".join(str(r["no"]) for r in off if r["venue"] == v)) for v in dict.fromkeys(r["venue"] for r in off)))
    L += ["", "■ 경주별 시간표 (결과는 1-2-3착 순서)"] + ["%s %s" % (_hms(t), s) for t, s in chap]
    if rest:
        L += ["", "■ 같은 시간에 다른 경마장을 보여 드려 화면에 없던 경주"] + ["· " + line(r) for r in rest]
    L += ["", FOOT, "", "#경마 #배당흐름 #AI관찰"]
    desc = "\n".join(L)
    note = []
    if not end:
        note.append("방송이 아직 진행 중이라 %s까지의 초안입니다." % time.strftime("%H:%M", time.localtime(now)))
    wait = [r for r in rs if r["state"] == "확인 중"]
    if wait:
        note.append("공식 결과를 아직 못 받은 경주(세지 않음): " + ", ".join("%s %d" % (r["venue"], r["no"]) for r in wait))
    for r in rs:
        if r["order"] and r.get("saved") and r["saved"] != r["order"]:
            note.append("%s %d경주: 우리 저장값 %s ↔ 공식 %s (공식 값을 씀)" % (r["venue"], r["no"], _c(r["saved"]), _c(r["order"])))
    note += ["공식 사이트 확인 실패 " + f for f in fail]
    if len(title) > 100:
        note.append("제목이 100자를 넘습니다(%d자)." % len(title))
    if len(desc) > 5000:
        note.append("설명이 5,000자를 넘습니다(%d자)." % len(desc))
    if (end or now) - bc["start"] > 11.5 * 3600:
        note.append("방송이 12시간에 가깝거나 넘었습니다. 12시간이 넘으면 다시보기가 저장되지 않을 수 있습니다.")
    return title, desc, note, wait


def _write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, p)


def main(argv):
    now, auto = time.time(), "--auto" in argv
    ymd = next((a for a in argv if re.fullmatch(r"\d{4}_\d\d_\d\d", a)), None)
    bcs = broadcasts(obs_events())
    if ymd or not auto:
        ymd = ymd or time.strftime("%Y_%m_%d")
        bcs = [b for b in bcs if time.strftime("%Y_%m_%d", time.localtime(b["start"])) == ymd]
    if auto and not bcs:
        return 0
    if not bcs:
        print("그날의 방송 기록이 OBS 에 없습니다.")
        return 1
    # 시험으로 잠깐 켠 방송이 뒤에 있어도 그날의 본방송(가장 긴 것)을 고른다. 자동은 마지막 방송의 날짜만 본다
    ymd = ymd or time.strftime("%Y_%m_%d", time.localtime(bcs[-1]["start"]))
    bcs = [b for b in bcs if time.strftime("%Y_%m_%d", time.localtime(b["start"])) == ymd]
    if auto and (bcs[-1]["stop"] is None or os.path.exists(os.path.join(LB.BASE, "youtube_out", "auto_live", "done", ymd + ".json"))):
        return 0                        # 방송을 자동으로 끝낸 날은 after_live.py 가 만들고 유튜브에도 올린다
    bc = max(bcs, key=lambda b: (b["stop"] or now) - b["start"])
    done = os.path.join(OUT_DIR, ymd + "_완성.txt")
    if auto and (os.path.exists(done) or now - bc["stop"] > 12 * 3600 or bc["stop"] - bc["start"] < 1800):
        return 0
    got = make(ymd, bc, now)
    if not got:
        if auto:
            return 0
        print("방송 시간 안에 발주한 경주가 없습니다.")
        return 1
    title, desc, note, wait, _ = got
    if len(bcs) > 1:
        note.append("이날 OBS 방송 시작이 %d번 있었습니다. 가장 긴 %s 방송으로 만들었으니, 끊겼다가 같은 방송으로 이어졌다면 시각을 확인해 주세요."
                    % (len(bcs), time.strftime("%H:%M", time.localtime(bc["start"]))))
    out = os.path.join(OUT_DIR, ymd + "_제목과_시간표.txt")
    _write(out, "[제목]\n%s\n\n[설명]\n%s\n\n[확인할 것 — 붙여 넣지 않습니다]\n%s\n" % (title, desc, "\n".join("· " + x for x in note) or "· 없음"))
    print(out)
    if bc["stop"] and (not wait or now - bc["stop"] > GIVE_UP):
        _write(done, time.strftime("%Y-%m-%d %H:%M:%S"))
        print("DONE")                   # broadcast_watch 가 이 글자를 보고 PC 에 알림창을 한 번 띄운다
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
