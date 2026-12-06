# -*- coding: utf-8 -*-
"""방송 리허설 감시 — 실제 경주가 도는 동안 8014 방송 화면을 지켜보고 기록한다(읽기 전용).

    python -u tools/youtube/rehearsal.py --minutes 120

무엇을 보나(폴링 10초):
  ① 장면 전환 — 판마다 wait → live → money → result 가 언제 바뀌는지. 바뀔 때마다 화면 캡처(PNG)
  ② 배당 멈춤 — live 장면인데 마지막 공식 틱이 STALE_SEC 넘게 오래됨
  ③ 빈 판    — live 장면인데 공식 틱 0(사설 틱만 있는 경주 등)
  ④ 결과 지연 — 발주 → 결과가 화면에 뜨기까지 몇 초 · 유지 시간(5분) 안에 안 뜨면 「결과 없음」
  ⑤ 차단 계수 — banned_hit 가 늘면 즉시 기록(방송 금칙어가 화면 직전에 걸린 것)
  ⑥ 응답     — /api/state 가 3초 넘게 걸리거나 실패

기록: youtube_out/rehearsal_<YYYYMMDD>/events.jsonl · 캡처 PNG · 끝나면 summary.md
장면 판정은 화면 JS(modeOf)와 같은 규칙을 파이썬으로 옮긴 것이다 — 화면을 고치면 여기도 고친다.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = "http://127.0.0.1:8014"
POLL = 10
STALE_SEC = 120          # 마지막 공식 틱이 이보다 오래되면 「배당 멈춤」(수집 주기 30초 · 여유 4배)
SLOW_SEC = 3.0


def _get(path, timeout=10):
    t0 = time.time()
    with urllib.request.urlopen(URL + path, timeout=timeout) as r:
        body = json.loads(r.read().decode("utf-8"))
    return body, time.time() - t0


def mode_of(v, now, active_before):
    # 화면 JS modeOf 와 같다(FORCE 제외)
    if not v:
        return "none"
    if v.get("result"):
        return "result"
    if (v.get("post") or 0) - now > active_before:
        return "wait"
    if v.get("money"):
        return "money"
    return "live"


def _browser():
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"):
        if os.path.exists(p):
            return p
    return None


def shot(out_png):
    exe = _browser()
    if not exe:
        return None
    prof = tempfile.mkdtemp(prefix="reh_")
    cmd = [exe, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
           "--user-data-dir=" + prof, "--force-device-scale-factor=1", "--window-size=1920,1080",
           "--virtual-time-budget=6000", "--screenshot=" + os.path.abspath(out_png), URL + "/"]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except Exception:
        return None
    return out_png if os.path.exists(out_png) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=120)
    ap.add_argument("--no-shot", action="store_true")
    a = ap.parse_args()
    out = os.path.join(BASE, "youtube_out", "rehearsal_" + time.strftime("%Y%m%d"))
    os.makedirs(out, exist_ok=True)
    evp = os.path.join(out, "events.jsonl")
    end = time.time() + a.minutes * 60

    def ev(kind, **kw):
        e = {"t": time.strftime("%H:%M:%S"), "ev": kind}
        e.update(kw)
        with io.open(evp, "a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
        print(json.dumps(e, ensure_ascii=False), flush=True)
        return e

    ev("start", minutes=a.minutes)
    prev = {"c": None, "h": None}
    prev_rk = {"c": None, "h": None}
    post_seen = {}           # rk → post epoch
    result_seen = {}         # rk → 결과가 처음 보인 시각
    flagged = set()          # (rk, 문제) 한 번만
    stat0 = None
    polls = slow = fail = 0
    while time.time() < end:
        polls += 1
        try:
            s, dt = _get("/api/state")
        except Exception as x:
            fail += 1
            ev("fail", err=str(x)[:80])
            time.sleep(POLL)
            continue
        if dt > SLOW_SEC:
            slow += 1
            ev("slow", sec=round(dt, 1))
        now = s.get("now") or time.time()
        ab = s.get("activeBefore") or 600
        st = s.get("stat") or {}
        if stat0 is None:
            stat0 = dict(st)
        if st.get("banned_hit", 0) > (stat0.get("banned_hit") or 0):
            ev("banned_hit", n=st.get("banned_hit"))
            stat0["banned_hit"] = st.get("banned_hit")
        modes = {}
        for k in ("c", "h"):
            v = s.get(k)
            m = mode_of(v, now, ab)
            modes[k] = m
            rk = (v or {}).get("rk")
            if rk:
                post_seen[rk] = v.get("post")
                if v.get("result") and rk not in result_seen:
                    result_seen[rk] = now
                    ev("result", panel=k, rk=rk, after_post=int(now - (v.get("post") or now)),
                       order=v["result"].get("order"), quinella=v["result"].get("quinella"))
                if m in ("live", "money"):
                    if not v.get("ticks") and (rk, "empty") not in flagged:
                        flagged.add((rk, "empty"))
                        ev("empty_board", panel=k, rk=rk, privTicks=v.get("privTicks"))
                    lt = v.get("lastT")
                    if lt and now - lt > STALE_SEC and (v.get("post") or 0) > now and (rk, "stale") not in flagged:
                        flagged.add((rk, "stale"))
                        ev("stale", panel=k, rk=rk, age=int(now - lt), ticks=v.get("ticks"))
                if m == "money" and (rk, "money") not in flagged:
                    flagged.add((rk, "money"))
                    ev("money", panel=k, rk=rk, horse=v["money"].get("horse"), combos=v["money"].get("combos"))
            if prev_rk[k] and prev_rk[k] != rk and prev_rk[k] not in result_seen:
                ev("no_result", panel=k, rk=prev_rk[k])
            prev_rk[k] = rk
        if modes != prev:
            png = None
            if not a.no_shot:
                png = shot(os.path.join(out, "%s_c-%s_h-%s.png" % (time.strftime("%H%M%S"), modes["c"], modes["h"])))
            ev("scene", c=modes["c"], h=modes["h"],
               crk=(s.get("c") or {}).get("rk"), hrk=(s.get("h") or {}).get("rk"),
               png=os.path.basename(png) if png else None)
            prev = modes
        time.sleep(POLL)

    # ── 요약 ──
    evs = [json.loads(l) for l in io.open(evp, encoding="utf-8") if l.strip()]
    run = evs[max(i for i, e in enumerate(evs) if e["ev"] == "start"):]
    cnt = {}
    for e in run:
        cnt[e["ev"]] = cnt.get(e["ev"], 0) + 1
    res = [e for e in run if e["ev"] == "result"]
    lag = sorted(e["after_post"] for e in res)
    lines = ["# 방송 리허설 요약 %s" % time.strftime("%Y-%m-%d"),
             "",
             "- 폴링 %d회 · 실패 %d · 3초 초과 %d" % (polls, fail, slow),
             "- 장면 전환 %d · 돈 몰림 %d · 결과 %d · 결과 없음 %d" % (cnt.get("scene", 0), cnt.get("money", 0),
                                                         len(res), cnt.get("no_result", 0)),
             "- 배당 멈춤 %d · 빈 판 %d · 금칙어 차단 %d" % (cnt.get("stale", 0), cnt.get("empty_board", 0),
                                                 cnt.get("banned_hit", 0)),
             "- 발주→결과 표시(초) 중앙 %s · 최대 %s" % (lag[len(lag) // 2] if lag else "-", lag[-1] if lag else "-"),
             "", "## 문제 목록"]
    for e in run:
        if e["ev"] in ("stale", "empty_board", "no_result", "banned_hit", "fail", "slow"):
            lines.append("- %s %s %s" % (e["t"], e["ev"], json.dumps({k: v for k, v in e.items() if k not in ("t", "ev")},
                                                                       ensure_ascii=False)))
    io.open(os.path.join(out, "summary.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
