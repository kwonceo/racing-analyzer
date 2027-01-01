# -*- coding: utf-8 -*-
"""방송이 끝난 뒤 유튜브 정리 (2027-01-01 대표 「모든걸 자동화해 경기 끝나고 정리까지도」)

  ① 다시보기 제목·설명을 「결과」와 경주별 시간표로 바꾼다(result_chapters)
  ② 그날의 복기 그림(daily_recap)으로 세로 짧은 영상을 만들어 쇼츠로 올린다

사용  python tools/youtube/after_live.py                할 일이 남았으면 한다(broadcast_watch 가 5분마다 부른다)
      python tools/youtube/after_live.py --short 날짜    올리지 않고 쇼츠 파일만 만든다
켜기  <BASE>/youtube_out/after_live/on.txt 가 있으면 실제로 바꾸고 올린다. 없으면 바꿀 내용을 파일로만 남긴다(연습). 지우면 멈춘다.

받는 것  auto_live.py 가 방송이 정말 끝난 뒤 쓰는 youtube_out/auto_live/done/<날짜>.json {"ymd","videos":[영상 ID],"start","end"}
원칙
 · 계정 연결은 live_chat.py 의 것을 그대로 쓴다(열쇠는 저장소 밖 · 화면에 찍지 않는다). 하루 한도 기록(quota.json)도 함께 쓴다
 · 바꾸기 전 제목·설명을 state 파일에 남긴다 — 되돌릴 수 있다. 지우기와 공개 범위 바꾸기는 하지 않는다
 · 쇼츠는 하루 한 편. 올리기 **전에** 올린다고 적고, 올라갔는지 모르게 끊기면 다시 올리지 않고 알린다(두 번 올라가지 않게)
 · 금칙어가 있으면 올리지 않는다
 · 게시물(커뮤니티)은 여기서 올리지 않는다 — 유튜브가 그 기능을 일부 회사에만 열어 두었다(2026-11-16 시작 · 2027년 확대 예정)
"""
import html, io, json, os, re, struct, sys, time, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_recap as DR         # noqa: E402
import live_board as LB          # noqa: E402
import live_chat as LC           # noqa: E402
import result_chapters as RC     # noqa: E402

OUT = os.path.join(LB.BASE, "youtube_out", "after_live")
ON_FILE = os.path.join(OUT, "on.txt")
DONE_DIR = os.path.join(LB.BASE, "youtube_out", "auto_live", "done")
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
MAX_LIVE = 12 * 3600     # 유튜브는 12시간이 넘는 방송의 다시보기를 온전히 남기지 않는다 — 시간표가 맞지 않는다
TRIES = 5                # 같은 일이 이만큼 안 되면 알리고 그만둔다
SHORT_WAIT = 6 * 3600    # 방송이 끝나고 이 시간 안에 복기 그림이 안 나오면 쇼츠는 그날 건너뛴다
SW, SH, FPS, CARD_SEC = 1080, 1920, 10, 5


def say(t):
    print("알림 " + t)               # broadcast_watch 가 이 줄을 PC 알림창으로 띄운다


def _state(ymd):
    return LB._read_json(os.path.join(OUT, ymd + ".json")) or {"videos": {}, "short": {}}


def _save(ymd, st):
    RC._write(os.path.join(OUT, ymd + ".json"), json.dumps(st, ensure_ascii=False, indent=1))


# ── ① 다시보기 제목·시간표 ────────────────────────────────────────────────────
def _ask(y, units, path, body=None):
    if y.used() + units > LC.WRITE_STOP:
        raise LC.ApiError(0, "오늘 유튜브 하루 한도가 모자람")
    h = {"Authorization": "Bearer " + y.token(), "Accept": "application/json", "Content-Type": "application/json; charset=utf-8"}
    y.used(units)
    return LC._http(LC.API + path, json.dumps(body).encode() if body else None, h, "PUT" if body else None)


def replay(y, ymd, done, st, now, on):
    """할 일이 남았으면 True."""
    left = [v for v in done.get("videos") or [] if not (st["videos"].get(v) or {}).get("ok") and (st["videos"].get(v) or {}).get("fail", 0) < TRIES]
    if not left:
        return False
    try:
        got = {i["id"]: i for i in _ask(y, 1, "videos?part=snippet,liveStreamingDetails&id=" + ",".join(left)).get("items") or []}
    except (LC.ApiError, OSError, ValueError, KeyError) as e:
        for v in left:
            _fail(st, v, "영상 정보를 못 읽음 " + str(e)[:80])
        return True
    for v in left:
        me = st["videos"].setdefault(v, {})
        live = (got.get(v) or {}).get("liveStreamingDetails") or {}
        a, b = LC._iso(live.get("actualStartTime")), LC._iso(live.get("actualEndTime"))
        if not (a and b):
            _fail(st, v, "끝난 방송으로 확인되지 않음")
            continue
        if b - a > MAX_LIVE:
            me.update(ok=True, skip="12시간이 넘는 방송")
            say("방송이 12시간을 넘어 다시보기가 온전히 남지 않습니다. 제목과 시간표는 바꾸지 않았습니다.")
            continue
        r = RC.video(ymd, a, b, now)
        if not r or not r[4]:
            me.update(ok=True, skip="화면에 나온 경주가 없음")
            continue
        title, desc, note, wait, _n = r
        RC._write(os.path.join(RC.OUT_DIR, "%s_%s_제목과_시간표.txt" % (ymd, v)),
                  "[제목]\n%s\n\n[설명]\n%s\n\n[확인할 것]\n%s\n" % (title, desc, "\n".join("· " + x for x in note) or "· 없음"))
        if wait and now - b <= RC.GIVE_UP:
            continue                                    # 공식 결과가 다 올 때까지 기다린다
        bad = DR.check(title + "\n" + desc)
        if bad or len(title) > 100 or len(desc) > 5000:
            me["fail"] = TRIES
            say("다시보기 글에 쓰면 안 되는 말이 있거나 너무 길어 바꾸지 않았습니다. results 폴더의 글을 확인해 주세요.")
            continue
        if not on:
            me["ready"] = title
            continue
        old = got[v]["snippet"]
        me.setdefault("old", {"title": old.get("title"), "description": old.get("description")})
        sn = {k: old[k] for k in ("categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if old.get(k)}
        sn.update(title=title, description=desc)
        _save(ymd, st)                                  # 옛 글을 먼저 남긴다
        try:
            _ask(y, 50, "videos?part=snippet", {"id": v, "snippet": sn})
            me.update(ok=True, title=title, at=time.strftime("%Y-%m-%d %H:%M:%S"))
            say("다시보기 제목과 시간표를 바꿨습니다: " + title)
        except (LC.ApiError, OSError, ValueError) as e:
            _fail(st, v, "제목을 못 바꿈 " + str(e)[:80])
    return True


def _fail(st, v, why):
    me = st["videos"].setdefault(v, {})
    me["fail"], me["why"] = me.get("fail", 0) + 1, why
    if me["fail"] == TRIES:
        say("다시보기 정리를 마치지 못했습니다(%s). results 폴더의 글을 직접 붙여 넣어 주세요." % why)


# ── ② 쇼츠 ────────────────────────────────────────────────────────────────────
def avi(path, frames, w, h, fps):
    """JPEG 그림들을 AVI(MJPEG)로 묶는다 — PC 에 영상 프로그램을 따로 깔지 않아도 되게. 유튜브는 AVI 를 받는다."""
    n, big = len(frames), max(map(len, frames))
    ch = lambda i, d: i + struct.pack("<I", len(d)) + d + (b"\0" if len(d) % 2 else b"")
    lst = lambda i, d: b"LIST" + struct.pack("<I", len(d) + 4) + i + d
    avih = struct.pack("<14I", 1000000 // fps, big * fps, 0, 0x10, n, 0, 1, big, w, h, 0, 0, 0, 0)
    strh = b"vidsMJPG" + struct.pack("<IHHIIIIIIIIhhhh", 0, 0, 0, 0, 1, fps, 0, n, big, 0xFFFFFFFF, 0, 0, 0, w, h)
    strf = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0x47504A4D, w * h * 3, 0, 0, 0, 0)
    hdr = lst(b"hdrl", ch(b"avih", avih) + lst(b"strl", ch(b"strh", strh) + ch(b"strf", strf)))
    idx, off, body = [], 4, []
    for f in frames:
        c = ch(b"00dc", f)
        idx.append(b"00dc" + struct.pack("<III", 0x10, off, len(f)))
        off += len(c)
        body.append(c)
    data = hdr + lst(b"movi", b"".join(body)) + ch(b"idx1", b"".join(idx))
    with io.open(path + ".tmp", "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", len(data) + 4) + b"AVI " + data)
    os.replace(path + ".tmp", path)


def short_file(ymd):
    """복기 그림 → 세로 영상. 위에 날짜, 가운데 그림, 맨 위에 넘어가는 막대. 그림이 3장이 안 되면 None."""
    import fitz                                         # PyMuPDF — 서버가 한국 출마표를 읽을 때 쓰는 것과 같다
    d = os.path.join(DR.OUT, ymd)
    cards = sorted(f for f in os.listdir(d) if re.fullmatch(r"\d_.+\.png", f))
    if len(cards) < 3:
        return None
    _, m, day = (int(x) for x in ymd.split("_"))
    wd = DR.DAYS[time.strptime(ymd, "%Y_%m_%d").tm_wday]
    css = DR.CSS + ("html,body{width:%dpx;height:%dpx}body{padding:0;background:#111;color:#fff}img{position:absolute;left:0;top:270px;width:1080px;height:1350px}"
                    "h1{position:absolute;left:64px;top:118px;font-size:84px}p{position:absolute;left:64px;right:64px;top:1664px;font-size:34px;line-height:1.5}" % (SW, SH))
    pics, N = [], len(cards) * CARD_SEC * FPS
    for c in cards:
        out = os.path.join(d, "_s.png")
        src = "file:///" + os.path.join(d, c).replace("\\", "/").lstrip("/")
        if not DR.shot("<!doctype html><meta charset=utf-8><style>%s</style><h1>%d월 %d일 %s요일 복기</h1><img src='%s'><p>맞은 경주도 틀린 경주도 그대로 보여 드립니다</p>"
                       % (css, m, day, wd, html.escape(src)), out, (SW, SH)):
            return None
        pics.append(fitz.Pixmap(out))
        os.remove(out)
    frames, gap = [], 12
    bw = (SW - 128 - gap * (len(cards) - 1)) / len(cards)
    for i, p in enumerate(pics):
        if p.alpha:
            p = fitz.Pixmap(p, 0)
        for k in range(CARD_SEC * FPS):
            for j in range(len(cards)):
                x = 64 + j * (bw + gap)
                full = bw if j < i else 0 if j > i else bw * (k + 1) / (CARD_SEC * FPS)
                p.set_rect(fitz.IRect(int(x), 72, int(x + bw), 80), (90, 90, 90))
                if full:
                    p.set_rect(fitz.IRect(int(x), 72, int(x + full), 80), (224, 36, 27))
            frames.append(p.tobytes("jpeg", jpg_quality=88))
    assert len(frames) == N
    out = os.path.join(d, "쇼츠.avi")
    avi(out, frames, SW, SH, FPS)
    return out


def short_text(ymd):
    """글.txt → (제목, 설명). 제목은 첫 번째 후보를 쓴다."""
    with io.open(os.path.join(DR.OUT, ymd, "글.txt"), encoding="utf-8") as f:
        t = f.read().split("[확인할 것")[0]
    body = t.split("[게시물 글]", 1)[1].split("[영상·쇼츠 제목 후보]")[0].strip()
    title = t.split("[영상·쇼츠 제목 후보]", 1)[1].strip().splitlines()[0].strip()
    tags = ["#경마", "#경마예상", "#경마복기"] + [x for w, x in (("한국경마", "#한국경마"), ("일본경마", "#일본경마"), ("경륜", "#일본경륜")) if w in t.replace("한국 경마", "한국경마")]
    return title, body + "\n\n" + " ".join(tags)


def upload(y, path, title, desc):
    """→ 영상 ID. 요청이 거절되면 ApiError(올라가지 않음이 확실), 보내는 중 끊기면 OSError(모름)."""
    size = os.path.getsize(path)
    h = {"Authorization": "Bearer " + y.token(), "Content-Type": "application/json; charset=utf-8", "X-Upload-Content-Type": "video/x-msvideo", "X-Upload-Content-Length": str(size)}
    meta = {"snippet": {"title": title, "description": desc, "categoryId": "17", "defaultLanguage": "ko"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    try:
        with urllib.request.urlopen(urllib.request.Request(UPLOAD, data=json.dumps(meta).encode(), headers=h, method="POST"), timeout=30) as r:
            loc = r.headers["Location"]
    except urllib.error.HTTPError as e:
        raise LC.ApiError(e.code, e.read().decode("utf-8", "replace")[:200])
    except OSError as e:                                # 아직 파일을 보내기 전이라 올라갔을 수 없다
        raise LC.ApiError(0, str(e)[:120])
    with io.open(path, "rb") as f:
        req = urllib.request.Request(loc, data=f, headers={"Content-Type": "video/x-msvideo", "Content-Length": str(size)}, method="PUT")
        with urllib.request.urlopen(req, timeout=900) as r:
            return json.loads(r.read().decode("utf-8"))["id"]


def short(y, ymd, done, st, now, on):
    s = st["short"]
    if s.get("id") or s.get("skip") or s.get("fail", 0) >= TRIES:
        return
    if s.get("sending"):
        s["skip"] = "올리는 중에 끊김"
        say("쇼츠를 올리는 중에 끊겼습니다. 유튜브 스튜디오에서 올라갔는지 확인해 주세요. 다시 올리지는 않습니다.")
        return
    if not os.path.exists(os.path.join(DR.OUT, ymd, "글.txt")):
        if now - float(done["end"]) > SHORT_WAIT:
            s["skip"] = "복기 그림이 없음"
            say("복기 그림이 만들어지지 않아 오늘 쇼츠는 올리지 않았습니다.")
        return
    title, desc = short_text(ymd)
    path = os.path.join(DR.OUT, ymd, "쇼츠.avi")
    if not os.path.exists(path):
        path = short_file(ymd)
    if not path:
        s["skip"] = "그림이 모자람"
        say("복기 그림이 모자라 오늘 쇼츠는 올리지 않았습니다.")
        return
    bad = DR.check(title + "\n" + desc)
    if bad or len(title) > 100 or len(desc) > 5000:
        s["skip"] = "금칙어 %s" % bad
        say("쇼츠 글에 쓰면 안 되는 말이 있거나 너무 길어 올리지 않았습니다.")
        return
    if not on:
        s["ready"] = title
        return
    s["sending"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save(ymd, st)
    try:
        s["id"] = upload(y, path, title, desc)
        say("쇼츠를 올렸습니다: " + title)
    except LC.ApiError as e:
        s["fail"], s["why"] = s.get("fail", 0) + 1, str(e)[:200]
        if s["fail"] == TRIES:
            say("쇼츠를 올리지 못했습니다(%s)." % s["why"][:80])
    except (OSError, ValueError, KeyError) as e:
        s["why"] = str(e)[:200]
        return                                          # sending 을 남겨 다음 번에 알리고 멈춘다
    s.pop("sending", None)


def main(argv, now=None):
    if argv[:1] == ["--short"]:
        print(short_file(argv[1]))
        return 0
    now, on = now or time.time(), os.path.exists(ON_FILE)
    for t in (now, now - 86400):
        ymd = time.strftime("%Y_%m_%d", time.localtime(t))
        done = LB._read_json(os.path.join(DONE_DIR, ymd + ".json"))
        if not done:
            continue
        st, y = _state(ymd), LC.YouTube("h")
        try:
            replay(y, ymd, done, st, now, on)
        finally:
            _save(ymd, st)
        try:
            short(y, ymd, done, st, now, on)
        finally:
            _save(ymd, st)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
