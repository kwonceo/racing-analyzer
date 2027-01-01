# -*- coding: utf-8 -*-
"""[취소 의심] 발주가 가까운데 공식 배당이 한 번도 없고 배당판 숫자도 멈춘 경주를 가려낸다 (2026-12-27).

실사고: 2026-12-27 카나자와 1~3경주가 눈으로 취소됐는데 일정표에는 남아 있었다. 공식 배당은 0틱,
  사설 배당판은 옛 숫자 그대로였고 그 숫자로 만든 추천이 회원 카톡으로 세 번 나갔다.

판정(셋 다 맞을 때만):
  ① 최근 LOOKBACK_SEC 안에 공식 배당 틱이 하나도 없다
  ② 배당판(사설) 틱이 지금도 들어온다(STALE_SEC 안) — 탭이 닫혀 끊긴 것은 여기서 판정하지 않는다
  ③ 그 배당판 숫자가 모든 조합에서 똑같이 FROZEN_SEC 이상(틱 MIN_TICKS 개 이상) 이어졌다
⚠ 공식 수집만 고장 난 날은 ③이 안 맞아(배당판은 움직인다) 카톡이 그대로 나간다.
⚠ 배당이 정상으로 나오다가 발주 직전에 취소된 경주는 못 잡는다(공식 틱이 있으므로).
읽기 전용 순수 함수 — app.py(카톡)와 live_board.py(방송 화면)가 같은 규칙을 쓴다.
"""
LOOKBACK_SEC = 1800.0
STALE_SEC = 150.0
FROZEN_SEC = 240.0      # 11/27~12/27 3,233경주 소급: 120·180·240초 모두 발동 3건(카나자와 1~3R) · 결과 있는 경주를 막은 것 0건 → 가장 엄격한 값
MIN_TICKS = 3
OFFICIAL = ("oddspark", "netkeiba", "keirinjp", "keirin.jp", "keiba")


def is_official(src):
    s = str(src or "").lower()
    return "private" not in s and any(k in s for k in OFFICIAL)


def _sig(q):
    try:
        return tuple(sorted((str(k), round(float(v), 2)) for k, v in q.items() if v))
    except (AttributeError, TypeError, ValueError):
        return None


def suspect(snapshots, now):
    """odds_history 의 snapshots → None(정상·판정 안 함) / {"ticks", "sec"}(취소 의심)."""
    T = [s for s in snapshots or [] if isinstance(s, dict) and s.get("quinella")
         and now - LOOKBACK_SEC <= (s.get("t") or 0) <= now]
    if not T or any(is_official(s.get("src")) for s in T):
        return None
    T.sort(key=lambda s: s["t"])
    last = T[-1]
    if now - last["t"] > STALE_SEC:
        return None
    sig = _sig(last["quinella"])
    if not sig:
        return None
    same = []
    for s in reversed(T):
        if _sig(s["quinella"]) != sig:
            break
        same.append(s["t"])
    sec = same[0] - same[-1]
    if len(same) < MIN_TICKS or sec < FROZEN_SEC:
        return None
    return {"ticks": len(same), "sec": round(sec)}


# ── 한국 경주 (2027-01-01 대표 「다시 보내기」) ──
# 공식 배당이 따로 들어오지 않아 배당판이 사실상 유일한 출처다. 화면이 끝난 경주에 머물면 낡은 숫자로 카톡이 나간다.
# 12/25~1/01 55경주, 발주 5분 전 기준: 배당 0틱 9 · 기록 없음 1 · 멈춤 4(부산 3·4·6, 제주 4). 정상 경주의 최장 무변화는 285초.
KOREA_FROZEN_SEC = 360.0


def korea_stale(snapshots, now):
    """한국 경주 → None(지금 배당을 믿고 보낼 수 있음) / {"why"}(배당이 없거나 낡음). 일본과 달리 기록이 없으면 막는다:
    같은 이름의 지난주 경주 배당이 저장소에 남아 있을 수 있다."""
    T = sorted((s for s in snapshots or [] if isinstance(s, dict) and s.get("quinella")
                and (s.get("t") or 0) <= now), key=lambda s: s["t"])
    if not T:
        return {"why": "오늘 배당 0틱"}
    age = now - T[-1]["t"]
    if age > STALE_SEC:
        return {"why": "배당이 %d초째 안 들어옴" % age}
    sig, since = _sig(T[-1]["quinella"]), T[-1]["t"]
    for s in reversed(T):
        if _sig(s["quinella"]) != sig:
            break
        since = s["t"]
    if now - since > KOREA_FROZEN_SEC:
        return {"why": "배당이 %d초째 그대로" % (now - since)}
    return None
