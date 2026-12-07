# -*- coding: utf-8 -*-
"""회원 추천 「발주 전 지문 → 결과 뒤 공개」 증거 장부.

대표 2026-12-07 「우리가 추천했다는 내역을 어떻게 보여주나 · 의심할 수도 있다」 → 「깃허브로」
  · 경주 전: 카톡이 나간 즉시 그 메시지의 지문(SHA-256)만 한 줄 적는다 — 내용은 안 보인다(회원 몫 보호)
  · 결과 뒤: 원문 + 비밀 덧붙임(nonce)을 적는다 — 누구나 같은 지문이 나오는지 다시 계산해 볼 수 있다
  · 증명력은 **GitHub 가 받은 시각**에서 나온다(로컬 커밋 시각은 고칠 수 있다) ⇒ 지문은 받는 즉시 push 해야 한다
지문 = sha256( sentAt | raceKey | phase | 본문(링크 줄 제거) | nonce )   — nonce 는 줄마다 새로 만든 무작위 32바이트(hex)
nonce 는 공개 전까지 <BASE>/youtube_out/proof_secret/ 에만 둔다(youtube_out 은 gitignore) · 🔒 화면·로그에 찍지 않는다

사용:
  python tools/youtube/proof_ledger.py --once [--push]     # 한 번 훑기
  python tools/youtube/proof_ledger.py --loop [--push] [--start-now]   # 10초마다 · --start-now = 오늘 이미 나간 건 안 올림(사용자 세션에서 — 서버(SYSTEM)는 push 를 못 한다)
  LIVE_BOARD_BASE=<운영 폴더>  ·  PROOF_REPO=<증거 저장소 로컬 경로>(기본 <BASE>/youtube_out/proof_repo)
"""
import os, sys, io, re, json, time, hashlib, secrets, subprocess

BASE = os.environ.get("LIVE_BOARD_BASE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KAKAO_DIR = os.path.join(BASE, "data", "kakao_sent")
RES_DIR = os.path.join(BASE, "data", "race_results")
SECRET_DIR = os.path.join(BASE, "youtube_out", "proof_secret")
REPO = os.environ.get("PROOF_REPO") or os.path.join(BASE, "youtube_out", "proof_repo")
REVEAL_AFTER = 120          # 결과 파일이 생기고 이 초가 지나면 공개(배당 확정 대기 없음 — 착순만 있으면 된다)
STAT = {"commit": 0, "reveal": 0, "push_ok": 0, "push_fail": 0}

_URL = re.compile(r"https?://|www\.", re.I)


def _scrub(text):
    """사설·링크 줄은 공개하지 않는다(방송 규칙과 같다). 지문도 이 본문으로 만든다."""
    return "\n".join(l for l in (text or "").splitlines() if not _URL.search(l)).strip()


def _digest(e, nonce):
    s = "|".join([e["sentAt"], e["raceKey"], e["phase"] or "", _scrub(e.get("text")), nonce])
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _jload(p, dflt):
    try:
        with io.open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return dflt


def _jsave(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60,
                          env=dict(os.environ, GCM_INTERACTIVE="never", GIT_TERMINAL_PROMPT="0"))


def _ensure_repo():
    if not os.path.isdir(os.path.join(REPO, ".git")):
        os.makedirs(REPO, exist_ok=True)
        _git("init", "-q", "-b", "main")
        # 🔒 공개 저장소라 작성자 이름·메일이 그대로 드러난다 — 개인 메일을 쓰지 않고 중립 이름만 둔다
        _git("config", "user.name", "proof-ledger")
        _git("config", "user.email", "proof-ledger@localhost")
        io.open(os.path.join(REPO, "README.md"), "w", encoding="utf-8").write(README)
        io.open(os.path.join(REPO, "verify.py"), "w", encoding="utf-8").write(VERIFY)
        _git("add", "README.md", "verify.py")
        _git("commit", "-q", "-m", "증거 장부 시작")


def _key(e):
    return "%s|%s|%s" % (e.get("sentAt"), e.get("raceKey"), e.get("phase"))


def start_now(ymd8):
    """이미 나간 발송은 장부에 안 올린다 — 경주 뒤에 올린 지문은 증명력이 없어 오히려 오해를 산다."""
    sec_p = os.path.join(SECRET_DIR, ymd8 + ".json")
    sec = _jload(sec_p, {})
    n = 0
    for e in _jload(os.path.join(KAKAO_DIR, ymd8 + ".json"), []) or []:
        if e.get("raceKey") and e.get("sentAt") and _key(e) not in sec:
            sec[_key(e)] = {"skip": True, "revealed": True}
            n += 1
    _jsave(sec_p, sec)
    return n


def scan(ymd8, push=False):
    """ymd8 = 20261207. 새 발송은 지문 줄, 결과가 난 경주는 공개 줄."""
    _ensure_repo()
    sends = [e for e in (_jload(os.path.join(KAKAO_DIR, ymd8 + ".json"), []) or [])
             if e.get("kakaoOk") is not False and e.get("raceKey") and e.get("sentAt")]
    sec_p = os.path.join(SECRET_DIR, ymd8 + ".json")
    sec = _jload(sec_p, {})          # key -> {nonce, hash, revealed}
    day = "%s-%s-%s" % (ymd8[:4], ymd8[4:6], ymd8[6:])
    commits_p = os.path.join(REPO, day, "commits.txt")
    reveals_p = os.path.join(REPO, day, "reveals.jsonl")
    os.makedirs(os.path.dirname(commits_p), exist_ok=True)
    new_c, new_r = [], []
    for e in sends:
        k = _key(e)
        if k in sec:
            continue
        nonce = secrets.token_hex(32)
        h = _digest(e, nonce)
        sec[k] = {"nonce": nonce, "hash": h, "revealed": False}
        new_c.append("%s\t%s\t%s\t%s" % (e["sentAt"], e["raceKey"], e.get("phase") or "", h))
    ymd_ = "%s_%s_%s" % (ymd8[:4], ymd8[4:6], ymd8[6:])
    now = time.time()
    for e in sends:
        k = _key(e)
        s = sec.get(k)
        if not s or s["revealed"]:
            continue
        rp = os.path.join(RES_DIR, "%s_%s.json" % (ymd_, e["raceKey"].replace(" ", "_")))
        if not os.path.exists(rp) or now - os.path.getmtime(rp) < REVEAL_AFTER:
            continue
        rec = {"sentAt": e["sentAt"], "raceKey": e["raceKey"], "phase": e.get("phase") or "",
               "text": _scrub(e.get("text")), "nonce": s["nonce"], "sha256": s["hash"]}
        assert _digest(e, s["nonce"]) == s["hash"]
        s["revealed"] = True
        new_r.append(json.dumps(rec, ensure_ascii=False))
    if not (new_c or new_r):
        return 0, 0
    _jsave(sec_p, sec)               # 🔴 비밀을 먼저 저장하고 그다음 공개 저장소에 쓴다(반대면 지문만 남고 nonce 를 잃는다)
    if new_c:
        with io.open(commits_p, "a", encoding="utf-8") as f:
            f.write("\n".join(new_c) + "\n")
    if new_r:
        with io.open(reveals_p, "a", encoding="utf-8") as f:
            f.write("\n".join(new_r) + "\n")
    _git("add", day)
    msg = "%s 지문 %d · 공개 %d" % (day, len(new_c), len(new_r))
    r = _git("commit", "-q", "-m", msg)
    if r.returncode != 0:
        print("commit 실패:", (r.stderr or r.stdout or "")[-200:])
    else:
        STAT["commit"] += len(new_c)
        STAT["reveal"] += len(new_r)
    if push:
        p = _git("push", "-q", "origin", "main")
        STAT["push_ok" if p.returncode == 0 else "push_fail"] += 1
        if p.returncode != 0:
            print("push 실패:", (p.stderr or "")[-200:])
    return len(new_c), len(new_r)


README = """# 경주 전 추천 지문 장부

회원에게 카카오톡으로 나간 추천을 **경주 전에** 지문(SHA-256)으로 먼저 올리고, **결과가 나온 뒤** 원문을 공개합니다.

- `YYYY-MM-DD/commits.txt` — 발송 즉시 올리는 줄: `발송시각  경주  구분  지문`
- `YYYY-MM-DD/reveals.jsonl` — 결과 뒤 공개: 원문과 비밀 덧붙임(nonce)
- 지문 = sha256(`발송시각|경주|구분|본문|nonce`)
- 지문 줄이 이 저장소에 **언제 들어왔는지**는 GitHub 커밋·푸시 기록으로 누구나 볼 수 있습니다.
  공개된 원문으로 지문을 다시 계산해 같으면, 그 추천은 그 시각 이전에 이미 정해져 있던 것입니다.

확인: `python verify.py 2026-12-07`

빗나간 경주도 똑같이 공개됩니다. 배당·적중 판정은 주최 측 공식 확정 결과 기준입니다.
"""

VERIFY = r'''# -*- coding: utf-8 -*-
import sys, json, hashlib, io
day = sys.argv[1]
commits = {}
for l in io.open(day + "/commits.txt", encoding="utf-8"):
    p = l.rstrip("\n").split("\t")
    if len(p) == 4:
        commits[p[3]] = p
ok = bad = miss = 0
for l in io.open(day + "/reveals.jsonl", encoding="utf-8"):
    r = json.loads(l)
    h = hashlib.sha256("|".join([r["sentAt"], r["raceKey"], r["phase"], r["text"], r["nonce"]]).encode("utf-8")).hexdigest()
    if h != r["sha256"]:
        bad += 1; print("불일치", r["raceKey"], r["sentAt"])
    elif h not in commits:
        miss += 1; print("지문 줄 없음", r["raceKey"], r["sentAt"])
    else:
        ok += 1
print("일치 %d · 불일치 %d · 지문 없음 %d · 아직 미공개 %d" % (ok, bad, miss, len(commits) - ok))
'''


def main():
    push = "--push" in sys.argv
    if "--start-now" in sys.argv:
        print("이전 발송 건너뜀", start_now(time.strftime("%Y%m%d")))
    if "--loop" in sys.argv:
        while True:
            try:
                c, r = scan(time.strftime("%Y%m%d"), push)
                if c or r:
                    print(time.strftime("%H:%M:%S"), "지문", c, "공개", r, STAT)
            except Exception as ex:
                print("오류:", repr(ex)[:200])
            time.sleep(10)
    ymd8 = next((a for a in sys.argv[1:] if re.fullmatch(r"\d{8}", a)), time.strftime("%Y%m%d"))
    print(scan(ymd8, push), STAT)


if __name__ == "__main__":
    main()
