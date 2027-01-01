# -*- coding: utf-8 -*-
"""유튜브 라이브 채팅 참여 (2026-12-27 대표 「잘 만들어서 진행해봐」)

  ① 한 마리 고르기  화면에 나온 경주의 번호를 시청자가 채팅에 하나 적는다 → 발주 1분 전 마감 → 결과 확정 뒤 맞힌 사람 수를 알린다
  ② 배당 변화 알림  발주 3분~1분 전, 단승이 크게 내려간 말 하나를 채팅에 적는다(경주당 한 번)

  실행  python -u tools/youtube/live_chat.py             계속 돈다 · 기본은 연습(채팅에 올리지 않고 기록만)
        python tools/youtube/live_chat.py --login        유튜브 계정 연결(처음 한 번 · 공식 로그인 화면)
        python tools/youtube/live_chat.py --check        연결된 채널과 지금 방송을 확인만 한다
        --kind c 면 경륜 방송용(기본 h = 일본 지방경마 + 한국경마 · OBS 장면을 보고 바꾼다)
  켜기  <BASE>/youtube_out/live_chat/on.txt 가 있으면 실제로 올린다. 지우면 그 즉시 멈춘다.

  🔒 원칙
   ① 유튜브 공식 API 만 쓴다. 열쇠 파일은 저장소 밖(~/.racing_live_chat)에 둔다 — 화면·로그에 찍지 않는다
   ② 배당·경주는 방송 화면(live_board)과 같은 함수로 읽는다 = 공식 배당만 · 화면에 나온 경주와 늘 같다
      한국경마는 8016 화면이 지금 보여 주는 값을 그대로 받는다. 발주 전 공식 배당이 없으므로 배당 숫자는 적지 않는다(단승도 거의 안 들어와 복승 움직임만)
   ③ 취소가 의심되거나 공식 배당이 멈춘 경주에는 아무것도 올리지 않는다
      OBS 장면이 「본방송」이면 지방경마, 「한국경마」면 한국경마 새 글만 올린다. 다른 장면이면 새 글이 없다(장면 이름을 바꾸면 SCENE 도 바꾼다)
   ④ 금칙어가 하나라도 있으면 그 글을 올리지 않는다(banned) · 회원 추천은 쓰지 않는다
   ⑤ 시청자 이름은 저장하지 않는다. 하루짜리 소금을 친 표식만 두고 7일 뒤 지운다
   ⑥ 같은 글을 두 번 올리지 않는다 — 보내기 **전에** 보냈다고 적는다(못 보낸 글은 그냥 빠진다)
"""
import base64
import datetime
import glob
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import socket
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_board as LB  # noqa: E402

OUT = os.path.join(LB.BASE, "youtube_out", "live_chat")
ON_FILE = os.path.join(OUT, "on.txt")
SCREEN_FILE = os.path.join(OUT, "screen.json")        # 방송 화면(live_board)이 아래 줄에 띄운다
def _key_dir(home=None, exe=None):
    """열쇠 폴더. PC 를 켤 때 윈도우(SYSTEM)가 대신 띄우면 홈 폴더가 다르다 — 그때는 파이썬이 깔린 사용자 폴더(C:\\Users\\이름\\AppData\\…)에서 찾는다."""
    first = os.path.join(home or os.path.expanduser("~"), ".racing_live_chat")
    head, cut, _ = (exe or sys.executable or "").replace("\\", "/").partition("/AppData/")
    other = os.path.join(head, ".racing_live_chat")
    return other if cut and not os.path.isdir(first) and os.path.isdir(other) else first


KEY_DIR = os.environ.get("LIVE_CHAT_KEYS") or _key_dir()
CLIENT_FILE, TOKEN_FILE = os.path.join(KEY_DIR, "client.json"), os.path.join(KEY_DIR, "token.json")
API = "https://www.googleapis.com/youtube/v3/"
SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"

CLOSE_BEFORE = 60        # 발주 이 초 전에 참여 마감
MIN_PLAY = 120           # 마감까지 이보다 짧게 남았으면 그 경주는 고르기를 열지 않는다
TICK_FRESH = 180         # 공식 배당이 이 초 안에 들어온 경주만
RESULT_WAIT = 3 * 3600   # 이 시간이 지나도 결과가 없으면(취소 등) 조용히 끝낸다
# 배당 변화 문턱 — 12/21~26 지방경마 288경주 소급: 75경주(26%)에서 한 번. 그중 15번은 마감 때 절반 넘게 되돌아갔다
DROP_MIN, DROP_MAX_ODDS, DROP_FROM, DROP_TO = 0.35, 30.0, 180, 60
DROP_BASE = (240, 420)   # 비교하는 옛 값 = 4~7분 전 공식 틱
KOREA_STATE = "http://127.0.0.1:%s/api/state" % os.environ.get("KOREA_BOARD_PORT", "8016")
KOREA_REF_MAX = 8        # 한국 배당판이 이 분보다 오래전 값과 비교한 것이면 알리지 않는다

# 유튜브 하루 한도 10,000 (읽기 5 · 쓰기 20 · 방송 찾기 1, 태평양시 자정에 새로 시작)
COST = {"read": 5, "write": 20, "find": 1}
SOFT, READ_STOP, WRITE_STOP = 6000, 8500, 9500
MAX_LEN = 200
BANNED = LB.BANNED + ["추천", "적중", "베팅하", "구매", "토토", "당첨금"]
STAT = {}
W = {"h": {"one": "한 마리 고르기", "who": "말", "sub": "마"}, "c": {"one": "한 명 고르기", "who": "선수", "sub": "선수"}}
W["k"] = W["h"]


def hit(k, n=1):
    STAT[k] = STAT.get(k, 0) + n


def log(*a):
    print(time.strftime("[%m-%d %H:%M:%S]"), *a, flush=True)


def save_json(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    for i in range(8):                                   # 윈도우는 다른 프로그램이 읽는 순간 바꿔 쓰기를 거부한다(12/27 16:57 실측)
        try:
            return os.replace(tmp, p)
        except PermissionError:
            if i == 7:
                raise
            hit("save_retry")
            time.sleep(0.1)


# ───────── 글 (순수 함수) ─────────
def safe(t):
    """금칙어가 있거나 너무 길면 None — 그 글은 올리지 않는다."""
    low = (t or "").lower()
    if not t or len(t) > MAX_LEN or any(w in low for w in BANNED):
        hit("banned")
        return None
    return t


def open_text(kind, name, post):
    w = W[kind]
    return safe("🙋 %s · %s (발주 %s) · 3착 안에 들 것 같은 %s 번호 하나만 채팅에 적어 주세요. 예) 5 · 발주 1분 전 마감 · 상품 없는 놀이입니다"
                % (w["one"], name, time.strftime("%H:%M", time.localtime(post)), w["who"]))


def drop_text(name, d):
    return safe("📉 배당 변화 · %s · %s번 단승 %.1f배 → %.1f배 (약 %d분 사이, 공식 배당) · 돈이 몰렸다는 뜻이고 들어온다는 뜻은 아닙니다"
                % (name, d["no"], d["old"], d["new"], d["min"]))


def move_text(name, m, ref):
    """한국경마 — 방송 화면 아래 줄과 같은 말. 배당 숫자는 적지 않는다."""
    return safe("📉 배당 변화 · %s · %s번이 들어간 주요 복승 %d개 중 %d개가 약 %d분 사이 10%% 넘게 내려갔습니다 · 돈이 몰렸다는 뜻이고 들어온다는 뜻은 아닙니다"
                % (name, m["h"], m["of"], m["n"], ref))


def score(picks, order):
    nos = [p[0] for p in picks.values()]
    return {"n": len(nos), "in3": sum(1 for x in nos if x in order), "win": sum(1 for x in nos if x == order[0])}


def result_text(kind, name, order, s):
    head = "🏁 %s · %s 결과 %s · " % (W[kind]["one"], name, "-".join(map(str, order)))
    if s["in3"]:
        t = "%d명 중 %d명이 3착 안을 골랐습니다" % (s["n"], s["in3"]) + (" (1착을 고른 분 %d명)" % s["win"] if s["win"] else "")
    else:
        t = "참여 %d명, 이번에는 3착 안을 고른 분이 없었습니다" % s["n"]
    return safe(head + t + " · 함께해 주셔서 고맙습니다")


_PICK = re.compile(r"^(\d{1,2})(?:번(?:\s.*)?|\s*[!.~^ㅎㅋ]*)$", re.S)


def parse_pick(text, n):
    """「5」 「5번」 「⑤」 「5번 갑니다」 → 5. 번호가 둘이거나 없는 번호면 None."""
    t = unicodedata.normalize("NFKC", str(text or "")).strip()
    m = _PICK.match(t)
    if not m or len(re.findall(r"\d+", t)) != 1:
        return None
    x = int(m.group(1))
    return x if 1 <= x <= n else None


def find_drop(snaps, post, now):
    """발주 3분~1분 전, 4~7분 전보다 단승이 가장 크게 내려간 말 하나(공식 틱만). 바로 앞 틱에서도 내려가고 있어야 한다."""
    S = [(s["t"], s["win"]) for s in snaps or [] if s.get("src") in LB.SRC_ALLOW and s.get("win") and (s.get("t") or 0) <= now]
    if not S or not DROP_TO <= post - now <= DROP_FROM or now - S[-1][0] > 60:
        return None
    t, w = S[-1]
    old = [s for s in S if DROP_BASE[0] <= t - s[0] <= DROP_BASE[1]]
    prev = [s for s in S if s[0] <= t - 20]
    if not old or not prev:
        return None
    t0, b = old[-1]
    ok = lambda x: isinstance(x, (int, float)) and x > 0
    best = None
    for k, v in w.items():
        o, p = b.get(k), prev[-1][1].get(k)
        if ok(v) and ok(o) and ok(p) and v <= DROP_MAX_ODDS and (o - v) / o >= DROP_MIN and (o - p) / o >= DROP_MIN * 0.6:
            if best is None or (o - v) / o > best["r"]:
                best = {"no": int(k), "old": float(o), "new": float(v), "r": (o - v) / o, "min": max(1, round((t - t0) / 60))}
    return best


def kind_of_title(title):
    """방송 제목 → 어느 종목 방송인가. 지방경마·한국경마는 한 방송이라 어느 글을 올릴지는 OBS 장면이 정한다."""
    t = title or ""
    if "경륜" in re.sub(r"경륜\s*[·・,/&]\s*경마", "", t) and "경마" not in re.sub(r"경륜\s*[·・,/&]\s*경마", "", t):
        return "c"
    if re.search(r"한국|서울|부산|부경|제주|영천", t) and not re.search(r"일본|지방", t):
        return "k"
    return "h"


SCENE = {"h": "본방송", "c": "경륜", "k": "한국경마"}      # OBS 장면 이름에 이 말이 있을 때만 새 글을 올린다
OBS_LOGS = os.path.join(os.environ.get("APPDATA") or "", "obs-studio", "logs")
_SCENE_LINE = re.compile(r"witched to scene '(.*)'\s*$", re.M)
_SCENE = {"key": None, "name": None}


def scene():
    """지금 방송에 나가는 OBS 장면 이름. 줄에 날짜가 없으니 최신 기록 파일의 맨 마지막 전환 줄을 쓴다. 모르면 None(= 올리지 않는다)."""
    try:
        p = max(glob.glob(os.path.join(OBS_LOGS, "*.txt")), key=os.path.getmtime)
        key = (p, os.path.getmtime(p), os.path.getsize(p))
        if key != _SCENE["key"]:
            with io.open(p, encoding="utf-8", errors="replace") as f:
                L = _SCENE_LINE.findall(f.read())
            _SCENE.update(key=key, name=L[-1] if L else None)
        return _SCENE["name"]
    except (OSError, ValueError):
        hit("scene_fail")
        return None


def on_air(kind):
    return SCENE[kind] in (scene() or "")


# ───────── 유튜브 ─────────
class ApiError(Exception):
    def __init__(self, code, reason):
        Exception.__init__(self, "%s %s" % (code, reason))
        self.code, self.reason = code, reason


def _http(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            er = json.loads(e.read().decode("utf-8")).get("error")
            reason = ((er.get("errors") or [{}])[0].get("reason") or er.get("status")) if isinstance(er, dict) else er
        except Exception:
            reason = ""
        raise ApiError(e.code, reason or "")


KINDS = {"h": ("h", "k"), "c": ("c",)}      # 한 프로그램이 맡는 종목(앞엣것 먼저)


class YouTube:
    def __init__(self, kind):
        self.kind, self.tok, self.chat, self.page = kind, None, None, None
        self.next_find = self.stop_until = 0
        self.quota_file = os.path.join(OUT, "quota.json")

    # 한도는 태평양시 자정에 돌아온다 — 여름 시간은 무시한다(한 시간 늦게 세는 쪽이라 안전)
    def used(self, add=0):
        day = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 8 * 3600))
        d = LB._read_json(self.quota_file) or {}
        if d.get("day") != day:
            d = {"day": day, "used": 0}
        if add:
            d["used"] += add
            save_json(self.quota_file, d)
        return d["used"]

    def token(self):
        if self.tok and self.tok[1] > time.time() + 60:
            return self.tok[0]
        c, t = _client(), LB._read_json(TOKEN_FILE)
        if not (c and t):
            raise ApiError(0, "notLinked")
        r = _http(c["token_uri"], urllib.parse.urlencode({"client_id": c["client_id"], "client_secret": c.get("client_secret", ""),
                  "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}).encode())
        self.tok = (r["access_token"], time.time() + float(r.get("expires_in", 3000)))
        return self.tok[0]

    def call(self, what, path, params, body=None):
        h = {"Authorization": "Bearer " + self.token(), "Accept": "application/json"}
        if body is not None:
            h["Content-Type"] = "application/json; charset=utf-8"
        self.used(COST[what])
        return _http(API + path + "?" + urllib.parse.urlencode(params), json.dumps(body).encode() if body is not None else None, h)

    def _bad(self, e, where):
        hit("api_fail")
        log("유튜브 오류:", where, str(e)[:120])
        r = getattr(e, "reason", "")
        if r in ("quotaExceeded", "dailyLimitExceeded"):
            self.stop_until = time.time() + 3600
        elif r in ("invalid_grant", "notLinked", "unauthorized_client"):
            hit("need_login")
            self.stop_until = time.time() + 600
        elif r in ("liveChatEnded", "liveChatDisabled", "liveChatNotFound", "pageTokenInvalid") or getattr(e, "code", 0) == 404:
            self.chat, self.page, self.next_find = None, None, time.time() + 60

    def ready(self):
        """지금 켜져 있는 내 방송 중 이 종목 방송의 채팅방을 잡는다."""
        now = time.time()
        if now < self.stop_until:
            return False
        if now >= self.next_find:
            self.next_find = now + 300
            try:
                r = self.call("find", "liveBroadcasts", {"part": "snippet", "broadcastStatus": "active", "broadcastType": "all", "maxResults": 10})
                L = [(kind_of_title(i["snippet"].get("title")), i["snippet"]["liveChatId"]) for i in r.get("items") or [] if i["snippet"].get("liveChatId")]
                c = next((cid for k in KINDS[self.kind] for kk, cid in L if kk == k), None)
                if c != self.chat:
                    self.chat, self.page = c, None
                    log("채팅방", "연결됨" if c else "없음(이 종목 방송이 켜져 있지 않습니다)")
            except (ApiError, OSError, ValueError, KeyError) as e:
                self._bad(e, "방송 찾기")
        return bool(self.chat)

    def send(self, text):
        if self.used() + COST["write"] > WRITE_STOP:
            hit("quota_skip")
            return False
        try:
            self.call("write", "liveChat/messages", {"part": "snippet"},
                      {"snippet": {"liveChatId": self.chat, "type": "textMessageEvent", "textMessageDetails": {"messageText": text}}})
            return True
        except (ApiError, OSError, ValueError) as e:
            self._bad(e, "글 올리기")
            return False

    def every(self):
        return 20 if self.used() < SOFT else 45

    def read(self):
        """→ (새 채팅 [(시청자 채널 id, 글, 시각)], 끝까지 읽었나) — 우리 채널이 쓴 글은 뺀다."""
        out, full = [], False
        for _ in range(3):
            if self.used() + COST["read"] > READ_STOP:
                hit("quota_skip")
                break
            p = {"part": "snippet,authorDetails", "liveChatId": self.chat, "maxResults": 2000}
            if self.page:
                p["pageToken"] = self.page
            try:
                r = self.call("read", "liveChat/messages", p)
            except (ApiError, OSError, ValueError) as e:
                self._bad(e, "채팅 읽기")
                break
            self.page = r.get("nextPageToken") or self.page
            items = r.get("items") or []
            for i in items:
                s, a = i.get("snippet") or {}, i.get("authorDetails") or {}
                if s.get("type") == "textMessageEvent" and a.get("channelId") and not a.get("isChatOwner"):
                    out.append((a["channelId"], s.get("displayMessage") or "", _iso(s.get("publishedAt"))))
            if len(items) < 200:
                full = True
                break
        return out, full

    def room(self):
        """고르기 한 번(읽기 40번쯤)을 끝까지 셀 한도가 남았나 — 모자라면 아예 열지 않는다."""
        return self.used() + 250 < READ_STOP


def _iso(s):
    try:
        return datetime.datetime.strptime(re.sub(r"\.\d+", "", s).replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except (TypeError, ValueError):
        return 0.0


class Practice:
    """연습 — 유튜브에 연결하지 않는다. 올렸을 글을 기록만 한다."""
    def ready(self):
        return True

    def send(self, text):
        return True

    def every(self):
        return 60

    def read(self):
        return [], True

    def room(self):
        return True


# ───────── 진행 ─────────
class Game:
    def __init__(self, kind, yt, live):
        self.kind, self.yt, self.live = kind, yt, live
        self.day, self.D, self.next_read, self.moved = None, None, 0, None

    def path(self, ymd):
        return os.path.join(OUT, "%s%s_%s.json" % ("" if self.live else "practice_", ymd, self.kind))

    def load(self, ymd):
        if self.day != ymd:
            self.day = ymd
            self.D = LB._read_json(self.path(ymd)) or {"salt": secrets.token_hex(16), "games": {}, "sent": []}
            for f in glob.glob(os.path.join(OUT, "*_[ch].json")):
                if time.time() - os.path.getmtime(f) > 7 * 86400:
                    os.remove(f)

    def save(self):
        save_json(self.path(self.day), self.D)

    def post(self, what, rk, text, now):
        if not text:
            return False
        self.D["sent"].append({"t": round(now), "what": what, "rk": rk, "text": text})
        self.save()                                   # 보내기 전에 적는다(다시 켜져도 두 번 올리지 않게)
        ok = self.yt.send(text)
        self.D["sent"][-1]["ok"] = ok
        hit(what if ok else what + "_fail")
        log("올림" if ok and self.live else ("연습" if ok else "못 올림"), "|", text)
        self.save()
        return ok

    def view(self, now, ymd):
        cards = LB._schedule()[0]
        card = LB._pick(cards, self.kind, None, ymd)
        return LB._race_view(card, ymd) if card else None

    def view_k(self, now, ymd):
        """8016 한국경마 화면이 지금 보여 주는 경주. 못 받거나, 배당이 아직 없거나 늦거나, 앞 경주 배당이 떠 있으면(wait) 올리지 않는다."""
        try:
            with urllib.request.urlopen(KOREA_STATE, timeout=5) as r:
                d = json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError):
            hit("korea_fail")
            return None
        c = d.get("cur")
        if not c or not c.get("post") or d.get("ymd") != ymd:
            return None
        o = c.get("odds") or {}
        bad = not o.get("top") or o.get("wait") or o.get("stale")
        S = [s for s in self.snaps(c["rk"], ymd) or [] if s.get("quinella") and (s.get("t") or 0) <= now]
        nos = [int(x) for k in (S[-1]["quinella"] if S else {}) for x in re.findall(r"\d+", str(k))]
        return {"rk": c["rk"], "venue": c["venue"], "no": c["rno"], "post": c["post"], "n": max(nos or [0]), "lastT": None if bad else o.get("t"),
                "result": c.get("result"), "move": None if bad else o.get("move"), "ref": o.get("refMin")}

    def find_move(self, v):
        """한국경마 — 주요 복승의 절반 넘게 10%+ 내려간 말. 다음 배당에서도 같은 말이어야 한다(한 번 튄 값은 뺀다)."""
        m, was = v.get("move"), self.moved
        if not m or not v.get("ref") or v["ref"] > KOREA_REF_MAX:
            self.moved = None
            return None
        if was and was[:2] == (v["rk"], m["h"]):
            return m if v["lastT"] > was[2] else None
        self.moved = (v["rk"], m["h"], v["lastT"])
        return None

    def snaps(self, rk, ymd):
        return (LB._read_json(os.path.join(LB.ODDS_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))) or {}).get("snapshots")

    def order(self, rk, ymd, post):
        p = os.path.join(LB.RES_DIR, "%s_%s.json" % (ymd, rk.replace(" ", "_")))
        if not os.path.exists(p) or os.path.getmtime(p) < post:      # 발주 전에 생긴 결과 파일은 다른 날 것이다
            return None
        r = (LB._read_json(p) or {}).get("result") or {}
        try:
            return [int(r[k]) for k in ("1st", "2nd", "3rd")]
        except (KeyError, TypeError, ValueError):
            return None

    def step(self, now):
        ymd = time.strftime("%Y_%m_%d", time.localtime(now))
        self.load(ymd)
        if not self.yt.ready():
            return
        G = self.D["games"]
        for k in KINDS[self.kind]:
            if k == self.kind:
                self.race(k, self.view(now, ymd), now, ymd)
            elif on_air(k):
                self.race(k, self.view_k(now, ymd), now, ymd)
        self.collect(now)
        for rk, g in G.items():
            if g["done"] or now < g["post"] or (not g.get("shut") and now < g["post"] + 300):
                continue
            o = self.order(rk, ymd, g["post"])
            if o or now - g["post"] > RESULT_WAIT:
                g["done"] = True
                if o and g["picks"] and g.get("shut") and not g.get("bad"):
                    g["score"], g["order"], g["resAt"] = score(g["picks"], o), o, now
                    self.post("result", rk, result_text(g.get("kind", self.kind), g["name"], o, g["score"]), now)
                self.save()
        if self.live:
            self.screen(now)

    def race(self, kind, v, now, ymd):
        """지금 화면에 나온 경주 하나 — 고르기를 열고, 배당 변화를 알린다."""
        if not v:
            return
        G, left, rk = self.D["games"], v["post"] - now, v["rk"]
        name = "%s %sR" % (v["venue"], v["no"])
        good = (0 < left <= LB.ACTIVE_BEFORE and not v.get("cancel") and not v.get("result") and (v.get("n") or 0) >= 5
                and v.get("lastT") and now - v["lastT"] <= TICK_FRESH)
        if good and not on_air(kind):             # 다른 화면이 나가는 중 — 새 글은 없다. 이미 연 고르기의 결과만 알린다
            good = False
            hit("scene_off")
        g = G.get(rk)
        if good and g is None and left >= CLOSE_BEFORE + MIN_PLAY and self.yt.room():
            g = G[rk] = {"kind": kind, "name": name, "n": v["n"], "post": v["post"], "at": now, "picks": {}, "done": False}
            if not self.post("open", rk, open_text(kind, name, v["post"]), now):
                g["done"] = True                  # 안내가 안 나갔으면 고르기도 없다
                self.save()
        elif g and not g["done"] and now < g["post"] - CLOSE_BEFORE:
            g["post"] = v["post"]                 # 발주가 늦춰지면 마감도 따라간다
        if good and kind != "c" and DROP_TO <= left <= DROP_FROM and not any(s["what"] == "drop" and s["rk"] == rk for s in self.D["sent"]):
            if kind == "k":
                m = self.find_move(v)
                t = move_text(name, m, v["ref"]) if m else None
            else:
                d = find_drop(self.snaps(rk, ymd), v["post"], now)
                t = drop_text(name, d) if d else None
            if t:
                self.post("drop", rk, t, now)

    def collect(self, now):
        """열려 있는 고르기의 채팅을 모은다. 마감 뒤 한 번 더 읽어 마지막 글까지 넣는다(시각은 유튜브가 적은 것)."""
        live = [g for g in self.D["games"].values() if not g["done"] and not g.get("shut")]
        if not live or now < self.next_read:
            return
        self.next_read = now + self.yt.every()
        msgs, full = self.yt.read()
        for uid, text, t in msgs:
            at = [g for g in live if g["at"] <= t < g["post"] - CLOSE_BEFORE]
            if not at:
                continue
            g = max(at, key=lambda g: g["at"])        # 화면을 바꿔 두 경주가 함께 열려 있으면 나중에 연 경주의 번호로 센다
            x = parse_pick(text, g["n"])
            if x:
                u = hashlib.sha256((self.D["salt"] + uid).encode()).hexdigest()[:16]
                if t >= g["picks"].get(u, [0, 0])[1]:
                    g["picks"][u] = [x, t]            # 마감 전까지 바꿀 수 있다 — 마지막 번호만 센다
        for g in live:
            end = g["post"] - CLOSE_BEFORE
            if now >= end + 5 and (full or now > end + 300):
                g["shut"], g["bad"] = True, not full      # 끝까지 못 읽었으면 인원을 말하지 않는다
                if not full:
                    hit("count_bad")
                hit("players", len(g["picks"]))
        self.save()

    def screen(self, now):
        items = []
        for rk, g in self.D["games"].items():
            if g.get("kind", self.kind) != self.kind:      # 한국경마 참여 현황은 8014 화면에 띄우지 않는다
                continue
            if not g["done"] and now < g["post"]:
                c = {}
                for x, _t in g["picks"].values():
                    c[x] = c.get(x, 0) + 1
                top = " · ".join("%d번 %d명" % e for e in sorted(c.items(), key=lambda e: (-e[1], e[0]))[:3])
                shut = now >= g["post"] - CLOSE_BEFORE
                t = ("참여 %d명 · %s" % (len(g["picks"]), top) if top else ("" if shut else "3착 안에 들 것 같은 번호 하나를 채팅에 적어 주세요"))
                if t:
                    items.append({"rk": rk, "k": W[self.kind]["one"] + (" 마감" if shut else ""), "t": t, "until": g["post"]})
            elif g.get("score") and now - g["resAt"] < 300:
                s = g["score"]
                items.append({"rk": None, "k": W[self.kind]["one"] + " 결과", "until": g["resAt"] + 300,
                              "t": "%s %s · %d명 중 %d명이 3착 안" % (g["name"], "-".join(map(str, g["order"])), s["n"], s["in3"])})
        try:
            save_json(SCREEN_FILE, {"t": now, "kind": self.kind, "items": items, "stat": STAT})
        except PermissionError:                          # 화면 표시만 다음 차례로 늦어진다 — 채팅 글은 멈추지 않는다
            hit("screen_busy")


# ───────── 계정 연결 ─────────
def _client():
    d = LB._read_json(CLIENT_FILE) or {}
    return d.get("installed")


def login():
    """구글 공식 로그인 창을 띄우고(이 PC 안에서만 받는 주소) 허락을 받아 열쇠를 저장한다."""
    import webbrowser
    from http.server import BaseHTTPRequestHandler, HTTPServer
    os.makedirs(KEY_DIR, exist_ok=True)
    if not _client():
        L = sorted(glob.glob(os.path.join(os.path.expanduser("~"), "Downloads", "client_secret*.json")), key=os.path.getmtime)
        if not L:
            return log("받은 파일이 없습니다 — 구글 화면에서 내려받은 client_secret 파일이 「다운로드」 폴더에 있어야 합니다")
        shutil.move(L[-1], CLIENT_FILE)
    c = _client()
    if not c:
        return log("파일 종류가 다릅니다 — 구글 화면에서 「데스크톱 앱」으로 만든 파일이 필요합니다")
    got, state = {}, secrets.token_urlsafe(24)
    ver = secrets.token_urlsafe(64)

    class R(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            q = {k: x[0] for k, x in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            if q.get("state") == state:
                got.update(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(("연결됐습니다. 이 창은 닫으셔도 됩니다." if got.get("code") else "연결되지 않았습니다.").encode("utf-8"))

    srv = HTTPServer(("127.0.0.1", 0), R)
    srv.timeout = 5
    back = "http://127.0.0.1:%d" % srv.server_port
    url = c["auth_uri"] + "?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": back, "response_type": "code", "scope": SCOPE, "state": state,
        "access_type": "offline", "prompt": "consent select_account", "code_challenge_method": "S256",
        "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b"=").decode()})
    log("구글 로그인 창을 엽니다. 10분 안에 허락해 주세요.")
    webbrowser.open(url)
    end = time.time() + 600
    while not got and time.time() < end:
        srv.handle_request()
    srv.server_close()
    if not got.get("code"):
        return log("허락을 받지 못했습니다:", got.get("error") or "시간 초과")
    r = _http(c["token_uri"], urllib.parse.urlencode({"client_id": c["client_id"], "client_secret": c.get("client_secret", ""), "code": got["code"],
              "code_verifier": ver, "grant_type": "authorization_code", "redirect_uri": back}).encode())
    if not r.get("refresh_token"):
        return log("열쇠를 받지 못했습니다. 다시 해 주세요.")
    save_json(TOKEN_FILE, {"refresh_token": r["refresh_token"]})
    check("h")


def check(kind):
    y = YouTube(kind)
    try:
        r = y.call("find", "channels", {"part": "snippet", "mine": "true"})
        log("연결된 채널:", ", ".join(i["snippet"]["title"] for i in r.get("items") or []) or "없음")
        r = y.call("find", "liveBroadcasts", {"part": "snippet", "broadcastStatus": "active", "broadcastType": "all"})
        for i in r.get("items") or []:
            s = i["snippet"]
            log("켜진 방송:", s.get("title"), "· 종류", kind_of_title(s.get("title")), "· 채팅", "있음" if s.get("liveChatId") else "없음")
        if not r.get("items"):
            log("켜진 방송이 없습니다")
    except (ApiError, OSError, ValueError) as e:
        log("확인 실패:", str(e)[:160])


def main(argv):
    kind = "c" if "--kind" in argv and argv[argv.index("--kind") + 1:][:1] == ["c"] else "h"
    if "--login" in argv:
        return login()
    if "--check" in argv:
        return check(kind)
    # 두 개가 같이 돌면 글이 두 번 올라간다 — 포트 하나를 잡아 막는다
    lock = socket.socket()
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        lock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        lock.bind(("127.0.0.1", 8017 if kind == "h" else 8018))
    except OSError:
        return log("이미 돌고 있습니다")
    g, was = None, None
    while True:
        live = os.path.exists(ON_FILE)
        if live != was:
            was, g = live, Game(kind, YouTube(kind) if live else Practice(), live)
            log("채팅 올리기 켜짐" if live else "연습 중 — 채팅에 올리지 않습니다")
        try:
            g.step(time.time())
        except Exception as e:
            hit("step_fail")
            log("오류:", type(e).__name__, str(e)[:160])
        time.sleep(5)


if __name__ == "__main__":
    main(sys.argv[1:])
