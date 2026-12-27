# -*- coding: utf-8 -*-
"""오버레이 분석을 방송 화면용으로 추린다 (2026-12-27 대표 「오른쪽 오버레이 정보들도 같이 보여주면 좋겠다」).

입력은 analysis_log 한 건뿐(읽기 전용 · 추천·판정 무영향). 오버레이 글을 그대로 옮기지 않고 저장된 값으로 새로 쓴다 —
오버레이에는 「지금 사세요」「추천 필수」 같은 말이 섞여 있어 방송에 그대로 낼 수 없다.

🔴 한국 경주(korea=True)는 역배열·신호 수·확신도·급락 복병을 내지 않는다. 12/26~27 서울 7경주 실측:
   쌍승 배당은 마사회 첫 값 하나가 발주 직전까지 그대로이고 복승만 새로 들어온다 → 「역배열」은 멈춘 쌍승과 움직인 복승을 견준 값이고,
   첫 배당판 틱에서는 출처가 바뀌며 37.0 → 3.3배 같은 가짜 급락이 생긴다. 신호 수·확신도에도 이 둘이 들어간다.
   한국의 돈 움직임은 배당판 값끼리만 견준 korea_board._odds_view 의 move 를 쓴다.
"""
import re

MAX_KEY, MAX_DARK = 3, 3
_REV = re.compile(r"실질 1착: (\d+)번|실질순위 역전: (\d+)번")


def _ints(xs):
    out = []
    for x in xs or []:
        try:
            x = int(x)
        except (TypeError, ValueError):
            continue
        if x not in out:
            out.append(x)
    return out


def _dark(cp, key):
    """복병 — 오버레이와 같이 신호가 있는 말만. 출전마 절반 넘게 신호가 붙으면 구별이 안 되는 것이라 내지 않는다
    (12/27 미즈사와 1R: 배당판이 앞 경주 값을 띄우던 구간 때문에 12두 전부에 급락 신호가 붙었다)."""
    rows = []
    for h in cp.get("darkHorsePicks") or []:
        if not isinstance(h, dict) or h.get("no") is None:
            continue
        a, s, f = int(h.get("anomCount") or 0), bool(h.get("smartMoney")), bool(h.get("forced"))
        if a or s or f:
            rows.append((3 if s and (f or a >= 10) else 2 if f or a >= 10 or s else 1, a, int(h["no"]), s))
    n = len(_ints(cp.get("rosterNos"))) or int(cp.get("raceHorseCount") or 0)
    if n and len(rows) * 2 > n:
        return []
    rows.sort(key=lambda r: (-r[0], -r[1], r[2]))
    return [{"h": no, "why": "자금 유입" if s else "배당 급락"} for _p, _a, no, s in rows if no not in key]


def facts(an, korea=False):
    """→ {key, dark, sig, conf, trio, out, noForm} 또는 None(유력마가 아직 없을 때)."""
    cp = (an or {}).get("corePicks") or {}
    key = _ints(cp.get("keyHorses") or (an or {}).get("keyHorses"))[:MAX_KEY]
    if not key:
        return None
    sb = cp.get("summaryBox") or {}
    out = {"key": key, "dark": [], "sig": None, "conf": None,
           "trio": [{"c": _ints(t.get("combo")), "ins": bool(t.get("ins"))} for t in (sb.get("trios") or [])[:2]
                    if isinstance(t, dict) and len(_ints(t.get("combo"))) == 3],
           "out": [h for h in _ints([e.get("no") for e in sb.get("excluded") or [] if isinstance(e, dict)]) if h not in key],
           "noForm": bool(cp.get("formMissing"))}
    if korea:
        return out
    dark = _dark(cp, key)
    for s in an.get("signals_detected") or []:
        m = _REV.search(str((s or {}).get("detail") or ""))
        lead = int(m.group(1) or m.group(2)) if m else None
        if lead and lead not in key and lead not in [d["h"] for d in dark]:
            dark.append({"h": lead, "why": "역배열"})
    g = cp.get("raceGrade") or {}
    try:
        out["sig"] = int(g["signalCount"])
        out["conf"] = round(float(g["confidence"])) or None
    except (KeyError, TypeError, ValueError):
        pass
    out["dark"] = dark[:MAX_DARK]
    return out
