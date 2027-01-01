# -*- coding: utf-8 -*-
"""유튜브 방송 자동 시작·종료 (2027-01-01 대표 「경주끝나면 자동 종료를 시켜」「그다음 시작도 자동으로 되게」)

  시작  그날 첫 경주 30분 전 — 날짜·요일이 든 제목으로 새 방송을 만들고 OBS 송출을 켠 뒤 공개로 내보낸다
  종료  마지막 경주 결과가 다 나온 뒤(발주 10분 뒤부터, 늦어도 40분 뒤) 「4 방송종료」 장면을 2분 보여 주고 끝낸다
        끝난 것을 유튜브에서 확인하면 youtube_out/auto_live/done/<날짜>.json 을 쓴다 — 경주 뒤 정리 프로그램은 이 파일을 보고 시작한다
  실행  pythonw tools/youtube/auto_live.py      계속 돈다(OBS 와 같은 윈도우 로그인 안에서 떠야 OBS 를 켤 수 있다)
        python tools/youtube/auto_live.py --check   읽기만: 오늘 계획 · 유튜브 연결 · OBS 연결
  멈춤  <BASE>/youtube_out/auto_live/off.txt 가 있으면 아무것도 하지 않는다

  🔒 원칙
   ① 시작도 종료도 하루 한 번. 대표가 낮에 직접 끈 방송을 다시 켜지 않고, 밤에 직접 다시 켠 방송을 끄지 않는다
   ② 이미 켜져 있는 방송이 있으면 새로 만들지 않고 그대로 이어받는다(종료만 맡는다)
   ③ 경주가 없는 날 · 일정을 못 받은 날은 켜지 않는다
   ④ OBS 비밀번호 · 유튜브 열쇠는 이 PC 의 파일에서 읽기만 하고 화면·기록에 남기지 않는다
   ⑤ OBS 연결이 안 되면 유튜브 쪽 방송만 끝낸다. 시작이 안 되면 PC 에 알림창을 한 번 띄운다
"""
import base64
import hashlib
import io
import json
import os
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_chat as LC  # noqa: E402

LB = LC.LB
LC.COST["manage"] = 50
OUT = os.path.join(LB.BASE, "youtube_out", "auto_live")
STATE, OFF, LOG = os.path.join(OUT, "state.json"), os.path.join(OUT, "off.txt"), os.path.join(OUT, "log.txt")
SCHED = os.path.join(LB.BASE, "data", "today_schedule.json")
OBS_EXE = r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"
OBS_CONF = os.path.join(os.environ.get("APPDATA") or "", "obs-studio", "plugin_config", "obs-websocket", "config.json")
ON_AIR = ("japan_local", "korea")     # 방송에 나가는 종목. 경륜 방송을 시작하면 여기에 더한다
LEAD = 30 * 60                        # 첫 경주 이만큼 전에 시작
LATE = 20 * 60                        # 마지막 경주가 이만큼도 안 남았으면 새로 켜지 않는다
END_MIN, END_MAX = 10 * 60, 40 * 60   # 마지막 발주 뒤 결과를 기다리는 시간
AFTER_RESULT = 3 * 60                 # 마지막 결과 카드가 보이는 시간
BYE, BYE_SEC = "4 방송종료", 120
SCENE = {"korea": "3 한국경마", "japan_local": "2 본방송"}
DAYS = "월화수목금토일"
NOWIN = 0x08000000


def log(*a):
    s = time.strftime("[%Y-%m-%d %H:%M:%S] ") + " ".join(str(x) for x in a)
    try:
        os.makedirs(OUT, exist_ok=True)
        with io.open(LOG, "a", encoding="utf-8") as f:
            f.write(s + "\n")
        print(s, flush=True)
    except Exception:          # pythonw 는 화면이 없다
        pass


def popup(msg):
    try:
        subprocess.run(["msg", "*", "/TIME:600", msg], capture_output=True, creationflags=NOWIN)
    except Exception:
        pass


# ───────── 계획 (순수 함수) ─────────
def plan(d, ymd):
    """일정표 → 그날 방송할 경주 [(발주, 종류, 경마장, 번호)]. 다른 날 일정표면 빈 목록."""
    if str((d or {}).get("ymd")) != ymd.replace("_", ""):
        return []
    return sorted((float(r.get("postEpoch") or r.get("planEpoch")), t["category"], t["venue"], int(r["raceNo"]))
                  for t in d.get("tracks") or [] if t.get("category") in ON_AIR
                  for r in t.get("races") or [] if r.get("postEpoch") or r.get("planEpoch"))


def title_desc(races, ymd):
    """문구는 프로젝트 파일 「소개글-검색어-2027-01-01」 3·4번."""
    t = time.strptime(ymd, "%Y_%m_%d")
    day, wd = "%d월 %d일" % (t.tm_mon, t.tm_mday), DAYS[t.tm_wday]
    ven = lambda k: list(dict.fromkeys(r[2] for r in races if r[1] == k))
    kr, jp = ven("korea"), ven("japan_local")
    if kr:
        name = wd + "요경마"
        title = "🔴 %s %s 실시간 | 배당이 뚝 떨어진 말은? | %s 한국경마%s AI 분석" % (day, name, "·".join(kr), "·일본경마" if jp else "")
        head = "%s %s %s%s의 배당을 AI로 실시간 분석합니다." % (day, name, ", ".join(v + "경마" for v in kr), "와 일본경마" if jp else "")
        tags = "#%s #경마예상 #%s" % (name, "일본경마" if jp else "한국경마")
    else:
        title = "🔴 %s (%s) 일본경마 실시간 | 막판에 돈 몰린 말은? | %s AI 분석" % (day, wd, "·".join(jp))
        head = "%s 일본경마(%s)의 배당을 AI로 실시간 분석합니다." % (day, ", ".join(jp))
        tags = "#일본경마 #경마예상 #일본지방경마"
    desc = "\n".join([head, "경주 직전 배당이 뚝 떨어진 말을 바로 보여 드리고, 맞은 경주도 빗나간 경주도 모두 공개합니다.", "",
                      "정보와 데이터 관찰용이며 베팅을 권하지 않습니다.", "적중이나 수익을 약속하지 않습니다.",
                      "화면 배당은 실제보다 늦을 수 있습니다.", "만 19세 미만은 시청을 삼가 주세요.", "", tags])
    return title[:100], desc


def result_time(r, ymd):
    """그 경주 결과 파일이 생긴 시각. 발주 전에 생긴 파일은 다른 날 것이므로 안 센다."""
    p = os.path.join(LB.BASE, "data", "race_results", "%s_%s_%d경주.json" % (ymd, r[2], r[3]))
    try:
        m = os.path.getmtime(p)
        return m if m >= r[0] and ((LB._read_json(p) or {}).get("result") or {}).get("1st") else None
    except OSError:
        return None


def finished(races, ymd, now, rt=result_time):
    """방송을 끝낼 때인가. 마지막 발주 40분 안에 달린 경주의 결과를 모두 기다린다(취소면 결과가 없으니 40분에서 끊는다)."""
    last = max(r[0] for r in races)
    if now < last + END_MIN:
        return False
    if now >= last + END_MAX:
        return True
    ts = [rt(r, ymd) for r in races if r[0] > last - END_MAX]
    return all(ts) and now >= max(ts) + AFTER_RESULT


# ───────── OBS (내장 원격 제어 · 이 PC 안에서만) ─────────
class Obs:
    def __init__(self):
        c = json.load(io.open(OBS_CONF, encoding="utf-8-sig"))
        if not c.get("server_enabled"):
            raise OSError("OBS 원격 제어(WebSocket)가 꺼져 있습니다")
        self.s = socket.create_connection(("127.0.0.1", int(c.get("server_port") or 4455)), 8)
        self.s.settimeout(15)
        try:
            self.f = self.s.makefile("rb")
            key = base64.b64encode(os.urandom(16)).decode()
            self.s.sendall(("GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
                            "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n" % key).encode())
            if b" 101 " not in self.f.readline():
                raise OSError("OBS 연결 거절")
            while self.f.readline().strip():
                pass
            a = self._get(0).get("authentication")
            me = {"rpcVersion": 1, "eventSubscriptions": 0}
            if a:
                h = lambda x: base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
                me["authentication"] = h(h(c.get("server_password", "") + a["salt"]) + a["challenge"])
            self._put(1, me)
            self._get(2)
        except Exception:
            self.s.close()
            raise

    def _put(self, op, d, code=1):
        b = json.dumps({"op": op, "d": d}).encode() if code == 1 else d
        m, n = os.urandom(4), len(b)
        size = bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n)
        self.s.sendall(bytes([128 | code]) + size + m + bytes(x ^ m[i % 4] for i, x in enumerate(b)))

    def _read(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise OSError("OBS 연결이 끊겼습니다")
        return b

    def _get(self, op):
        buf = b""
        while True:
            a, n = self._read(2)
            n &= 127
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            b, code = self._read(n), a & 15
            if code == 8:
                raise OSError("OBS 가 연결을 닫았습니다(비밀번호가 바뀌었을 수 있습니다)")
            if code == 9:
                self._put(0, b, 10)
            elif code in (0, 1):
                buf += b
                if a & 128:
                    d, buf = json.loads(buf.decode("utf-8")), b""
                    if d["op"] == op:
                        return d["d"]

    def ask(self, what, **data):
        self._put(6, {"requestType": what, "requestId": what, "requestData": data})
        d = self._get(7)
        if not d["requestStatus"]["result"]:
            raise OSError("OBS %s 실패: %s" % (what, d["requestStatus"].get("comment") or d["requestStatus"].get("code")))
        return d.get("responseData") or {}

    def streaming(self):
        return bool(self.ask("GetStreamStatus").get("outputActive"))

    def scene(self, name):
        try:
            self.ask("SetCurrentProgramScene", sceneName=name)
        except OSError as e:                                         # 장면 이름이 바뀌었어도 시작·종료는 한다
            log(str(e)[:120])

    def close(self):
        self.s.close()


def obs_running():
    q = subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe"], capture_output=True, creationflags=NOWIN)
    return b"obs64.exe" in q.stdout


def obs_launch():
    """꺼져 있으면 켜면서 바로 송출한다."""
    subprocess.Popen([OBS_EXE, "--profile", "Broadcast", "--collection", "Broadcast", "--startstreaming"], cwd=os.path.dirname(OBS_EXE))


# ───────── 유튜브 ─────────
class Tube:
    def __init__(self):
        self.y = LC.YouTube("h")

    def list(self, status):
        r = self.y.call("find", "liveBroadcasts", {"part": "id,snippet,contentDetails,status", "broadcastStatus": status, "broadcastType": "all", "maxResults": 20})
        return r.get("items") or []

    def life(self, bid):
        L = self.y.call("find", "liveBroadcasts", {"part": "status", "id": bid}).get("items") or []
        return L[0]["status"]["lifeCycleStatus"] if L else None

    def streams(self):
        return self.y.call("find", "liveStreams", {"part": "id,status,contentDetails", "mine": "true", "maxResults": 20}).get("items") or []

    def create(self, title, desc, post):
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(post))
        return self.y.call("manage", "liveBroadcasts", {"part": "snippet,status,contentDetails"}, {
            "snippet": {"title": title, "description": desc, "scheduledStartTime": at},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
            "contentDetails": {"enableAutoStart": False, "enableAutoStop": False, "enableDvr": True, "recordFromStart": True,
                               "monitorStream": {"enableMonitorStream": False}}})["id"]

    def bind(self, bid, sid):
        self.y.call("manage", "liveBroadcasts/bind", {"part": "id", "id": bid, "streamId": sid}, {})

    def unbind(self, bid):
        self.y.call("manage", "liveBroadcasts/bind", {"part": "id", "id": bid}, {})

    def move(self, bid, to):
        self.y.call("manage", "liveBroadcasts/transition", {"part": "id,status", "id": bid, "broadcastStatus": to}, {})


def bound(b):
    return (b.get("contentDetails") or {}).get("boundStreamId")


# ───────── 진행 ─────────
class Auto:
    """상태(state.json): ymd · phase("" → live → ended) · races · bid(만들어 둔 새 방송) · stream(송출 통로) · videos · start · fail"""
    def __init__(self, tube, obs=Obs, running=obs_running, launch=obs_launch, sleep=time.sleep, warn=popup):
        self.tube, self.obs, self.running, self.launch, self.sleep, self.warn = tube, obs, running, launch, sleep, warn
        self.S = LB._read_json(STATE) or {}
        self.next = 0

    def save(self):
        LC.save_json(STATE, self.S)

    def connect(self):
        try:
            return self.obs()
        except (OSError, ValueError, KeyError) as e:
            log("OBS 연결 안 됨:", str(e)[:120])
            return None

    def step(self, now):
        if now < self.next:
            return
        S, today = self.S, time.strftime("%Y_%m_%d", time.localtime(now))
        if S.get("ymd") != today and S.get("phase") != "live":      # 어제 방송이 아직 안 끝났으면 그것부터 끝낸다
            stream = S.get("stream")
            S.clear()
            S.update(ymd=today, phase="", races=[], stream=stream, fail=0)
            self.save()
        new = plan(LB._read_json(SCHED), S["ymd"])
        if new:                                                      # 일정표가 잠깐 비거나 줄어도 알던 경주를 잃지 않는다
            old = {(r[2], r[3]): tuple(r) for r in S["races"]}
            old.update({(r[2], r[3]): r for r in new})
            if sorted(old.values()) != [tuple(r) for r in S["races"]]:
                S["races"] = sorted(old.values())
                self.save()
        R = S["races"]
        if not R or S["phase"] == "ended":
            return
        try:
            if S["phase"] == "" and now >= R[0][0] - LEAD:
                self.begin(R, now)
            elif S["phase"] == "live" and finished(R, S["ymd"], now):
                self.finish(now)
            S["fail"] = 0
        except (LC.ApiError, OSError, ValueError, KeyError) as e:
            S["fail"] = S.get("fail", 0) + 1
            what = "시작" if S["phase"] == "" else "종료"
            log("방송 %s 실패 %d번째:" % (what, S["fail"]), type(e).__name__, str(e)[:160])
            self.next = now + min(60 * S["fail"], 300)               # 한도를 아끼려고 점점 띄워 다시 한다
            if S["fail"] == 3:
                self.warn("[방송 자동 %s 실패] OBS 를 열어 직접 「방송 %s」을 눌러 주세요." % (what, "시작" if what == "시작" else "중단"))
            self.save()

    def begin(self, R, now):
        S = self.S
        act = self.tube.list("active")
        if act and not any(b["id"] == S.get("bid") for b in act):
            S.update(phase="live", videos=[b["id"] for b in act], stream=bound(act[0]) or S.get("stream"), start=now)
            self.save()
            return log("이미 켜져 있는 방송을 이어받음", S["videos"])
        if now > R[-1][0] - LATE:
            S["phase"] = "ended"
            self.save()
            return log("오늘 경주가 거의 끝나 새로 켜지 않음")
        sid = S.get("stream") or self.pick_stream()
        if not S.get("bid"):
            # 유튜브 스튜디오가 미리 만들어 둔 「자동 시작」 방송이 같은 통로에 있으면 송출과 함께 둘 다 켜진다 → 통로에서 뗀다
            for b in self.tube.list("upcoming"):
                if bound(b) == sid and (b.get("contentDetails") or {}).get("enableAutoStart"):
                    self.tube.unbind(b["id"])
                    log("자동 시작으로 걸려 있던 빈 방송을 떼어 둠", b["id"])
            title, desc = title_desc(R, S["ymd"])
            S["bid"] = self.tube.create(title, desc, max(R[0][0], now + 60))
            S["stream"] = sid
            self.save()                                              # 다시 시도할 때 방송을 두 개 만들지 않게 먼저 적는다
            log("새 방송 만듦", S["bid"], title)
        if not S.get("bound"):
            self.tube.bind(S["bid"], sid)
            S["bound"] = True
            self.save()
        self.send_on(R)
        for _ in range(12):
            if any(s["id"] == sid and s["status"].get("streamStatus") == "active" for s in self.tube.streams()):
                break
            self.sleep(10)
        else:
            raise OSError("OBS 화면이 유튜브에 도착하지 않습니다")
        if self.tube.life(S["bid"]) not in ("live", "liveStarting"):
            self.tube.move(S["bid"], "live")
        for _ in range(12):
            if self.tube.life(S["bid"]) == "live":
                S.update(phase="live", videos=[S["bid"]], start=time.time())
                self.save()
                return log("방송 시작됨", S["bid"])
            self.sleep(10)
        raise OSError("방송이 공개로 바뀌지 않습니다")

    def pick_stream(self):
        """처음 한 번만 — 지금 들어오고 있는 통로, 없으면 하나뿐인 재사용 통로. 둘 이상이면 고르지 않는다."""
        L = self.tube.streams()
        a = [s["id"] for s in L if s["status"].get("streamStatus") == "active"] or [s["id"] for s in L if (s.get("contentDetails") or {}).get("isReusable")]
        if len(a) != 1:
            raise OSError("어느 스트림 키를 쓰는지 알 수 없습니다(%d개)" % len(a))
        return a[0]

    def send_on(self, R):
        """OBS 송출 켜기. 첫 경주가 한국이면 한국경마 장면, 아니면 본방송 장면으로 시작한다."""
        if not self.running():
            self.launch()
            log("OBS 를 켬")
            self.sleep(20)
        o = self.connect()
        if not o:
            return                                                   # 송출이 이미 켜져 있을 수 있다 — 도착했는지는 유튜브에서 본다
        try:
            o.scene(SCENE[R[0][1]])
            if not o.streaming():
                o.ask("StartStream")
                log("OBS 송출 켬")
        finally:
            o.close()

    def finish(self, now):
        S = self.S
        o = self.connect()
        if o:
            try:
                if o.streaming():
                    o.scene(BYE)
                    self.sleep(BYE_SEC)
                    o.ask("StopStream")
                    log("OBS 송출 끔")
                    self.sleep(10)
            finally:
                o.close()
        mine = lambda: [b["id"] for b in self.tube.list("active") if b["id"] in S["videos"] or (S.get("stream") and bound(b) == S["stream"])]
        for bid in mine():
            if bid not in S["videos"]:
                S["videos"].append(bid)
            try:
                self.tube.move(bid, "complete")
            except LC.ApiError as e:
                if e.reason != "redundantTransition":
                    raise
        for _ in range(6):
            if not mine():
                break
            self.sleep(10)
        else:
            raise OSError("유튜브에서 방송이 아직 켜져 있습니다")
        LC.save_json(os.path.join(OUT, "done", S["ymd"] + ".json"),
                     {"ymd": S["ymd"], "videos": S["videos"], "start": S.get("start"), "end": time.time(), "obsStopped": bool(o)})
        S["phase"] = "ended"
        self.save()
        log("방송 끝냄", S["videos"], "" if o else "(OBS 송출은 그대로 켜져 있음)")


def check():
    hm = lambda t: time.strftime("%H:%M", time.localtime(t))
    ymd = time.strftime("%Y_%m_%d")
    R = plan(LB._read_json(SCHED), ymd)
    if R:
        print("오늘 %d경주 · 첫 %s(방송 시작 %s) · 마지막 %s(종료 %s~%s)" % (len(R), hm(R[0][0]), hm(R[0][0] - LEAD), hm(R[-1][0]), hm(R[-1][0] + END_MIN), hm(R[-1][0] + END_MAX)))
        print("제목:", title_desc(R, ymd)[0])
    else:
        print("오늘 방송할 경주 없음")
    try:
        t = Tube()
        act = t.list("active")
        print("유튜브 연결 정상 · 켜진 방송:", [b["snippet"]["title"] for b in act] or "없음", "· 예약된 방송 %d개" % len(t.list("upcoming")))
        print("스트림 통로 %d개 · 들어오는 중 %d개" % (len(t.streams()), sum(s["status"].get("streamStatus") == "active" for s in t.streams())))
    except (LC.ApiError, OSError, ValueError, KeyError) as e:
        print("🔴 유튜브:", str(e)[:160])
    try:
        o = Obs()
        print("OBS 연결 정상 · 송출", "켜짐" if o.streaming() else "꺼짐")
        o.close()
    except (OSError, ValueError, KeyError) as e:
        print("🔴 OBS:", str(e)[:160])
    print("지금 상태:", {k: v for k, v in (LB._read_json(STATE) or {}).items() if k != "races"})


def main(argv):
    if "--check" in argv:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        return check()
    lock = socket.socket()                                           # 두 개가 같이 돌지 않게 포트 하나를 잡는다
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        lock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        lock.bind(("127.0.0.1", 8019))
    except OSError:
        return log("이미 돌고 있습니다")
    a = Auto(Tube())
    log("켜짐")
    while True:
        try:
            if not os.path.exists(OFF):
                a.step(time.time())
            with io.open(os.path.join(OUT, "last.txt"), "w", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S"))          # 이게 멈추면 프로그램이 죽은 것
        except Exception as e:
            log("오류:", type(e).__name__, str(e)[:160])
        time.sleep(20)


if __name__ == "__main__":
    main(sys.argv[1:])
