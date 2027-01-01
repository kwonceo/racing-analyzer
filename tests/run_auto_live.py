# -*- coding: utf-8 -*-
"""방송 자동 시작·종료(tools/youtube/auto_live.py) — 실제 진행 함수를 가짜 유튜브·가짜 OBS·가짜 시각으로 돌린다(원칙 12).
사용: python tests/run_auto_live.py"""
import json
import os
import socketserver
import struct
import sys
import tempfile
import threading
import time

BASE = tempfile.mkdtemp(prefix="auto_")
os.environ["LIVE_BOARD_BASE"], os.environ["LIVE_CHAT_KEYS"] = BASE, os.path.join(BASE, "keys")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "youtube"))
import auto_live as A  # noqa: E402

BAD = []


def ok(name, cond):
    print(("✅ " if cond else "🔴 ") + name)
    if not cond:
        BAD.append(name)


def ep(d, hm):
    return time.mktime(time.strptime(d + " " + hm, "%Y_%m_%d %H:%M"))


def sched(d, tracks):
    os.makedirs(os.path.dirname(A.SCHED), exist_ok=True)
    json.dump({"ymd": d.replace("_", ""), "tracks": [{"venue": v, "category": c, "races": [
        {"raceNo": i + 1, ("planEpoch" if c == "korea" else "postEpoch"): ep(d, h)} for i, h in enumerate(hs)]} for v, c, hs in tracks]},
        open(A.SCHED, "w", encoding="utf-8"))


def result(d, v, n, at):
    p = os.path.join(BASE, "data", "race_results", "%s_%s_%d경주.json" % (d, v, n))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump({"result": {"1st": 1, "2nd": 2, "3rd": 3}}, open(p, "w"))
    os.utime(p, (at, at))


class World:
    """OBS 와 유튜브가 이어진 가짜 세상."""
    def __init__(self, send=False, ws=True, open_=True):
        self.send, self.ws, self.open, self.B, self.did, self.warned, self.n = send, ws, open_, {}, [], 0, 0
        self.auto_start = False
        w = self

        class Obs:
            def __init__(s):
                if not (w.ws and w.open):
                    raise OSError("꺼짐")

            def streaming(s):
                return w.send

            def scene(s, name):
                w.did.append(name)

            def ask(s, what, **k):
                w.did.append(what)
                w.send = what == "StartStream"

            def close(s):
                pass
        self.Obs = Obs

    def launch(self):
        self.open = self.send = True
        self.did.append("launch")

    def add(self, state, stream="S", auto=False):
        self.n += 1
        b = "v%d" % self.n
        self.B[b] = {"id": b, "state": state, "snippet": {"title": "옛 방송"}, "contentDetails": {"boundStreamId": stream, "enableAutoStart": auto}}
        return b

    # 유튜브
    def list(self, st):
        return [b for b in self.B.values() if b["state"] == {"active": "live", "upcoming": "ready"}[st]]

    def life(self, b):
        return self.B[b]["state"]

    def streams(self):
        return [{"id": "S", "status": {"streamStatus": "active" if self.send else "inactive"}, "contentDetails": {"isReusable": True}}]

    def create(self, t, d, post):
        b = self.add("ready", None)
        self.B[b]["snippet"]["title"] = t
        return b

    def bind(self, b, s):
        self.B[b]["contentDetails"]["boundStreamId"] = s

    def unbind(self, b):
        self.B[b]["contentDetails"]["boundStreamId"] = None

    def move(self, b, to):
        if to == "live" and not self.send:
            raise A.LC.ApiError(403, "errorStreamInactive")
        self.B[b]["state"] = to

    def auto(self):
        def warn(m):
            self.warned += 1
        return A.Auto(self, self.Obs, lambda: self.open, self.launch, lambda s: None, warn)


def run(a, d, frm, to):
    t = ep(d, frm)
    while t <= ep(d, to):
        a.step(t)
        t += 60


def fresh():
    if os.path.exists(A.STATE):
        os.remove(A.STATE)


D1, D2 = "2027_01_01", "2027_01_02"
T1 = [("부산", "korea", ["10:45", "17:55"]), ("코치", "japan_local", ["12:45", "18:50"]), ("다케오", "cycle", ["23:30"])]
T2 = [("서울", "korea", ["10:35"]), ("제주", "korea", ["11:10"]), ("코치", "japan_local", ["10:20", "18:00"])]
live = lambda w: [b["id"] for b in w.list("active")]

# 1. 오늘: 며칠째 켜진 방송을 이어받아 밤에 끝내고, 다음 날 새 방송을 켠다
w = World(send=True)
old = w.add("live")
w.add("ready", "S", True)                                  # 스튜디오가 미리 만들어 둔 자동 시작 방송
sched(D1, T1)
result(D1, "부산", 2, ep(D1, "18:10"))
a = w.auto()
run(a, D1, "17:30", "18:58")
ok("경주 중에는 끄지 않는다", live(w) == [old] and "StopStream" not in w.did)
run(a, D1, "18:59", "19:05")
ok("마지막 결과가 없으면 기다린다", live(w) == [old])
result(D1, "코치", 2, ep(D1, "19:06"))
run(a, D1, "19:06", "19:08")
ok("결과 카드가 보일 시간을 둔다", live(w) == [old])
run(a, D1, "19:09", "19:12")
ok("결과가 나오면 종료 장면 → OBS 끄기 → 유튜브 종료", live(w) == [] and w.did[-2:] == [A.BYE, "StopStream"] and w.B[old]["state"] == "complete")
done = json.load(open(os.path.join(A.OUT, "done", D1 + ".json"), encoding="utf-8"))
ok("정리 프로그램이 볼 파일", done["videos"] == [old] and done["obsStopped"])
n = w.add("live"); w.send = True
run(a, D1, "19:13", "23:59")
ok("끝낸 뒤 대표가 직접 켠 방송은 안 끈다", live(w) == [n])
w.B[n]["state"] = "complete"; w.send = False
run(a, D2, "00:00", "09:49")                               # 일정표가 아직 어제 것
ok("어제 일정표로 켜지 않는다", not w.send and not live(w))
sched(D2, T2)
a = w.auto()                                               # 중간에 프로그램이 다시 켜져도 이어진다
run(a, D2, "00:30", "09:49")
ok("30분 전까지는 켜지 않는다", not w.send)
run(a, D2, "09:50", "09:52")
ok("첫 경주 30분 전에 새 방송 하나만 켠다", len(live(w)) == 1 and w.send and w.B["v2"]["state"] == "ready" and w.B["v2"]["contentDetails"]["boundStreamId"] is None)
ok("제목", w.B[live(w)[0]]["snippet"]["title"] == "🔴 1월 2일 토요경마 실시간 | 배당이 뚝 떨어진 말은? | 서울·제주 한국경마·일본경마 AI 분석")
ok("첫 경주가 일본이면 본방송 장면", "2 본방송" in w.did)
w.B[live(w)[0]]["state"] = "complete"; w.send = False
k = len(w.B)
run(a, D2, "12:00", "18:41")
ok("낮에 대표가 직접 끄면 다시 켜지 않는다", len(w.B) == k and not w.send)
ok("그날도 정리 파일은 나온다(결과가 없으면 40분 뒤)", os.path.exists(os.path.join(A.OUT, "done", D2 + ".json")))

# 2. OBS 원격 제어가 꺼져 있을 때: 유튜브 방송만 끝내고, 다음 날 들어오는 송출로 새로 연다
fresh(); w = World(send=True, ws=False); old = w.add("live")
sched(D1, T1); a = w.auto()
run(a, D1, "19:20", "19:31")
ok("원격 제어 없이도 유튜브 방송은 끝난다", live(w) == [] and w.send)
sched(D2, T2)
run(a, D2, "09:50", "09:52")
ok("다음 날 새 방송", len(live(w)) == 1 and live(w) != [old])

# 3. OBS 가 꺼져 있으면 켠다 / 아예 안 되면 방송을 여러 개 만들지 않고 알림은 한 번
fresh(); w = World(open_=False); a = w.auto()
run(a, D2, "09:50", "09:52")
ok("OBS 를 켜서 시작", "launch" in w.did and len(live(w)) == 1)
fresh(); w = World(ws=False); a = w.auto()
run(a, D2, "09:50", "12:00")
ok("실패해도 빈 방송은 하나 · 알림은 한 번", len(w.B) == 1 and w.warned == 1)
w.send = True
run(a, D2, "12:01", "12:10")
ok("송출이 들어오면 만들어 둔 방송으로 시작", live(w) == ["v1"])

# 4. 경주 없는 날 · 늦게 켠 날
fresh(); w = World(); sched(D2, [("다케오", "cycle", ["12:00"])]); a = w.auto()
run(a, D2, "00:00", "23:59")
ok("방송할 경주가 없으면 켜지 않는다", not w.B and not w.did)
fresh(); sched(D2, T2); a = w.auto()
run(a, D2, "17:45", "20:00")
ok("마지막 경주 직전이면 새로 켜지 않는다", not w.B)
t, desc = A.title_desc([(0, "japan_local", "카와사키", 1), (1, "japan_local", "나고야", 1)], "2027_01_04")
ok("일본만 있는 날 제목", t == "🔴 1월 4일 (월) 일본경마 실시간 | 막판에 돈 몰린 말은? | 카와사키·나고야 AI 분석")
head = t + desc.split("정보와 데이터 관찰용이며")[0]      # 그 아래는 대표가 정한 고지문(「권하지 않습니다」)이라 금칙어 낱말이 들어 있다
ok("금칙어 없음", not [b for b in A.LB.BANNED if b in head])
ok("채팅 프로그램이 종목을 알아본다", A.LC.kind_of_title(t) == "h")


# 5. OBS 연결 — 진짜 주고받기 규칙대로 답하는 가짜 서버(비밀번호 · 126바이트 넘는 답 포함)
class H(socketserver.StreamRequestHandler):
    def put(self, op, d):
        b = json.dumps({"op": op, "d": d}).encode()
        self.wfile.write(b"\x81" + (bytes([len(b)]) if len(b) < 126 else b"\x7e" + struct.pack(">H", len(b))) + b)

    def get(self):
        n = self.rfile.read(2)[1] & 127
        n = struct.unpack(">H", self.rfile.read(2))[0] if n == 126 else n
        m, b = self.rfile.read(4), self.rfile.read(n)
        return json.loads(bytes(x ^ m[i % 4] for i, x in enumerate(b)))

    def handle(self):
        while self.rfile.readline().strip():
            pass
        self.wfile.write(b"HTTP/1.1 101 Switching Protocols\r\n\r\n")
        self.put(0, {"authentication": {"challenge": "+IxH4CnCiqpX1rM9scsNynZzbOe4KhDeYcTNS3PDaeY=", "salt": "lM1GncleQOaCu9lT1yeUZhFYnqhsLLP1G5lAGo3ixaI="}})
        if self.get()["d"]["authentication"] != "1Ct943GAT+6YQUUX47Ia/ncufilbe6+oD6lY+5kaCu4=":
            return self.wfile.write(b"\x88\x00")
        self.put(2, {})
        q = self.get()["d"]
        self.put(7, {"requestStatus": {"result": True}, "responseData": {"outputActive": q["requestType"] == "GetStreamStatus", "pad": "x" * 300}})


srv = socketserver.TCPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
A.OBS_CONF = os.path.join(BASE, "ws.json")
conf = {"server_enabled": True, "server_port": srv.server_address[1], "server_password": "supersecretpassword"}
json.dump(conf, open(A.OBS_CONF, "w"))
o = A.Obs()
ok("OBS 비밀번호 연결과 송출 상태 읽기", o.streaming())
o.close()
for name, c in (("비밀번호가 다르면 실패로 안다", dict(conf, server_password="x")), ("꺼져 있으면 실패로 안다", dict(conf, server_enabled=False))):
    json.dump(c, open(A.OBS_CONF, "w"))
    try:
        A.Obs()
        ok(name, False)
    except OSError:
        ok(name, True)

print("\n%s" % ("🔴 실패 %d개: %s" % (len(BAD), ", ".join(BAD)) if BAD else "✅ 모두 통과"))
sys.exit(1 if BAD else 0)
