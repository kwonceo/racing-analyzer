# -*- coding: utf-8 -*-
"""한국 경마 방송 장면 (2026-12-25 대표 「한국 경마 방송 준비해봐」) — 127.0.0.1:8016 · OBS 브라우저 소스 1920×1080.

원칙(8014 live_board 와 같다)
  ① 경주 전 배당 = 사설 배당판 틱(odds_history · 대표 12/25 결정 「배당은 사설배당판으로 잡고」) — 한국 공식 실시간 출처가 없다
     (마사회 API 는 경주 후에만 · 12/25 부산 1R 1,040건 ↔ 발주 전 2R 0건). 출처 이름·주소·링크는 화면에 절대 안 쓴다 · 상한값 100.0 은 버린다.
     배당판이 경주 이름만 넘기고 배당은 끝난 경주 것을 띄우는 동안(12/25 실측 9분)은 「전환 대기」로 숨긴다.
  ② 배당은 **경주 후 마사회 공식 발표값**(API160_1 integratedInfo · 복승식)만 · 적중 판정은 analysis_log 결과 착순.
  ③ 추천 = 분석기 판정 명단(displayedCombos.quinellas) + 결론 상자(summaryBox) · 발주 뒤에는 발주 전 마지막 명단으로 고정.
  ④ 금칙어(BANNED)는 빈칸 · 사설판 이름·주소·권유 문구 없음.
데이터 analysis_log / odds_history / today_schedule(마사회 경주계획표 발주 시각 · 없으면 deadline_epoch) · 서버 요청 0 · 마사회 API 는 경주당 결과 뒤 1회(캐시).
실행 python tools/youtube/korea_board.py  →  http://127.0.0.1:8016/   (?date=YYYY_MM_DD 미리보기)
"""
import glob
import gzip
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overlay_facts as OF  # noqa: E402

BASE = os.environ.get("LIVE_BOARD_BASE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ALOG_DIR = os.path.join(BASE, "data", "analysis_log")
ODDS_DIR = os.path.join(BASE, "data", "odds_history")
PORT = int(os.environ.get("KOREA_BOARD_PORT", "8016"))
CHANNEL = os.environ.get("LIVE_BOARD_CHANNEL", "").strip()
VENUES = ("서울", "부산", "제주")
MEET = {"서울": "1", "제주": "2", "부산": "3"}
KRA_API_BASE = "https://apis.data.go.kr/B551015/API160_1/integratedInfo_1"
FACTS_ON = os.environ.get("KOREA_BOARD_FACTS", "1") != "0"   # 오른쪽 위 「분석기가 본 것」 칸 · 끄면 종전처럼 결과만
HOLD_AFTER_POST = 300          # 발주 뒤 이 시간(초)까지는 그 경주를 「지금 경주」로 둔다
BANNED = ["사세요", "사라", "확실", "보장", "무조건", "필승", "대박", "오늘의 픽", "수익", "회수율", "추천", "private", "asyukk", "dke-d11diw", "사설"]
STAT = {"banned_hit": 0, "kra_ok": 0, "kra_fail": 0, "pick_frozen": 0}
_PICK_LAST = {}                # (ymd, rk) -> 발주 전 마지막 명단(youtube_out/korea_picks_<날짜>.json 에도 저장)
_KRA = {}                      # (ymd, rk) -> {"q": {(a,b): odds}, "t": 시각} | {"fail": n, "t": 시각}
_LOCK = threading.Lock()
VER = int(os.path.getmtime(os.path.abspath(__file__)))   # 화면 코드가 바뀌면 OBS 안의 화면이 스스로 새로고침한다


def _channel():
    if CHANNEL:
        return CHANNEL
    try:
        with io.open(os.path.join(BASE, "youtube_out", "channel.txt"), encoding="utf-8-sig") as f:   # 8014 와 같은 파일
            return f.readline().strip()[:30]
    except Exception:
        return ""


def _today():
    return time.strftime("%Y_%m_%d")


def _key():
    k = (os.environ.get("KRA_API_KEY") or "").strip()
    if k:
        return k
    try:
        for ln in io.open(os.path.join(BASE, ".env"), encoding="utf-8"):
            if ln.strip().startswith("KRA_API_KEY"):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


def _scrub(o):
    if isinstance(o, str):
        for w in BANNED:
            if w in o:
                STAT["banned_hit"] += 1
                return ""
        return o
    if isinstance(o, list):
        return [_scrub(x) for x in o]
    if isinstance(o, dict):
        return {k: _scrub(v) for k, v in o.items()}
    return o


def _read(p):
    try:
        op = gzip.open if p.endswith(".gz") else io.open
        with op(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _pair(c):
    try:
        a, b = sorted(int(x) for x in c)
        return (a, b)
    except Exception:
        return None


# 🔴 [2026-12-26] 파일 이름을 바꿨다 — 옛 kra_cache.json 은 복승 칸에 삼복승 배당이 덮어써진 값이라 읽지 않는다
KRA_CACHE = os.path.join(BASE, "youtube_out", "kra_quinella_cache.json")
KRA_POOL = ("복승식", "복승")     # 이름이 똑같을 때만 — 「복승」 포함으로 찾으면 삼복승식·복연승식까지 걸린다
KRA_SUM = (1.2, 1.6)            # 복승 전 조합 1/배당 합(공제율 27% = 1.37 · 12/26 17경주 모두 1.37~1.38). 벗어나면 다른 승식이 섞인 값
_KRA_BUSY = set()              # 지금 받는 중인 경주
_KRA_GATE = threading.Lock()   # 마사회에는 한 번에 한 경주씩만 묻는다


def _kra_quinella(items):
    """마사회 응답(여러 승식이 한 목록)에서 복승식만 → {(a, b): 배당}. 합이 복승답지 않으면 None(틀린 배당을 「마사회 발표」로 내지 않는다)."""
    q = {}
    for it in items or []:
        if str(it.get("pool") or "").strip() not in KRA_POOL:
            continue
        p = _pair([it.get("chulNo"), it.get("chulNo2")])
        try:
            if p and float(it.get("odds") or 0) > 0:
                q[p] = float(it["odds"])
        except (TypeError, ValueError):
            pass
    if not q:
        return None
    if not KRA_SUM[0] <= sum(1 / o for o in q.values()) <= KRA_SUM[1]:
        STAT["kra_bad"] = STAT.get("kra_bad", 0) + 1
        return None
    return q


def _kra_load():
    try:
        for k, q in json.load(io.open(KRA_CACHE, encoding="utf-8")).items():
            y, v, n = k.split("|")
            _KRA[(y, v, int(n))] = {"q": {tuple(int(x) for x in c.split("+")): o for c, o in q.items()}, "t": time.time()}
    except Exception:
        pass


def _kra_save():
    try:
        d = {"%s|%s|%d" % k: {"%d+%d" % c: o for c, o in v["q"].items()} for k, v in list(_KRA.items()) if "q" in v}
        tmp = "%s.%d.tmp" % (KRA_CACHE, os.getpid())
        with io.open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False))
        os.replace(tmp, KRA_CACHE)
    except Exception as e:
        STAT["kra_err"] = "cache: " + str(e)[:80]


def _kra_q(ymd, venue, rno):
    """경주 후 마사회 공식 복승식 배당 — 경주당 성공 1회(파일에도 저장) · 실패는 2분 뒤 재시도.
    🔴 화면 요청 안에서 받지 않는다(2026-12-25) — 마사회 응답이 느려 처음 켤 때 화면이 1분 넘게 비었고,
       방송 중에도 경주가 끝날 때마다 화면이 멈출 수 있었다. 받는 동안은 「배당 확인 중」."""
    ck = (ymd, venue, rno)
    c = _KRA.get(ck)
    if c and ("q" in c or time.time() - c["t"] < 120):
        return c.get("q")
    if ck not in _KRA_BUSY:
        _KRA_BUSY.add(ck)

        def run():
            try:
                with _KRA_GATE:
                    if _kra_fetch(ymd, venue, rno):
                        _kra_save()
            finally:
                _KRA_BUSY.discard(ck)
        threading.Thread(target=run, daemon=True).start()
    return None


def _kra_fetch(ymd, venue, rno):
    ck = (ymd, venue, rno)
    key = _key()
    if not key:
        return None
    params = {"serviceKey": key, "numOfRows": "1500", "pageNo": "1", "meet": MEET[venue],
              "rc_date": ymd.replace("_", ""), "rc_no": str(rno), "_type": "json"}
    try:
        req = urllib.request.Request(KRA_API_BASE + "?" + urllib.parse.urlencode(params),
                                     headers={"User-Agent": "Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace"))
        items = ((((d.get("response") or {}).get("body") or {}).get("items") or {}).get("item")) or []
        if isinstance(items, dict):
            items = [items]
        q = _kra_quinella(items)
        if q:
            _KRA[ck] = {"q": q, "t": time.time()}
            STAT["kra_ok"] += 1
            return q
    except Exception as e:
        STAT["kra_err"] = "%s %s%s: %s" % (venue, rno, "R", str(e)[:80])
    STAT["kra_fail"] += 1
    _KRA[ck] = {"fail": 1, "t": time.time()}
    return None


SCHED_FILE = os.path.join(BASE, "data", "today_schedule.json")
SCHED_ON = os.environ.get("KOREA_BOARD_SCHED", "1") != "0"
POST_SLACK = 60                # 발주 뒤 이 시간(초)이 지난 틱은 이 경주 배당으로 안 쓴다
_SCHED = {"m": None, "ymd": None, "d": {}}


def _sched(ymd):
    """[2026-12-26] 마사회 경주계획표(서버가 today_schedule.json 에 넣은 것)의 발주 시각 — 오늘 것만.
    🔴 배당판이 다음 경주로 넘어가면 앞 경주 파일의 마감 시각이 다음 경주 것으로 덮인다(12/25 부산 4R 13:45 → 14:09 · 제주 4R 14:10 → 14:35)
       → 카운트다운이 25분 틀리고 발주 뒤에도 남의 배당이 그 경주 이름으로 보였다."""
    if not SCHED_ON:
        return {}
    try:
        m = os.path.getmtime(SCHED_FILE)
        if m != _SCHED["m"]:
            j = _read(SCHED_FILE) or {}
            if j.get("ymd"):               # 쓰는 중이라 못 읽었으면 앞엣것 유지
                d = {}
                for t in j.get("tracks") or []:
                    if t.get("category") == "korea" and t.get("venue") in VENUES:
                        for r in t.get("races") or []:
                            ep = r.get("postEpoch") or r.get("planEpoch")   # 한국은 계획표 시각이 planEpoch 에 온다
                            if r.get("raceNo") and ep:
                                d[(t["venue"], int(r["raceNo"]))] = float(ep)
                _SCHED.update(m=m, ymd=str(j["ymd"]), d=d)
    except Exception as e:
        STAT["sched_err"] = str(e)[:80]
    return _SCHED["d"] if _SCHED["ymd"] == ymd.replace("_", "") else {}


def _races(ymd):
    out = []
    sched = _sched(ymd)
    seen = set()
    for v in VENUES:
        for p in glob.glob(os.path.join(ALOG_DIR, "%s_%s_*경주.json" % (ymd, v))):
            m = re.search(r"_(\d+)경주\.json$", p)
            if not m:
                continue
            rno = int(m.group(1))
            base = os.path.basename(p)[:-5]
            oh = None
            for q in (os.path.join(ODDS_DIR, base + ".json"), os.path.join(ODDS_DIR, base + ".json.gz")):
                if os.path.exists(q):
                    oh = _read(q)
                    break
            post = sched.get((v, rno))
            if post:
                if oh and oh.get("deadline_epoch") and abs(float(oh["deadline_epoch"]) - post) > 120:
                    STAT["post_fixed"] = STAT.get("post_fixed", 0) + 1
                if oh:                     # 발주 뒤 틱은 다음 경주 배당일 수 있다
                    oh = dict(oh, snapshots=[s for s in oh.get("snapshots") or []
                                             if isinstance(s, dict) and float(s.get("t") or 0) <= post + POST_SLACK])
            else:
                post = (oh or {}).get("deadline_epoch")
            seen.add((v, rno))
            out.append({"venue": v, "rno": rno, "rk": "%s %d경주" % (v, rno), "path": p,
                        "post": float(post) if post else None, "oh": oh})
    for (v, rno), post in sched.items():   # 아직 분석이 없는 경주도 순서·카운트다운은 보인다
        if (v, rno) not in seen:
            out.append({"venue": v, "rno": rno, "rk": "%s %d경주" % (v, rno), "path": None, "post": post, "oh": None})
    out.sort(key=lambda r: (r["post"] or 0, r["venue"], r["rno"]))
    return out


ODDS_CAP = 100.0               # 사설판 표시 상한 — 정확히 이 값은 「모름」으로 본다(12/25 부산 2R 55조합 중 36개)
ODDS_REF_SEC = 300             # 이 시간(초) 전 틱과 비교해 변화율
ODDS_STALE_SEC = 90            # 마지막 틱이 이보다 오래되면 「갱신 지연」
DROP_MARK = 10.0               # 이만큼(%) 이상 내린 조합은 강조


def _odds_view(oh, picks):
    """[2026-12-25 대표 「배당은 사설배당판으로 잡고」] 경주 전 실시간 배당 — 출처 이름·주소는 화면에 안 쓴다.
    상한값(100.0)·0 은 버린다 · 인기 상위 8 · 우리 추천 조합 배당 · 5분 전 대비 변화율."""
    sn = [s for s in ((oh or {}).get("snapshots") or [])
          if isinstance(s, dict) and s.get("quinella") and not s.get("odds_suspect") and not s.get("next_race_blocked")]
    if not sn:
        return None

    def qm(s):
        out = {}
        for k, v in (s.get("quinella") or {}).items():
            p = _pair(str(k).replace("-", "+").split("+"))
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if p and 0 < v < ODDS_CAP:
                out[p] = v
        return out
    last = sn[-1]
    q1 = qm(last)
    if not q1:
        return None
    t1 = float(last.get("t") or 0)
    # 변화율 기준 틱은 「이 경주 배당」 구간 안에서만 고른다 — 배당판이 앞 경주 배당을 띄우던 틱(전환 대기)과 비교하면
    #   −86%·+104% 같은 엉터리가 나온다(12/25 제주 2R). 이웃 틱끼리 공통 조합의 절반 넘게 ±30% 밖이면 구간이 끊긴 것으로 본다.
    start = 0
    for i in range(len(sn) - 1, 0, -1):
        a_, b_ = qm(sn[i]), qm(sn[i - 1])
        ks = [k for k in a_ if k in b_]
        if len(ks) < 3 or sum(1 for k in ks if abs(a_[k] - b_[k]) <= 0.30 * b_[k]) / len(ks) < 0.5:
            start = i
            break
    ref = [s for s in sn[start:] if t1 - float(s.get("t") or 0) >= ODDS_REF_SEC]
    q0 = qm(ref[-1]) if ref else {}

    def row(p):
        v = q1.get(p)
        ch = round((v - q0[p]) / q0[p] * 100, 1) if (v and p in q0) else None
        return {"c": list(p), "o": v, "ch": ch, "dr": bool(ch is not None and ch <= -DROP_MARK)}
    # 말별 움직임 — 50배 이하 조합 중 5분 전보다 10%+ 내린 것이 절반 넘는 말(자막용)
    mv = {}
    for p, v in q1.items():
        if p in q0 and q0[p] <= 50:
            dn = (v - q0[p]) / q0[p] * 100 <= -DROP_MARK
            for h in p:
                a = mv.setdefault(h, [0, 0])
                a[0] += dn
                a[1] += 1
    mv = sorted(((n, t, h) for h, (n, t) in mv.items() if n >= 3 and n * 2 > t), reverse=True)
    top = [row(p) for p in sorted(q1, key=lambda p: q1[p])[:8]]
    mine = [row(p) for p in (picks or [])]
    return {"t": t1, "hm": time.strftime("%H:%M:%S", time.localtime(t1)), "stale": (time.time() - t1) > ODDS_STALE_SEC,
            "top": top, "mine": mine, "move": ({"h": mv[0][2], "n": mv[0][0], "of": mv[0][1]} if mv else None), "refMin": (round((t1 - float(ref[-1].get("t") or 0)) / 60) if ref else None)}


def _axis_of(q):
    """축·상대를 화면에 보이는 복승 명단에서 뽑는다 — 규칙은 app._summary_box 와 같다(가장 많이 든 말 · 같으면 먼저 나온 말).
    [2026-12-27 서울 2R] 저장된 축은 장수를 줄이기 전 명단에서 뽑혀, 보이는 3장 어디에도 없는 3번이 축으로 나왔다."""
    hs = [h for c in q for h in c]
    if not hs:
        return None, []
    axis = max(hs, key=lambda h: (hs.count(h), -hs.index(h)))
    return axis, [h for h in dict.fromkeys(hs) if h != axis][:3]


def _picks(an):
    cp = (an or {}).get("corePicks") or {}
    q = [p for p in (_pair(c) for c in ((cp.get("displayedCombos") or {}).get("quinellas") or [])) if p]
    axis, partners = _axis_of(q)
    return {"q": q, "axis": axis, "partners": partners, "facts": OF.facts(an, korea=True) if q and FACTS_ON else None, "at": str((cp.get("displayedCombos") or {}).get("at") or "")}


PICK_DIR = os.path.join(BASE, "youtube_out")
_PICK_READ = set()             # 파일에서 이미 불러온 날짜


def _pick_file(ymd):
    return os.path.join(PICK_DIR, "korea_picks_%s.json" % ymd)


def _pick_load(ymd):
    """[2026-12-27] 발주 전 명단을 파일에서 되살린다(날짜마다 처음 한 번). 메모리에만 있어서 화면을 다시 켜면
    서울 1R 처럼 발주 뒤 다시 분석된 경주가 「발주 뒤에 생긴 명단」으로 빠졌다. _LOCK 안에서 부른다."""
    if ymd in _PICK_READ:
        return
    _PICK_READ.add(ymd)
    p = _pick_file(ymd)
    if not os.path.exists(p):
        return
    try:
        with io.open(p, encoding="utf-8") as f:
            d = json.load(f)
        got = {(ymd, rk): dict(v, q=[tuple(c) for c in v["q"]]) for rk, v in d.items()}
    except Exception as e:
        STAT["pick_err"] = "load: " + str(e)[:80]
        try:                                  # 깨진 파일은 다음 저장이 덮기 전에 옆에 남긴다(원칙 9)
            shutil.copyfile(p, "%s.bad_%d" % (p, time.time()))
        except Exception:
            pass
        return
    for k, v in got.items():
        v["axis"], v["partners"] = _axis_of(v["q"])
        _PICK_LAST.setdefault(k, v)
    STAT["pick_restored"] = STAT.get("pick_restored", 0) + len(got)


def _pick_save(ymd):
    """그날 명단을 통째로 쓴다. 실패해도 화면은 계속 나온다. _LOCK 안에서 부른다."""
    try:
        d = {rk: v for (y, rk), v in _PICK_LAST.items() if y == ymd}
        os.makedirs(PICK_DIR, exist_ok=True)
        tmp = "%s.%d.tmp" % (_pick_file(ymd), os.getpid())
        with io.open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False))
        os.replace(tmp, _pick_file(ymd))
        STAT["pick_saved"] = STAT.get("pick_saved", 0) + 1
    except Exception as e:
        STAT["pick_err"] = "save: " + str(e)[:80]


def _live_facts(f, odds):
    """오버레이 분석에 배당판의 최근 움직임을 붙인다 — 많이 내린 조합 2개 · 돈이 들어온 말이 유력마 밖이면 복병."""
    o = odds or {}
    f = dict(f, drops=[], refMin=o.get("refMin"))
    if o.get("wait") or o.get("stale"):
        return f
    rows = {tuple(x["c"]): x for x in (o.get("mine") or []) + (o.get("top") or []) if x.get("dr") and x.get("o")}
    f["drops"] = [{"c": list(x["c"]), "o": x["o"], "ch": x["ch"]} for x in sorted(rows.values(), key=lambda x: x["ch"])[:2]]
    m = o.get("move")
    if m and m["h"] not in f["key"]:
        f["dark"] = [{"h": m["h"], "why": "배당 하락"}]
    return f


def _made_late(ymd, pk, post):
    """[2026-12-26] 명단이 발주 뒤에 만들어졌나 — 12/25 부산 7·8·10R·제주 6·7R 은 경주가 끝난 뒤 배당판이 떠서
    그때 명단이 생겼고, 그대로 채점하면 결과를 보고 적은 것과 같다. 시각을 모르면 늦은 것으로 본다(채점 안 함)."""
    if not post:
        return True
    try:
        return time.mktime(time.strptime(ymd + " " + pk["at"], "%Y_%m_%d %H:%M:%S")) > post + POST_SLACK
    except Exception:
        return True


def _result(an):
    r = (an or {}).get("result") or {}
    try:
        return [int(r["1st"]), int(r["2nd"]), int(r["3rd"])]
    except Exception:
        return None


def _tips(c, now, last):
    """[2026-12-26 대표 「화면만 내보내자」] 말하는 사람이 없으므로 화면이 스스로 설명한다 — 계산된 사실만 · 권유 없음."""
    if not c["post"]:
        return []
    left = c["post"] - now
    q = ["%d+%d" % tuple(x) for x in c["q"]]
    if left <= 0:
        return ["발주 시각이 지났습니다. 결과는 보통 7~13분 뒤에 나옵니다."] + (
            ["지금 보이는 %d조합은 발주 전에 분석기가 주목한 것입니다. 결과가 나와도 바꾸지 않습니다." % len(q)] if q else
            ["이 경주는 발주 전에 분석이 나오지 않아 성적에 넣지 않습니다."])
    if left <= 60 and q:
        return ["곧 출발합니다. 분석은 여기서 멈추고 발주 뒤에는 바꾸지 않습니다."]
    o = c.get("odds") or {}
    t = []
    m = o.get("move")
    if m and o.get("refMin") and not o.get("stale"):
        t.append("%d번이 들어간 주요 조합 %d개 중 %d개가 %d분 사이 10%% 넘게 내려갔습니다. %d번 쪽으로 돈이 더 몰렸다는 뜻이고, 들어온다는 뜻은 아닙니다."
                 % (m["h"], m["of"], m["n"], o["refMin"], m["h"]))
    if q and c.get("axis"):
        t.append("분석기는 %s번을 중심으로 복승 %d조합에 주목했습니다: %s. 발주 직전까지 바뀔 수 있습니다." % (c["axis"], len(q), " · ".join(q)))
    if last and left > 240:
        r_ = "-".join(str(x) for x in last["result"])
        nm = "%s %d경주" % (last["venue"], last["rno"])
        if last["hit"]:
            t.append("%s 결과 %s. 분석기가 주목한 %d조합 중 하나가 맞았습니다%s." % (nm, r_, len(last["q"]), ("(복승 %.1f배)" % last["pay"]) if last.get("pay") else ""))
        else:
            ax = last.get("axis")
            t.append("%s 결과 %s. 분석기가 주목한 조합은 빗나갔습니다.%s" % (nm, r_, "" if not ax else
                     " 중심으로 본 %s번은 %d착이었습니다." % (ax, last["result"].index(ax) + 1) if ax in last["result"] else " 중심으로 본 %s번은 3착 안에 들지 못했습니다." % ax))
    if o.get("top"):
        t.append("금색은 분석기가 가장 먼저 주목한 조합, 초록은 나머지입니다. 주황 테두리는 최근 %d분 사이 배당이 10%% 넘게 내려간 조합입니다." % (o.get("refMin") or 5))
        t.append("복승은 1·2등으로 들어올 두 마리를 순서 없이 맞히는 방식입니다. 배당이 낮을수록 많이 팔린 조합입니다.")
    else:
        t.append("배당과 분석은 보통 발주 25분 전부터 차례로 나옵니다." if left > 900 else "이 경주의 배당을 기다리는 중입니다. 들어오면 바로 표시합니다.")
        t.append("이 방송은 분석을 경주 전에 공개하고, 맞은 경주와 빗나간 경주를 모두 남깁니다.")
    return t


def state(qs):
    ymd = (qs.get("date") or [_today()])[0]
    if not re.fullmatch(r"\d{4}_\d{2}_\d{2}", ymd or ""):
        ymd = _today()
    now = time.time()
    races = _races(ymd)
    cards, done = [], []
    with _LOCK:
        _pick_load(ymd)
    for r in races:
        an = (_read(r["path"]) if r["path"] else None) or {}
        pk = _picks(an)
        ck = (ymd, r["rk"])
        with _LOCK:
            if r["post"] and now < r["post"]:
                if pk["q"] and _PICK_LAST.get(ck) != pk:
                    _PICK_LAST[ck] = pk
                    _pick_save(ymd)
            elif ck in _PICK_LAST:
                pk = _PICK_LAST[ck]           # 발주 뒤에는 발주 전 마지막 명단(원칙 27)
                STAT["pick_frozen"] += 1
            elif pk["q"] and _made_late(ymd, pk, r["post"]):
                pk = {"q": [], "axis": None, "partners": [], "facts": None}      # 발주 뒤에 생긴 명단은 보이지도 세지도 않는다
                STAT["pick_late"] = STAT.get("pick_late", 0) + 1
        res = _result(an)
        card = {"rk": r["rk"], "venue": r["venue"], "rno": r["rno"], "post": r["post"],
                "postHM": time.strftime("%H:%M", time.localtime(r["post"])) if r["post"] else None,
                "axis": pk["axis"], "partners": pk["partners"], "q": [list(x) for x in pk["q"]],
                "facts": pk.get("facts"),
                "result": res}
        if res:
            top2 = tuple(sorted(res[:2]))
            card["hit"] = top2 in set(pk["q"]) if pk["q"] else None
            kq = _kra_q(ymd, r["venue"], r["rno"])
            card["pay"] = (kq or {}).get(top2)
            card["paySrc"] = "마사회 발표" if card["pay"] else None
            done.append(card)
        card["_oh"] = r.get("oh")
        cards.append(card)
    cur = None
    for c in cards:
        if c["post"] and now < c["post"] + HOLD_AFTER_POST and not (c["result"] and now > c["post"] + 60):
            cur = c
            break
    if cur:
        try:
            cur["odds"] = _odds_view(cur.get("_oh"), [tuple(x) for x in cur["q"]])
            if cur["odds"]:
                _m1 = {tuple(t["c"]): t["o"] for t in cur["odds"]["top"]}
                for o in cards:
                    if o is cur or not o.get("post") or o["post"] > now:
                        continue
                    ov = _odds_view(o.get("_oh"), [])
                    _m0 = {tuple(t["c"]): t["o"] for t in (ov or {}).get("top") or []}
                    ks = [k for k in _m1 if k in _m0]
                    if len(ks) >= 5 and sum(1 for k in ks if abs(_m1[k] - _m0[k]) <= 0.15 * _m0[k]) / len(ks) >= 0.8:
                        cur["odds"] = {"wait": True, "prev": o["rk"]}
                        # 이 동안의 분석은 앞 경주 배당으로 만든 것이다 → 추천도 숨긴다
                        cur["q"], cur["axis"], cur["partners"], cur["facts"] = [], None, [], None
                        STAT["odds_wait"] = STAT.get("odds_wait", 0) + 1
                        break
        except Exception:
            cur["odds"] = None
    for c in cards:
        c.pop("_oh", None)
        if c is not cur:
            c.pop("facts", None)
    if cur and cur.get("facts"):
        cur["facts"] = _live_facts(cur["facts"], cur.get("odds"))
    # 발주는 끝났는데 결과가 아직인 경주 · 앞으로의 경주(시간표)
    brief = lambda c: {"venue": c["venue"], "rno": c["rno"], "hm": c["postHM"], "q": c["q"]}
    pend = [brief(c) for c in cards if c is not cur and not c["result"] and c["post"] and 0 <= now - c["post"] < 2400]
    nxt = [brief(c) for c in cards if c is not cur and c["post"] and c["post"] > now]
    graded = [c for c in done if c.get("hit") is not None]
    if cur:
        lg = [c for c in graded if c is not cur and c["post"] and 0 < now - c["post"] < 3600]
        cur["tips"] = _tips(cur, now, lg[-1] if lg else None)
    out = {"now": now, "ver": VER, "ymd": ymd, "channel": _channel(), "cur": cur,
           "done": list(reversed(done))[:8], "pend": pend[-2:], "next": nxt[:4], "left": len(nxt),
           "hits": [{"venue": c["venue"], "rno": c["rno"], "result": c["result"], "pay": c["pay"], "n": len(c["q"])} for c in graded if c["hit"]],
           "tickets": sum(len(c["q"]) for c in graded), "noPick": len(done) - len(graded),
           "tally": {"hit": sum(1 for c in graded if c["hit"]), "n": len(graded)},
           "stat": dict(STAT)}
    return _scrub(out)


PAGE = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>KOREA BOARD</title>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0}
html,body{width:1920px;height:1080px;overflow:hidden;background:#0b0f17;color:#e8eef6;font-family:"Noto Sans KR",sans-serif;font-variant-numeric:tabular-nums}
.top{height:72px;display:flex;align-items:center;gap:18px;padding:0 32px;border-bottom:1px solid #1c2638}
.top .ch{font-size:28px;font-weight:900}.top .ti{font-size:22px;color:#93a1b5}
.live{padding:4px 12px;border-radius:6px;background:#d92d2d;color:#fff;font-size:17px;font-weight:900}
.top .tl{margin-left:auto;font-size:22px;color:#c9d3e0}.top .tl b{color:#ffd23f;font-size:26px}.top .clk{margin-left:28px;font-size:24px;color:#c9d3e0}
.main{height:944px;display:flex;gap:32px;padding:32px}
.p{background:#131a26;border-radius:18px;display:flex;flex-direction:column;overflow:hidden}
.a{width:1040px}.b{flex:1}
.ph{height:110px;flex-shrink:0;padding:0 32px;display:flex;align-items:center;gap:18px;background:#182131}
.tag{padding:6px 14px;border-radius:8px;font-size:20px;font-weight:700;color:#fff;background:#b8321f}
.vn b{font-size:46px;font-weight:900}.vn span{display:block;font-size:17px;color:#93a1b5}
.cdw{margin-left:auto;text-align:right}.cdw .l{font-size:15px;color:#93a1b5}.cd{font-size:64px;font-weight:900;color:#ffd23f;line-height:1}.cd.off{color:#93a1b5;font-size:40px}
.bd{flex:1;padding:32px 40px;display:flex;flex-direction:column;gap:28px;overflow:hidden}
.sec .h{font-size:20px;color:#93a1b5;margin-bottom:14px}
.ax{display:flex;align-items:center;gap:22px}
.no{width:92px;height:92px;border-radius:16px;display:flex;align-items:center;justify-content:center;font-size:54px;font-weight:900;background:#2f6fe0;color:#fff}
.no.s{width:72px;height:72px;font-size:40px;background:#24324a}
.ax .x{font-size:24px;color:#93a1b5}
.qs{display:flex;flex-wrap:wrap;gap:16px}
.qq{padding:14px 26px;border-radius:12px;background:#17773f;font-size:40px;font-weight:900}
.qs.many{gap:10px}.qs.many .qq{padding:10px 14px;font-size:30px}.qs.many small{font-size:17px}
.sec .qq.h{background:#ffd23f;color:#111;font-size:inherit;margin:0}.qs .qq.h{font-size:40px}.qs.many .qq.h{font-size:30px}.qq.d{background:#1b2433;color:#7d8a9c}
.qq small{display:block;font-size:20px;font-weight:700;opacity:.9;margin-top:2px}.qq small.dr{color:#ffd98a}
.qq .rk{display:block;font-size:17px;font-weight:700;line-height:1.2;opacity:.85}.qq.f{background:#d6a324;color:#1c1400}.qq.f small{opacity:1}.qq.f small.dr{color:#7a1800}.qs.many .rk{font-size:15px}
.tp{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.tc{background:#1b2433;border-radius:10px;padding:10px 14px;display:flex;justify-content:space-between;align-items:baseline;font-size:26px;font-weight:700}
.tc b{font-weight:700}.tc.m b::before{content:"";display:inline-block;width:12px;height:22px;border-radius:4px;background:#2fb566;margin-right:10px;vertical-align:-2px}.tc.dr{box-shadow:inset 0 0 0 3px #e8590c}.tc i{font-style:normal;font-size:18px;color:#93a1b5}.tc i.dr{color:#ff9a4d;font-weight:900}
.st{font-size:16px;color:#93a1b5;margin-left:10px}.st.w{color:#ff9a4d}
.note{font-size:18px;color:#93a1b5;line-height:1.6}
.wait{flex:1;display:flex;align-items:center;justify-content:center;font-size:34px;color:#93a1b5;text-align:center;line-height:1.7}
.rw{display:flex;align-items:center;gap:16px;padding:18px 28px;border-bottom:1px solid #1c2638;font-size:24px}
.rw .rn{width:150px;font-weight:700}.rw .rs{width:170px;color:#c9d3e0}.rw .rq{flex:1;color:#93a1b5;font-size:20px}
.rw .rh{width:200px;text-align:right;font-weight:900}.rw .rh.y{color:#ffd23f}.rw .rh.n{color:#7d8a9c}
.nx{padding:16px 28px;background:#182131;margin-top:auto}.nx .h{font-size:18px;color:#93a1b5;margin-bottom:10px}
.nx .r{display:flex;gap:10px}.nx .c{flex:1;background:#131a26;border-radius:10px;padding:10px 6px;text-align:center;font-size:20px;font-weight:700}.nx .c b{display:block;font-size:26px;color:#ffd23f}
.fh{height:72px;padding:0 28px;display:flex;align-items:center;background:#182131;font-size:28px;font-weight:900}.fh i{margin-left:auto;font-style:normal;font-size:16px;font-weight:500;color:#93a1b5}
.fx{padding:6px 28px 14px;border-bottom:6px solid #0b0f17}
.fr{display:flex;align-items:center;gap:12px;min-height:66px;border-bottom:1px solid #1c2638;font-size:25px;font-weight:700}.fr:last-child{border:0}
.fr .k{width:112px;flex:none;font-size:20px;font-weight:500;color:#93a1b5}.fr small{font-size:18px;font-weight:500;color:#93a1b5}
.hb{min-width:50px;height:50px;padding:0 8px;border-radius:10px;display:inline-flex;align-items:center;justify-content:center;font-size:29px;font-weight:900;background:#2f6fe0}.hb.d{background:#8b3fc4}.hb.o{background:#1b2433;color:#93a1b5}
.fr em{font-style:normal;color:#ff9a4d}
#RH.sm{height:58px}#RH.sm b{font-size:24px!important}#RH.sm span{display:none}.sm2 .rw{padding:13px 28px;font-size:22px}
.cap{margin-top:auto;min-height:124px;background:#1f2b40;border-radius:14px;padding:20px 28px;font-size:29px;font-weight:700;line-height:1.5;display:flex;align-items:center;word-break:keep-all}
.sum{padding:40px;display:flex;flex-direction:column;gap:20px}.sum .b{font-size:64px;font-weight:900}.sum .b b{color:#ffd23f}.sum .s{font-size:26px;color:#c9d3e0}
.sum .r{display:flex;gap:28px;font-size:32px;font-weight:700;border-top:1px solid #1c2638;padding-top:16px}.sum .r b{margin-left:auto;color:#ffd23f}
.foot b{font-size:21px;font-weight:700;color:#e8eef6}.foot span{margin-left:auto}
.foot{height:64px;display:flex;align-items:center;padding:0 32px;font-size:16px;color:#93a1b5;margin-top:-32px}
#off{position:absolute;left:0;top:0;width:1920px;height:72px;background:#7a3b00;color:#fff;display:none;align-items:center;justify-content:center;font-size:28px;font-weight:900}
.flash{position:absolute;left:0;top:0;width:1920px;height:1080px;background:rgba(5,8,14,.86);display:none;align-items:center;justify-content:center}
.fc{background:#131a26;border:4px solid #ffd23f;border-radius:28px;padding:56px 90px;text-align:center}
.fc .t{font-size:40px;color:#ffd23f;font-weight:900}.fc .r{font-size:30px;margin-top:18px;color:#c9d3e0}.fc .p{font-size:120px;font-weight:900;margin-top:18px;background:none;display:block}
.fc .s{font-size:20px;color:#93a1b5;margin-top:14px}
</style></head><body>
<div class="top"><span class="live">LIVE</span><span class="ch" id="ch"></span><span class="ti">한국 경마 · 분석기 실시간</span>
<span class="tl" id="tl"></span><span class="clk" id="clk"></span></div>
<div class="main"><div class="p a" id="A"></div><div class="p b"><div id="X" style="display:none"></div><div class="ph" id="RH"><div class="vn"><b style="font-size:34px">오늘 결과</b><span>착순 · 마사회 발표 복승 배당(경주 후)</span></div></div><div id="B" style="flex:1;overflow:hidden"></div><div class="nx" id="N" style="display:none"></div></div></div>
<div class="foot"><b>정보·데이터 관찰용 | 베팅 권유 아님 | 19세 미만 시청 금지</b><span>경주 전 배당은 실제보다 늦을 수 있습니다 · 결과 배당은 마사회 공식 발표값</span></div>
<div class="flash" id="F"></div><div id="off">배당 연결을 다시 잡는 중입니다 · 화면의 배당은 잠시 전 값입니다</div>
<script>
let S=null,T0=0,SEEN={},OK=Date.now();const qs=location.search;
const pp=c=>c.join("+");
function mmss(s){if(s>=3600)return Math.floor(s/3600)+"시간 "+Math.floor(s%3600/60)+"분";s=Math.max(0,Math.round(s));return Math.floor(s/60)+"분 "+String(s%60).padStart(2,"0")+"초"}
function render(){if(!S)return;const now=S.now+(Date.now()-T0)/1000;
 document.getElementById("ch").textContent=S.channel||"";
 document.getElementById("clk").textContent=new Date(now*1000).toLocaleTimeString("ko-KR",{hour12:false});
 document.getElementById("tl").innerHTML=S.tally.n?("오늘 분석기 주목 적중 <b>"+S.tally.hit+" / "+S.tally.n+"</b>"):"";
 const c=S.cur,A=document.getElementById("A");
 if(!c&&(S.done||[]).length&&!(S.left>0)){const t=S.tally;A.innerHTML='<div class="sum"><div class="s">오늘 한국 경마 결산</div><div class="b">'+t.n+'경주 중 <b>'+t.hit+'경주</b> 적중</div><div class="s">발주 전에 공개한 '+S.tickets+'조합 중 '+t.hit+'조합이 맞았고, '+(t.n-t.hit)+'경주는 빗나갔습니다.'+(S.noPick?' 분석이 나오지 않은 '+S.noPick+'경주는 뺐습니다.':'')+((S.pend||[]).length?' 아직 결과를 기다리는 경주가 있어 숫자가 바뀔 수 있습니다.':'')+'</div>'+(S.hits||[]).slice(-7).map(d=>'<div class="r"><span>'+d.venue+' '+d.rno+'경주</span><span>'+d.result.join("-")+'</span><b>'+(d.pay?'복승 '+d.pay.toFixed(1)+'배':'적중')+'</b></div>').join("")+'<div class="s">시청해 주셔서 고맙습니다.</div></div>'}
 else if(!c){A.innerHTML='<div class="wait">다음 경주를 기다리고 있습니다'+((S.next||[])[0]?'<br><span style="font-size:44px;font-weight:900;color:#ffd23f">'+S.next[0].venue+' '+S.next[0].rno+'경주 · 발주 '+S.next[0].hm+'</span>':'')+'</div>'}
 else{const left=c.post?c.post-now:null;
  let cd=left==null?'<div class="cd off">발주 시각 확인 중</div>':left>0?'<div class="cd">'+mmss(left)+'</div>':'<div class="cd off">발주</div>';
  const far=left!=null&&left>1500&&!c.axis;
  let ax=c.axis?'<div class="ax"><div class="no">'+c.axis+'</div><span class="x">중심</span>'+(c.partners||[]).map(n=>'<div class="no s">'+n+'</div>').join("")+(c.partners&&c.partners.length?'<span class="x">함께 본 말</span>':'')+'</div>':'<div class="note">'+(far?'발주 20분쯤 전부터 분석이 나옵니다':'분석 준비 중')+'</div>';
  const top2=c.result?[c.result[0],c.result[1]].sort((a,b)=>a-b).join("+"):null;
  const O=c.odds,om={};if(O&&!O.wait&&!c.result)(O.mine||[]).forEach(m=>om[pp(m.c)]=m);
  const chs=m=>m&&m.ch!=null?((m.ch>0?'+':'')+m.ch.toFixed(0)+'%'):'';
  let q=(c.q&&c.q.length)?'<div class="qs'+(c.q.length>5?' many':'')+'">'+c.q.map((x,i)=>{const m=om[pp(x)];return '<div class="qq'+(top2?(pp(x)==top2?' h':' d'):i==0?' f':'')+'"><span class="rk">주목 '+(i+1)+'</span>'+pp(x)+(m&&m.o?'<small class="'+(m.dr?'dr':'')+'">'+m.o.toFixed(1)+'배 '+chs(m)+'</small>':'')+'</div>'}).join("")+'</div>':'<div class="note">분석 준비 중</div>';
  const qset={};(c.q||[]).forEach(x=>qset[pp(x)]=1);
  let tp='';if(O&&!c.result){tp=O.wait?'<div class="sec"><div class="h">복승 인기 순위</div><div class="note">배당판이 다음 경주로 넘어가는 중입니다 · 잠시 뒤 표시됩니다</div></div>':(O.top&&O.top.length?'<div class="sec"><div class="h">복승 인기 순위 <span class="st'+(O.stale&&!(left<=0)?' w':'')+'">배당 '+O.hm+(left!=null&&left<=0?' · 발주 전 마지막 배당':O.stale?' · 갱신 지연':'')+(O.refMin?' · 변화는 '+O.refMin+'분 전 대비':'')+'</span></div><div class="tp">'+O.top.map(t=>'<div class="tc'+(qset[pp(t.c)]?' m':'')+(t.dr?' dr':'')+'"><b>'+pp(t.c)+'</b> <span>'+t.o.toFixed(1)+'<i class="'+(t.dr?'dr':'')+'"> '+chs(t)+'</i></span></div>').join("")+'</div></div>':'')}
  A.innerHTML='<div class="ph"><span class="tag">한국</span><div class="vn"><b>'+c.venue+' '+c.rno+'경주</b><span>'+(c.postHM?c.postHM+' 발주':'')+'</span></div><div class="cdw"><div class="l">'+(left!=null&&left<=0?'':'발주까지')+'</div>'+cd+'</div></div>'+
   '<div class="bd"><div class="sec"><div class="h">분석기가 주목한 말</div>'+ax+'</div><div class="sec"><div class="h">분석기가 주목한 복승 '+((c.q||[]).length?(c.q.length+'조합'):'')+'</div>'+q+'</div>'+tp+
   (c.result?'<div class="sec"><div class="h">결과</div><div style="font-size:44px;font-weight:900">'+c.result.join(" - ")+'</div></div>':'')+
   ((tl)=>tl.length?'<div class="cap">'+tl[Math.floor(now/12)%tl.length]+'</div>':'')((c.tips||[]).filter(x=>x))+'</div>'}
 // [2026-12-27 대표] 오버레이 분석을 오른쪽 위에 — 지금 경주의 분석이 있을 때만 · 없으면 종전처럼 결과가 전체를 쓴다
 const f=c&&!c.result&&c.facts,X=document.getElementById("X");X.style.display=f?"block":"none";
 document.getElementById("RH").classList.toggle("sm",!!f);
 if(f){const hb=(n,k)=>'<span class="hb'+(k?' '+k:'')+'">'+n+'</span>',row=(k,v)=>'<div class="fr"><span class="k">'+k+'</span>'+v+'</div>';
  X.innerHTML='<div class="fh">분석기가 본 것<i>'+c.venue+' '+c.rno+'경주'+(c.post&&c.post<=now?' · 발주 전 분석':'')+'</i></div><div class="fx">'+
   row("유력마",f.key.map(n=>hb(n)).join(""))+
   (f.dark.length?row("복병",f.dark.map(d=>hb(d.h,"d")+'<small>'+d.why+'</small>').join("")):'')+
   (f.drops.length?row("돈 움직임",f.drops.map(d=>'<span>'+pp(d.c)+' <em>'+d.o.toFixed(1)+'배 '+d.ch.toFixed(0)+'%</em></span>').join("<small>·</small>")+(f.refMin?'<small>'+f.refMin+'분 전 대비</small>':'')):'')+
   (f.trio.length?row("삼복승 참고",f.trio.map(t=>'<span>'+pp(t.c)+(t.ins?' <small>보조</small>':'')+'</span>').join("<small>·</small>")):'')+
   (f.out.length?row("뺀 말",f.out.map(n=>hb(n,"o")).join("")):'')+
   (f.noForm?row("분석 근거",'<small>지난 성적 자료 없이 배당 흐름만 보고 낸 분석입니다</small>'):'')+'</div>'}
 const N=document.getElementById("N"),nx=S.next||[];N.style.display=nx.length?"block":"none";
 N.innerHTML='<div class="h">다음 경주 · 남은 '+(S.left||0)+'경주</div><div class="r">'+nx.map(d=>'<div class="c"><b>'+d.hm+'</b>'+d.venue+' '+d.rno+'R</div>').join("")+'</div>';
 const B=document.getElementById("B"),pd=S.pend||[];B.classList.toggle("sm2",!!f);
 B.innerHTML=pd.slice().reverse().map(d=>'<div class="rw"><span class="rn">'+d.venue+' '+d.rno+'R</span><span class="rs">결과 대기</span><span class="rq">'+(d.q||[]).map(pp).join(" · ")+'</span><span class="rh n">'+d.hm+' 발주</span></div>').join("")+((S.done||[]).slice(0,8-pd.length).map(d=>'<div class="rw"><span class="rn">'+d.venue+' '+d.rno+'R</span><span class="rs">'+(d.result||[]).join("-")+'</span><span class="rq">'+(d.q||[]).map(pp).join(" · ")+'</span><span class="rh '+(d.hit?'y':'n')+'">'+(d.hit==null?'분석 없음':d.hit?('적중 '+(d.pay?d.pay.toFixed(1)+'배':'배당 확인 중')):'빗나감')+'</span></div>').join("")||(pd.length?"":'<div class="wait" style="font-size:24px;padding-top:120px">아직 끝난 경주가 없습니다</div>'));
 if(f){const lim=B.getBoundingClientRect().bottom+1;[...B.children].forEach(e=>{if(e.getBoundingClientRect().bottom>lim)e.style.display="none"})}   // 반쯤 잘린 줄은 통째로 감춘다
 const F=document.getElementById("F");const h=(S.done||[]).find(d=>d.hit&&d.pay&&!SEEN[d.rk]);
 if(h){SEEN[h.rk]=Date.now();F.innerHTML='<div class="fc"><div class="t">분석기 주목 적중</div><div class="r">'+h.venue+' '+h.rno+'경주 · '+h.result.join(" - ")+'</div><div class="p">복승 '+h.pay.toFixed(1)+'배</div><div class="s">마사회 발표 배당 · 주목한 '+(h.q||[]).length+'조합 중 '+pp([h.result[0],h.result[1]].sort((a,b)=>a-b))+'</div></div>';F.style.display="flex";setTimeout(()=>F.style.display="none",20000)}
}
async function poll(){try{const r=await fetch("/api/state"+qs,{cache:"no-store"});if(!r.ok)throw 0;const j=await r.json();if(S&&S.ver&&j.ver&&S.ver!=j.ver){location.reload();return}S=j;T0=Date.now();OK=T0;
 if(!poll.init){(S.done||[]).forEach(d=>{if(d.hit&&d.pay)SEEN[d.rk]=1});poll.init=1}render()}catch(e){}}
poll();setInterval(()=>{document.getElementById("off").style.display=Date.now()-OK>25000?"flex":"none"},1000);setInterval(poll,5000);setInterval(render,1000);
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if u.path == "/api/state":
            try:
                return self._send(200, json.dumps(state(parse_qs(u.query)), ensure_ascii=False), "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)[:200]}), "application/json")
        if u.path == "/api/stat":
            return self._send(200, json.dumps(STAT), "application/json")
        return self._send(404, "not found", "text/plain")


def main():
    _kra_load()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print("[한국 방송화면] http://127.0.0.1:%d/" % PORT)
    srv.serve_forever()


if __name__ == "__main__":
    main()
