# -*- coding: utf-8 -*-
"""
유튜브 실시간 방송 화면 (2026-12-04 대표 승인 · 1단계 · 2026-12-05 배당판 형식으로 개편)

  경륜 · 지방경마 두 경주를 한 화면(1920×1080)에 나란히 띄운다. OBS 「브라우저 소스」로 잡는다.
  실행  python -u tools/youtube/live_board.py        → http://127.0.0.1:8014/   (127.0.0.1 전용)
        LIVE_BOARD_PORT 로 포트 변경 · ?c=<경륜 경주키>&h=<경마 경주키> 로 수동 고정 · &date=YYYY_MM_DD 로 지난 날짜
        LIVE_BOARD_CHANNEL 에 채널 이름을 넣으면 위쪽에 표시(비우면 숨김)

  화면 (설계 시안 https://claude.ai/artifact/CbYRWARtQQh1zkLknS7EEU · 대표 「좋아 변경해」)
   장면 0 대기    앞으로 1시간 안에 경주가 없음 → 다음 경주 카운트다운 · 오늘 일정 · 보는 법
   종목 분리     /  = 지방경마만 · /cycle = 경륜만(2026-12-27 대표 「경륜과 지방경마는 따로 방송」) · 왼쪽 예상평 · 오른쪽 배당표
   칸 대기       발주 10분 넘게 남은 칸 · 경주가 없는 칸 → 예상평·출전표·오늘 결과를 WAIT_PAGE_SEC 마다 넘긴다(waiting_content.py)
                 왼쪽은 늘 경륜 · 오른쪽은 늘 지방경마(2026-12-26 대표 「경륜 따로 경마 따로」)
   장면 1 평소    번호×번호 복승 격자표 + 단승 열(경륜은 차량별 지지율) · 분석기 맛보기
   장면 2 돈 몰림  마감 급락 알림(logs/late_drop)이 있으면 주황 띠 · 그 번호 줄 강조
   장면 3 결과    발주 후 5분 · 정답 칸 노랑 · 회원 추천 적중/빗나감 그대로
   결과 확정 팝업  결과가 늦게 들어와도(실측 발주 뒤 12~35분) 확정되는 순간 그 종목 판에 「회원 추천 적중」 카드(FLASH_SEC)
                 · 빗나감은 카드 없이 「직전 결과」 줄에만 · 오늘 적중 n/m 경주 (2026-12-06 대표 「확정되면 바로 적중 표시」)
   배당판과 같은 것은 「보는 방식」뿐 — 로고·색·글꼴·이름은 우리 것 · 사설 배당판 화면은 쓰지 않는다

  🔒 원칙 (docs/youtube_plan.html)
   ① 배당은 공식 공개 출처만(SRC_ALLOW). 사설 배당판(private 등)은 읽지 않는다 → 계수 blocked_src
   ② 화면으로 나가는 모든 글자를 금칙어 검사(BANNED) → 걸리면 그 칸을 비운다 → 계수 banned_hit
   ③ 회원 추천 공개(2026-12-06 대표 결정 · 회원 유치) — 판정 명단 analysis_log corePicks.displayedCombos 를 읽는다.
      카톡 발송 기록 파일(data/kakao_sent)은 아직 열지 않는다. 결과·배당은 data/race_results(공식 확정)만
   ④ 본 서버(8011)·추천 경로 무변경 — 저장 파일 읽기만(서버에 요청하지 않는다)
"""
import os, sys, io, json, time, re, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import waiting_content as WC  # noqa: E402
import overlay_facts as OF  # noqa: E402
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cancel_suspect as CS  # noqa: E402

BASE = os.environ.get("LIVE_BOARD_BASE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # 미리보기: 원본 폴더 코드를 운영 데이터로 띄울 때
ODDS_DIR = os.path.join(BASE, "data", "odds_history")
LATE_DIR = os.path.join(BASE, "logs", "late_drop")
SCHED_FILE = os.path.join(BASE, "data", "today_schedule.json")
ALOG_DIR = os.path.join(BASE, "data", "analysis_log")
PORT = int(os.environ.get("LIVE_BOARD_PORT", "8014"))
CHANNEL = os.environ.get("LIVE_BOARD_CHANNEL", "").strip()
CHANNEL_FILE = os.path.join(BASE, "youtube_out", "channel.txt")   # 채널 이름 한 줄 — 넣으면 재시작 없이 바로 화면에 나온다(없으면 숨김)
SHOW_PICKS = True            # 대표 「최초에는 픽을 맛보기로 띄운다」 · 끄려면 False
SHOW_FACTS = os.environ.get("LIVE_BOARD_FACTS", "1") != "0"   # 아래 줄에 오버레이 분석(유력마·복병·신호)을 함께 보인다(2026-12-27 대표)
HOLD_AFTER_POST = 300        # 발주 뒤 결과까지 이 시간(초) 동안 그 경주를 유지
ACTIVE_BEFORE = 600          # 발주 이 시간(초) 전부터 배당표를 켠다(그 전은 대기 장면)

SRC_ALLOW = {"oddspark", "netkeiba", "keirinjp", "keirin.jp", "keiba.go.jp", "keiba"}
BANNED = ["사세요", "사라", "확실", "보장", "무조건", "필승", "대박", "오늘의 픽", "수익", "회수율", "private", "asyukk",
          "place_type", "http", "www.", ".com", ".kr", "사설"]
MONEY_BASE_SEC = 180         # 돈 몰림 공식 재확인: 알림 시점 공식 틱 ↔ 그 3분 전 공식 틱
MONEY_OFFICIAL_DROP = 15.0   # 공식 틱으로 이만큼(%) 이상 내린 조합만 띠에 싣는다(카톡 문턱 25 보다 느슨 · 확인용)
RES_DIR = os.path.join(BASE, "data", "race_results")
KAKAO_DIR = os.path.join(BASE, "data", "kakao_sent")
PROOF_DIR = os.path.join(BASE, "youtube_out", "proof")
# 대표 2026-12-07 「고배당을 맞혔는데 우리가 추천했다는 걸 어떻게 보여주나 · 의심할 수 있다」
#  ① 적중 카드에 그 조합이 회원 카톡으로 **실제로 나간 시각**(5분 전 정식 / 변경 알림)을 적는다
#     — 나고야 9R 3-8 은 5분 전 카톡에 없었고 마감 약 2분 전 변경 알림으로 추가됐다. 「5분 전 조합」이라 적으면 사실과 다르다
#  ② 카톡이 나가면 방송 화면 아래 띠에 발송 기록을 띄우고(라이브 영상이 증거), 발주 직전 화면을 찍어 적중 카드에 붙인다
PROOF_BEFORE = int(os.environ.get("LIVE_BOARD_PROOF_BEFORE", "80"))   # 발주 이 초 안에 들어오면 화면을 한 번 찍는다
_KAKAO_CACHE = {}            # ymd -> (mtime, list)
_PROOF_DONE = set()          # (ymd, rk)
_PROV_SEEN = set()           # (ymd, rk, combo) — 계수기는 조합당 한 번
FLASH_SEC = int(os.environ.get("LIVE_BOARD_FLASH_SEC", "75"))               # 결과 확정 뒤 이 시간(초) 동안 「적중」 카드를 띄운다(확정 시각 = race_results 파일 시각)
# [2026-12-07 대표 「제안대로」] 고배당은 크게 · 본전권은 작게 · 카드 시간은 「처음 화면에 뜬 때」부터 센다.
BIG_PAY = float(os.environ.get("LIVE_BOARD_BIG_PAY", "10"))          # 이 배당 이상 적중 = 「고배당 적중」 카드
SMALL_PAY = float(os.environ.get("LIVE_BOARD_SMALL_PAY", "2"))       # 이 배당 미만 적중 = 카드 없이 띠에 「본전 미만」
BIG_FLASH_SEC = int(os.environ.get("LIVE_BOARD_BIG_FLASH_SEC", "120"))
FLASH_PENDING_SEC = int(os.environ.get("LIVE_BOARD_FLASH_PENDING_SEC", "2400"))   # 확정 뒤 이 시간 안이면 화면이 비는 때를 기다려 띄운다
HIGHLIGHT_DAYS = int(os.environ.get("LIVE_BOARD_HIGHLIGHT_DAYS", "30"))
STAT = {"blocked_src": 0, "banned_hit": 0, "sched_fail": 0, "money_unconfirmed": 0,
        "result_flash": 0, "result_seen": 0, "big_flash": 0, "small_hit": 0, "flash_wait": 0,
        "late_view": 0, "late_move": 0, "proof_shot": 0, "proof_fail": 0, "prov_found": 0, "prov_missing": 0}
# 대표 2026-12-07 「처음 저배당으로 시작해서 중간에 크게 바뀌는 게 없었다」 — 실측 10분 전↔5분 전 1번 인기 같음 89~91%.
# 판이 움직이는 건 마지막 1~2분이라, 발주 LATE_SEC 안에서는 「2분 전 대비」로 칸을 칠하고 위 줄에 움직인 칸을 적는다.
LATE_SEC = int(os.environ.get("LIVE_BOARD_LATE_SEC", "120"))
LATE_DROP = float(os.environ.get("LIVE_BOARD_LATE_DROP", "0.10"))
LATE_MAX_ODDS = float(os.environ.get("LIVE_BOARD_LATE_MAX_ODDS", "100"))   # 이보다 큰 배당은 소액에도 출렁여 뺀다
CANCEL_BEFORE = 420           # 발주 7분 전부터만 본다(공식 배당은 10분 전쯤부터 모이므로 그전엔 0회가 정상)
_LATE_SEEN = set()           # (rk, "view"|"move") — 계수기는 경주당 한 번(원칙 23)
_FLASH_FIRST = {}            # (ymd, rk) -> 카드를 처음 띄운 시각(재기동하면 비워져 PENDING 안의 적중은 한 번 더 뜬다)
_HL = {"t": 0, "data": None, "busy": False}
_EVAL = {}                   # (ymd, rk) -> 회원 추천 채점(결과가 들어온 뒤엔 바뀌지 않으므로 한 번만 읽는다)
_FLASH_SEEN = set()
_PICK_LAST = {}               # rk -> 발주 전 마지막 맛보기 픽(발주 뒤 고정용 · 재기동하면 비워진다)
_BLOCKED_SEEN = set()        # blocked_src 는 (경주·틱) 한 번만 센다 — 폴링마다 늘면 「새로 막힌 것」이 안 보인다


def _channel():
    if CHANNEL:
        return CHANNEL
    try:
        with io.open(CHANNEL_FILE, encoding="utf-8-sig") as f:
            return f.readline().strip()[:30]
    except Exception:
        return ""


def _today():
    return time.strftime("%Y_%m_%d")


def _clean(s):
    """금칙어가 있으면 빈 문자열(원칙 ②)."""
    s = "" if s is None else str(s)
    low = s.lower()
    for w in BANNED:
        if w in low:
            STAT["banned_hit"] += 1
            return ""
    return s


def _scrub(o):
    if isinstance(o, dict):
        return {k: _scrub(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_scrub(v) for v in o]
    if isinstance(o, str):
        return _clean(o)
    return o


def _venue_name(v):
    return re.sub(r"경륜$", "", str(v or ""))


CYCLE_NONE = {"v": False}      # 오늘 경륜 개최가 없다고 서버가 확인했나(일정을 못 받은 것과 다르다)


def _schedule():
    """오늘 일정 = 서버가 저장한 data/today_schedule.json(파일 읽기 · 서버 부하 0).
    ⚠ /api/multi/dashboard 는 응답 18~60초+ 라 쓰지 않는다(2026-12-04 실측)."""
    CYCLE_NONE["v"] = False
    try:
        with io.open(SCHED_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        STAT["sched_fail"] = STAT.get("sched_fail", 0) + 1
        return [], []
    if str(d.get("ymd")) != time.strftime("%Y%m%d"):
        return [], []
    CYCLE_NONE["v"] = d.get("cycleNone") is True
    cards, venues = [], []
    for tr in d.get("tracks") or []:
        sp = tr.get("sport")
        kind = "c" if sp == "cycle" else ("h" if sp == "horse" and tr.get("category") == "japan_local" else None)
        if not kind:
            continue
        races = [rc for rc in (tr.get("races") or []) if rc.get("postEpoch")]
        if not races:
            continue
        for rc in races:
            cards.append({"kind": kind, "venue": tr.get("venue"), "raceNo": rc.get("raceNo"),
                          "postTime": rc.get("postTime"), "postEpoch": float(rc["postEpoch"]),
                          "raceKey": "%s %s경주" % (tr.get("venue"), rc.get("raceNo"))})
        venues.append({"kind": kind, "name": _venue_name(tr.get("venue")), "n": len(races),
                       "first": races[0].get("postTime"), "last": races[-1].get("postTime"),
                       "start": float(races[0]["postEpoch"]), "end": float(races[-1]["postEpoch"])})
    venues.sort(key=lambda v: v["start"])
    return cards, venues


def _read_json(p):
    if not os.path.exists(p):
        return None
    for _ in range(3):
        try:
            with io.open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            time.sleep(0.15)          # 서버가 쓰는 중일 수 있다 — 읽기만 하므로 다시 시도
    return None


def _alog_picks(rk, ymd):
    d = _read_json(os.path.join(ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_"))))
    if not d:
        return None
    cp = d.get("corePicks") or {}
    kh = cp.get("keyHorses") or d.get("keyHorses") or []
    fq = cp.get("finalQuinellas") or []
    pair = fq[0].get("combo") if fq and isinstance(fq[0], dict) else None
    # 대표 2026-12-07 「배당판에 색이 있어야 — 어떤 게 유력이고 추천인지 구분이 어렵다」
    # rec = 판정 명단(displayedCombos.quinellas · T-5 뒤로는 회원 카톡 수신분과 같은 명단) · kh = 유력마 상위 3
    rec = _combos(((cp.get("displayedCombos") or {}).get("quinellas")), 2)
    trio = _combos(((cp.get("displayedCombos") or {}).get("trifectas")), 3)
    # 대표 2026-12-09 — 초록 칸 = 회원이 실제로 받은 명단(T-5 카톡 + 변경 카톡). 판정 명단과 오늘 22경주 중 11경주가 달랐다
    # (막판 변경 카톡으로 보낸 조합이 판정 명단에서 빠짐 · 미즈사와 5R 5+10 ↔ 5+8). 발송 기록이 없으면(T-5 전) 종전 판정 명단.
    ms = _member_set(rk, ymd) if MEMBER_GREEN else None
    if ms is not None:
        rec, trio = ms["q"], ms["t"]
        STAT["rec_member"] = STAT.get("rec_member", 0) + 1
    else:
        STAT["rec_judge"] = STAT.get("rec_judge", 0) + 1
    khs = []
    for x in kh[:3]:
        try:
            khs.append(int(x))
        except (TypeError, ValueError):
            pass
    if not kh and not pair and not rec:
        return None
    # 대표 2026-12-25 「일본 경마·경륜도 한국처럼 배당 밑에 추천 마권」 — trio·src 를 실어 격자표 아래 마권 줄로 낸다
    return {"axis": kh[0] if kh else None, "pair": pair, "rec": rec, "trio": trio, "kh": khs,
            "src": "member" if ms is not None else "judge",
            "facts": OF.facts(d) if SHOW_FACTS else None}


def _combos(lst, n):
    out = []
    for c in lst or []:
        if isinstance(c, dict):
            c = c.get("combo")
        try:
            c = sorted(int(x) for x in c)
        except Exception:
            continue
        if len(c) == n and c not in out:
            out.append(c)
    return out


def _hit_pay(ev):
    """적중 배당(공식 확정만) — 복승·삼복승 중 큰 값. 없으면 0(배당 미확정 적중)."""
    best = 0.0
    for k in ("qPay", "tPay"):
        try:
            best = max(best, float(ev.get(k) or 0))
        except (TypeError, ValueError):
            pass
    return best


_COMBO_RE = re.compile(r"\d+(?:\+\d+)+")


def _cj(c):
    return "-".join(str(x) for x in sorted(int(y) for y in c))


CARD_V2_MARK = "━ 왜 이렇게 골랐나"     # 새 카톡 카드(app.py _kakao_card_v2 · tools/kakao_card.py) 표식
CARD_TEXT_SCORE = os.environ.get("LIVE_BOARD_CARD_TEXT", "1") != "0"
# 새 카드에서 「사는 조합」이 실리는 줄 머리 — tools/kakao_card.py 의 rec 줄과 같다.
#   「· 삼복승 참고」 와 「━ 왜」 아래(뺀 짝 참고 등)는 사는 것이 아니라 세지 않는다.
_CARD_Q_HEADS = ("✅ 복승", "💎 고배당 한 장", "🐎 복병 한 장", "💥 고배당 한 장", "🎯 한방 승부")
_CARD_T_HEADS = ("🎯 삼복승", "🎯 3등 노림 삼복승")


def _card_buys(text):
    """새 카드 글 → 회원이 산 복승·삼복승(["a-b"], ["a-b-c"]). 새 카드가 아니면 None.
    [2026-12-11 대표 「고쳐」] 발송 기록의 sentQuinellas 는 finalQuinellas+💎 라 새 카드(판정 명단으로 보냄)와
    76건 중 53건이 달랐고, 삼복승 줄 머리도 바뀌어 삼복승 적중을 하나도 못 셌다 ⇒ 회원이 본 글 자체를 읽는다."""
    if not text or CARD_V2_MARK not in text:
        return None
    q, t, st = [], [], None
    for ln in text.split(CARD_V2_MARK)[0].split("\n"):
        s = ln.strip()
        if s.startswith(_CARD_T_HEADS):
            st = "t"
        elif s.startswith(_CARD_Q_HEADS):
            st = "q"
        elif not (ln.startswith("   ") and st):
            st = None                                  # 들여쓴 이어지는 줄만 앞 머리를 따른다
        if not st:
            continue
        for m in _COMBO_RE.findall(s):
            n = m.count("+")
            c = _cj(m.split("+"))
            if st == "q" and n == 1 and c not in q:
                q.append(c)
            elif st == "t" and n == 2 and c not in t:
                t.append(c)
    STAT["card_text"] = STAT.get("card_text", 0) + 1
    return q, t


_AMT_RE = re.compile(r"(\d+)\+(\d+) ([\d,]+)원")


def _split_amounts(text):
    """카톡의 「💰 … 1만원 나눠 사기」 금액 → {"a-b": 원}. 없으면 None(tools/kakao_card.split_lines 와 같은 모양)."""
    out, on = {}, False
    for ln in (text or "").split("\n"):
        if ln.startswith("💰") and "1만원 나눠 사기" in ln:
            on = True
        elif on and ln.startswith("   ") and _AMT_RE.search(ln):
            for a, b, w in _AMT_RE.findall(ln):
                out[_cj((a, b))] = int(w.replace(",", ""))
        elif on:
            break
    return out or None


def _kakao_events(rk, ymd):
    """그 경주의 회원 카톡 발송 기록(성공분만) → 시각순 [{t, hm, phase, qAdd, qDel, tAdd, tDel}]."""
    p = os.path.join(KAKAO_DIR, ymd.replace("_", "") + ".json")
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return []
    c = _KAKAO_CACHE.get(ymd)
    if not c or c[0] != mt:
        c = (mt, _read_json(p) or [])
        _KAKAO_CACHE[ymd] = c
    out = []
    for x in c[1] if isinstance(c[1], list) else []:
        if not isinstance(x, dict) or x.get("raceKey") != rk or x.get("kakaoOk") is False:
            continue
        t = x.get("sentEpoch")
        if not isinstance(t, (int, float)):
            continue
        e = {"t": t, "hm": time.strftime("%H:%M:%S", time.localtime(t)), "phase": x.get("phase") or "",
             "qAdd": [], "qDel": [], "tAdd": [], "tDel": []}
        _cb = _card_buys(x.get("text")) if (CARD_TEXT_SCORE and e["phase"].startswith("T-")) else None
        if _cb is not None:
            e["qAdd"], e["tAdd"] = list(_cb[0]), list(_cb[1])
        elif e["phase"].startswith("T-"):
            for q in (x.get("sentQuinellas") or []) + (x.get("sentDia") or []):
                try:
                    e["qAdd"].append(_cj(q.get("combo") if isinstance(q, dict) else q))
                except Exception:
                    pass
            for line in (x.get("text") or "").split("\n"):
                if line.strip().startswith("삼복승") and "참고" not in line:
                    e["tAdd"] += [_cj(m.split("+")) for m in _COMBO_RE.findall(line) if m.count("+") == 2]
        else:
            for line in (x.get("text") or "").split("\n"):
                hd = line.split(":")[0].strip()
                key = {"복승 추가": "qAdd", "복승 추가 방어": "qAdd", "복승 제외": "qDel",
                       "삼복승 추가": "tAdd", "삼복승 제외": "tDel"}.get(hd)
                if key:
                    e[key] += [_cj(m.split("+")) for m in _COMBO_RE.findall(line.split(":", 1)[1])]
        e["amt"] = _split_amounts(x.get("text"))
        if any(e[k] for k in ("qAdd", "qDel", "tAdd", "tDel")):
            out.append(e)
    out.sort(key=lambda e: e["t"])
    return out


MEMBER_GREEN = os.environ.get("LIVE_BOARD_MEMBER_GREEN", "1") != "0"


def _member_set(rk, ymd, until=None):
    """회원이 실제로 받은 명단 — T-5 카톡 + 즉시변경 추가/제외를 시각순으로 접는다.
    반환 {"q": [[a,b],..], "t": [[a,b,c],..]} · 발송 기록이 없으면 None(그때는 판정 명단으로 대신한다 · 계수 rec_judge/eval_judge)."""
    evts = [e for e in _kakao_events(rk, ymd) if until is None or e["t"] <= until]
    if not evts:
        return None
    q, t = [], []
    for e in evts:
        for lst, add, dele in ((q, e["qAdd"], e["qDel"]), (t, e["tAdd"], e["tDel"])):
            for c in add:
                if c not in lst:
                    lst.append(c)
            for c in dele:
                if c in lst:
                    lst.remove(c)
    conv = lambda xs: [sorted(int(y) for y in c.split("-")) for c in xs]
    # 카톡 금액 — 마지막 명단과 조합이 똑같은 금액표만 쓴다(명단이 더 바뀌었으면 None → 똑같이 나눠 산 것으로 센다)
    amt = next((e["amt"] for e in reversed(evts) if e.get("amt") and set(e["amt"]) == set(q)), None)
    return {"q": conv(q), "t": conv(t), "amt": amt}


def _profit(ev):
    """적중 경주를 「수익 적중」(산 돈 이상 돌아옴)과 「본전권」으로 가른다 — 대표 2026-12-25 승인.
    산 돈 = 받은 장수(복승+삼복승)만큼 · 복승 몫은 카톡에 금액이 있으면 그 비율대로, 없으면 한 장씩 똑같이.
    공식 배당이 다 안 들어와 아직 모르면 None(「배당 집계 중」) · 적중이 아니면 None."""
    if not ev["hit"]:
        return None
    nq, nt = len(ev["q"]), len(ev["t"])
    amt, got, miss = ev.get("amt"), 0.0, False
    for hit, pay, unit in ((ev["qHit"], ev["qPay"], (nq * amt[ev["qHit"]] / sum(amt.values())) if (amt and ev["qHit"]) else 1.0),
                           (ev["tHit"], ev["tPay"], 1.0)):
        if hit:
            try:
                got += unit * float(pay)
            except (TypeError, ValueError):
                miss = True
    if got >= nq + nt - 1e-9:
        return True
    return None if miss else False


def _hit_split(evs):
    """적중 n 의 속 — {"profit", "even", "pend"} (합 = 적중 수)."""
    h = [e.get("profit") for e in evs if e["hit"]]
    return {"profit": h.count(True), "even": h.count(False), "pend": h.count(None)}


def _mmss_kr(sec):
    sec = max(0, int(round(sec)))
    return ("%d분 %02d초" % (sec // 60, sec % 60)) if sec >= 60 else ("%d초" % sec)


def _provenance(ev, ymd, post):
    """적중 조합이 회원 카톡으로 처음 나간 시각 한 줄 — 없으면 없다고 적는다."""
    evts = _kakao_events(ev["rk"], ymd)
    lines = []
    for combo, key in ((ev.get("qHit"), "qAdd"), (ev.get("tHit"), "tAdd")):
        if not combo:
            continue
        first = next((e for e in evts if combo in e[key]), None)
        lab = ("복승 " if key == "qAdd" else "삼복승 ") + combo
        if (ymd, ev["rk"], combo) not in _PROV_SEEN:
            _PROV_SEEN.add((ymd, ev["rk"], combo))
            STAT["prov_found" if first else "prov_missing"] += 1
        if not first:
            lines.append("%s · 발주 전 기록 시각 없음(분석기 주목)" % lab)
            continue
        kind = "첫 기록" if first["phase"].startswith("T-") else "변경 기록"
        gap = (post - first["t"]) if post else None
        when = ("발주 %s 전" % _mmss_kr(gap)) if gap is not None and gap > 0 else "발주 뒤"
        lines.append("%s · %s %s · %s" % (lab, first["hm"], kind, when))
    return lines


_FP_CACHE = {}               # day -> (mtime, {(sentAt, rk): sha256})


def _proof_fp(ev, ymd):
    """적중 조합이 처음 나간 카톡의 공개 증거 장부 지문(youtube_out/proof_repo/<날짜>/commits.txt · GitHub 공개 저장소와 같은 파일).
    대표 2026-12-09 「다른 곳과 비교해 보충」 — 조사한 방송·서비스 어디에도 사전 공개 증명이 없었다. 없으면 None."""
    evts = _kakao_events(ev["rk"], ymd)
    first = None
    for combo, key in ((ev.get("qHit"), "qAdd"), (ev.get("tHit"), "tAdd")):
        if combo:
            f = next((e for e in evts if combo in e[key]), None)
            if f and (first is None or f["t"] < first["t"]):
                first = f
    if not first:
        return None
    day = ymd.replace("_", "-")
    p = os.path.join(BASE, "youtube_out", "proof_repo", day, "commits.txt")
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return None
    c = _FP_CACHE.get(day)
    if not c or c[0] != mt:
        m = {}
        try:
            for line in io.open(p, encoding="utf-8"):
                x = line.rstrip("\r\n").split("\t")
                if len(x) >= 4:
                    m[(x[0], x[1])] = x[3]
        except Exception:
            pass
        c = (mt, m)
        _FP_CACHE[day] = c
    h = c[1].get((time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(first["t"])), ev["rk"]))
    STAT["fp_found" if h else "fp_missing"] = STAT.get("fp_found" if h else "fp_missing", 0) + 1
    return {"hm": first["hm"], "h": h[:16]} if h else None


def _proof_path(ymd, rk):
    return os.path.join(PROOF_DIR, ymd, rk.replace(" ", "_") + ".png")


def _proof_loop():
    """발주 PROOF_BEFORE 초 안에 들어온 경주의 방송 화면을 한 번 찍어 둔다(적중 카드에 붙일 「발주 직전 이 화면」)."""
    try:
        import rehearsal
        rehearsal.URL = "http://127.0.0.1:%d" % PORT
    except Exception as e:
        print("[방송화면] 발주 직전 캡처 꺼짐:", e)
        return
    while True:
        try:
            S = state({})
            ymd = _today()
            for k in ("c", "h"):
                v = S.get(k)
                if not v or not v.get("post"):
                    continue
                left = v["post"] - time.time()
                key = (ymd, v["rk"])
                if 10 < left <= PROOF_BEFORE and key not in _PROOF_DONE:
                    _PROOF_DONE.add(key)
                    out = _proof_path(ymd, v["rk"])
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    rehearsal.URL = "http://127.0.0.1:%d%s" % (PORT, "/cycle" if k == "c" else "")
                    if rehearsal.shot(out):
                        STAT["proof_shot"] += 1
                    else:
                        STAT["proof_fail"] += 1
        except Exception as e:
            STAT["proof_fail"] += 1
            print("[방송화면] 캡처 오류:", str(e)[:120])
        time.sleep(5)


def _member_eval(rk, ymd, kind):
    """확정 결과 × 회원 추천(판정 명단 = 회원 수신분에 맞춘 명단) 채점.
    결과·배당은 race_results(공식 확정)만. 결과가 아직 없으면 None.
    반환 confirmedAt = race_results 파일 시각(처음 저장된 시각 ≈ 확정이 들어온 시각)."""
    # 🔴 키에 날짜를 넣는다 — rk 만 쓰면 자정을 넘긴 프로그램이 어제 「다마노 10경주」 채점을 오늘 것으로 낸다(원칙 16)
    old = _EVAL.get((ymd, rk))
    # 적중인데 공식 배당이 아직이면 1분마다 다시 읽는다(종전엔 첫 채점이 굳어 재기동 전까지 배당이 안 떴다)
    # 오늘 경주는 빗나갔어도 공식 배당이 늦게 오면 채운다(대기 칸 「오늘 끝난 경주」의 「집계 중」)
    late_pay = old and ((old["hit"] and old["profit"] is None) or (old["resPay"] is None and ymd == _today()))
    if old and not (late_pay and time.time() - old["_at"] > 60):
        return old
    p = os.path.join(RES_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))
    if not os.path.exists(p):
        return None
    r = _read_json(p) or {}
    res = r.get("result") or {}
    order = [res.get("1st"), res.get("2nd"), res.get("3rd")]
    if not (order[0] and order[1]):
        return None
    pay = r.get("payouts") or {}
    d = _read_json(os.path.join(ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
    dc = ((d.get("corePicks") or {}).get("displayedCombos") or {})
    qs, ts = _combos(dc.get("quinellas"), 2), _combos(dc.get("trifectas"), 3)
    # 대표 2026-12-09 — 「회원 추천 적중」은 회원이 실제로 받은 명단으로 채점한다(초록 칸과 같은 출처). 발송 기록 없으면 판정 명단.
    ms = _member_set(rk, ymd) if MEMBER_GREEN else None
    src = "member" if ms is not None else "judge"
    if ms is not None:
        qs, ts = ms["q"], ms["t"]
    if not old:
        STAT["eval_" + src] = STAT.get("eval_" + src, 0) + 1
    top2 = sorted(int(x) for x in order[:2])
    top3 = sorted(int(x) for x in order) if all(order) else None
    qhit = top2 in qs
    thit = bool(top3 and top3 in ts)
    # 대표 2026-12-07 「추천한 말들이 1등·3등으로 들어오면 그것도 한 개의 적중이니 표시」
    # = 추천 복승 조합의 두 말이 모두 3착 안(와이드 기준). 복승·삼복승 적중이 아닐 때만 · 적중 n/m 에는 안 섞고 따로 센다
    wide = [c for c in qs if top3 and set(c) <= set(top3)] if not (qhit or thit) else []
    tpay = pay.get("trifecta") if kind == "c" else (pay.get("trio") or pay.get("trifecta"))  # 경륜·지방 trifecta = 3連複
    off = r.get("payout_source") == "official"   # 원칙 ①: 공식 확정이 아니면 배당은 안 싣는다(적중 표시는 착순으로)
    # [2026-12-25] 결과 저장이 결과표보다 먼저 끝난 경주는 race_results 가 끝까지 「미확정」으로 남는다(12/18~24 적중 415 중 26).
    #   분석 기록(result.payouts)은 주최 측 결과표 값이다 — 착순이 같을 때만 그것을 쓴다(기간 성적표 period_board 와 같은 값)
    if not off:
        ar = d.get("result") or {}
        ap = ar.get("payouts") or {}
        if ap.get("quinella") and [str(ar.get(x)) for x in ("1st", "2nd", "3rd")] == [str(x) for x in order]:
            pay, off = ap, True
            tpay = pay.get("trifecta") if kind == "c" else (pay.get("trio") or pay.get("trifecta"))
    j = lambda c: "-".join(str(x) for x in c)
    ev = {"rk": rk, "venue": _venue_name(rk.split(" ")[0]), "no": re.sub(r"\D", "", rk.split(" ")[-1]),
          "order": order, "q": [j(c) for c in qs], "t": [j(c) for c in ts],
          "qHit": j(top2) if qhit else None, "qPay": pay.get("quinella") if (qhit and off) else None,
          "tHit": j(top3) if thit else None, "tPay": tpay if (thit and off) else None,
          "hit": bool(qhit or thit), "hasPicks": bool(qs or ts),
          "wHit": j(wide[0]) if wide else None,
          "wPos": "·".join(str(i) for i in sorted([int(o) if o else None for o in order].index(x) + 1 for x in wide[0])) + "착" if wide else None,
          "resPay": pay.get("quinella") if off else None,      # 적중과 무관한 그 경주의 공식 복승 배당(대기 칸 「오늘 끝난 경주」)
          "official": off, "kind": kind, "src": src, "amt": ms.get("amt") if ms else None, "_at": time.time(),
          "confirmedAt": os.path.getmtime(p)}
    ev["pay"] = _hit_pay(ev)
    ev["tier"] = ("big" if ev["pay"] >= BIG_PAY else ("small" if 0 < ev["pay"] < SMALL_PAY else "normal")) if ev["hit"] else None
    ev["profit"] = _profit(ev)
    if old:
        ev["confirmedAt"] = old["confirmedAt"]        # 착순 확정 시각은 처음 것을 지킨다(적중 카드가 다시 뜨지 않게)
    else:
        STAT["result_seen"] += 1
    _EVAL[(ymd, rk)] = ev
    return ev


def _flash_sec(e):
    return BIG_FLASH_SEC if e.get("tier") == "big" else FLASH_SEC


def _results_of(cards, kind, now, ymd, v=None):
    """그 종목의 「직전 결과」·「적중 카드」·「오늘 적중 n/m」.
    카드 시간은 확정 시각이 아니라 **처음 화면에 뜬 때**부터 센다 — 결과가 다음 경주 발주 직전에 몰려
    카드가 한 번도 못 뜨던 것(2026-12-06 기후 3·4·5R 연속). 다음 경주 발주 2분 전 ~ 발주, 발주 전 돈 몰림 때는
    새 카드를 시작하지 않고 기다렸다가(FLASH_PENDING_SEC 안) 화면이 비면 띄운다. 2배 미만은 카드 없이 띠에만."""
    evs = []
    for c in cards:
        if c["kind"] != kind or c["postEpoch"] > now:
            continue
        ev = _member_eval(c["raceKey"], ymd, kind)
        if ev and ev["hasPicks"]:
            ev = dict(ev)
            ev["postTime"] = c.get("postTime")
            if ev["hit"]:
                ev["prov"] = _provenance(ev, ymd, c.get("postEpoch"))
                ev["fp"] = _proof_fp(ev, ymd)
                pp = _proof_path(ymd, ev["rk"])
                if os.path.exists(pp):
                    ev["proofImg"] = "/proof/%s/%s.png" % (ymd, ev["rk"].replace(" ", "_"))
                    ev["proofAt"] = time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(pp)))
            evs.append(ev)
    if not evs:
        return None
    last = max(evs, key=lambda e: e["confirmedAt"])
    if MEMBER_GREEN:                                   # 적중 카드·「오늘 적중 n/m」 = 카톡이 실제로 나간 경주만(직전 결과 줄은 「분석기 추천」으로 적는다)
        evs = [e for e in evs if e["src"] == "member"]
    flash = None
    # ① 이미 띄우는 중이면 끝까지 유지
    for e in evs:
        t0 = _FLASH_FIRST.get((ymd, e["rk"]))
        if t0 and now - t0 < _flash_sec(e):
            flash = e
            break
    if flash is None:
        cand = [e for e in evs if e["hit"] and e.get("tier") != "small"
                and 0 <= now - e["confirmedAt"] < FLASH_PENDING_SEC and (ymd, e["rk"]) not in _FLASH_FIRST]
        if cand:
            cand.sort(key=lambda e: (0 if e.get("tier") == "big" else 1, e["confirmedAt"]))
            e = cand[0]
            left = (v.get("post") - now) if (v and v.get("post")) else None
            blocked = bool(left is not None and ((0 < left < 120 + _flash_sec(e))
                                                 or (v.get("money") and left > 0)))
            if blocked:
                STAT["flash_wait"] += 1
            else:
                _FLASH_FIRST[(ymd, e["rk"])] = now
                flash = e
                STAT["result_flash"] += 1
                if e.get("tier") == "big":
                    STAT["big_flash"] += 1
    for e in evs:
        if e.get("tier") == "small" and e["rk"] not in _FLASH_SEEN:
            _FLASH_SEEN.add(e["rk"])
            STAT["small_hit"] += 1
    return {"last": last, "flash": flash,
            "tally": dict(_hit_split(evs), hit=sum(1 for e in evs if e["hit"]), n=len(evs),
                          wide=sum(1 for e in evs if e.get("wHit")))}


def _highlights_build():
    """최근 HIGHLIGHT_DAYS 일 회원 추천 적중 중 BIG_PAY 이상(공식 확정 배당) + 같은 기간 적중 n/m."""
    import datetime
    since = (datetime.date.today() - datetime.timedelta(days=HIGHLIGHT_DAYS)).strftime("%Y_%m_%d")
    # 대표 2026-12-09 「다른 곳과 비교해 보충」 — Racing Post Naps 표처럼 기간 성적을 상시 띠로(빗나감 포함 · 같은 채점)
    wk_since = (datetime.date.today() - datetime.timedelta(days=6)).strftime("%Y_%m_%d")
    # [적중, 추천 경주, 수익 적중] — 셋째 칸은 2026-12-25 「수익 적중 / 본전권」
    week = {"c": [0, 0, 0], "h": [0, 0, 0]}
    top, tally, nosend = [], {"c": [0, 0, 0], "h": [0, 0, 0]}, 0
    try:
        names = sorted(os.listdir(RES_DIR))
    except Exception:
        names = []
    for fn in names:
        m = re.match(r"(\d{4}_\d{2}_\d{2})_(.+)\.json$", fn)
        if not m or m.group(1) < since:
            continue
        ymd, rk = m.group(1), m.group(2).replace("_", " ")
        d = _read_json(os.path.join(ALOG_DIR, fn)) or {}
        sp, cat = d.get("sport"), d.get("category")
        kind = "c" if sp == "cycle" else ("h" if sp == "horse" and cat == "japan_local" else None)
        if not kind:
            continue
        ev = _member_eval(rk, ymd, kind)
        if not (ev and ev["hasPicks"]):
            continue
        # [2026-12-25 공개 방송 준비] 「회원 추천」은 회원 카톡이 실제로 나간 경주만 센다 — 발송 기록이 없는 경주(30일 775경주 ·
        #   고배당 37건)를 「회원 추천 적중」이라 부르면 사실과 다르다. 맞은 것도 빗나간 것도 같이 뺀다.
        if MEMBER_GREEN and ev["src"] != "member":
            nosend += 1
            continue
        tally[kind][1] += 1
        if ymd >= wk_since:
            week[kind][1] += 1
            week[kind][0] += 1 if ev["hit"] else 0
            week[kind][2] += 1 if ev["profit"] else 0
        if ev["hit"]:
            tally[kind][0] += 1
            tally[kind][2] += 1 if ev["profit"] else 0
            if ev["pay"] >= BIG_PAY:
                kinds = []
                if ev.get("qPay"):
                    kinds.append("복승 %s %s배" % (ev["qHit"], ev["qPay"]))
                if ev.get("tPay"):
                    kinds.append("삼복승 %s %s배" % (ev["tHit"], ev["tPay"]))
                top.append({"date": "%d/%d" % (int(ymd[5:7]), int(ymd[8:10])), "kind": kind,
                            "venue": ev["venue"], "no": ev["no"], "pay": ev["pay"], "what": " · ".join(kinds)})
    top.sort(key=lambda x: -x["pay"])
    return {"days": HIGHLIGHT_DAYS, "big": BIG_PAY, "n": len(top), "top": top[:12],
            "topK": {k: [x for x in top if x["kind"] == k][:9] for k in ("c", "h")},
            "nC": sum(1 for x in top if x["kind"] == "c"), "nH": sum(1 for x in top if x["kind"] == "h"),
            "tally": tally, "week": week, "nosend": nosend}


def _highlights():
    """30분마다 새로 만든다(수천 파일 · 처음 몇 초) — 요청은 막지 않고 직전 값을 준다."""
    if (_HL["data"] is None or time.time() - _HL["t"] > 1800) and not _HL["busy"]:
        _HL["busy"] = True

        def run():
            try:
                _HL["data"] = _highlights_build()
                _HL["t"] = time.time()
            except Exception as e:
                print("[방송화면] 고배당 모음 실패:", str(e)[:120])
            finally:
                _HL["busy"] = False
        threading.Thread(target=run, daemon=True).start()
    return _HL["data"]


def _support(q):
    """복승 배당 → 번호별 지지율(%) = 그 번호가 든 조합의 1/배당 합 ÷ (전체 합 × 2)."""
    acc, tot = {}, 0.0
    for k, v in (q or {}).items():
        try:
            a, b = [int(x) for x in str(k).split("+")]
            iv = 1.0 / float(v)
        except Exception:
            continue
        if iv <= 0:
            continue
        tot += iv
        acc[a] = acc.get(a, 0.0) + iv
        acc[b] = acc.get(b, 0.0) + iv
    if tot <= 0:
        return {}
    return {str(h): round(100.0 * x / (2 * tot), 2) for h, x in acc.items()}


def _money(rk, ymd, off_snaps=None):
    d8 = ymd.replace("_", "")
    p = os.path.join(LATE_DIR, d8 + ".jsonl")
    if not os.path.exists(p):
        return None
    hit = None
    try:
        with io.open(p, encoding="utf-8") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except Exception:
                    continue
                if e.get("rk") == rk and e.get("ok"):
                    hit = e
    except Exception:
        return None
    if not hit:
        return None
    # 🔴 카톡 알림(late_drop)은 사설 배당판 틱까지 섞어 계산한다(src 필터 없음).
    #    방송에는 **공식 틱(off_snaps)으로 다시 계산해 확인된 조합만**, 그 공식 배당·하락률로 싣는다.
    #    공식 틱이 없거나 공식으로 하락이 확인 안 되면 띠를 안 띄운다(계수 money_unconfirmed).
    at = hit.get("t") or 0
    off = [s for s in (off_snaps or []) if (s.get("t") or 0) <= at + 30]
    picks = []
    if off:
        last = off[-1]
        tl = last.get("t") or 0
        base_l = [s for s in off if (s.get("t") or 0) <= tl - MONEY_BASE_SEC]
        base = base_l[-1] if base_l else off[0]
        for pk in hit.get("picks") or []:
            cb = pk.get("combo") or []
            k = "+".join(str(x) for x in sorted(cb))
            o1 = (last.get("quinella") or {}).get(k)
            o0 = (base.get("quinella") or {}).get(k)
            if not (isinstance(o1, (int, float)) and isinstance(o0, (int, float)) and o0 > 0 and o1 > 0):
                continue
            dr = round((o1 - o0) / o0 * 100.0, 1)
            if dr <= -MONEY_OFFICIAL_DROP:
                picks.append({"combo": cb, "odds": o1, "drop": dr})
    if not picks:
        STAT["money_unconfirmed"] += 1
        return None
    cnt = {}
    for pk in picks:
        for h in pk.get("combo") or []:
            cnt[h] = cnt.get(h, 0) + 1
    # 카톡 문구(tools/late_drop.lines)와 같은 기준 — 급락 조합 2개 이상 · 한 번호가 2번 이상일 때만 「N번」
    top = max(cnt.items(), key=lambda x: x[1])
    horse = top[0] if (len(picks) >= 2 and top[1] >= 2) else None
    return {"horse": horse, "combos": picks[:3],
            "at": time.strftime("%H:%M:%S", time.localtime(at))}


def _race_view(card, ymd):
    rk = card.get("raceKey")
    d = _read_json(os.path.join(ODDS_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
    snaps = []
    priv = 0
    for s in d.get("snapshots") or []:
        if s.get("src") not in SRC_ALLOW:
            _bk = (rk, s.get("t"))
            if _bk not in _BLOCKED_SEEN:
                _BLOCKED_SEEN.add(_bk)
                STAT["blocked_src"] += 1
            priv += 1
            continue
        if not s.get("quinella"):
            continue
        snaps.append(s)
    post = d.get("deadline_epoch") or card.get("postEpoch") or time.time()
    pre = [s for s in snaps if (s.get("t") or 0) <= post + 30]
    q, q5, w, w5 = {}, {}, {}, {}
    q0, q2 = {}, {}
    if pre:
        last = pre[-1]
        tl = last.get("t") or 0
        old = [s for s in pre if (s.get("t") or 0) <= tl - 300]
        prev = old[-1] if old else pre[0]
        q = {k: v for k, v in (last.get("quinella") or {}).items() if isinstance(v, (int, float)) and v > 0}
        q5 = prev.get("quinella") or {}
        w = {k: v for k, v in (last.get("win") or {}).items() if isinstance(v, (int, float)) and v > 0}
        w5 = prev.get("win") or {}
        q0 = pre[0].get("quinella") or {}
        old2 = [s for s in pre if (s.get("t") or 0) <= tl - 120]
        q2 = (old2[-1] if old2 else pre[0]).get("quinella") or {}
    late = _late_movers(q, q2, q0)
    if pre and 0 < post - time.time() <= LATE_SEC:
        if (rk, "view") not in _LATE_SEEN:
            _LATE_SEEN.add((rk, "view")); STAT["late_view"] += 1
        if late and (rk, "move") not in _LATE_SEEN:
            _LATE_SEEN.add((rk, "move")); STAT["late_move"] += 1
    n = 0
    for k in q:
        try:
            n = max(n, *[int(x) for x in k.split("+")])
        except Exception:
            pass
    res = d.get("result") or {}
    result = None
    if res.get("1st"):
        result = {"order": [res.get("1st"), res.get("2nd"), res.get("3rd")],
                  "quinella": (res.get("payouts") or {}).get("quinella")}
    picks = _alog_picks(rk, ymd) if SHOW_PICKS else None
    # 발주 뒤에는 발주 전에 마지막으로 보인 픽으로 고정(분석 기록이 발주 뒤에도 갱신돼 「축 2번→1번」으로 바뀌어 보였다 · 리허설 와카야마 10R)
    if time.time() < post:
        if picks:
            _PICK_LAST[rk] = picks
    elif rk in _PICK_LAST:
        picks = _PICK_LAST[rk]
    # 2026-12-27 카나자와 1~3경주 눈 취소 — 공식 배당이 한 번도 없고 배당판도 멈춘 경주는 추천을 내리고 「취소 여부 확인 중」
    #   (회원 카톡 보류와 같은 규칙 · tools/cancel_suspect.py). 결과가 나오면 취소가 아니었으므로 종전대로 보인다.
    cancel = bool(not result and post - time.time() <= CANCEL_BEFORE and CS.suspect(d.get("snapshots"), min(time.time(), post)))
    if cancel:
        picks = None
        _PICK_LAST.pop(rk, None)
        if (rk, "cancel") not in _LATE_SEEN:
            _LATE_SEEN.add((rk, "cancel")); STAT["cancel_view"] = STAT.get("cancel_view", 0) + 1
    post_time = card.get("postTime") or (time.strftime("%H:%M", time.localtime(post)) if d.get("deadline_epoch") else "")
    return {
        "kind": card.get("kind"), "rk": rk, "venue": _venue_name(card.get("venue") or rk.split(" ")[0]),
        "no": card.get("raceNo"), "postTime": post_time, "post": post,
        "n": n, "q": q, "q5": q5, "q2": q2, "late": late, "win": w, "win5": w5,
        "sent": [{"hm": e["hm"], "phase": e["phase"], "qAdd": e["qAdd"], "qDel": e["qDel"], "tAdd": e["tAdd"], "tDel": e["tDel"]}
                 for e in _kakao_events(rk, ymd) if e["t"] <= post + 30],
        "support": _support(q), "support5": _support(q5) if q5 else {},
        "money": _money(rk, ymd, pre), "result": result, "picks": picks, "ticks": len(pre),
        "lastT": (pre[-1].get("t") if pre else None), "privTicks": priv, "cancel": cancel,
        "member": _member_eval(rk, ymd, card.get("kind")) if result else None,
    }


def _late_movers(q, q2, q0, top=3):
    """2분 전보다 LATE_DROP 이상 떨어진 조합(배당 LATE_MAX_ODDS 이하) — 처음 배당도 함께 싣는다."""
    out = []
    for k, x in (q or {}).items():
        p = (q2 or {}).get(k)
        if not isinstance(p, (int, float)) or p <= 0 or x > LATE_MAX_ODDS:
            continue
        d = (x - p) / p
        if d <= -LATE_DROP:
            f = (q0 or {}).get(k)
            out.append({"k": k, "first": f if isinstance(f, (int, float)) else None, "p2": p, "now": x, "drop": round(d * 100)})
    out.sort(key=lambda e: e["drop"])
    return out[:top]


DEAD_BEFORE = int(os.environ.get("LIVE_BOARD_DEAD_BEFORE", "300"))


def _dead(c, now, ymd):
    """발주 5분 전이 지났는데 공식 배당 파일이 아예 없으면 취소·미발매 경주로 본다.
    2026-12-06 고치(낙뢰 · 4R 이후)·사가(악천후 · 4R 이후) 취소 — 일정표엔 남아 반쪽 화면이 경주마다 비었다."""
    if c["postEpoch"] - now > DEAD_BEFORE:
        return False
    p = os.path.join(ODDS_DIR, "%s_%s.json" % (ymd, c["raceKey"].replace(" ", "_")))
    return not (os.path.exists(p) or os.path.exists(p + ".gz"))


def _pick(cards, kind, fixed=None, ymd=None):
    cs = [c for c in cards if c["kind"] == kind]
    if ymd and not fixed:
        _now = time.time()
        alive = [c for c in cs if not _dead(c, _now, ymd)]
        if len(alive) < len(cs):
            STAT["dead_skip"] = STAT.get("dead_skip", 0) + 1
        if alive:          # 전부 죽었으면(서버 수집 정지 등) 종전대로 보여 준다 — 「남은 경주 없음」 오판 방지
            cs = alive
    if fixed:
        for c in cs:
            if c["raceKey"] == fixed:
                return c
        return {"kind": kind, "venue": fixed.split(" ")[0], "raceNo": re.sub(r"\D", "", fixed.split(" ")[-1]),
                "postTime": "", "postEpoch": None, "raceKey": fixed}
    now = time.time()
    # 다음 경주가 배당표를 켤 시간(ACTIVE_BEFORE)이면 다음 경주가 우선 — 발주 끝난 경주를 5분 붙잡느라
    # 다음 경주 마감이 화면에 안 나왔다(리허설 2026-12-06 오비히로 4R · 코치 2R 이 15:35 까지 화면 점유).
    # 결과는 「결과 확정 카드」·「직전 결과」 줄이 늦게 와도 보여 준다.
    up = [c for c in cs if c["postEpoch"] >= now]
    nxt = min(up, key=lambda c: c["postEpoch"]) if up else None
    if nxt and nxt["postEpoch"] - now <= ACTIVE_BEFORE:
        return nxt
    recent = [c for c in cs if -HOLD_AFTER_POST <= c["postEpoch"] - now < 0]
    if recent:
        return max(recent, key=lambda c: c["postEpoch"])
    return nxt


TT_N = int(os.environ.get("LIVE_BOARD_TT_N", "3"))            # 시간표 띠에 보일 다음 경주 수
TT_WITHIN = int(os.environ.get("LIVE_BOARD_TT_WITHIN", "3600"))  # 이 초 안에 발주하는 경주만
_TT_CACHE = {}               # (ymd, rk) -> (t, pan, axis)
_P7 = {"m": None, "err": False}


def _p7():
    """예상평 문장 규칙(tools/preview7.build_doc)을 그대로 쓴다 — 카톡과 같은 문장. 못 읽으면 None(띠는 시각만)."""
    if _P7["m"] is None and not _P7["err"]:
        try:
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            os.environ.setdefault("PREVIEW_BASE", BASE)
            import preview7 as _m
            _P7["m"] = _m
        except Exception as e:
            _P7["err"] = True
            STAT["tt_p7_fail"] = STAT.get("tt_p7_fail", 0) + 1
            print("[방송화면] 예상평 모듈 실패:", str(e)[:120])
    return _P7["m"]


def _tt_pan(rk, ymd, sent):
    """다음 경주 한 줄 = 예상평의 「판 읽기」(라인·페이스·시장 쏠림 — 추천 아님).
    축은 **회원 카톡이 나간 뒤에만** 붙인다(회원 먼저 · 대표 2026-12-09 「시간표에 예상평을 미리」).
    시장 문장은 공식 배당(SRC_ALLOW)만으로 만든다(원칙 ①)."""
    key = (ymd, rk)
    c = _TT_CACHE.get(key)
    if c and time.time() - c[0] < 60:
        return c[1], (c[2] if sent else None)
    pan, axis = "", None
    m = _p7()
    d = _read_json(os.path.join(ALOG_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_"))))
    if m and d:
        od = _read_json(os.path.join(ODDS_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}
        qm = {}
        for s in reversed(od.get("snapshots") or []):
            if s.get("src") in SRC_ALLOW and s.get("quinella"):
                for k, v in s["quinella"].items():
                    try:
                        a, b = sorted(int(x) for x in str(k).split("+"))
                        qm[(a, b)] = float(v)
                    except Exception:
                        pass
                break
        try:
            r = m.build_doc(d, rk, qm, head=False) or {}
            for lab, txt in r.get("lines") or []:
                if lab == "판 읽기":
                    pan = _clean(txt)
                elif lab == "축" and axis is None:
                    axis = _clean(txt.split("  ")[0])
            STAT["tt_pan"] = STAT.get("tt_pan", 0) + (1 if pan else 0)
        except Exception as e:
            STAT["tt_fail"] = STAT.get("tt_fail", 0) + 1
            print("[방송화면] 시간표 판 읽기 실패:", rk, str(e)[:120])
    _TT_CACHE[key] = (time.time(), pan, axis)
    return pan, (axis if sent else None)


def _timetable(cards, ymd, now):
    """다음 발주 TT_N 경주(경륜·지방경마 섞어 시각순) — 시각·경주·판 읽기·(발송 뒤) 축."""
    up = sorted((c for c in cards if 0 < c["postEpoch"] - now <= TT_WITHIN), key=lambda c: c["postEpoch"])[:TT_N]
    out = []
    for c in up:
        sent = bool(_kakao_events(c["raceKey"], ymd))
        pan, axis = _tt_pan(c["raceKey"], ymd, sent)
        out.append({"hm": c.get("postTime") or time.strftime("%H:%M", time.localtime(c["postEpoch"])),
                    "kind": c["kind"], "name": "%s %sR" % (_venue_name(c["venue"]), c["raceNo"]),
                    "pan": pan, "axis": axis, "sent": sent})
    return out


def _next_of(cards, kind, after):
    cs = [c for c in cards if c["kind"] == kind and c["postEpoch"] > after]
    c = min(cs, key=lambda c: c["postEpoch"]) if cs else None
    return ("%s %sR" % (_venue_name(c["venue"]), c["raceNo"])) if c else None


# 2026-12-26 대표 「경륜 따로 경마 따로」 — 기본 끔. 켜려면 LIVE_BOARD_SOLO_H=1
# 2026-12-27 부터 화면은 종목마다 따로다(state 의 kind) — 이 스위치는 두 종목을 함께 보는 ?kind=both 에서만 쓰인다
SOLO_H = os.environ.get("LIVE_BOARD_SOLO_H", "0") != "0"
WAIT_PAGE_SEC = int(os.environ.get("LIVE_BOARD_WAIT_PAGE_SEC", "20"))     # 읽을거리 한 쪽을 보여 주는 시간(초)
OPEN_BEFORE = int(os.environ.get("LIVE_BOARD_OPEN_BEFORE", "3600"))       # 다음 경주가 이보다 멀면 두 칸 대신 전체 대기 화면
STARTERS_FILE = os.path.join(BASE, "starters_store.json")
TREND_DAYS = int(os.environ.get("LIVE_BOARD_TREND_DAYS", "60"))
TREND_DIR = os.path.join(BASE, "youtube_out", "venue")
_SOLO = {"c": None, "h": None}   # 두 칸 모두 지방경마일 때 경주가 좌우로 튀지 않게 어느 칸에 있었는지 기억


def _solo_cards(cards, ymd):
    """[2026-12-25] 경륜 일정이 하나도 없는 날(일본 경륜 중단·keirin.jp 점검) — 왼쪽 칸에도 지방경마를 띄운다.
    종전에는 왼쪽 절반이 「오늘 남은 경주가 없습니다」로 비었다. 경륜 일정이 들어오면 저절로 종전 화면으로 돌아간다."""
    a = _pick(cards, "h", None, ymd)
    b = _pick([c for c in cards if c is not a], "h", None, ymd) if a else None
    two = [x for x in (a, b) if x]
    keys = {x["raceKey"]: x for x in two}
    slot = {k: keys.pop(_SOLO[k]) if _SOLO[k] in keys else None for k in ("c", "h")}
    rest = sorted(keys.values(), key=lambda c: c["postEpoch"])
    for k in (("h", "c") if len(two) == 1 else ("c", "h")):      # 한 경주만 남으면 오른쪽(결과 카드가 뜨는 칸)
        if slot[k] is None and rest:
            slot[k] = rest.pop(0)
    if len(two) == 1 and slot["h"] is None:
        slot["h"], slot["c"] = slot["c"], None
    for k in ("c", "h"):
        _SOLO[k] = slot[k]["raceKey"] if slot[k] else None
    return slot


_ST = {"sig": None, "db": {}}
_TR = {"day": None, "data": None, "busy": False, "try": 0}


def _starters(rk, kind):
    """출전표(서버가 저장한 starters_store.json). 키에 날짜가 없어 **오늘 저장된 것만** 쓴다(원칙 16) · 종목이 다르면 버린다."""
    try:
        sig = os.path.getmtime(STARTERS_FILE)
    except OSError:
        return None
    if sig != _ST["sig"]:
        d = _read_json(STARTERS_FILE)
        if isinstance(d, dict):                      # 서버가 쓰는 중이면 직전 것을 그대로 쓴다
            _ST["db"], _ST["sig"] = d, sig
    r = _ST["db"].get(rk) or {}
    try:
        if time.strftime("%Y_%m_%d", time.localtime(float(r["t"]))) != _today():
            return None
    except (KeyError, TypeError, ValueError):
        return None
    if (r.get("source") == "keirin") != (kind == "c"):
        STAT["wait_kind_skip"] = STAT.get("wait_kind_skip", 0) + 1
        return None
    return r


def _trends():
    """경기장 성격(tools/measure_venue_trends.py) — 하루 한 번 따로 도는 낮은 우선순위 프로세스로 만든다.
    수천 파일을 읽으므로 이 프로그램 안에서 돌리면 화면이 끊긴다. 실패하면 1시간 뒤 다시 · 그동안은 그 쪽만 빠진다."""
    day = _today()
    if _TR["day"] != day and not _TR["busy"] and time.time() - _TR["try"] > 3600:
        _TR["busy"], _TR["try"] = True, time.time()

        def run():
            import subprocess
            try:
                out = os.path.join(TREND_DIR, "board_%s.json" % day)
                if not os.path.exists(out):
                    os.makedirs(TREND_DIR, exist_ok=True)
                    f = lambda n: time.strftime("%Y_%m_%d", time.localtime(time.time() - 86400 * n))
                    tool = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "measure_venue_trends.py")
                    flags = 0x00004000 | 0x08000000 if os.name == "nt" else 0      # BELOW_NORMAL | CREATE_NO_WINDOW
                    subprocess.run([sys.executable, tool, f(TREND_DAYS), f(1), "--json", out + ".tmp"], check=True, timeout=3000,
                                   env=dict(os.environ, LIVE_BOARD_BASE=BASE), creationflags=flags,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    os.replace(out + ".tmp", out)
                d = _read_json(out)
                if d:
                    _TR["data"], _TR["day"] = d, day
            except Exception as e:
                STAT["trend_fail"] = STAT.get("trend_fail", 0) + 1
                print("[방송화면] 경기장 성격 실패:", str(e)[:160])
            finally:
                _TR["busy"] = False
        threading.Thread(target=run, daemon=True).start()
    return _TR["data"]


def _canon(venue, kind):
    try:
        if os.path.dirname(os.path.dirname(os.path.abspath(__file__))) not in sys.path:
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import measure_venue_trends as VT
        return VT.venue(str(venue or ""), kind)
    except Exception:
        return venue


_PK = {}                     # (ymd, rk) -> 추천한 말의 착순(발주 전 값만 쓰므로 한 번만 읽는다)


def _pick_horses(e, post, ymd):
    """발주 전 회원 카톡에 든 말이 몇 착이었나 — {"n", "in": [{"no","pos","win","pop"}]} · 발송 기록이 없으면 None.
    win = 발주 직전 공식 단승 배당 · 경륜은 단승이 없어 pop(복승 지지율 순위)으로 대신한다. 둘 다 없으면 착순만."""
    key = (ymd, e["rk"], tuple(e["order"]))
    if key in _PK:
        return _PK[key]
    d = _read_json(os.path.join(ODDS_DIR, "%s_%s.json" % (ymd, e["rk"].replace(" ", "_")))) or {}
    post = d.get("deadline_epoch") or post
    ms = _member_set(e["rk"], ymd, until=post)
    if ms is None:
        return None
    nos = sorted({x for c in ms["q"] + ms["t"] for x in c})
    win, sup = {}, {}
    for s in d.get("snapshots") or []:
        if s.get("src") in SRC_ALLOW and post - 600 <= (s.get("t") or 0) <= post + 30:
            win = s.get("win") or win
            sup = _support(s.get("quinella")) or sup
    rank = {int(h): i + 1 for i, h in enumerate(sorted(sup, key=lambda h: -sup[h]))}
    out = {"n": len(nos), "in": []}
    for i, x in enumerate(e["order"]):
        if x and int(x) in nos:
            w = win.get(str(int(x)))
            out["in"].append({"no": int(x), "pos": i + 1, "win": w if isinstance(w, (int, float)) and w > 0 else None, "pop": rank.get(int(x))})
            k = "pk_win" if out["in"][-1]["win"] else ("pk_pop" if out["in"][-1]["pop"] else "pk_noodds")
            STAT[k] = STAT.get(k, 0) + 1
    _PK[key] = out
    return out


def _wait_pages(kind, v, cards, ymd, now):
    """발주가 10분 넘게 남았거나 경주가 없는 칸에 돌릴 읽을거리."""
    evs = []
    for c in cards:
        if c["kind"] == kind and c["postEpoch"] <= now:
            e = _member_eval(c["raceKey"], ymd, kind)
            if e:
                evs.append(dict(e, postEpoch=c["postEpoch"]))
    evs.sort(key=lambda e: -e["postEpoch"])
    for e in evs[:WC.RES_ROWS]:
        if e["src"] == "member":
            e["pk"] = _pick_horses(e, e["postEpoch"], ymd)
    name = rec = q = canon = None
    if v:
        name = "%s %sR" % (v["venue"], v["no"])
        rec, q = _starters(v["rk"], kind), v.get("q")
        canon = _canon(v["rk"].split(" ")[0], kind)
    hl = _HL["data"] or {}
    P = WC.pages(kind, name, rec, q, evs, _trends(), canon, hl=bool((hl.get("topK") or {}).get(kind)),
                 **({k: v.get(k) for k in ("win", "win5")} if v else {}), sup=(v or {}).get("support"))
    if v:
        k = "wait_preview" if any(p.get("title") == "예상평" for p in P) else "wait_nopreview"
        if (v["rk"], k) not in _LATE_SEEN:             # 경주당 한 번(원칙 23·24 — 예상문이 안 나가는 경주를 센다)
            _LATE_SEEN.add((v["rk"], k))
            STAT[k] = STAT.get(k, 0) + 1
    return P


def _comment(v, now):
    """경주 하나의 예상평 — 유력·복병 번호는 배당표가 켜지는 발주 10분 전부터만 넘긴다(그 전에는 추천이 새지 않게)."""
    open_ = v["post"] - now <= ACTIVE_BEFORE
    P = v.get("picks") or {}
    fx = dict(P["facts"], rec=[x for c in P.get("rec") or [] for x in c]) if open_ and P.get("facts") else None
    return WC.comment("%s %sR" % (v["venue"], v["no"]), _starters(v["rk"], "h"), v.get("q"), v.get("win"), v.get("win5"), v.get("support"),
                      facts=fx, tr=_trends(), canon=_canon(v["rk"].split(" ")[0], "h"))


def _talk(v, now):
    """배당표 아래 줄에 돌려 보여 줄 예상평 조각 [{"k": 이름표, "t": 문장, "b": 조심할 점}]."""
    if v["kind"] == "c":
        P = WC.preview("", _starters(v["rk"], "c"), v.get("q"), _trends(), _canon(v["rk"].split(" ")[0], "c"))
        return [{"k": k, "t": t} for k, t in P["rows"]] if P else []
    P = _comment(v, now)
    if not P:
        t = WC._odds_line(v.get("q"), v.get("win"), v.get("win5"))
        return [{"k": "배당", "t": t}] if t else []
    return ([{"k": "전개", "t": P["lead"]}] if P["lead"] else []) + [
        {"k": " ".join(x for x in ("%d번" % r["no"], r["tag"] or r["style"]) if x), "t": r["good"], "b": r["bad"]} for r in P["rows"][:4]
    ] + [{"k": k, "t": t} for k, t in P["lines"]]


RECAP_SEC = int(os.environ.get("LIVE_BOARD_RECAP_SEC", "1800"))   # 결과가 확정된 뒤 이 시간(초) 동안 복기 쪽을 번갈아 보인다
SAID_DIR = os.path.join(BASE, "youtube_out", "comments")
_SAID = {"day": None, "d": {}}


def _said(ymd):
    """그날 발주 전 화면에 실제로 띄운 예상평 {경주: {"at", "rows": {번호: 문장}}} — 다시 켜도 남게 파일에 둔다."""
    if _SAID["day"] != ymd:
        _SAID["day"], _SAID["d"] = ymd, _read_json(os.path.join(SAID_DIR, ymd + ".json")) or {}
    return _SAID["d"]


def _said_save(v, big, small, ymd, now):
    """발주 전에만 적는다 — 발주 뒤에는 고치지 않는다(결과를 보고 쓴 것이 되지 않게)."""
    if now >= v["post"] or ymd != _today():
        return
    D = _said(ymd)
    rows = {str(r["no"]): " · ".join(x for x in (r["good"], r["bad"]) if x) for r in big}
    rows.update({str(r["no"]): r["good"].split(" · ")[0] for r in small})      # 짧은 줄은 화면에 나온 만큼만
    if (D.get(v["rk"]) or {}).get("rows") == rows:
        return
    D[v["rk"]] = {"at": round(now), "rows": rows}
    try:
        os.makedirs(SAID_DIR, exist_ok=True)
        f = os.path.join(SAID_DIR, ymd + ".json")
        tmp = "%s.%d.%d.tmp" % (f, os.getpid(), threading.get_ident())
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(D, fh, ensure_ascii=False)
        os.replace(tmp, f)
        STAT["said_saved"] = STAT.get("said_saved", 0) + 1
    except OSError as e:
        STAT["said_fail"] = STAT.get("said_fail", 0) + 1
        print("[방송화면] 예상평 기록 실패:", str(e)[:120])


def _recap(cards, kind, ymd, now):
    """가장 최근에 결과가 확정된 경주의 복기 쪽(확정 뒤 RECAP_SEC 동안) · 없으면 None."""
    evs = [(e["confirmedAt"], e, c["postEpoch"]) for c in cards if c["kind"] == kind and c["postEpoch"] <= now
           for e in [_member_eval(c["raceKey"], ymd, kind)] if e and all(e["order"]) and 0 <= now - e["confirmedAt"] < RECAP_SEC]
    if not evs:
        return None
    _t, e, post = max(evs, key=lambda x: x[0])
    d = _read_json(os.path.join(ODDS_DIR, "%s_%s.json" % (ymd, e["rk"].replace(" ", "_")))) or {}
    post = d.get("deadline_epoch") or post
    T = [s for s in d.get("snapshots") or [] if s.get("src") in SRC_ALLOW and s.get("win") and (s.get("t") or 0) <= post + 30]
    win = T[-1]["win"] if T else {}
    win5 = next((s["win"] for s in reversed(T) if s["t"] <= post - 300), {})
    ms = _member_set(e["rk"], ymd, until=post)             # 발주 뒤에 바뀐 명단으로 「추천했다」고 하지 않는다
    buy = {x for c in ms["q"] + ms["t"] for x in c} if ms else None
    r = _said(ymd).get(e["rk"])
    P = WC.recap("%s %sR" % (e["venue"], e["no"]), e["order"], {int(k): t for k, t in r["rows"].items()} if r else None, buy, win, win5, WC._pop_rank(win, None))
    if P:
        STAT["recap"] = STAT.get("recap", 0) + 1
        P["venue"], P["no"] = e["venue"], e["no"]
    return P


def _side(out, kind, cards, ymd, now):
    """배당표 옆 큰 칸 — 그 종목 경주의 예상평. 옆 경주가 발주 전이면 그 경주, 발주 뒤면 다음 경주.
    → (머리말, 쪽 목록). 예상평을 쓸 자료가 없으면 오늘 결과·고배당 적중, 그것도 없으면 (None, [])."""
    m = out[kind]
    v = m
    if not v or v["post"] <= now:
        nx = [c for c in cards if c["kind"] == kind and c["postEpoch"] > now and not _dead(c, now, ymd)]
        v = _race_view(min(nx, key=lambda c: c["postEpoch"]), ymd) if nx else None
    P = None
    if v and not v.get("cancel"):             # 취소 의심 경주는 예상평을 쓰지도 기록하지도 않는다 — 옆 칸은 오늘 결과로
        rec = _starters(v["rk"], kind)
        P = _comment(v, now) if kind == "h" else WC.preview("", rec, v.get("q"), _trends(), _canon(v["rk"].split(" ")[0], "c"))
    # 마감 2분 동안은 예상평만 — 그 밖에는 방금 끝난 경주의 복기를 번갈아 보인다
    rv = _recap(cards, kind, ymd, now) if kind == "h" and not (P and 0 < v["post"] - now <= LATE_SEC) else None
    if not P:
        STAT["side_nocomment"] = STAT.get("side_nocomment", 0) + 1
        pages = ([rv] if rv else []) + _wait_pages(kind, None, cards, ymd, now)
        own = [p for p in out[kind + "W"] if p.get("type") != "res"]
        if own and any(p.get("type") == "res" for p in pages):
            out[kind + "W"] = own
        return ({"title": "오늘 결과"}, pages) if pages else (None, [])
    STAT["side_comment"] = STAT.get("side_comment", 0) + 1
    if m and m["rk"] == v["rk"]:
        if v["post"] - now <= ACTIVE_BEFORE:                  # 배당표 아래 줄과 겹치지 않게 나눈다
            if kind == "h":
                m["talk"] = [{"k": k, "t": t} for k, t in P["lines"]] or m.get("talk")
                P["lines"] = []
            else:
                L = [r for r in P["rows"] if r[0] in ("배당", "경기장")]
                m["talk"] = [{"k": k, "t": t} for k, t in L] or m.get("talk")
                P["rows"] = [r for r in P["rows"] if r not in L]
        rest = [p for p in out[kind + "W"] if p.get("title") != "예상평"]
        out[kind + "W"] = rest or out[kind + "W"]
    head = {"venue": v["venue"], "no": v["no"], "postTime": v["postTime"], "cond": WC.cond(rec), "n": v["n"]}
    if kind == "c":
        return head, [dict(P, sub="")]
    big, small = WC.split_rows(P["rows"])
    _said_save(v, big, small, ymd, now)
    return head, [dict(P, rows=big, short=small, sub="")] + ([rv] if rv else [])


CHAT_FILE = os.path.join(BASE, "youtube_out", "live_chat", "screen.json")


def _chat_talk(out):
    """라이브 채팅 「한 마리 고르기」 참여 현황·결과를 배당표 아래 줄에 섞는다(tools/youtube/live_chat.py 가 채팅에 올리는 동안만 파일이 새로 쓰인다)."""
    d = _read_json(CHAT_FILE)
    if not isinstance(d, dict) or out["now"] - (d.get("t") or 0) > 60:
        return
    v = out.get(d.get("kind"))
    if not v or v.get("cancel") or v["post"] - out["now"] > ACTIVE_BEFORE:
        return
    L = [{"k": i["k"], "t": i["t"]} for i in d.get("items") or [] if i.get("rk") in (None, v["rk"]) and out["now"] < i.get("until", 0)]
    if L:
        v["talk"] = L + (v.get("talk") or [])
        STAT["chat_talk"] = STAT.get("chat_talk", 0) + 1


def state(qs):
    ymd = (qs.get("date") or [_today()])[0]
    if not re.fullmatch(r"\d{4}_\d{2}_\d{2}", ymd or ""):
        ymd = _today()
    cards, venues = _schedule()
    # 2026-12-27 대표 「경륜과 지방경마는 따로 방송」 — 화면 주소마다 한 종목만(/ = 지방경마 · /cycle = 경륜). 값이 없으면 둘 다(캡처·감시 프로그램용)
    only = (qs.get("kind") or [None])[0]
    if only in ("c", "h"):
        cards, venues = [c for c in cards if c["kind"] == only], [x for x in venues if x.get("kind") == only]
    out = {"now": time.time(), "c": None, "h": None, "channel": _channel(),
           "activeBefore": ACTIVE_BEFORE, "hold": HOLD_AFTER_POST, "lateSec": LATE_SEC, "lateMax": LATE_MAX_ODDS,
           "pageSec": WAIT_PAGE_SEC, "openBefore": OPEN_BEFORE,
           "venues": venues, "cycleNone": CYCLE_NONE["v"], "stat": dict(STAT)}
    solo = bool(SOLO_H and not qs.get("c") and not qs.get("h") and any(c["kind"] == "h" for c in cards)
                and only != "h" and not any(c["kind"] == "c" for c in cards))
    out["solo"] = solo
    slot = _solo_cards(cards, ymd) if solo else None
    if solo:
        STAT["solo_h"] = STAT.get("solo_h", 0) + 1
    for k in ("c", "h"):
        card = slot[k] if solo else _pick(cards, k, (qs.get(k) or [None])[0], ymd)
        if card:
            try:
                v = _race_view(card, ymd)
                v["next"] = _next_of(cards, "h" if solo else k, v["post"])
                out[k] = v
            except Exception as e:
                print("[방송화면] 경주 구성 실패:", card.get("raceKey"), str(e)[:120])
        try:
            out[k + "R"] = _results_of(cards, k, out["now"], ymd, out[k])
        except Exception as e:
            out[k + "R"] = None
            print("[방송화면] 결과 채점 실패:", k, str(e)[:120])
    out["hl"] = _highlights()
    for k in ("c", "h"):
        out[k + "W"] = []
        if only in ("c", "h") and k != only:
            continue
        v = out[k]
        if v:
            v["cond"] = WC.cond(_starters(v["rk"], v["kind"]))
        if v and v.get("cancel"):
            v["talk"] = [{"k": "안내", "t": "공식 배당이 아직 나오지 않아 취소 여부 확인 중"}]
            continue
        if v and v["post"] - out["now"] <= ACTIVE_BEFORE and (qs.get("force") or [None])[0] != "wait":
            try:
                v["talk"] = _talk(v, out["now"])
            except Exception as e:
                STAT["talk_fail"] = STAT.get("talk_fail", 0) + 1
                print("[방송화면] 예상평 줄 실패:", v["rk"], str(e)[:120])
            continue
        try:
            out[k + "W"] = _wait_pages("h" if solo else k, v, cards, ymd, out["now"])
        except Exception as e:
            STAT["wait_fail"] = STAT.get("wait_fail", 0) + 1
            print("[방송화면] 읽을거리 실패:", k, str(e)[:120])
    out["only"], out["side"] = only if only in ("c", "h") else None, None
    if out["only"]:
        other = "h" if only == "c" else "c"
        try:
            out["side"], out[other + "W"] = _side(out, only, cards, ymd, out["now"])
        except Exception as e:
            out[other + "W"] = []
            STAT["side_fail"] = STAT.get("side_fail", 0) + 1
            print("[방송화면] 예상평 칸 실패:", str(e)[:120])
    _chat_talk(out)
    try:
        out["tt"] = _timetable(cards, ymd, out["now"])
    except Exception as e:
        out["tt"] = []
        print("[방송화면] 시간표 실패:", str(e)[:120])
    # 미리보기 전용 ?demo=big|normal|small — 지난 적중 하나를 경륜 판에 띄운다(실방송 화면엔 영향 없음)
    demo = (qs.get("demo") or [None])[0]
    if demo in ("big", "normal", "small"):
        pool = [e for (_y, _r), e in list(_EVAL.items()) if e.get("tier") == demo]
        if pool:
            e = dict(max(pool, key=lambda x: x["pay"]) if demo != "small" else pool[-1])
            try:
                _pe = next((c["postEpoch"] for c in cards if c["raceKey"] == e["rk"]), None)
                e["prov"] = _provenance(e, ymd, _pe)
                if os.path.exists(_proof_path(ymd, e["rk"])):
                    e["proofImg"] = "/proof/%s/%s.png" % (ymd, e["rk"].replace(" ", "_"))
                    e["proofAt"] = time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(_proof_path(ymd, e["rk"]))))
            except Exception:
                pass
            dk = e.get("kind") if e.get("kind") in ("c", "h") else "c"
            R = dict(out.get(dk + "R") or {"tally": {"hit": 0, "n": 0}})
            R["last"] = e
            R["flash"] = None if demo == "small" else e
            out[dk + "R"], out[dk] = R, None
    out["stat"] = dict(STAT)
    return _scrub(out)


PAGE = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<title>LIVE BOARD</title>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0}
html,body{width:1920px;height:1080px;overflow:hidden;background:#0b0f17;color:#e8eef6;font-family:"Noto Sans KR",sans-serif;font-variant-numeric:tabular-nums}
.top{height:72px;display:flex;align-items:center;gap:18px;padding:0 32px;border-bottom:1px solid #1c2638}
.top .ch{font-size:28px;font-weight:900}.top .ti{font-size:22px;color:#93a1b5}
.live{padding:4px 12px;border-radius:6px;background:#d92d2d;color:#fff;font-size:17px;font-weight:900}
.top .clk{margin-left:auto;font-size:24px;color:#c9d3e0}.top .wk{margin-left:auto;font-size:19px;color:#93a1b5}.top .wk b{color:#e8eef6}.top .wk+.clk{margin-left:28px}
.fpz{font-size:16px;color:#93a1b5;margin-top:6px}.fpz b{color:#c9d3e0;font-family:Consolas,monospace}
.foot .tt{flex:1;min-width:0;display:flex;gap:28px;overflow:hidden;white-space:nowrap}.foot .tt>span{max-width:600px;overflow:hidden;text-overflow:ellipsis;color:#c9d3e0}
.foot .tt b{color:#ffd23f;margin-right:8px}.foot .tt i{font-style:normal;color:#7fd1a0}.foot .tt em{font-style:normal;color:#93a1b5}.foot .dis{flex:none;font-size:20px;font-weight:700;color:#e8eef6}
.main{height:944px;display:flex;gap:32px;padding:32px 32px 32px 32px}
.foot{height:64px;display:flex;align-items:center;gap:16px;padding:0 32px;font-size:17px;color:#93a1b5;margin-top:-32px}
.foot .nx{margin-left:auto}
.p{width:912px;height:880px;background:#131a26;border-radius:18px;display:flex;flex-direction:column;overflow:hidden}
.ph{height:96px;padding:0 28px;display:flex;align-items:center;gap:16px;background:#182131;flex-shrink:0}
.tag{padding:6px 14px;border-radius:8px;font-size:20px;font-weight:700;color:#fff}.tag.c{background:#2f6fde}.tag.h{background:#15803d}
.vn{display:flex;flex-direction:column}.vn b{font-size:36px;font-weight:900;line-height:1.1}.vn span{font-size:15px;color:#93a1b5}.lag{font-style:normal;color:#ff9a4d;font-weight:700}
#off{position:absolute;left:0;top:0;width:1920px;height:72px;background:#7a3b00;color:#fff;display:none;align-items:center;justify-content:center;font-size:28px;font-weight:900}
.cdw{margin-left:auto;display:flex;flex-direction:column;align-items:flex-end}.cdw .cdl{font-size:14px;color:#93a1b5}
.cd{font-size:48px;font-weight:900;line-height:1;color:#ffd23f}.cd.m{color:#f2a516}.cd.off{color:#93a1b5;font-size:36px}
.body{flex:1;display:flex;gap:24px;padding:20px 24px 12px;min-height:0}
.mx{flex:1;min-width:0;display:flex;flex-direction:column;gap:10px}
.lb{display:flex;justify-content:space-between;font-size:15px;color:#93a1b5}
.grid{display:grid;gap:3px}
.cl{display:flex;align-items:center;justify-content:center;border-radius:5px;border:2px solid transparent;color:#d5deea;font-weight:500}
.cl.hd{background:#24324a;color:#e8eef6;font-weight:900}.cl.hd.mh{background:#f2a516;color:#1a1205}
.cl.dg{background:#0f1520}.cl.od{background:#1b2433}
.cl.dr{background:#6b4a12;color:#ffd98a;font-weight:700}
.cl.tp{border-color:#ffd23f;font-weight:900;color:#fff}.cl.tp.dr{color:#ffd98a}
.cl.mr{background:#2e2410}.cl.mr.dr{background:#6b4a12}
.cl.dim{color:#7d8a9c}.cl.dim.dr{background:#3a2c12;color:#b39a62}
.cl.hit{background:#ffd23f;color:#111;border-color:#fff;font-weight:900}
.cl.rc{background:#17773f;color:#fff;font-weight:900}.cl.rc.dr{background:#17773f;color:#ffd98a}.cl.rc.dim{background:#123a24;color:#9fc7ad}
.cl.hd.kh{background:#2f6fe0;color:#fff}
.cl.lt{background:#e8590c;color:#fff;font-weight:900;animation:ltp 1.1s ease-in-out infinite}.cl.rc.lt{box-shadow:inset 0 0 0 4px #17773f}
@keyframes ltp{0%,100%{filter:brightness(1)}50%{filter:brightness(1.35)}}
.lb.late{background:#3a1d08;border:2px solid #e8590c;border-radius:8px;padding:5px 12px;color:#ffd7b5;font-size:18px;align-items:center;white-space:nowrap;overflow:hidden}.lb.late .lr{font-size:14px;color:#c79a76;margin-left:10px}
.lb.late b{color:#ff9a4d;font-weight:900;margin-right:12px}.lb.late em{font-style:normal;color:#fff;font-weight:800}
/* 자리가 모자라면 둘째 조합을 통째로 감춘다(글자가 중간에 잘리지 않게) */
.lb.late .lf{display:flex;min-width:0;flex:1}.lb.late .li{display:flex;flex-wrap:wrap;height:27px;line-height:27px;overflow:hidden;min-width:0;flex:1}.lb.late .li i{font-style:normal;margin-right:14px;font-size:17px}.lb.late .lf>b,.lb.late .lr{flex:none;line-height:27px}
.lb.late.calm{border-color:#46566e;background:#1b2433;color:#c3cede}.lb.late.calm b{color:#e8eef6}
.tk{display:flex;align-items:center;gap:8px;flex-wrap:nowrap;overflow:hidden;white-space:nowrap;margin-top:6px;padding:6px 10px;background:#10251a;border:1px solid #17773f;border-radius:8px;height:40px;flex-shrink:0}
.tk .tl{font-size:16px;font-weight:900;color:#8fe3b0;margin-right:6px}.tk .tl i{font-style:normal;font-weight:500;font-size:14px}.tk .tg{font-size:14px;color:#93a1b5;margin-left:6px}
.tk .tq{flex:none;display:inline-flex;align-items:baseline;gap:calc(6px*var(--z,1));background:#17773f;border-radius:6px;padding:2px calc(10px*var(--z,1))}.tk .tq b{font-size:calc(20px*var(--z,1));color:#fff;font-weight:900}.tk .tq i{font-style:normal;font-size:calc(17px*var(--z,1));color:#ffd98a;font-weight:700}
.tk .tq.tt{background:#24324a}.tk .tq.th{background:#ffd23f}.tk .tq.th b,.tk .tq.th i{color:#111}
.lg{display:flex;gap:18px;white-space:nowrap;font-size:14px;color:#93a1b5;align-items:center;margin-top:4px}
.lg i{display:inline-block;width:16px;height:16px;border-radius:3px;margin-right:6px;vertical-align:-3px}
.sd{width:236px;flex-shrink:0;display:flex;flex-direction:column;gap:6px}
.lg.x{gap:10px;font-size:13px}.lg.x i{width:13px;height:13px;margin-right:4px;vertical-align:-2px}.sd.x{gap:2px}.sd.x .bd{height:24px}.sd .t{font-size:15px;color:#93a1b5;margin-bottom:2px}.sd .nt{font-size:13px;color:#93a1b5;margin-top:4px}
.sr{display:flex;align-items:center;gap:10px;padding:4px 8px;border-radius:8px}
.sr.mh{background:#3a2c0c}.sr.win{background:#2a3550}
.bd{width:34px;height:28px;display:flex;align-items:center;justify-content:center;border-radius:6px;font-weight:900;font-size:17px;background:#24324a}
.sr.kh .bd{background:#2f6fe0;color:#fff}.sr.mh .bd{background:#f2a516;color:#111}.sr.win .bd{background:#ffd23f;color:#111}
.bar{flex:1;height:8px;background:#233047;border-radius:4px;overflow:hidden}.bar div{height:100%;background:#4a8cf0}.sr.mh .bar div{background:#f2a516}
.sv{width:64px;text-align:right;font-weight:700}.ar{width:18px;font-size:16px;color:#7d8a9c}.ar.dn{color:#f2a516}
.bt{height:112px;flex-shrink:0;padding:0 28px;display:flex;align-items:center;gap:20px;border-top:1px solid #233047}
.bt .k{font-size:18px;color:#93a1b5}.bt .v{font-size:30px;font-weight:700}.bt .v em{font-style:normal;color:#ffd23f}.bt .r{margin-left:auto;font-size:15px;color:#93a1b5}
.fct{margin-left:auto;flex:none;text-align:right;line-height:1.35}.fct div{display:flex;gap:16px;justify-content:flex-end;font-size:20px;color:#93a1b5}.fct b{font-size:25px;color:#8fb7ff}.fct b.d{color:#d79bff}.fct i{font-style:normal;font-size:17px;color:#93a1b5}
.bt.money{background:#f2a516;color:#1a1205;border:0;gap:18px}.bt.money b{font-size:32px;font-weight:900;display:block}.bt.money span{font-size:19px;font-weight:700}
.bt.res{background:#1d2a40;border-top:1px solid #2e3f5c;gap:24px}.bt.res .o{font-size:40px;font-weight:900;color:#ffd23f}.bt.res .q{font-size:24px;font-weight:700}
.bt.res .pr{margin-left:auto;display:flex;flex-direction:column;align-items:flex-end;gap:2px}.bt.res .pr span{font-size:17px;color:#93a1b5}.bt.res .pr b{font-size:20px}
.bt.res .pr b.ok{color:#ffd23f;font-size:24px}.bt.res .pr b.no{color:#c9d3e0}
.prv{height:48px;flex-shrink:0;display:flex;align-items:center;gap:14px;padding:0 28px;background:#101725;border-top:1px solid #233047;font-size:18px;color:#c9d3e0;white-space:nowrap;overflow:hidden}
.prv .k{font-size:15px;color:#93a1b5}.prv .o{font-weight:900}.prv .ok{color:#111;background:#ffd23f;border-radius:6px;padding:2px 10px;font-weight:900}
.prv .no{color:#93a1b5}.prv .tl{margin-left:auto;color:#93a1b5;font-size:16px}.prv .tl b{color:#ffd23f}
.fl{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;padding:24px 40px;background:radial-gradient(ellipse at center,#3a2f0a 0%,#131a26 70%);text-align:center}
.fl .a{font-size:24px;color:#c9d3e0}.fl .rn{font-size:30px;font-weight:700}.fl .od{font-size:64px;font-weight:900;color:#fff;letter-spacing:4px}
.fl .st{font-size:76px;font-weight:900;color:#111;background:#ffd23f;border-radius:18px;padding:6px 40px;box-shadow:0 0 48px rgba(255,210,63,.45)}
.fl .cb{display:flex;gap:22px;align-items:baseline;justify-content:center;flex-wrap:wrap}.fl .cb span{font-size:30px;color:#c9d3e0}.fl .cb b{font-size:52px;font-weight:900;color:#ffd23f}.fl .cb i{font-style:normal;font-size:40px;font-weight:900;color:#fff}
.fl .ls{font-size:19px;color:#93a1b5;line-height:1.5}.fl .tl{font-size:22px;color:#c9d3e0}.fl .tl b{color:#ffd23f}
.fl.big{background:radial-gradient(ellipse at center,#6b4a00 0%,#2a1d05 45%,#131a26 80%)}
.fl.big .st{font-size:92px;background:linear-gradient(180deg,#ffe27a,#ffb800);box-shadow:0 0 80px rgba(255,190,0,.7)}
.fl.big .cb i{font-size:72px;color:#ffd23f}.fl .pt{font-size:20px;color:#93a1b5}
.fl.hasp{gap:8px;padding:14px 40px}.fl.hasp .od{font-size:50px}.fl.hasp .st{font-size:60px;padding:4px 34px}.fl.big.hasp .st{font-size:70px}.fl.hasp .cb b{font-size:44px}.fl.big.hasp .cb i{font-size:60px}.fl.hasp .a{font-size:20px}.fl.hasp .rn{font-size:26px}
.fl .pv{display:flex;flex-direction:column;gap:4px}.fl .pv span{font-size:22px;font-weight:700;color:#fff;background:rgba(23,119,63,.55);border-radius:8px;padding:3px 14px}
.fl .pfw{display:flex;gap:20px;align-items:center;justify-content:center}.fl figure{margin:0;display:flex;flex-direction:column;align-items:center;gap:4px}
.fl figure img{width:256px;height:144px;border:2px solid #46566e;border-radius:6px;object-fit:cover}.fl figcaption{font-size:15px;color:#93a1b5}
.bt .snt{display:flex;flex-direction:column;gap:3px;min-width:0}.bt .snt .k{font-size:16px}.bt .snt .ln{font-size:19px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bt .snt .ln i{font-style:normal;color:#93a1b5;font-weight:500;margin-right:8px}.bt .snt .ln em{font-style:normal;color:#8fe3b0}.bt .snt .ln s{color:#d08a8a}
.prv .sm{color:#c9d3e0;background:#2a3550;border-radius:6px;padding:2px 10px;font-weight:700}
.prv .wd{color:#d9f5e3;background:#17773f;border-radius:6px;padding:2px 10px;font-weight:700}
.hl{flex:1;display:flex;flex-direction:column;gap:10px;padding:22px 28px;min-height:0}
.hl h3{font-size:26px;font-weight:900}.hl h3 em{font-style:normal;color:#ffd23f}
.hl .hs{font-size:16px;color:#93a1b5;margin-top:-6px}
.hr{display:flex;align-items:center;gap:14px;padding:9px 14px;border-radius:10px;background:#182131;font-size:21px;white-space:nowrap;overflow:hidden}
.hr .d{width:60px;color:#93a1b5;font-size:18px}.hr .tag{font-size:15px;padding:3px 9px}.hr .r{font-weight:700;width:150px}.hr .w{color:#c9d3e0;overflow:hidden;text-overflow:ellipsis}.hr .hp{margin-left:auto;font-size:28px;font-weight:900;color:#ffd23f}
.hl .hf{margin-top:auto;font-size:17px;color:#93a1b5}.hl .hf b{color:#e8eef6}
.wait{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;color:#93a1b5}
.wait b{font-size:72px;font-weight:900;color:#ffd23f}.wait span{font-size:24px}
.wp{flex:1;min-height:0;display:flex;flex-direction:column;padding:26px 32px 18px;gap:18px}
.wp .wh{display:flex;align-items:baseline;gap:16px;white-space:nowrap}.wp .wh h3{font-size:36px;font-weight:900}.wp .wh span{font-size:21px;color:#93a1b5}
.wp .dots{margin-left:auto;display:flex;gap:8px;align-self:center}.wp .dots i{width:10px;height:10px;border-radius:5px;background:#2e3f5c}.wp .dots i.on{width:28px;background:#ffd23f}
.wp .wb{flex:1;min-height:0;overflow:hidden;display:flex;flex-direction:column}
.wp .wf{font-size:18px;color:#93a1b5}
.wx{flex:1;display:flex;flex-direction:column;justify-content:space-evenly}
.wx div{display:grid;grid-template-columns:128px 1fr;gap:20px;align-items:start}.wx b{font-size:22px;font-weight:700;color:#ffd23f;line-height:38px}.wx span{font-size:27px;line-height:1.42;font-weight:500;word-break:keep-all}
.wt{width:100%;border-collapse:collapse;height:100%;font-size:25px}.wt th{font-size:18px;font-weight:500;color:#93a1b5;text-align:left;padding:0 10px 8px}
.wt td{padding:4px 10px;border-top:1px solid #233047;font-weight:500;white-space:nowrap}.wt.tight td{padding:2px 10px}.wt.tight .bd{height:26px}.wt td.k{color:#ffd23f;font-weight:900}.wt td.mut{color:#7d8a9c}
.wt .bd{display:inline-flex}
.wr{flex:1;display:flex;flex-direction:column}.wr .r{flex:1;max-height:120px;border-top:1px solid #233047;display:flex;flex-direction:column;justify-content:center;gap:6px}
.wr .r>div{display:grid;grid-template-columns:190px 210px 1fr auto;align-items:baseline;white-space:nowrap;font-size:25px}.wr .r b{font-weight:700}.wr .o{font-weight:900}.wr .q{color:#c9d3e0;font-size:22px}.wr .v{color:#93a1b5;font-size:23px;font-weight:700}.wr .v.ok{color:#ffd23f;font-weight:900}
.wr .r>div.s{display:flex;gap:12px;font-size:20px;color:#93a1b5}.wr .s i{font-style:normal;color:#e8eef7;font-weight:700;background:#1d2a40;border-radius:6px;padding:1px 10px}.wr .s i.f{background:#24457a}.wr .s u{text-decoration:none;font-weight:500;color:#c9d3e0}.wr .s u.h{color:#ffb454;font-weight:900}
.ws{flex:1;display:flex;flex-direction:column;justify-content:space-evenly}.ws .r{display:grid;grid-template-columns:1fr auto;row-gap:10px;align-items:baseline}
.ws .r span{font-size:25px;font-weight:500}.ws .r b{font-size:40px;font-weight:900;color:#ffd23f;line-height:1}.ws .r em{font-style:normal;font-size:19px;color:#93a1b5;font-weight:500;margin-left:14px}
.ws .br{grid-column:1/3;height:14px;background:#233047;border-radius:7px;position:relative}.ws .br i{position:absolute;left:0;top:0;height:14px;border-radius:7px;background:#4a8cf0}.ws .br u{position:absolute;top:-5px;width:4px;height:24px;margin-left:-2px;background:#fff;border-radius:2px}
.yp{flex:1;min-height:0;display:flex;flex-direction:column;gap:8px}.yp .ld{font-size:25px;font-weight:700;line-height:1.35;color:#ffd23f;word-break:keep-all;padding-bottom:6px}
.yp .yr{flex:1;max-height:118px;min-height:0;display:grid;grid-template-columns:52px 88px 1fr 96px;gap:16px;align-items:center;border-top:1px solid #233047}
.yp .bd{width:48px;height:42px;font-size:26px}.yp .kh .bd{background:#2f6fe0;color:#fff}.yp .dk .bd{background:#7b3fb0;color:#fff}
.yp .ys{font-size:19px;color:#93a1b5;line-height:1.3}.yp .ys b{display:block;font-size:21px;color:#8fb7ff}.yp .dk .ys b{color:#d79bff}
.yp .yt{font-size:25px;font-weight:700;line-height:1.3;word-break:keep-all}.yp .yt i{display:block;font-style:normal;font-size:20px;font-weight:500;color:#c9d3e0}.yp .yt i.w{color:#ffab6b}
.yp .yo{text-align:right;font-size:18px;color:#93a1b5}.yp .yo b{display:block;font-size:25px;color:#fff}
.yp .yl{display:grid;grid-template-columns:72px 1fr;gap:12px;font-size:21px;color:#c9d3e0;padding-top:8px;border-top:1px solid #233047}.yp .yl b{color:#93a1b5;font-weight:500}
.yp .ysh{flex:none;display:grid;grid-template-columns:1fr 1fr;column-gap:24px;border-top:1px solid #233047;padding-top:8px}.yp .ysh>div{display:flex;align-items:center;gap:10px;height:40px;min-width:0}
.yp .ysh .bd{width:36px;height:30px;font-size:19px;flex:none}.yp .ysh .bd.t{background:#2f6fe0;color:#fff}.yp .ysh .t{flex:1;min-width:0;font-size:19px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#dbe4ef}.yp .ysh i{font-style:normal;font-size:18px;color:#93a1b5}
.yp .rc2 .bd{background:#17773f;color:#fff}.yp .rc2 .ys b{color:#7fd1a0}
.rv{flex:1;min-height:0;display:flex;flex-direction:column}.rv .ld{font-size:28px;font-weight:700;color:#ffd23f;padding-bottom:16px}
.rv .rr{flex:1;max-height:200px;display:grid;grid-template-columns:150px 1fr;gap:20px;align-items:center;border-top:1px solid #233047}.rv .rp{display:flex;align-items:center;gap:14px}.rv .rp b{font-size:30px;font-weight:900}.rv .bd{width:56px;height:50px;font-size:30px;background:#ffd23f;color:#111}
.rv .rh{display:flex;align-items:center;gap:14px;font-size:21px;color:#93a1b5;margin-bottom:10px}.rv em{font-style:normal;font-size:19px;font-weight:700;border-radius:6px;padding:3px 12px}.rv em.y{background:#17773f;color:#fff}.rv em.n{background:#7a3b1a;color:#ffd7b5}
.rv .rs{font-size:25px;font-weight:700;line-height:1.35;word-break:keep-all}.rv .rs i{display:block;font-style:normal;font-size:18px;font-weight:500;color:#93a1b5}.rv .rs.m{color:#ffab6b}
.talk{flex:1;min-width:0;display:flex;flex-direction:column;gap:4px}.talk b{font-size:18px;color:#ffd23f}.talk span{font-size:22px;font-weight:700;line-height:1.3;word-break:keep-all;max-height:58px;overflow:hidden}.talk span i{font-style:normal;font-weight:500;color:#ffab6b}
.op{height:944px;display:flex;flex-direction:column;margin-top:0}
.opm{flex:1;display:flex;gap:48px;padding:48px 64px 24px;min-height:0}
.opl{flex:1;display:flex;flex-direction:column;gap:20px;justify-content:center}
.opl .a{font-size:26px;color:#93a1b5}.opl .b{font-size:160px;font-weight:900;line-height:1;color:#ffd23f}.opl .c{font-size:40px;font-weight:700}
.opr{width:820px;flex-shrink:0;background:#131a26;border-radius:18px;padding:28px 32px;display:flex;flex-direction:column;gap:16px}
.opr h2{font-size:26px;font-weight:900}.cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px}
.col{display:flex;flex-direction:column;gap:10px}.col .tag{align-self:flex-start;font-size:18px;padding:4px 12px}
.vr{display:flex;justify-content:space-between;font-size:20px;padding:6px 0;border-bottom:1px solid #1f2a3d}.vr b{font-weight:700}.vr span{color:#c9d3e0}.vr.done{opacity:.45}
.how{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px;padding:0 64px 28px}
.how div{background:#131a26;border-radius:14px;padding:20px 24px;display:flex;flex-direction:column;gap:8px}
.how b{font-size:22px;font-weight:900}.how span{font-size:18px;color:#c9d3e0;line-height:1.5}
</style></head><body>
<div class="top"><span class="ch" id="ch"></span><span class="ti" id="ti">실시간 배당 흐름</span><span class="live">LIVE</span><span class="wk" id="wk"></span><span class="clk" id="clock"></span></div>
<div id="stage"></div><div id="off">배당 연결을 다시 잡는 중입니다 · 화면의 배당은 잠시 전 값입니다</div>
<div class="foot"><span class="tt" id="tt"></span><span class="dis">정보·데이터 관찰용 | 베팅 권유 아님 | 19세 미만 시청 금지</span><span class="nx" id="nx" style="display:none"></span></div>
<script>
{
const esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=v=>v>=100?String(Math.round(v)):Number(v).toFixed(1);
const key=(a,b)=>a<b?a+"+"+b:b+"+"+a;
let S=null,T0=0,SIG="",OK=Date.now();
const KIND=location.pathname.startsWith("/cycle")?"c":(new URLSearchParams(location.search).get("kind")||"h");   // 화면 하나 = 종목 하나 · 둘 다 보려면 ?kind=both
const KN={c:"경륜",h:"지방경마"};
const qs=(()=>{const q=new URLSearchParams(location.search);q.set("kind",KIND);return "?"+q.toString()})();
const FORCE=new URLSearchParams(location.search).get("force");
const TICKETS=new URLSearchParams(location.search).get("tickets")!=="0";   // ?tickets=0 이면 추천 마권 줄 끔
const DEMO=new URLSearchParams(location.search).get("demo");   // 미리보기 전용: big | normal | small   // 미리보기 전용: live | money | wait
const nowS=()=>S?S.now+(Date.now()-T0)/1000:Date.now()/1000;
// 대표 2026-12-07 「13:51」이 오후 1시 51분처럼 읽힌다 → 「13분 51초」로 적는다
function mmss(s){s=Math.max(0,Math.round(s));const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return h?h+"시간 "+m+"분":(m?m+"분 "+String(x).padStart(2,"0")+"초":x+"초")}
function modeOf(v,now){
  if(!v)return "none";
  if(FORCE==="money"&&v.money)return "money";
  if(FORCE==="live"&&v.n)return "live";
  if(FORCE==="late"&&v.n)return "live";
  if(FORCE==="wait")return "wait";
  if(v.result)return "result";
  if(v.post&&v.post-now>S.activeBefore)return "wait";
  if(v.money)return "money";
  return "live";
}
function isLate(v,mode){const now=nowS();if(FORCE==="late")return !!(v.q2&&Object.keys(v.q2).length);return (mode==="live"||mode==="money")&&v.post&&v.post-now>0&&v.post-now<=(S.lateSec||120)&&v.q2&&Object.keys(v.q2).length>0}
function lateLabel(v,mode){if(!isLate(v,mode))return '<div class="lb"><span>복승 배당</span></div>';
  const L=v.late||[];
  if(!L.length)return '<div class="lb late calm"><span><b>마감 2분</b>판 그대로 — 처음 인기 순서가 바뀌지 않았습니다</span></div>';
  const it=L.slice(0,2).map(e=>`<em>${esc(e.k.replace("+","-"))}</em> ${esc(fmt(e.p2))}→<em>${esc(fmt(e.now))}</em> ▼${esc(Math.abs(e.drop))}%`).map(x=>`<i>${x}</i>`).join("");
  return `<div class="lb late"><span class="lf"><b>${L.length>1?"":"마감 2분 · "}돈이 움직인 칸</b><span class="li">${it}</span></span>${L.length>1?"":'<span class="lr">2분 전→지금</span>'}</div>`}
function matrix(v,mode,pv){
  const n=v.n||0;const late=isLate(v,mode);if(n<2)return `<div class="wait"><span>${v.cancel?"취소 여부 확인 중":"공식 배당 수집 대기"}</span></div>`;
  // 위 삼각형만 그린다: 행 1~n-1 · 열 2~n (2026-12-06 리허설 — 9대 경주에서 마지막 빈 줄이 아래 맛보기와 겹쳤다)
  const _tk=TICKETS&&((v.picks||{}).rec||[]).length>0;
  // [2026-12-27] 실제로 남는 높이로도 한 번 더 막는다 — 칸 사이 3px 과 「직전 결과」 줄(48px)을 안 세어 추천 마권 줄이 눌렸다(미즈사와 2R 12두)
  const room=(pv?592:640)-(late?41:22)-24-20-(_tk?56:0)-4;
  const H=Math.max(20,Math.min(62,Math.max(26,Math.floor(((late?480:512)-(_tk?52:0))/n)),Math.floor((room-3*(n-1))/n))),F=Math.max(12,Math.min(24,Math.round(H*0.37)));
  const ents=Object.entries(v.q).sort((a,b)=>a[1]-b[1]);const lows=ents.slice(0,3).map(e=>e[0]);
  const hit=v.result&&v.result.order[0]&&v.result.order[1]?key(v.result.order[0],v.result.order[1]):null;
  const mh=mode==="money"&&v.money?v.money.horse:null;
  const P=v.picks||{},rec=(P.rec||[]).map(c=>key(c[0],c[1])),khs=P.kh||[];
  // [2026-12-12] 대표 「너무 많아서 시청자가 헷갈린다」 — 내린 칸을 전부 칠하지 않고 가장 많이 내린 DROP_TOP 개만(DROP_MIN 이상 · 100배 이하)
  const DROP_TOP=S.dropTop||3,DROP_MIN=S.dropMin||0.15,dref=late?v.q2:v.q5,dmax=late?(S.lateMax||100):100;
  const dtop=Object.keys(v.q).map(k=>{const x=v.q[k],o=dref&&dref[k];return (o&&x&&x<=dmax)?[k,(o-x)/o]:null}).filter(e=>e&&e[1]>=DROP_MIN).sort((a,b)=>b[1]-a[1]).slice(0,DROP_TOP).map(e=>e[0]);
  let h="";
  for(let i=0;i<n;i++)for(let j=0;j<=n;j++){
    if(j===1)continue;
    if(!i&&!j){h+='<div class="cl"></div>';continue}
    if(!i||!j){const no=i||j;h+=`<div class="cl hd${no===mh?" mh":(khs.indexOf(no)>=0?" kh":"")}">${no}</div>`;continue}
    if(j<=i){h+=`<div class="cl${i===j?" dg":""}"></div>`;continue}
    const k=key(i,j),x=v.q[k],x5=v.q5[k];
    if(!x){h+='<div class="cl od"></div>';continue}
    let c="cl od";
    if(dtop.indexOf(k)>=0)c+=late?" lt":" dr";
    if(lows.indexOf(k)>=0)c+=" tp";
    if(rec.indexOf(k)>=0)c+=" rc";
    if(mh&&(i===mh||j===mh))c+=" mr";
    if(mode==="result"){c+=(k===hit?" hit":" dim")}
    h+=`<div class="${c}">${fmt(x)}</div>`;
  }
  return `<div class="grid" style="grid-template-columns:repeat(${n},minmax(0,1fr));grid-auto-rows:${H}px;font-size:${F}px">${h}</div>
  <div class="lg${mode==="result"?" x":""}">${rec.length?'<span><i style="background:#17773f"></i>주목</span>':""}${khs.length?'<span><i style="background:#2f6fe0"></i>유력</span>':""}${late?'<span><i style="background:#e8590c"></i>배당 급락(2분)</span>':'<span><i style="background:#6b4a12"></i>배당 급락(5분)</span>'}<span><i style="border:2px solid #ffd23f"></i>인기 1~3위</span>${mode==="result"?'<span><i style="background:#ffd23f"></i>정답</span>':""}</div>${_tk?tickets(v,mode,hit):""}`;
}
// 추천 마권 줄 — 격자표 바로 아래 · 복승은 지금 배당 · 삼복승은 조합만(실시간 삼복승 배당 없음)
function tickets(v,mode,hit){const P=v.picks||{};
  const t3=v.result&&v.result.order.every(x=>x!=null)?v.result.order.map(Number).sort((a,b)=>a-b).join("-"):null;
  const q=(P.rec||[]).map(c=>{const k=key(c[0],c[1]),x=v.q[k];const h=mode==="result"&&k===hit;
    return `<span class="tq${h?" th":""}"><b>${esc(c[0])}-${esc(c[1])}</b>${x?`<i>${esc(fmt(x))}배</i>`:""}</span>`}).join("");
  const t=(P.trio||[]).map(c=>{const k=c.join("-"),h=mode==="result"&&k===t3;return `<span class="tq tt${h?" th":""}"><b>${esc(k)}</b></span>`}).join("");
  // 카톡 발송 시각 — 「경주 전에 냈다」의 증거라 줄이되 남긴다(대표 2026-12-07)
  const t5=(v.sent||[]).filter(e=>e.phase.startsWith("T-")).slice(-1)[0],cg=(v.sent||[]).filter(e=>!e.phase.startsWith("T-")).slice(-1)[0];
  const lab=P.src==="member"?"발주 전 주목"+(t5?" "+esc(t5.hm.slice(0,5)):"")+(cg?` <i>변경 ${esc(cg.hm.slice(0,5))}</i>`:""):"분석기 주목";
  return `<div class="tk"><span class="tl">${lab}</span><span class="tg">복승</span>${q}${t?'<span class="tg">삼복승</span>'+t:""}</div>`}
function side(v,mode){
  const n=v.n||0,win=Object.keys(v.win||{}).length>=2;let rows=[],title;
  if(win){title="단승 배당 (▼ 5분 새 하락)";
    const mn=Math.min(...Object.values(v.win));
    rows=Object.entries(v.win).map(([k,x])=>{const p=v.win5[k];return {no:+k,val:fmt(x),ch:p?(x-p)/p:0,pct:Math.max(4,Math.min(100,100*mn/x)),s:x}}).sort((a,b)=>a.s-b.s);
  }else{title="인기 비율 (▼ 돈이 들어옴)";
    rows=Object.entries(v.support||{}).map(([k,x])=>{const p=(v.support5||{})[k];return {no:+k,val:x.toFixed(1)+"%",ch:p?-(x-p)/10:0,pct:Math.min(100,x*3),s:-x}}).sort((a,b)=>a.s-b.s);
  }
  const ord=v.result?v.result.order:[],mh=mode==="money"&&v.money?v.money.horse:null,khs=(v.picks||{}).kh||[];
  const pad=n>12?"1px 8px":(n<=9?"9px 8px":"3px 8px"),fs=n<=9?"20px":"16px";
  return `<div class="sd${n>14?" x":""}"><div class="t">${title}</div>${rows.map(r=>{const c=r.no===mh?" mh":(mode==="result"&&ord.indexOf(r.no)>=0?" win":(khs.indexOf(r.no)>=0?" kh":""));
    const a=r.ch<=-0.10?'<span class="ar dn">▼</span>':(r.ch>=0.10?'<span class="ar">▲</span>':'<span class="ar"></span>');
    return `<div class="sr${c}" style="padding:${pad}"><span class="bd">${r.no}</span><div class="bar"><div style="width:${r.pct.toFixed(0)}%"></div></div><span class="sv" style="font-size:${fs}">${esc(r.val)}</span>${a}</div>`}).join("")}</div>`;
}
function bottom(v,mode){
  if(mode==="money"){const m=v.money;
    const head=m.horse?`마감 직전 ${esc(m.horse)}번에 돈이 몰렸습니다`:`마감 직전 복승 ${esc(m.combos.map(c=>(c.combo||[]).join("-")).join(" · "))}에 돈이 몰렸습니다`;
    const line=m.combos.map(c=>`${esc((c.combo||[]).join("-"))}  ${esc(c.odds)}배 (${esc(Math.round(c.drop))}%)`).join("   ·   ");
    return `<div class="bt money"><svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#1a1205" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9 8l3 4 3-4M12 12v5M9.5 13.5h5"/></svg><div><b>${head}</b><span>${line}</span></div></div>`}
  if(mode==="result"){const o=v.result.order.filter(x=>x!=null);let pr="";
    const mb=v.member;
    if(mb&&mb.hasPicks){pr=`<div class="pr"><span>${who(mb)} ${esc(mb.q.length)}조합${mb.t.length?" · 삼복승 "+esc(mb.t.length):""}</span>`+
      (mb.hit?`<b class="ok">적중 · ${mb.qHit?"복승 "+esc(mb.qHit)+(mb.qPay?" "+esc(mb.qPay)+"배":""):""}${mb.tHit?(mb.qHit?" · ":"")+"삼복승 "+esc(mb.tHit)+(mb.tPay?" "+esc(mb.tPay)+"배":""):""}</b>`:`<b class="no">이번엔 빗나감</b>`)+`</div>`}
    else if(v.picks&&(v.picks.axis||v.picks.pair)){const parts=[];
      if(v.picks.axis){const at=o.indexOf(v.picks.axis);parts.push(`중심 ${esc(v.picks.axis)}번 `+(at>=0?`${at+1}착`:"착외"))}
      // 위 줄에 보여 준 추천 전부로 판정한다(첫 조합만 보면 다른 추천이 맞아도 「빗나감」이 됐다 · 미즈사와 1R 5-9)
      const rc=(v.picks.rec||[]).length?v.picks.rec:(v.picks.pair?[v.picks.pair]:[]);
      if(rc.length&&o.length>=2){const ok=rc.some(c=>c.indexOf(o[0])>=0&&c.indexOf(o[1])>=0);parts.push(ok?`복승 ${esc([o[0],o[1]].sort((a,b)=>a-b).join("-"))} 적중`:"복승 빗나감")}
      pr=`<div class="pr"><span>분석기 주목</span><b>${parts.join(" · ")}</b></div>`}
    return `<div class="bt res"><span class="k">결과</span><span class="o">${esc(o.join(" - "))}</span>${v.result.quinella?`<span class="q">복승 ${esc(v.result.quinella)}배</span>`:""}${pr}</div>`}
  const L=v.talk||[],t=L.length?L[talkNo(v,nowS())]:null;
  const tb=t?`<div class="talk"><b>${esc(t.k)}</b><span>${esc(t.t||"")}${t.b?`${t.t?" · ":""}<i>${esc(t.b)}</i>`:""}</span></div>`:"";
  return `<div class="bt">${tb}${factsBox(v)}</div>`;
}
// 아래 줄 예상평 — 8초마다 다음 조각
function talkNo(v,now){const n=((v||{}).talk||[]).length;return n?Math.floor(now/8)%n:-1}
// [2026-12-27 대표] 오버레이 분석 요약 — 저장된 값만(배당 숫자 없음 · 이 화면은 공식 배당만 낸다)
function factsBox(v){const f=v.picks&&v.picks.facts;if(!f)return "";
  const a=`<span>유력 <b>${f.key.map(esc).join("·")}</b></span>`+(f.dark.length?`<span>복병 <b class="d">${f.dark.map(d=>esc(d.h)).join("·")}</b></span>`:"");
  const b=[f.sig!=null?`신호 ${esc(f.sig)}개`:"",f.conf!=null?`확신도 ${esc(f.conf)}점`:"",f.noForm?"지난 성적 없음":""].filter(x=>x).join(" · ");
  return `<div class="fct"><div>${a}</div><i>${b}</i></div>`}
function who(e){return e.src==="member"?"발주 전 주목":"분석기 주목"}   // 「발주 전 주목」 = 카톡이 실제로 나간 경주만
function hitLine(e){const p=[];
  if(e.qHit)p.push(`<span>복승</span><b>${esc(e.qHit)}</b>${e.qPay?`<i>${esc(e.qPay)}배</i>`:""}`);
  if(e.tHit)p.push(`<span>삼복승</span><b>${esc(e.tHit)}</b>${e.tPay?`<i>${esc(e.tPay)}배</i>`:""}`);
  return p.join('<span style="width:24px"></span>')}
// 적중의 속 — 본전 이상(산 돈 이상 돌아옴) / 본전 미만(맞았지만 산 돈보다 적음) / 배당 집계 중
function hs(T){return T.hit?` <span>(본전 이상 ${esc(T.profit)} · 본전 미만 ${esc(T.even)}${T.pend?" · 배당 집계 중 "+esc(T.pend):""})</span>`:""}
function flashCard(e,name,R){const o=e.order.filter(x=>x!=null).join(" - ");
  const all=e.q.map(esc).join(" · ")+(e.t.length?"  /  삼복승 "+e.t.map(esc).join(" · "):"");
  const big=e.tier==="big";
  const hp=!!((e.prov&&e.prov.length)||e.proofImg);
  return `<div class="fl${big?" big":""}${hp?" hasp":""}"><span class="a">결과 확정 · ${esc(name)}</span><span class="rn">${esc(e.venue)} ${esc(e.no)}R${e.postTime?` <span class="pt">· ${esc(e.postTime)} 발주</span>`:""}</span><span class="od">${esc(o)}</span>
  <span class="st">${big?"고배당 적중":who(e)+" 적중"}${e.profit===true?" · 본전 이상":(e.profit===false?" · 본전 미만":"")}</span><div class="cb">${hitLine(e)}</div>
  ${(e.prov&&e.prov.length)?`<div class="pv">${e.prov.map(x=>`<span>${esc(x)}</span>`).join("")}</div>`:""}
  ${e.fp?`<div class="fpz">${esc(e.fp.hm)} 기록 지문 <b>${esc(e.fp.h)}…</b> · 기록 즉시 공개 증거 장부(GitHub)에 기록 — 결과 뒤 원문 공개</div>`:""}
  <div class="pfw">${e.proofImg?`<figure><img src="${esc(e.proofImg)}" alt=""><figcaption>${esc(e.proofAt)} 발주 직전 이 방송 화면</figcaption></figure>`:""}<span class="ls">${e.src==="member"?"발주 전에 기록한 조합":"분석기가 주목한 조합"}<br>복승 ${all}</span></div>
  <span class="tl">오늘 ${esc(name)} 발주 전 주목 적중 <b>${esc(R.tally.hit)}</b> / ${esc(R.tally.n)}경주${hs(R.tally)}${R.tally.wide?` · 포착 ${esc(R.tally.wide)}`:""}</span></div>`}
function prevLine(e,R){const o=e.order.filter(x=>x!=null).join("-");
  const h=e.hit?`<span class="${e.profit===false?"sm":"ok"}">${e.profit===true?"적중 (본전 이상)":(e.profit===false?"적중 (본전 미만)":who(e)+" 적중")} ${e.qHit?"복승 "+esc(e.qHit)+(e.qPay?" "+esc(e.qPay)+"배":""):""}${e.tHit?(e.qHit?" · ":"")+"삼복승 "+esc(e.tHit)+(e.tPay?" "+esc(e.tPay)+"배":""):""}</span>`:(e.wHit?`<span class="wd">포착 · 주목한 둘 ${esc(e.wHit)} ${esc(e.wPos)}</span>`:`<span class="no">${who(e)} 빗나감</span>`);
  return `<div class="prv"><span class="k">직전 결과</span><span class="o">${esc(e.venue)} ${esc(e.no)}R  ${esc(o)}</span>${h}<span class="tl">오늘 적중 <b>${esc(R.tally.hit)}</b> / ${esc(R.tally.n)}경주 (본전 이상 ${esc(R.tally.profit)})${R.tally.wide?` · 포착 ${esc(R.tally.wide)}`:""}</span></div>`}
function kindOf(slot){return S.solo?"h":slot}      // 경륜 일정이 없는 날은 왼쪽 칸도 지방경마
function flashOn(v,kind,now){const R=S[kind+"R"];if(!R||!R.flash)return null;
  const m=modeOf(v,now);
  if(m==="money"&&v.post&&v.post>now)return null;               // 발주 전 돈 몰림이 우선(발주 뒤엔 적중 카드가 우선 — 리허설 코치 1R 카드가 가려졌다)
  if(m==="live"&&v.post&&v.post-now>0&&v.post-now<120)return null;   // 발주 2분 전부터 발주까지는 배당표를 가리지 않는다
  return R.flash}
function hlBoard(rows,kd){const H=S.hl;if(!H||!H.top||!H.top.length)return "";
  const t=H.tally||{};const tc=t.c||[0,0],th=t.h||[0,0];
  const li=(kd?(H.topK||{})[kd]||[]:H.top).slice(0,rows).map(x=>`<div class="hr"><span class="d">${esc(x.date)}</span><span class="tag ${x.kind}">${x.kind==="c"?"경륜":"지방"}</span><span class="r">${esc(x.venue)} ${esc(x.no)}R</span><span class="w">${esc(x.what)}</span><span class="hp">${esc(fmt(x.pay))}배</span></div>`).join("");
  if(kd){const n=kd==="c"?"경륜":"지방경마",z=kd==="c"?tc:th;
    return `<div class="hl" style="padding:0"><span class="hs" style="margin:0">발주 전에 기록한 경주만 · 공식 확정 배당</span>${li}<span class="hf">같은 기간 ${n} 발주 전 주목 적중 <b>${esc(z[0])}</b> / ${esc(z[1])}경주 (본전 이상 ${esc(z[2])}) · 빗나간 경주도 함께 셈</span></div>`}
  return `<div class="hl"><h3>최근 ${esc(H.days)}일 발주 전 주목 <em>고배당 적중</em></h3><span class="hs">${esc(H.big)}배 이상 ${esc(H.n)}건 (경륜 ${esc(H.nC)} · 지방경마 ${esc(H.nH)}) · 발주 전에 기록한 경주만 · 공식 확정 배당</span>${li}
  <span class="hf">같은 기간 발주 전 주목 적중 · 경륜 <b>${esc(tc[0])}</b> / ${esc(tc[1])}경주 (본전 이상 ${esc(tc[2])}) · 지방경마 <b>${esc(th[0])}</b> / ${esc(th[1])}경주 (본전 이상 ${esc(th[2])}) — 빗나간 경주도 함께 셈</span></div>`}
// 대기 칸 읽을거리 — 서버가 만든 쪽을 pageSec 마다 넘긴다. 두 칸이 한꺼번에 바뀌지 않게 오른쪽은 반 박자 늦춘다
const PAGE=new URLSearchParams(location.search).get("page");   // 미리보기 전용: 쪽 번호 고정
function pageNo(slot,now){const n=(S[slot+"W"]||[]).length;if(!n)return -1;if(PAGE!==null)return Math.min(n-1,+PAGE||0);
  const s=S.pageSec||20;return Math.floor((now+(slot==="h"?s/2:0))/s)%n}
function ypRow(r){return `<div class="yr${r.tag==="유력"?" kh":(r.tag==="복병"?" dk":(r.tag==="주목"?" rc2":""))}"><span class="bd">${esc(r.no)}</span><span class="ys">${r.tag?`<b>${esc(r.tag)}</b>`:""}${esc(r.style||"")}</span>
  <span class="yt">${esc(r.good||r.bad)}${r.good&&r.bad?`<i class="w">${esc(r.bad)}</i>`:(r.more?`<i>${esc(r.more)}</i>`:"")}</span><span class="yo">${r.win?`<b>${esc(fmt(r.win))}배</b>`:""}${r.pop?`인기 ${esc(r.pop)}위`:""}</span></div>`}
function waitBox(slot,kind,now){const L=S[slot+"W"]||[],i=pageNo(slot,now);if(i<0)return "";const p=L[i];let b="",t=p.title,sub=p.sub,f=p.foot;
  if(p.type==="hl"){t="최근 "+S.hl.days+"일 고배당 적중";sub=S.hl.big+"배 이상 "+(kind==="c"?S.hl.nC:S.hl.nH)+"건";b=hlBoard(9,kind)}
  else if(p.type==="text")b=`<div class="wx">${p.rows.map(r=>`<div><b>${esc(r[0])}</b><span>${esc(r[1])}</span></div>`).join("")}</div>`;
  else if(p.type==="yp")b=`<div class="yp">${p.lead?`<div class="ld">${esc(p.lead)}</div>`:""}${p.rows.slice(0,S.only&&slot!==S.only?6:(p.lines.length?4:5)).map(ypRow).join("")}${(p.short||[]).length?`<div class="ysh">${p.short.map(r=>`<div><span class="bd${r.tag?" t":""}">${esc(r.no)}</span><span class="t">${esc(r.good.split(" · ")[0])}</span>${r.win?`<i>${esc(fmt(r.win))}배</i>`:""}</div>`).join("")}</div>`:""}${p.lines.map(x=>`<div class="yl"><b>${esc(x[0])}</b><span>${esc(x[1])}</span></div>`).join("")}</div>`;
  else if(p.type==="rv")b=`<div class="rv">${p.lead?`<div class="ld">${esc(p.lead)}</div>`:""}${p.rows.map(r=>`<div class="rr"><div class="rp"><b>${esc(r.pos)}착</b><span class="bd">${esc(r.no)}</span></div><div><div class="rh">${r.in===null?"":`<em class="${r.in?"y":"n"}">${r.in?"주목했던 말":"주목하지 않은 말"}</em>`}<span>${esc(r.odds)}</span></div><div class="rs${r.miss?" m":""}">${r.miss?"":"<i>발주 전 설명</i>"}${esc(r.said)}</div></div></div>`).join("")}</div>`;
  else if(p.type==="res")b=`<div class="wr">${p.rows.map(r=>`<div class="r"><div><b>${esc(r.race)}</b><span class="o">${esc(r.order)}</span><span class="q">${esc(r.pay)}</span><span class="v${r.hit?" ok":""}">${esc(r.v)}</span></div><div class="s">${esc(r.line)}${r.in.map(x=>`<i class="${x.first?"f":""}">${esc(x.t)}${x.o?` <u class="${x.high?"h":""}">${esc(x.o)}</u>`:""}</i>`).join("")}</div></div>`).join("")}</div>`;
  else if(p.type==="table"){const mk=(p.mark||[]).map(m=>m.join(","));
    b=`<table class="wt${p.rows.length>14?" tight":""}" style="font-size:${p.rows.length>12?20:25}px"><tr>${p.cols.map(c=>`<th>${esc(c)}</th>`).join("")}</tr>${p.rows.map((r,y)=>`<tr>${r.map((c,x)=>`<td class="${mk.indexOf(y+","+x)>=0?"k":(c==="-"||c==="집계 중"||c==="빗나감"?"mut":"")}">${p.no&&!x?`<span class="bd">${esc(c)}</span>`:esc(c)}</td>`).join("")}</tr>`).join("")}</table>`}
  return `<div class="wp"><div class="wh"><h3>${esc(t)}</h3><span>${esc(sub||"")}</span><div class="dots">${L.length<2?"":L.map((_,j)=>`<i class="${j===i?"on":""}"></i>`).join("")}</div></div><div class="wb">${b}</div>${f?`<div class="wf">${esc(f)}</div>`:""}</div>`}
function lagTag(v,mode,now){   // 배당이 멈췄는데 멀쩡해 보이는 화면을 막는다(발주 전 배당표가 켜진 동안만)
  if((mode!=="live"&&mode!=="money")||!v.lastT||!v.post||v.post<=now)return "";
  const s=now-v.lastT;return s>150?` · <em class="lag">배당 갱신 지연 ${esc(Math.floor(s/60))}분</em>`:""}
function panel(v,slot,now){
  const kind=kindOf(slot);
  const name=kind==="c"?"경륜":"지방경마";const mode=modeOf(v,now);const R=S[slot+"R"];const fl=flashOn(v,slot,now);
  const wb=(mode==="none"||mode==="wait")&&!fl?waitBox(slot,kind,now):"";
  if(S.only&&slot!==S.only){const f=S.side||{},k=S.only,b=waitBox(slot,k,now);
    const rp=(S[slot+"W"]||[])[pageNo(slot,now)];
    if(rp&&rp.type==="rv")return `<div class="p"><div class="ph"><span class="tag ${k}">${KN[k]}</span><div class="vn"><b>${esc(rp.venue)} ${esc(rp.no)}R</b><span>끝난 경주</span></div></div>${b}</div>`;
    if(!f.venue)return `<div class="p"><div class="ph"><span class="tag ${k}">${KN[k]}</span><div class="vn"><b>${esc(f.title||"예상평")}</b></div></div>${b||'<div class="wait"><span>예상평을 준비하고 있습니다</span></div>'}</div>`;
    return `<div class="p"><div class="ph"><span class="tag ${k}">${KN[k]}</span><div class="vn"><b>${esc(f.venue)} ${esc(f.no)}R</b><span>발주 ${esc(f.postTime)}${f.n?" · "+esc(f.n)+(k==="c"?"차":"두"):""}${f.cond?" · "+esc(f.cond):""}</span></div></div>${b}</div>`}
  if(mode==="none"&&!fl&&wb){const had=(S.venues||[]).some(x=>x.kind===kind);
    return `<div class="p"><div class="ph"><span class="tag ${kind}">${name}</span><div class="vn"><span style="font-size:20px">${had?"오늘 경주가 모두 끝났습니다":kind==="c"&&!S.cycleNone?"경륜 일정을 확인하고 있습니다":"오늘은 "+name+" 일정이 없습니다"}</span></div></div>${wb}${R&&R.last?prevLine(R.last,R):""}</div>`}
  if(mode==="none"&&!fl){const hb=hlBoard(9);return `<div class="p"><div class="ph"><span class="tag ${kind}">${name}</span><div class="vn"><span style="font-size:20px">${S.solo&&slot==="c"?"다음 경주를 기다리고 있습니다":"오늘 남은 경주가 없습니다"}</span></div></div>${hb||'<div class="wait"><span>오늘 남은 경주가 없습니다</span></div>'}${R&&R.last?prevLine(R.last,R):""}</div>`}
  if(mode==="none")return `<div class="p"><div class="ph"><span class="tag ${kind}">${name}</span></div>${flashCard(fl,name,R)}</div>`;
  const field=v.n?(v.n+(kind==="c"?"차":"두")):"";
  const head=`<div class="ph"><span class="tag ${kind}">${name}</span><div class="vn"><b>${esc(v.venue)} ${esc(v.no||"")}R</b><span>발주 ${esc(v.postTime||"")}${field?" · "+field:""}${v.cond?" · "+esc(v.cond):""}${lagTag(v,mode,now)}</span></div><div class="cdw"><span class="cdl"></span><span class="cd" data-post="${esc(v.post)}" data-mode="${mode}"></span></div></div>`;
  if(fl)return `<div class="p">${head}${flashCard(fl,name,R)}</div>`;
  const pv=(R&&R.last&&!(mode==="result"&&R.last.rk===v.rk))?prevLine(R.last,R):"";
  if(mode==="wait"&&wb)return `<div class="p">${head}${wb}${pv}</div>`;
  if(mode==="wait")return `<div class="p">${head}<div class="wait"><span>발주 10분 전부터 배당표가 켜집니다</span><b class="cdw2" data-post="${esc(v.post)}"></b></div>${pv}</div>`;
  return `<div class="p">${head}<div class="body"><div class="mx">${lateLabel(v,mode)}${matrix(v,mode,!!pv)}</div>${side(v,mode)}</div>${pv}${bottom(v,mode)}</div>`;
}
function opening(now){
  const ps=[S.c,S.h].filter(v=>v&&v.post&&v.post>now).sort((a,b)=>a.post-b.post);const nx=ps[0];
  const vs=S.venues||[];const col=k=>vs.filter(v=>v.kind===k).map(v=>`<div class="vr${v.end<now?" done":""}"><b>${esc(v.name)}</b><span>${esc(v.first)}~${esc(v.last)} · ${esc(v.n)}R</span></div>`).join("")||`<div class="vr"><span>${k==="c"?"아직 들어온 일정이 없습니다 · 들어오면 자동으로 나옵니다":"개최 없음"}</span></div>`;
  const d=new Date(now*1000),yp=(S.cW||[]).concat(S.hW||[]).find(p=>p.type==="yp");   // 다음 지방경마 경주의 예상평 세 마리
  return `<div class="op"><div class="opm"><div class="opl">${nx?`<span class="a">다음 경주를 기다리고 있습니다</span><span class="b" id="opcd" data-post="${esc(nx.post)}"></span>`:""}<span class="c">${nx?(S.only?"":KN[nx.kind]+" ")+esc(nx.venue)+" "+esc(nx.no)+"경주 · 발주 "+esc(nx.postTime)+(yp&&yp.lead?`<br><i style="font-style:normal;font-size:24px;font-weight:500;color:#ffd23f">${esc(yp.lead)}</i>`:""):(KIND==="c"&&!vs.length?(S.cycleNone?"오늘은 경륜 일정이 없습니다":"경륜 일정을 확인하고 있습니다"):"오늘 남은 경주가 없습니다")}</span></div>
  ${(!nx&&S.hl&&S.hl.top&&S.hl.top.length)?`<div class="opr" style="padding:0">${S.only?`<div class="wp"><div class="wh"><h3>최근 ${esc(S.hl.days)}일 고배당 적중</h3></div>${hlBoard(10,S.only)}</div>`:hlBoard(10)}</div>`:`<div class="opr"><h2>오늘 방송 일정 · ${d.getMonth()+1}월 ${d.getDate()}일</h2><div class="cols"${S.only?` style="grid-template-columns:1fr"`:""}>${(S.only?[S.only]:["c","h"]).map(k=>`<div class="col"><span class="tag ${k}">${KN[k]}</span>${col(k)}</div>`).join("")}</div></div>`}</div>
  ${yp?`<div class="how">${yp.rows.slice(0,3).map(r=>`<div><b>${esc(r.no)}번${r.style?" · "+esc(r.style):""}</b><span>${esc([r.good,r.bad].filter(x=>x).join(" · "))}</span></div>`).join("")}</div>`:""}</div>`;
}
// 전체 대기 화면은 1시간 안에 경주가 없을 때만 — 그 안이면 두 칸에 읽을거리를 띄운다
function idleOf(now,mc,mh,fc,fh){if(!((mc==="wait"||mc==="none")&&(mh==="wait"||mh==="none"))||fc||fh||DEMO)return false;
  const ps=[S.c,S.h].filter(v=>v&&v.post>now).map(v=>v.post-now);
  return !ps.length||Math.min(...ps)>(S.openBefore||3600)||!((S.cW||[]).length||(S.hW||[]).length)}
function render(){
  if(!S)return;const now=nowS();
  document.getElementById("ch").textContent=S.channel||"";
  document.getElementById("ti").textContent="실시간 배당 흐름 · "+(KIND==="h"||S.solo?"일본 지방경마":(KIND==="c"?"일본 경륜":"경륜 × 지방경마"));
  const mc=modeOf(S.c,now),mh=modeOf(S.h,now);
  const fc=flashOn(S.c,"c",now),fh=flashOn(S.h,"h",now);
  const idle=idleOf(now,mc,mh,fc,fh);
  const sig=JSON.stringify([idle,mc,mh,S.now,fc&&fc.rk,fh&&fh.rk,pageNo("c",now),pageNo("h",now),talkNo(S.c,now),talkNo(S.h,now)]);
  if(sig!==SIG){SIG=sig;
    document.getElementById("stage").innerHTML=idle?opening(now):`<div class="main">${KIND==="c"?panel(S.h,"h",now)+panel(S.c,"c",now):panel(S.c,"c",now)+panel(S.h,"h",now)}</div>`;
    // 추천이 4장을 넘으면 마지막 장이 잘렸다 — 줄 너비에 들어올 때까지 글자를 줄인다(2026-12-25)
    document.querySelectorAll(".tk").forEach(e=>{let z=1;while(e.scrollWidth>e.clientWidth&&z>0.5){z-=0.05;e.style.setProperty("--z",z);e.style.gap=(8*z)+"px"}});
  const nx=[];if(S.c&&S.c.next)nx.push((S.only?"":S.solo?"지방경마 ":"경륜 ")+S.c.next);if(S.h&&S.h.next)nx.push((S.only?"":"지방경마 ")+S.h.next);
    document.getElementById("nx").textContent=idle?"":(nx.length?"다음: "+nx.join(" · "):"");}
  // 시간표 띠(대표 2026-12-09) — 다음 경주 · 판 읽기 · 축은 회원 카톡이 나간 뒤에만
  const tt=(S.tt||[]).map(t=>`<span><b>${esc(t.hm)}</b>${S.only?"":KN[t.kind]+" "}${esc(t.name)}${t.sent&&t.axis?` · <i>중심 ${esc(t.axis)}</i>`:""}${t.pan?" · "+esc(t.pan):""}</span>`).join("");
  document.getElementById("tt").innerHTML=idle?"":(tt||(document.getElementById("nx").textContent?`<span>${esc(document.getElementById("nx").textContent)}</span>`:""));
  const W=S.hl&&S.hl.week;
  document.getElementById("wk").innerHTML=W?"최근 7일 발주 전 주목 적중 · "+(S.only?[S.only]:["c","h"]).map(k=>`${S.only?"":KN[k]+" "}<b>${esc(W[k][0])}/${esc(W[k][1])}</b> (본전 이상 ${esc(W[k][2])})`).join(" · "):"";
  tick();
}
function tick(){
  document.getElementById("off").style.display=Date.now()-OK>25000?"flex":"none";
  const now=nowS();
  document.getElementById("clock").textContent=new Date(now*1000).toLocaleTimeString("ko-KR",{hour12:false});
  document.querySelectorAll(".cd").forEach(e=>{const p=+e.dataset.post,m=e.dataset.mode,l=e.parentNode.querySelector(".cdl");
    if(m==="result"){e.className="cd off";e.textContent="확정";l.textContent="결과";return}
    const s=p-now;if(s>0){e.className="cd"+(m==="money"?" m":"");e.textContent=mmss(s);l.textContent="발주까지"}else{e.className="cd off";e.textContent="발주 후";l.textContent=""}});
  document.querySelectorAll(".cdw2,#opcd").forEach(e=>{const p=+e.dataset.post;e.textContent=p?mmss(p-now):""});
  if(!S)return;const mc=modeOf(S.c,now),mh=modeOf(S.h,now),fc=flashOn(S.c,"c",now),fh=flashOn(S.h,"h",now);
  if(JSON.stringify([idleOf(now,mc,mh,fc,fh),mc,mh,S.now,fc&&fc.rk,fh&&fh.rk,pageNo("c",now),pageNo("h",now),talkNo(S.c,now),talkNo(S.h,now)])!==SIG)render();
}
async function load(){
  try{const r=await fetch("/api/state"+qs,{cache:"no-store"});if(!r.ok)throw 0;S=await r.json();T0=Date.now();OK=T0;render()}catch(e){}
}
load();setInterval(load,5000);setInterval(tick,1000);
}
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
        if u.path in ("/", "/cycle", "/cycle/"):
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if u.path == "/api/state":
            try:
                return self._send(200, json.dumps(state(parse_qs(u.query)), ensure_ascii=False),
                                  "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)[:200]}), "application/json")
        m = re.fullmatch(r"/proof/(\d{4}_\d{2}_\d{2})/([^/\\]+)\.png", u.path)
        if m:
            from urllib.parse import unquote
            name = unquote(m.group(2))
            fp = os.path.join(PROOF_DIR, m.group(1), name + ".png")
            if ".." not in name and os.path.isfile(fp):
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), "image/png")
            return self._send(404, "not found", "text/plain")
        if u.path == "/api/stat":
            return self._send(200, json.dumps(STAT, ensure_ascii=False), "application/json; charset=utf-8")
        self._send(404, "not found", "text/plain")


def main():
    print("[방송화면] http://127.0.0.1:%d  (/ 지방경마 · /cycle 경륜 · 배당판 형식 · 공식 배당만)" % PORT)
    if os.environ.get("LIVE_BOARD_PROOF", "1") != "0":
        threading.Thread(target=_proof_loop, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()


if __name__ == "__main__":
    main()
