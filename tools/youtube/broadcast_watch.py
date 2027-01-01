# -*- coding: utf-8 -*-
"""방송 화면 지킴이 + 방송 전 점검표(2026-12-25 대표 「문제 없이 시작하자」).
사용  python tools/youtube/broadcast_watch.py --check   방송 전 점검(읽기만)
      python -u tools/youtube/broadcast_watch.py --loop 10초마다 8014·8016 을 불러 보고, 3번 연속 답이 없으면 그 화면만 다시 띄운다
왜    화면 프로그램은 부팅 때만 자동으로 뜬다 — 방송 중 죽으면 아무도 되살리지 않았다.
      start_aux.bat 은 「live_board.py 가 떠 있는가」로 보므로 시험용(다른 포트)이 하나만 있어도 8014 를 안 띄운다 → 여기는 **포트**로 본다.
기록  logs/broadcast_watch.jsonl(되살림·실패만) · logs/broadcast_watch_last.txt(매 바퀴 시각 — 이게 멈추면 지킴이가 죽은 것) """
import io, json, os, shutil, subprocess, sys, threading, time, urllib.request

BASE = os.environ.get("LIVE_BOARD_BASE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = sys.executable
BOARDS = {8014: "live_board", 8016: "korea_board"}
EVERY, FAILS, GRACE = 10, 3, 180
NOWIN = 0x08000000 | 0x00000008          # 창 없이 · 부모와 분리


def get(url, timeout=8):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.status, r.read()


def board_ok(port):
    try:
        st, b = get("http://127.0.0.1:%d/api/state" % port, 15)
        return st == 200 and "now" in json.loads(b)
    except Exception:
        return False


def owners(port):
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, creationflags=0x08000000).stdout.decode("cp949", "ignore")
    return sorted({ln.split()[-1] for ln in out.splitlines() if (":%d " % port) in ln.split("  0.0.0.0")[0] + " " and "LISTENING" in ln and ln.split()[1].endswith(":%d" % port)})


def cmdline(pid):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Process -Filter 'ProcessId=%s').CommandLine" % pid],
                       capture_output=True, creationflags=0x08000000)
    return r.stdout.decode("cp949", "ignore")


def log(**k):
    k["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with io.open(os.path.join(BASE, "logs", "broadcast_watch.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(k, ensure_ascii=False) + "\n")


def restart(port):
    name = BOARDS[port]
    killed = []
    for pid in owners(port):                      # 멈춘 것을 먼저 끈다 — 같은 포트에 둘이 뜨면 어느 쪽이 답할지 모른다
        if (name + ".py") in cmdline(pid):
            subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True, creationflags=0x08000000)
            killed.append(pid)
        else:
            log(ev="refuse", port=port, pid=pid)  # 우리 화면이 아닌 프로그램이 그 포트를 쓰면 손대지 않는다
            return False
    out = open(os.path.join(BASE, "logs", name + ".out"), "ab")
    err = open(os.path.join(BASE, "logs", name + ".err"), "ab")
    env = {k: v for k, v in os.environ.items() if k not in ("LIVE_BOARD_PORT", "KOREA_BOARD_PORT")}
    p = subprocess.Popen([PY, "-u", "tools/youtube/%s.py" % name], cwd=BASE, stdout=out, stderr=err, stdin=subprocess.DEVNULL, env=env, creationflags=NOWIN)
    time.sleep(6)
    ok = board_ok(port)
    log(ev="restart", port=port, killed=killed, pid=p.pid, ok=ok)
    return ok


def guard(port):
    """화면 하나를 맡는다. 되살린 뒤 GRACE 초 동안은 다시 끄지 않는다 — 켜는 데 오래 걸리는 화면을 계속 죽이던 것(2026-12-25 시험에서 발견)."""
    bad, last = 0, 0
    while True:
        try:
            bad = 0 if board_ok(port) else bad + 1
            if bad >= FAILS and time.time() - last > GRACE:
                bad, last = 0, time.time()
                restart(port)
        except Exception as e:
            log(ev="error", port=port, err=repr(e)[:200])
        time.sleep(EVERY)


KOREA_LEAD, KOREA_QUIET = 720, 240       # 발주 12분 전부터 · 배당판 틱이 4분 넘게 없으면 끊김


def korea_races():
    d = json.load(io.open(os.path.join(BASE, "data", "today_schedule.json"), encoding="utf-8"))
    if d.get("ymd") != time.strftime("%Y%m%d"):
        return []
    return sorted((float(r.get("postEpoch") or r.get("planEpoch")), t["venue"], int(r["raceNo"])) for t in d.get("tracks") or []
                  if t.get("category") == "korea" for r in t.get("races") or [] if r.get("postEpoch") or r.get("planEpoch"))


def korea_quiet(post, snaps, now):
    """배당판이 끊겼나 — 발주 12분~1분 전인데 배당판 틱(private)이 최근 4분 안에 없다. 마사회 사후 배당(kra_api)은 안 센다."""
    if not 60 <= post - now <= KOREA_LEAD:
        return False
    ts = [float(s.get("t") or 0) for s in snaps if (s.get("source") or s.get("src")) == "private" and float(s.get("t") or 0) <= now]
    return not ts or now - max(ts) > KOREA_QUIET


def korea_watch():
    """[2026-12-26] 12/25 15:13 한국 배당판 탭만 전송이 멈춰 그 뒤 5경주가 추천 없이 지나갔는데 아무도 몰랐다 → PC 에 경고창(경주당 1번 · 방송 화면에는 안 나간다)."""
    told = set()
    while True:
        try:
            now = time.time()
            for post, v, no in korea_races():
                k = (time.strftime("%Y_%m_%d"), v, no)
                if k in told or not 60 <= post - now <= KOREA_LEAD:
                    continue
                p = os.path.join(BASE, "data", "odds_history", "%s_%s_%d경주.json" % k)
                try:
                    sn = json.load(io.open(p, encoding="utf-8")).get("snapshots") or [] if os.path.exists(p) else []
                except ValueError:
                    continue                      # 쓰는 중 — 다음 바퀴에 다시
                if korea_quiet(post, sn, now):
                    told.add(k)
                    m = "[한국 배당판 끊김] %s %d경주 발주 %d분 전인데 배당이 안 들어옵니다. 크롬의 한국 배당판 탭을 열고 F5 를 눌러 주세요." % (v, no, (post - now) // 60)
                    q = subprocess.run(["msg", "*", "/TIME:240", m], capture_output=True, creationflags=0x08000000)
                    log(ev="korea_quiet", race="%s %d" % (v, no), popup=q.returncode == 0)
        except Exception as e:
            log(ev="error", port="korea", err=repr(e)[:200])
        time.sleep(30)


def result_watch():
    """[2026-12-27] 방송이 끝나면 유튜브에 붙일 「결과」 제목과 시간표를 만든다(result_chapters --auto 가 끝났는지·이미 만들었는지 스스로 본다)."""
    while True:
        time.sleep(300)
        try:
            q = subprocess.run([PY, "tools/youtube/result_chapters.py", "--auto"], cwd=BASE, capture_output=True, timeout=280, creationflags=0x08000000)
            if b"DONE" in q.stdout:
                subprocess.run(["msg", "*", "/TIME:600", "[방송 결과] 유튜브에 붙일 제목과 시간표가 준비됐습니다. youtube_out\\results 폴더를 열어 주세요."],
                               capture_output=True, creationflags=0x08000000)
                log(ev="result_chapters", ok=True)
            elif q.returncode:
                log(ev="error", port="result", err=(q.stderr or q.stdout).decode("utf-8", "replace")[-200:])
        except Exception as e:
            log(ev="error", port="result", err=repr(e)[:200])


def after_watch():
    """[2027-01-01 대표 「모든걸 자동화해 경기 끝나고 정리까지도」] 방송이 끝난 날의 다시보기 제목·시간표를 바꾸고 복기 쇼츠를 올린다(after_live 가 할 일이 남았는지 스스로 본다)."""
    while True:
        time.sleep(300)
        try:
            q = subprocess.run([PY, "tools/youtube/after_live.py"], cwd=BASE, capture_output=True, timeout=1700, creationflags=0x08000000)
            out = q.stdout.decode("utf-8", "replace")
            for ln in out.splitlines():
                if ln.startswith("알림 "):
                    subprocess.run(["msg", "*", "/TIME:600", "[경주 뒤 정리] " + ln[3:]], capture_output=True, creationflags=0x08000000)
                    log(ev="after_live", msg=ln[3:][:200])
            if q.returncode:
                log(ev="error", port="after", err=(q.stderr or q.stdout).decode("utf-8", "replace")[-200:])
        except Exception as e:
            log(ev="error", port="after", err=repr(e)[:200])


def loop():
    threading.Thread(target=korea_watch, daemon=True).start()
    threading.Thread(target=recap_watch, daemon=True).start()
    threading.Thread(target=result_watch, daemon=True).start()
    threading.Thread(target=after_watch, daemon=True).start()
    for port in BOARDS:
        threading.Thread(target=guard, args=(port,), daemon=True).start()
    while True:
        try:
            with io.open(os.path.join(BASE, "logs", "broadcast_watch_last.txt"), "w", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
        except Exception:
            pass
        time.sleep(EVERY)


def recap_watch():
    """[2027-01-01] 그날 경주가 모두 끝나면 복기 그림과 글을 만든다(daily_recap --auto 가 끝났는지·이미 만들었는지 스스로 본다)."""
    while True:
        time.sleep(300)
        try:
            q = subprocess.run([PY, "tools/youtube/daily_recap.py", "--auto"], cwd=BASE, capture_output=True, timeout=900, creationflags=0x08000000)
            if b"DONE" in q.stdout:
                subprocess.run(["msg", "*", "/TIME:600", "[오늘의 복기] 그림과 글이 준비됐습니다. youtube_out\\daily 폴더에서 오늘 날짜를 열어 주세요."],
                               capture_output=True, creationflags=0x08000000)
                log(ev="daily_recap", ok=True)
            elif q.returncode:
                log(ev="error", port="recap", err=(q.stderr or q.stdout).decode("utf-8", "replace")[-200:])
        except Exception as e:
            log(ev="error", port="recap", err=repr(e)[:200])


def check():
    R = []
    add = lambda ok, name, note="": R.append((ok, name, note))
    try:
        t = time.time(); st, _ = get("http://127.0.0.1:8011/api/snapshot/health", 25)
        add(st == 200, "본 서버", "응답 %.1f초" % (time.time() - t))
    except Exception as e:
        add(False, "본 서버", str(e)[:60])
    for port, nm in ((8014, "본방송 화면"), (8016, "한국경마 화면")):
        n = len(owners(port))
        add(board_ok(port) and n == 1, nm, "떠 있는 수 %d" % n)
    try:
        st = json.loads(get("http://127.0.0.1:8014/api/stat")[1])
        add(st.get("banned_hit", 0) == 0, "금칙어 걸린 횟수", str(st.get("banned_hit", 0)))
    except Exception as e:
        add(False, "화면 계수", str(e)[:60])
    try:
        d = json.load(io.open(os.path.join(BASE, "data", "today_schedule.json"), encoding="utf-8"))
        today = d.get("ymd") == time.strftime("%Y%m%d")
        tr = d.get("tracks") or []
        c = [x for x in tr if x.get("sport") == "cycle"]; h = [x for x in tr if x.get("category") == "japan_local"]
        add(today and bool(h or c), "오늘 일정", "지방경마 %d곳 · 경륜 %d곳%s" % (len(h), len(c), "" if today else " · 어제 일정임(자정 직후면 정상)"))
        add(None if not c else True, "경륜", "일정이 없어 화면 두 칸 모두 지방경마" if not c else "정상")
        now = time.time()
        kr = korea_races()
        add(True if kr else None, "한국 경마", "오늘 %d경주 · 첫 발주 %s" % (len(kr), time.strftime("%H:%M", time.localtime(kr[0][0]))) if kr else "오늘 일정 없음")
        live = [(r["postEpoch"], x["venue"], r["raceNo"]) for x in h + c for r in x.get("races") or [] if r.get("postEpoch") and 0 < r["postEpoch"] - now < 540]
        for ep, v, no in sorted(live)[:3]:
            p = os.path.join(BASE, "data", "odds_history", "%s_%s_%s경주.json" % (time.strftime("%Y_%m_%d"), v, no))
            age = now - os.path.getmtime(p) if os.path.exists(p) else None
            add(age is not None and age < 120, "배당 수집 %s %sR" % (v, no), "마지막 %s" % ("%d초 전" % age if age is not None else "없음"))
    except Exception as e:
        add(False, "오늘 일정", str(e)[:80])
    obs = shutil.which("obs64") or os.path.exists(r"C:\Program Files\obs-studio\bin\64bit\obs64.exe")
    add(bool(obs), "OBS 설치", "")
    add(os.path.exists(os.path.join(os.environ.get("APPDATA", ""), "obs-studio", "basic", "scenes", "Broadcast.json")), "OBS 방송 장면", "")
    ob = os.path.join(os.environ.get("APPDATA", ""), "obs-studio")      # 유튜브 연결 — 키가 「있는지」만 본다(값은 읽어 내보내지 않는다)
    prof, linked = "", False
    try:
        for ln in io.open(os.path.join(ob, "user.ini"), encoding="utf-8-sig"):
            if ln.startswith("ProfileDir="):
                prof = ln.split("=", 1)[1].strip()
        bi = io.open(os.path.join(ob, "basic", "profiles", prof, "basic.ini"), encoding="utf-8-sig").read()
        linked = "[Auth]" in bi and "Type=YouTube" in bi          # 「계정 연결」로 이은 경우(키 대신 로그인)
        linked = linked or bool((json.load(io.open(os.path.join(ob, "basic", "profiles", prof, "service.json"), encoding="utf-8")).get("settings") or {}).get("key"))
    except Exception:
        pass
    add(linked, "OBS 유튜브 연결", "프로필 %s · %s" % (prof or "?", "이어져 있음" if linked else "스트림 키 없음 — OBS 설정 → 방송 → YouTube 에서 넣기"))
    add(shutil.disk_usage(BASE).free > 30e9, "디스크 여유", "%dGB" % (shutil.disk_usage(BASE).free / 1e9))
    q = subprocess.run(["reg", "query", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired"], capture_output=True)
    add(None if q.returncode == 0 else True, "윈도우 업데이트 재시작", "재시작 대기 중 — 방송 전에 미리 재시작" if q.returncode == 0 else "대기 없음")
    try:
        age = time.time() - os.path.getmtime(os.path.join(BASE, "logs", "broadcast_watch_last.txt"))
        add(age < 90, "화면 지킴이", "%d초 전 확인" % age)
    except OSError:
        add(False, "화면 지킴이", "안 떠 있음")
    for ok, n, note in R:
        print("%s %s%s" % ("✅" if ok else ("⚠️" if ok is None else "❌"), n, (" — " + note) if note else ""))
    bad = sum(1 for r in R if r[0] is False)
    print("\n" + ("🟢 방송해도 됩니다" if not bad else "🔴 ❌ %d개를 먼저 해결하세요" % bad))
    return bad


if __name__ == "__main__":
    if "--loop" in sys.argv:
        loop()
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.exit(1 if check() else 0)
