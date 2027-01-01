# -*- coding: utf-8 -*-
"""[커밋 전 검증 파이프라인 (2026-07-30 신설)] — 단계적 차단.

■ 이게 무엇인가
  확인하는 것: **커밋해도 되는 상태인가.**
  왜 필요한가: 2026-07-30 에 편집 중 `except` 누락으로 서버가 내려간 적이 있고,
    문법 검증을 안 돌린 채 커밋한 이력이 있다.
  쉽게 말하면: 문을 나서기 전 가스·불·문단속을 한 번에 확인하는 체크리스트.

■ 두 등급
  🔴 **차단(blocking)** — 실패하면 `exit 1`. 커밋하면 안 되는 상태다.
     문법 검증 + 기존 테스트(run_report·run_formula·run_flow).
  🟡 **예견된 실패(expected_fail)** — 실패해도 커밋을 막지 않는다.
     아직 고치지 않은 결함을 **재현**하는 테스트라 지금은 실패가 정답이다.
     ⚠ 반대로 **통과하면 경고**를 낸다 — 기대값이 느슨하다는 뜻이기 때문이다.
     동결 구현 후 `EXPECTED_FAIL_SUITES` 에서 빼면 그때부터 차단으로 승격된다.

사용: python tests/run_precommit.py [--json]
"""
import argparse
import ast
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 🔴 [2026-07-31] 종전에는 **하드코딩 목록**이었고 `gemini_forecast.py` 가 빠져 있었다.
#    그래서 문법 오류가 그대로 나갔고, 서버는 `except` 로 삼켜 `_gforecast = None` 인 채
#    **예측 기능만 조용히 꺼진 상태로 하루를 돌았다**(로그 1줄뿐). 침묵 실패 4번째 사례.
#    ⇒ **사람이 목록을 관리하는 구조 자체가 사각지대**다. 자동 탐색으로 바꾼다.
#      새 파일을 만들어도 **자동으로 검사 대상이 된다.**
#    ⚠ 제외할 것만 아래에 둔다. 나머지는 전부 검사한다.
SYNTAX_SCAN_DIRS = [".", "tools", "tests"]          # 루트는 하위 재귀 안 함(1단계만)
SYNTAX_EXCLUDE_DIRS = {"__pycache__", ".git", "backup", "data", "logs",
                       "node_modules", "venv", ".venv", "docs"}
SYNTAX_EXCLUDE_FILES = {
    # 여기에 넣는 것은 **검사 사각지대가 된다.** 넣기 전에 이유를 남길 것.
}


def discover_syntax_targets():
    """검사 대상 .py 를 자동 수집. ⚠ 목록 누락이라는 사각지대 자체를 없앤다."""
    out = []
    for d in SYNTAX_SCAN_DIRS:
        base = os.path.join(BASE, d) if d != "." else BASE
        if not os.path.isdir(base):
            continue
        try:
            names = sorted(os.listdir(base))
        except Exception:
            continue
        for nm in names:
            if not nm.endswith(".py"):
                continue
            rel = nm if d == "." else "%s/%s" % (d, nm)
            if rel in SYNTAX_EXCLUDE_FILES or nm in SYNTAX_EXCLUDE_FILES:
                continue
            if os.path.isfile(os.path.join(base, nm)):
                out.append(rel)
    return out


SYNTAX_TARGETS = discover_syntax_targets()

# 🔴 [2026-07-31] `run_freeze_behavior.py` 를 차단 등급으로 승격.
#    마감 시점 동결이 구현됐으므로 이제부터 복원 경로가 끊기면 커밋을 막는다.
# 🔴 [2026-07-31] `run_smoke_render.py` 추가 — **문법 검사로는 안 잡히는 유형**을 잡는다.
#    실사고: 프롬프트 주석의 `100%)` 가 `%` 포맷과 충돌해 `ValueError` 로 생성이 통째로 죽었다.
#    `ast.parse` 는 통과했고(문법은 완벽) **실행해야만** 드러났다.
BLOCKING_SUITES = ["tests/run_korea_quinella.py", "tests/run_waiting_content.py", "tests/run_report.py", "tests/run_formula.py", "tests/run_flow.py",
                   "tests/run_freeze_behavior.py", "tests/run_smoke_render.py",
                   # 🔴 [2026-07-31] 원칙 16 — 날짜 없는 glob 매칭은 커밋에서 막는다.
                   #    중복 자체는 정상이라 매일 감시하면 영원히 빨간불이 된다(I5 제거·이관).
                   "tests/run_glob_safety.py",
                   # 🔴🔴 [2026-08-05] `run_gate_selfcheck.py` 를 **차단 등급**으로 넣는다.
                   #  왜 차단인가 — 실패했을 때 **회원 화면에 곧바로 나타나는 두 방향**을 잰다:
                   #    ⓐ 오염이 그대로 표시된다(8/4 히로시마 5R·벳푸 6R 유형)
                   #    ⓑ 🔴 **정상 경주가 막힌다** — 대표 지시대로 이쪽이 오염보다 나쁘다.
                   #  그리고 2026-08-04 `import io` 누락처럼 **`except` 가 삼켜 977번 조용히 죽는**
                   #  유형은 문법 검사·다른 회귀가 하나도 못 잡았다. 이 테스트만 결과로 잡는다.
                   #  ⚠ 비용이 낮다 — 네트워크·서버·실전 데이터를 쓰지 않고 임시 디렉터리에서만 돈다.
                   #  ⚠ 위험: app.py 앵커(구간 시작 문자열)가 바뀌면 커밋이 막힌다.
                   #    ⇒ 그때는 **앵커를 고치는 것이 맞다**(구간이 옮겨졌다는 뜻이므로).
                   "tests/run_gate_selfcheck.py",
                   # 🔴🔴 [2026-08-28] **schema contract test** — 차단 등급.
                   #  왜 차단인가 — 같은 유형의 소실이 **네 번** 반복됐다
                   #    (distance/surface/trackCond · corners 계열 · kimarite · declaredStyle).
                   #    전부 **파서는 뽑는데 저장행에서 빠지고 예외가 안 나서 아무도 몰랐다.**
                   #    한 번 소실되면 그 경주는 **소급 불가**다 — 커밋 전에 막는 것이 유일한 방법이다.
                   #  ⚠ 비용이 낮다 — AST 정적 분석만이라 네트워크·서버·실데이터를 쓰지 않는다.
                   #  ⚠ 폐기로 분류하려면 `tools/schema_contract.py` 에 **사유를 반드시 적는다.**
                   #    사유가 비면 그것도 실패다(「실수인지 의도인지」를 구분하기 위해서다).
                   "tests/run_schema_contract.py",
                   # [2026-12-26] 이른 T-2 잠금 · 잠긴 명단의 배당(서울 1경주 오버레이 ↔ 배당판)
                   "tests/run_premature_lock.py", "tests/run_cancel_hold.py",
                   # [2026-12-27] 라이브 채팅 글(배당 변화 · 한 마리 고르기) — 취소 경주 침묵 · 같은 글 두 번 금지 · 금칙어
                   "tests/run_live_chat.py",
                   # [2027-01-01] 방송 자동 시작·종료 — 경주 중에 끄지 않기 · 하루 한 번 · 방송을 두 개 만들지 않기
                   "tests/run_auto_live.py"]

# 🟡 아직 고치지 않은 결함을 재현하는 테스트 — 실패해도 커밋을 막지 않는다.
#
# 🔴 [2026-07-31 발견] `run_freeze_regression.py` 는 **여기서 뺄 수 없다.**
#    그 파일은 **고정 Fixture 만 읽는다** — Fixture 는 *이미 오염된 과거를 찍어둔 사진*이라
#    코드를 고쳐도 **영원히 초록이 되지 않는다.** '역사 기록'이지 '동작 검증'이 아니다.
#    ⇒ 그 파일은 외부 앵커(회원이 받은 카톡 원문)로서 **그대로 보존**하고,
#      동결이 실제로 되는지는 `run_freeze_behavior.py`(위 차단 목록)가 잰다.
EXPECTED_FAIL_SUITES = ["tests/run_freeze_regression.py"]


def _syntax():
    out = []
    for rel in SYNTAX_TARGETS:
        p = os.path.join(BASE, rel)
        if not os.path.exists(p):
            out.append({"target": rel, "ok": None, "msg": "파일 없음(건너뜀)"})
            continue
        try:
            ast.parse(open(p, encoding="utf-8").read())
            out.append({"target": rel, "ok": True, "msg": "문법 정상"})
        except Exception as e:
            out.append({"target": rel, "ok": False, "msg": "%s: %s" % (type(e).__name__, e)})
    return out


def _run(rel):
    p = os.path.join(BASE, rel)
    if not os.path.exists(p):
        return {"suite": rel, "ok": None, "code": None, "msg": "파일 없음(건너뜀)"}
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        # ⚠ Windows 기본 로케일(cp949)로 디코드하면 한글 출력에서 UnicodeDecodeError 가 난다.
        #   하위 프로세스가 UTF-8 로 찍으므로 여기서도 UTF-8 을 명시한다.
        r = subprocess.run([sys.executable, p], cwd=BASE, env=env,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
        tail = (r.stdout or "").strip().split("\n")[-1][:120]
        return {"suite": rel, "ok": (r.returncode == 0), "code": r.returncode,
                "msg": tail or (r.stderr or "").strip().split("\n")[-1][:120],
                "stdout": r.stdout}
    except Exception as e:
        return {"suite": rel, "ok": False, "code": -1, "msg": "%s: %s" % (type(e).__name__, e)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    syn = _syntax()
    blocking = [_run(s) for s in BLOCKING_SUITES]
    expected = []
    for s in EXPECTED_FAIL_SUITES:
        r = _run(s)
        # 예견된 실패 스위트는 내부에서 exit 0 을 내므로, 개별 케이스 통과 수로 판정한다.
        loose = False
        if "run_freeze_regression" in s and r.get("stdout"):
            loose = "예상 밖 통과" in r["stdout"]
        r["looseExpectation"] = loose
        expected.append(r)

    syn_bad = [x for x in syn if x["ok"] is False]
    blk_bad = [x for x in blocking if x["ok"] is False]
    loose = [x for x in expected if x.get("looseExpectation")]
    blocked = bool(syn_bad or blk_bad)

    if a.json:
        print(json.dumps({"syntax": syn, "blocking": blocking, "expectedFail": expected,
                          "blocked": blocked}, ensure_ascii=False, indent=1))
        return 1 if blocked else 0

    print("=" * 74)
    print("커밋 전 검증 파이프라인")
    print("=" * 74)
    print("\n[1] 문법 검증  🔴 차단")
    for x in syn:
        m = "✅" if x["ok"] else ("⏭" if x["ok"] is None else "❌")
        print("   %s %-38s %s" % (m, x["target"], x["msg"]))
    print("\n[2] 기존 테스트  🔴 차단")
    for x in blocking:
        m = "✅" if x["ok"] else ("⏭" if x["ok"] is None else "❌")
        print("   %s %-38s %s" % (m, x["suite"], x["msg"]))
    print("\n[3] 예견된 실패  🟡 차단 안 함 (아직 안 고친 결함을 재현하는 테스트)")
    for x in expected:
        if x.get("looseExpectation"):
            print("   🔴 %-38s 예상 밖 통과 — 기대값이 느슨하다. 재설계 필요" % x["suite"])
        else:
            print("   🟡 %-38s 예견대로 실패(정상)" % x["suite"])
    print("\n" + "=" * 74)
    if blocked:
        print("🔴 커밋 차단 — 문법 %d건 · 테스트 %d건 실패" % (len(syn_bad), len(blk_bad)))
    else:
        print("✅ 커밋 가능")
    if loose:
        print("⚠ 경고: 예견된 실패 스위트가 통과했다 → 기대값 재설계 필요")
    print("=" * 74)
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
