# -*- coding: utf-8 -*-
"""경주 뒤 정리가 유튜브에 한 번씩만, 옛 글을 남기고 올라가는가 — 실제 main() 을 부른다. 인터넷에는 묻지 않는다(가짜 응답)."""
import io, json, os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ["LIVE_BOARD_BASE"], os.environ["OBS_LOG_DIR"], os.environ["LIVE_CHAT_KEYS"] = TMP, os.path.join(TMP, "obs"), os.path.join(TMP, "k")
sys.path.insert(0, os.path.join(ROOT, "tools", "youtube"))
import after_live as A  # noqa: E402

END = time.time() - 3600
YMD = time.strftime("%Y_%m_%d", time.localtime(END))
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
bad, calls, ups = [], [], []


def ck(n, ok):
    print(("  ok  " if ok else "  실패 ") + n)
    bad.extend([] if ok else [n])


def put(p, s):
    os.makedirs(os.path.dirname(os.path.join(TMP, p)), exist_ok=True)
    io.open(os.path.join(TMP, p), "w", encoding="utf-8").write(s if isinstance(s, str) else json.dumps(s))


LIVE = {"actualStartTime": iso(END - 7200), "actualEndTime": iso(END)}


def http(url, data=None, headers=None, method=None):
    calls.append((method, url, json.loads(data) if data else None))
    return {"id": "V1"} if method == "PUT" else {"items": [{"id": "V1", "snippet": {"title": "옛 제목", "description": "옛 설명", "categoryId": "17", "tags": ["경마"], "channelId": "C"}, "liveStreamingDetails": LIVE}]}


A.LC._http = http
A.LC.YouTube.token = lambda self: "T"
video = lambda wait=(): (lambda ymd, a, b, now: ("[결과] 제목", "적중이나 수익을 약속하지 않습니다.", [], list(wait), 3))
A.RC.video = video()
A.short_file = lambda ymd: "x.avi"
A.upload = lambda y, p, t, d: ups.append((t, d)) or "S1"
state = lambda: json.load(io.open(os.path.join(A.OUT, YMD + ".json"), encoding="utf-8"))
puts = lambda: [c for c in calls if c[0] == "PUT"]


def reset():
    if os.path.exists(os.path.join(A.OUT, YMD + ".json")):
        os.remove(os.path.join(A.OUT, YMD + ".json"))
    del calls[:], ups[:]


A.main([])
ck("방송 끝 파일이 없으면 아무것도 안 한다", not calls)
put("youtube_out/auto_live/done/%s.json" % YMD, {"ymd": YMD, "videos": ["V1"], "start": END - 7200, "end": END})
put("youtube_out/daily/%s/글.txt" % YMD, "[게시물 글]\n본문\n\n[영상·쇼츠 제목 후보]\n첫 제목 | 일본경마\n둘째\n\n[확인할 것 · 올리지 마세요]\n비밀")
A.main([])
ck("켜기 파일이 없으면 바꾸지도 올리지도 않는다", not puts() and not ups and state()["videos"]["V1"]["ready"] == "[결과] 제목")
put("youtube_out/after_live/on.txt", "1")
A.RC.video = video(["기다림"])
reset(); A.main([])
ck("공식 결과를 기다리는 동안은 안 바꾼다", not puts())
A.main([], now=time.time() + 3 * 3600) if time.strftime("%Y_%m_%d", time.localtime(time.time() + 3 * 3600)) == YMD else None
A.RC.video = video()
reset(); A.main([]); A.main([])
sn = puts()[0][2]["snippet"]
ck("제목·설명을 한 번만 바꾼다", len(puts()) == 1 and sn["title"] == "[결과] 제목")
ck("분류와 태그는 그대로 보낸다", sn["categoryId"] == "17" and sn["tags"] == ["경마"] and "channelId" not in sn)
ck("옛 글을 남긴다", state()["videos"]["V1"]["old"]["title"] == "옛 제목")
ck("쇼츠는 하루 한 편 · 첫 제목 · 확인할 것은 빠진다", len(ups) == 1 and ups[0][0] == "첫 제목 | 일본경마" and "비밀" not in ups[0][1])


def boom(e):
    def f(*a):
        ups.append(1)
        raise e
    return f


reset(); A.upload = boom(OSError("끊김")); A.main([]); A.main([]); A.main([])
ck("보내다 끊기면 다시 올리지 않는다", len(ups) == 1 and state()["short"].get("skip"))
reset(); A.upload = boom(A.LC.ApiError(403, "거절"))
for _ in range(8):
    A.main([])
ck("거절되면 다섯 번까지만", len(ups) == A.TRIES)
reset(); A.RC.video = lambda *a: ("무조건 맞는다", "x", [], [], 3); A.main([])
ck("금칙어가 있으면 안 바꾼다", not puts())
reset(); A.RC.video = video(); LIVE["actualStartTime"] = iso(END - 90 * 3600); A.main([])
ck("여러 날 이어진 방송은 안 바꾼다", not puts() and state()["videos"]["V1"].get("skip"))
reset(); LIVE.pop("actualEndTime"); A.main([])
ck("아직 안 끝난 방송은 안 건드린다", not puts())

p = os.path.join(TMP, "t.avi")
A.avi(p, [b"\xff\xd8a\xff\xd9", b"\xff\xd8bb\xff\xd9"], 2, 2, 10)
b = io.open(p, "rb").read()
ck("영상 파일의 크기 표시가 맞다", int.from_bytes(b[4:8], "little") == len(b) - 8 and b.count(b"00dc") == 4)
print("\n실패 %d" % len(bad))
sys.exit(1 if bad else 0)
