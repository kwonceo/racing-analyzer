# -*- coding: utf-8 -*-
"""라이브 채팅 참여(tools/youtube/live_chat.py) — 실제 함수를 가짜 유튜브·가짜 시각으로 끝까지 돌려 본다(원칙 12).
번호 읽기 · 마감 시각 · 취소 의심이면 침묵 · 두 번 올리지 않기 · 못 센 경주는 인원을 말하지 않기 · 금칙어.
사용: python tests/run_live_chat.py"""
import json
import os
import sys
import tempfile
import time

BASE = tempfile.mkdtemp(prefix="chat_")
os.environ["LIVE_BOARD_BASE"] = BASE                     # 실데이터·실제 채팅을 건드리지 않는다
os.environ["LIVE_CHAT_KEYS"] = os.path.join(BASE, "keys")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "youtube"))
import live_chat as LC  # noqa: E402

LB = LC.LB
LC.KOREA_STATE = "file:///nonexistent-korea-state"      # 진짜 8016 에 묻지 않는다 · 닫힌 포트는 윈도우에서 매번 2초가 걸려 쓰지 않는다
BAD = []


def ok(name, cond):
    print(("✅ " if cond else "🔴 ") + name)
    if not cond:
        BAD.append(name)


ok("번호 읽기", [LC.parse_pick(t, 10) for t in ("5", " 5번 ", "５", "⑤", "5번 갑니다", "7!", "10")] == [5, 5, 5, 5, 5, 7, 10])
ok("번호가 아닌 글은 세지 않는다", not any(LC.parse_pick(t, 10) for t in ("5 7", "3-5", "5번 7번", "11", "0", "5배", "안녕하세요", "2등은 5", "", "5번 10배")))
ok("방송 종류", [LC.kind_of_title(t) for t in ("[LIVE] 12/28 카나자와 경마 배당 흐름 | AI 관찰", "[LIVE] 고쿠라 경륜 배당 흐름", "서울 경마 배당", "AI 경륜·경마 관찰소 일본 지방경마")] == ["h", "c", "k", "h"])
T = [LC.open_text("h", "카나자와 10R", 1e9), LC.open_text("c", "이와키타이라 12R", 1e9),
     LC.drop_text("카나자와 10R", {"no": 12, "old": 29.9, "new": 12.3, "min": 5}),
     LC.result_text("h", "카나자와 10R", [10, 12, 11], {"n": 120, "in3": 30, "win": 12}), LC.result_text("h", "사가 1R", [1, 2, 3], {"n": 4, "in3": 0, "win": 0})]
ok("글 다섯 가지가 길이·금칙어를 통과", all(T))
ok("금칙어가 들면 올리지 않는다", LC.safe("5번 추천") is None and LC.safe("회수율 100%") is None and LC.safe("가" * 201) is None)

P = 1800000000.0
LC.OBS_LOGS = os.path.join(BASE, "obs")
os.makedirs(LC.OBS_LOGS)


def obs(*names):
    """OBS 기록 — 켠 직후 줄은 「User」가 없고, 줄마다 시각만 있다(12/27 방송 PC 실물 모양)."""
    with open(os.path.join(LC.OBS_LOGS, "2026-12-26 08-53-32.txt"), "w", encoding="utf-8", newline="") as f:
        f.write("08:53:33.178: Switched to scene '1 시작대기'\r\n" + "".join("10:01:44.420: User switched to scene '%s'\r\n" % n for n in names) + "10:18:12.752: ==== Streaming Start ====\r\n")


ok("OBS 기록이 없으면 새 글을 올리지 않는다", LC.scene() is None and not LC.on_air("h"))
obs()
ok("OBS 를 켠 직후 첫 장면도 읽는다", LC.scene() == "1 시작대기" and not LC.on_air("h"))
obs("2 본방송", "3 한국경마")
ok("마지막 장면이 한국경마면 올리지 않는다", LC.scene() == "3 한국경마" and not LC.on_air("h"))
obs("3 한국경마", "2 본방송")
ok("마지막 장면이 본방송이면 지방경마만 올린다", LC.on_air("h") and not LC.on_air("c"))

obs("4 일본경륜")
ok("경륜 장면이면 경륜만 올린다", [LC.on_air(k) for k in "hkc"] == [False, False, True])
obs("경륜 본방송")
ok("장면 이름이 겹쳐도 한 종목만", [LC.on_air(k) for k in "hkc"] == [False, False, True])
obs("2 본방송")


def tick(sec, w, src="oddspark"):
    return {"t": P - sec, "src": src, "win": {str(i + 1): x for i, x in enumerate(w)}, "quinella": {"1+2": 5.0, "3+4": 8.0 + sec / 100, "5+6": 9.0}}


S = [tick(480, [2, 20, 9, 9, 9, 9]), tick(400, [2, 20, 9, 9, 9, 9]), tick(160, [2, 14, 9, 9, 9, 9]), tick(125, [2, 10, 9, 9, 9, 9])]
d = LC.find_drop(S, P, P - 120)
ok("배당이 크게 내려간 말", d and (d["no"], d["old"], d["new"], d["min"]) == (2, 20.0, 10.0, 5))
ok("한 틱만 튄 값·사설 배당판·시간 밖은 알리지 않는다",
   LC.find_drop(S[:2] + [tick(160, [2, 20, 9, 9, 9, 9])] + S[3:], P, P - 120) is None
   and LC.find_drop([dict(s, src="private") for s in S], P, P - 120) is None and LC.find_drop(S, P, P - 40) is None)


class Fake:
    def __init__(self):
        self.out, self.q, self.full, self.live = [], [], True, True

    def ready(self):
        return self.live

    def room(self):
        return True

    def every(self):
        return 20

    def send(self, t):
        self.out.append(t)
        return True

    def read(self):
        if not self.full:
            return [], False
        q, self.q = self.q, []
        return q, True


def run(full=True, cancel=False, restart=False, day=0, result=True, korea=None):
    """발주 11분 전부터 20분 뒤까지 5초씩 — 결과는 발주 10분 뒤에 들어온다."""
    post = P + 86400 * day
    ymd = time.strftime("%Y_%m_%d", time.localtime(post))
    for x in (LB.ODDS_DIR, LB.RES_DIR, LB.ALOG_DIR):
        os.makedirs(x, exist_ok=True)
    y = Fake()
    y.full = full
    g = LC.Game(y, True)
    v = {"rk": "카나자와 10경주", "venue": "카나자와", "no": 10, "post": post, "n": 6, "lastT": 0, "cancel": cancel, "result": None}
    LC.Game.view = lambda self, kind, now, _y: dict(v, lastT=now) if kind == "h" and now < post + 300 else None
    with open(os.path.join(LB.ODDS_DIR, ymd + "_카나자와_10경주.json"), "w", encoding="utf-8") as f:
        json.dump({"snapshots": [dict(s, t=s["t"] + 86400 * day) for s in S]}, f)
    now = post - 660
    while now < post + 1200:
        if korea and now == post + korea:
            obs("2 본방송", "3 한국경마")
        if now == post - 300:
            y.q += [("a", "2", now), ("b", "5번", now), ("c", "안녕하세요", now), ("d", "6", now)]
        if now == post - 200:
            y.q += [("b", "1", now)]                     # 마감 전에 바꿈 → 1번으로
        if now == post - 40:
            y.q += [("e", "1", now), ("d", "1", now)]    # 마감 뒤 → 안 셈
        if now == post + 600 and result:
            p = os.path.join(LB.RES_DIR, ymd + "_카나자와_10경주.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"result": {"1st": 1, "2nd": 4, "3rd": 2}}, f)
            os.utime(p, (now, now))
        if restart and now == post - 100:
            g = LC.Game(y, True)
        g.step(now)
        now += 5
    return y.out, g


o, g = run()
ok("안내 → 배당 변화 → 결과 순서로 한 번씩", [t[0] for t in o] == ["🙋", "📉", "🏁"])
ok("마감 뒤 글은 빼고 바꾼 번호로 센다", "3명 중 2명이 3착 안" in o[-1] and "1착을 고른 분 1명" in o[-1])
raw = open(g.path(g.day), encoding="utf-8").read()
ok("시청자 표식만 남는다", '"a":' not in raw and len(g.D["games"]["카나자와 10경주"]["picks"]) == 3)
ok("중간에 다시 켜져도 두 번 올리지 않는다", [t[0] for t in run(restart=True, day=1)[0]] == ["🙋", "📉", "🏁"])
ok("취소 의심 경주는 침묵", run(cancel=True, day=2)[0] == [])
ok("채팅을 못 읽은 경주는 인원을 말하지 않는다", [t[0] for t in run(full=False, day=3)[0]] == ["🙋", "📉"])
ok("결과가 없으면 조용히 기다린다", [t[0] for t in run(result=False, day=4)[0]] == ["🙋", "📉"])

ok("한국경마 화면이 나가는 동안은 침묵", run(day=5, korea=-660)[0] == [])
obs("3 한국경마", "2 본방송")
ok("도중에 한국경마로 바꾸면 배당 글은 없고, 참여한 분께 결과만 알린다", [t[0] for t in run(day=6, korea=-300)[0]] == ["🙋", "🏁"])

ok("한국경마 글도 길이·금칙어를 통과하고 배당 숫자가 없다", (lambda t: t and "배 " not in t and "공식" not in t)(LC.move_text("서울 11R", {"h": 12, "n": 9, "of": 13}, 5)))


def run_k(day, scenes=("3 한국경마",), odds=None, flicker=False, both=False):
    """한국경마 — 8016 이 돌려주는 모양 그대로 가짜 응답을 준다."""
    import io as _io
    post = P + 86400 * day
    ymd = time.strftime("%Y_%m_%d", time.localtime(post))
    obs(*scenes)
    y, clock = Fake(), {"t": 0}
    g = LC.Game(y, True)
    LC.Game.view = lambda self, kind, now, _y: dict({"rk": "카나자와 10경주", "venue": "카나자와", "no": 10, "post": post + 60, "n": 12, "result": None}, lastT=now) if both and kind == "h" else None
    with open(os.path.join(LB.ODDS_DIR, ymd + "_서울_9경주.json"), "w", encoding="utf-8") as f:
        json.dump({"snapshots": [{"t": post - 900, "src": "private", "quinella": {"1+2": 5.0, "3+10": 100.0}}]}, f)

    def state(url, timeout=0):
        now = clock["t"]
        tick = now - now % 15
        mv = {"h": 3, "n": 5, "of": 8} if post - tick <= 175 and (not flicker or post - tick > 150) else None
        o = dict({"t": tick, "stale": False, "top": [{"c": [1, 2], "o": 5.0}], "move": mv, "refMin": 5}, **(odds or {}))
        cur = {"rk": "서울 9경주", "venue": "서울", "rno": 9, "post": post, "result": None, "odds": o}
        return _io.BytesIO(json.dumps({"ymd": ymd, "cur": cur if now < post + 300 else None}).encode())
    real, LC.urllib.request.urlopen = LC.urllib.request.urlopen, state
    try:
        now = post - 660
        while now < post + 1200:
            clock["t"] = now
            if both and now == post - 400:
                obs("3 한국경마", "2 본방송")
            if now == post - 300:
                y.q += [("a", "10", now), ("b", "5", now)]
            if now == post + 600:
                p = os.path.join(LB.RES_DIR, ymd + "_서울_9경주.json")
                with open(p, "w", encoding="utf-8") as f:
                    json.dump({"result": {"1st": 10, "2nd": 4, "3rd": 2}}, f)
                os.utime(p, (now, now))
            g.step(now)
            now += 5
    finally:
        LC.urllib.request.urlopen = real
    return y.out, g


o, g = run_k(10)
ok("한국경마 화면이면 한국 경주로 안내 → 배당 변화 → 결과", [t[0] for t in o] == ["🙋", "📉", "🏁"] and all("서울 9R" in t for t in o) and "2명 중 1명이 3착 안" in o[-1])
ok("한국경마 참여 현황은 지방경마 화면에 뜨지 않는다", LB._read_json(LB.CHAT_FILE)["items"] == [])
ok("앞 경주 배당이 떠 있거나 배당이 늦으면 침묵", run_k(11, odds={"wait": True})[0] == [] and run_k(12, odds={"stale": True})[0] == [])
ok("한 번 튄 값·오래전 값과의 비교는 알리지 않는다", [t[0] for t in run_k(13, flicker=True)[0]] == ["🙋", "🏁"] and [t[0] for t in run_k(14, odds={"refMin": 12})[0]] == ["🙋", "🏁"])
ok("본방송·시작대기 화면에서는 한국 글이 없다", run_k(15, scenes=("2 본방송",))[0] == [] and run_k(16, scenes=("1 시작대기",))[0] == [])
o, g = run_k(17, both=True)
G = g.D["games"]
ok("화면을 바꿔 두 경주가 함께 열리면 나중 경주로만 센다", [len(G[k]["picks"]) for k in ("서울 9경주", "카나자와 10경주")] == [0, 2])


def run_c(day, scenes):
    """경륜 — 지방경마 경주도 같은 시각에 있다. 나가는 장면의 종목만 올라가야 한다."""
    post, y = P + 86400 * day, Fake()
    ymd = time.strftime("%Y_%m_%d", time.localtime(post))
    obs(*scenes)
    g, mid = LC.Game(y, True), None
    LC.Game.view = lambda self, kind, now, _y: dict({"c": {"rk": "나라 7경주", "venue": "나라", "no": 7, "n": 7}, "h": {"rk": "사가 5경주", "venue": "사가", "no": 5, "n": 9}}[kind],
                                                    post=post, lastT=now, result=None)
    now = post - 660
    while now < post + 900:
        if now == post - 300:
            y.q += [("a", "7", now), ("b", "8", now)]                # 7명 경주라 8은 없는 번호
        if now == post - 200:
            mid = LB._read_json(LB.CHAT_FILE)
        if now == post + 600:
            p = os.path.join(LB.RES_DIR, ymd + "_나라_7경주.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"result": {"1st": 7, "2nd": 4, "3rd": 2}}, f)
            os.utime(p, (now, now))
        g.step(now)
        now += 5
    return y.out, mid


o, mid = run_c(20, ("4 일본경륜",))
ok("경륜 장면이면 경륜 경주로 안내 → 결과(배당 글 없음)", [t[0] for t in o] == ["🙋", "🏁"] and all("한 명 고르기 · 나라 7R" in t for t in o) and "선수 번호" in o[0] and "1명 중 1명" in o[1])
ok("경륜 참여 현황은 경륜 화면으로", mid["kind"] == "c" and [i["rk"] for i in mid["items"]] == ["나라 7경주"])
ok("본방송 장면이면 같은 시각의 경륜 글은 없다", (lambda t: t and all("사가 5R" in x for x in t))(run_c(21, ("2 본방송",))[0]))

out = {"now": P, "h": {"rk": "r", "post": P + 100, "talk": [{"k": "전개", "t": "x"}]}}
LC.save_json(LB.CHAT_FILE, {"t": P - 5, "kind": "h", "items": [{"rk": "r", "k": "한 마리 고르기", "t": "참여 3명", "until": P + 100}, {"rk": "다른", "k": "x", "t": "y", "until": P + 100}]})
LB._chat_talk(out)
ok("화면 줄에 참여 현황", [t["k"] for t in out["h"]["talk"]] == ["한 마리 고르기", "전개"])
out = {"now": P + 300, "h": {"rk": "r", "post": P + 400, "talk": []}}
LB._chat_talk(out)
ok("프로그램이 멈추면 화면에서도 사라진다", out["h"]["talk"] == [])

y = LC.YouTube()
y.used(9490)
ok("하루 한도가 차면 올리지 않는다", y.send("x") is False and not y.room())

# 유튜브 요청·응답 모양(공식 문서) — 실제로 보내지 않고 _http 만 바꿔 끼운다
LC.save_json(LC.CLIENT_FILE, {"installed": {"client_id": "i", "client_secret": "s", "token_uri": "T", "auth_uri": "A"}})
LC.save_json(LC.TOKEN_FILE, {"refresh_token": "r"})
REQ, FAIL = [], []


def http(url, data=None, headers=None, method=None):
    REQ.append((url, data))
    if url == "T":
        return {"access_token": "t", "expires_in": 3600}
    if FAIL:
        raise FAIL.pop()
    if "/liveBroadcasts?" in url:
        return {"items": [{"snippet": {"title": "서울 경마", "liveChatId": "K"}}, {"snippet": {"title": "카나자와 경마", "liveChatId": "H"}}]}
    if data:
        return {"id": "m"}
    who = lambda c, own=False: {"channelId": c, "isChatOwner": own}
    m = lambda t: {"type": "textMessageEvent", "displayMessage": t, "publishedAt": "2027-01-15T08:00:00.123456Z"}
    return {"nextPageToken": "p2", "items": [{"snippet": m("5"), "authorDetails": who("u")}, {"snippet": m("6"), "authorDetails": who("me", True)}]}


LC._http = http
LC.save_json(y.quota_file, {})
ok("일본 경마 방송의 채팅방을 고른다", y.ready() and y.chat == "H")
TITLES = ["🔴 마감 직전, 배당이 뚝 떨어진 말은? | 한국경마·일본경마·일본경륜 AI 실시간 분석", "[LIVE] 고쿠라 경륜 배당 흐름"]
ok("세 종목이 든 제목·경륜만 든 제목도 채팅방을 찾는다", all(LC.kind_of_title(t) in LC.KINDS for t in TITLES))
ok("글 올리기 요청 모양", y.send("안녕") and json.loads(REQ[-1][1])["snippet"] == {"liveChatId": "H", "type": "textMessageEvent", "textMessageDetails": {"messageText": "안녕"}})
ok("채팅 읽기 — 우리 채널 글은 빼고, 다음 자리부터 이어 읽는다", y.read() == ([("u", "5", 1800000000.0)], True) and y.page == "p2")
ok("한도 계산(찾기 1 · 쓰기 20 · 읽기 5)", y.used() == 26)
FAIL.append(LC.ApiError(403, "liveChatEnded"))
ok("방송이 끝나면 채팅방을 놓는다", y.read() == ([], False) and y.chat is None)

_replace, BUSY = os.replace, [2]


def busy(a, b):
    if BUSY[0]:
        BUSY[0] -= 1
        raise PermissionError(13, "액세스 거부")
    return _replace(a, b)


LC.os.replace = busy
try:
    f = os.path.join(BASE, "busy.json")
    LC.save_json(f, {"a": 1})
    ok("파일이 잠깐 잠겨도 다시 써서 저장한다", LB._read_json(f) == {"a": 1})
    BUSY[0] = 8
    LC.Game.screen(type("G", (), {"D": {"games": {}}})(), P)
    ok("화면 파일이 끝내 잠겨 있어도 멈추지 않고 센다", LC.STAT.get("screen_busy") == 1)
    BUSY[0] = 8
    try:
        LC.save_json(f, {"a": 2})
        ok("기록 파일은 저장 실패를 숨기지 않는다", False)
    except PermissionError:
        ok("기록 파일은 저장 실패를 숨기지 않는다", True)
finally:
    LC.os.replace = _replace
print("\n결과:", "전부 통과" if not BAD else "실패 %d" % len(BAD))
sys.exit(1 if BAD else 0)
