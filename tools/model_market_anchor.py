# -*- coding: utf-8 -*-
"""시장 출발 확률 모델 오프라인 시험 (Phase 3 · 읽기 전용 · 2026-12-09)

질문: 발주 5분 전 복승 배당이 말하는 확률에서 출발해 보정을 얹으면, 표본 밖 경주에서
      시장보다 정답 조합을 더 잘 맞히는가(로그우도). 그리고 그 차이로 돈이 되는 자리가 생기는가.

모델: 경주 안 조건부 로짓 — 조합 c 의 점수 u_c = α·log p_mkt(c) + β·x_c → 경주 안 softmax
      x_c (전부 T-5 시점에 있던 값만 · 원칙 27):
        band_*    배당대 표식(인기·비인기 편향 보정)
        drift     log(T-5 배당 / T-10 배당) (10분→5분 변화 · 없으면 0 + 표식)
        hdrift    두 말 각각의 「복승 지지율」 10분→5분 변화 합
        pick      T-5 회원 카톡에 실린 조합(발송 기록이 있는 경주만 · 없으면 그 경주는 이 항에 정보 없음)
      시장 기준 = α=1 · β=0
판정: 날짜 앞 2/3 로 맞추고 뒤 1/3 로 잰다(표본 밖) · 경주 단위 부트스트랩 · 뒤 1/3 을 다시 둘로 갈라 같은 방향인지
돈:   표본 밖에서 「모델 확률 × T-5 배당」이 문턱을 넘는 조합만 샀을 때 회수(공식 확정 배당 · 1조합 1구좌 · 정제 없음)
참고: T-2 시장(마감 2분 전 배당)의 로그우도 — 막판 정보가 얼마나 큰지(5분 전에는 못 쓰는 값)

사용: python tools/model_market_anchor.py [시작 끝]   (기본 2026_08_15 2026_12_08)
      데이터는 한 번 모아 scratch 캐시(--rebuild 로 다시)
"""
import json, glob, os, gzip, math, sys, pickle, random, collections
import numpy as np

ROOT = "C:/Users/Administrator/Desktop/경마분석서버"
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
D0 = ARGS[0] if len(ARGS) > 0 else "2026_08_15"
D1 = ARGS[1] if len(ARGS) > 1 else "2026_12_08"
CACHE = os.path.join(os.environ.get("TEMP", "."), "model_market_anchor_%s_%s.pkl" % (D0, D1))
BANDS = [(1, 3), (3, 5), (5, 10), (10, 20), (20, 50), (50, 100), (100, 1e9)]   # 기준 = 10~20 없이 1~3 을 뺀다


def jl(p):
    for q in (p, p + ".gz"):
        if os.path.exists(q):
            try:
                return json.load(gzip.open(q, "rt", encoding="utf-8") if q.endswith(".gz") else open(q, encoding="utf-8"))
            except Exception:
                return None


def qmap(q):
    m = {}
    try:
        it = q.items() if isinstance(q, dict) else [("+".join(map(str, e["combo"])), e["odds"]) for e in q]
        for k, v in it:
            ns = tuple(sorted(int(x) for x in str(k).replace("-", "+").split("+")))
            o = float(v)
            if o > 0 and len(ns) == 2:
                m[ns] = min(o, m.get(ns, o))
    except Exception:
        pass
    return m


def snap(oh, lo, hi):
    best = None
    for s in (oh.get("archive_snapshots") or []) + (oh.get("snapshots") or []):
        if not isinstance(s, dict) or not s.get("quinella"):
            continue
        if s.get("odds_suspect") or s.get("baseline_reset") or s.get("next_race_blocked"):
            continue
        mb = s.get("minutes_before")
        if isinstance(mb, (int, float)) and lo <= mb <= hi:
            best = s
    return best


def kakao_t5():
    out = {}
    for f in glob.glob(ROOT + "/data/kakao_sent/2026*.json"):
        ymd = os.path.basename(f)[:8]
        try:
            xs = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        xs = xs if isinstance(xs, list) else list(xs.values())
        for x in xs:
            if not isinstance(x, dict) or x.get("phase") != "T-5":
                continue
            rk = str(x.get("raceKey") or "").strip()
            cs = set()
            for q in (x.get("quinellas") or []):
                try:
                    cs.add(tuple(sorted(int(n) for n in q["combo"])))
                except Exception:
                    pass
            if rk and cs:
                out[(ymd, rk)] = cs
    return out


def build():
    k5 = kakao_t5()
    races = []
    for f in sorted(glob.glob(ROOT + "/data/analysis_log/2026_*.json")):
        b = os.path.basename(f)[:-5]
        if not (D0 <= b[:10] <= D1):
            continue
        a = jl(f)
        if not a:
            continue
        sp, cat = a.get("sport"), str(a.get("category") or "")
        kind = "경륜" if sp == "cycle" else ("지방" if (sp == "horse" and cat == "japan_local") else None)
        if not kind:
            continue
        res = a.get("result") or {}
        try:
            w = tuple(sorted((int(res["1st"]), int(res["2nd"]))))
            qp = float((res.get("payouts") or {}).get("quinella"))
        except Exception:
            continue
        if not qp > 0:
            continue
        oh = jl(ROOT + "/data/odds_history/" + b + ".json")
        if not oh:
            continue
        s5 = snap(oh, 5, 5)          # 발주 5분 전 분 단위 마지막 틱(회원 T-5 카톡 시점) — 종전 4~6 은 사실상 4분 전이었다
        if not s5:
            continue
        q5 = qmap(s5["quinella"])
        if len(q5) < 6 or w not in q5:
            continue
        s10 = snap(oh, 9, 12)
        later = {m: qmap((snap(oh, m, m) or {}).get("quinella") or {}) for m in (4, 3, 2, 1)}
        ymd = b[:10].replace("_", "")
        rk = b[11:].replace("_", " ")
        races.append(dict(b=b, day=b[:10], kind=kind, w=w, qp=qp, q5=q5,
                          q10=qmap(s10["quinella"]) if s10 else {},
                          later=later, q2=later.get(2) or {},
                          pick=k5.get((ymd, rk))))
    return races


def horse_share(q):
    Z = sum(1 / o for o in q.values())
    h = collections.Counter()
    for (a, b), o in q.items():
        h[a] += (1 / o) / Z
        h[b] += (1 / o) / Z
    return h


FEATS = ["logp"] + ["band_%g" % lo for lo, _ in BANDS[1:]] + ["drift", "drift_na", "hdrift", "pick"]


def race_matrix(r):
    q5 = r["q5"]
    combos = sorted(q5)
    Z = sum(1 / o for o in q5.values())
    h5 = horse_share(q5)
    h10 = horse_share(r["q10"]) if len(r["q10"]) >= 6 else None
    X = np.zeros((len(combos), len(FEATS)))
    for i, c in enumerate(combos):
        o = q5[c]
        X[i, 0] = math.log((1 / o) / Z)
        for j, (lo, hi) in enumerate(BANDS[1:]):
            if lo <= o < hi:
                X[i, 1 + j] = 1
        o10 = r["q10"].get(c)
        if o10:
            X[i, FEATS.index("drift")] = max(-1.0, min(1.0, math.log(o / o10)))
        else:
            X[i, FEATS.index("drift_na")] = 1
        if h10:
            X[i, FEATS.index("hdrift")] = sum(h5[n] - h10.get(n, h5[n]) for n in c)
        if r["pick"] and c in r["pick"]:
            X[i, FEATS.index("pick")] = 1
    y = combos.index(r["w"])
    odds = np.array([q5[c] for c in combos])
    return X, y, odds, combos


def nll_grad_hess(theta, data, need_h=True):
    nll = 0.0
    g = np.zeros_like(theta)
    H = np.zeros((len(theta), len(theta)))
    for X, y, *_ in data:
        u = X @ theta
        u -= u.max()
        e = np.exp(u)
        p = e / e.sum()
        nll -= math.log(p[y] + 1e-300)
        mu = p @ X
        g -= X[y] - mu
        if need_h:
            Xc = X - mu
            H += (Xc * p[:, None]).T @ Xc
    return nll, g, H


def fit(data, mask, l2=1.0):
    k = len(FEATS)
    theta = np.zeros(k)
    theta[0] = 1.0
    idx = [i for i in range(k) if mask[i]]
    for _ in range(30):
        nll, g, H = nll_grad_hess(theta, data)
        g2 = g[idx] + l2 * (theta[idx] - np.eye(k)[0][idx])
        H2 = H[np.ix_(idx, idx)] + l2 * np.eye(len(idx))
        step = np.linalg.solve(H2, g2)
        theta[idx] -= step
        if np.abs(step).max() < 1e-6:
            break
    return theta


def per_race_ll(theta, data):
    out = []
    for X, y, *_ in data:
        u = X @ theta
        u -= u.max()
        p = np.exp(u)
        p /= p.sum()
        out.append(math.log(p[y] + 1e-300))
    return np.array(out)


def boot_ci(d, n=1000, seed=7):
    rng = np.random.default_rng(seed)
    m = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n)]
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


def money(theta, data, races, thr):
    """모델 확률 × T-5 배당 ≥ thr 인 조합을 1구좌씩 산다 · 회수는 공식 확정 배당"""
    tick = hit = 0
    pay = []
    for (X, y, odds, combos), r in zip(data, races):
        u = X @ theta
        u -= u.max()
        p = np.exp(u)
        p /= p.sum()
        for i in np.where(p * odds >= thr)[0]:
            tick += 1
            if i == y:
                hit += 1
                pay.append(r["qp"])
    tot = sum(pay)
    top3 = sum(sorted(pay)[-3:])
    return tick, hit, (100 * tot / tick if tick else 0), (100 * (tot - top3) / tick if tick else 0)


def main():
    if os.path.exists(CACHE) and "--rebuild" not in sys.argv:
        races = pickle.load(open(CACHE, "rb"))
    else:
        races = build()
        pickle.dump(races, open(CACHE, "wb"))
    print("기간 %s ~ %s · 캐시 %s" % (D0, D1, CACHE))
    for kind in ("경륜", "지방"):
        rs = sorted([r for r in races if r["kind"] == kind], key=lambda r: r["day"])
        days = sorted({r["day"] for r in rs})
        cut = days[int(len(days) * 2 / 3)]
        tr = [r for r in rs if r["day"] < cut]
        te = [r for r in rs if r["day"] >= cut]
        dtr = [race_matrix(r) for r in tr]
        dte = [race_matrix(r) for r in te]
        cov10 = sum(1 for r in rs if len(r["q10"]) >= 6) / len(rs)
        covpk = sum(1 for r in rs if r["pick"]) / len(rs)
        cov2 = sum(1 for r in rs if len(r["q2"]) >= 6) / len(rs)
        print("\n================ %s · 경주 %d (맞춤 %d ~%s · 시험 %d %s~) · 보유율 T-10 %.0f%% · T-5 카톡 %.0f%% · T-2 %.0f%%"
              % (kind, len(rs), len(tr), cut, len(te), cut, 100 * cov10, 100 * covpk, 100 * cov2))
        base = np.zeros(len(FEATS))
        base[0] = 1.0
        ll0 = per_race_ll(base, dte)
        models = [
            ("A 배당 기울기만(α)", [1] + [0] * (len(FEATS) - 1)),
            ("B α + 배당대", [1] * (1 + len(BANDS) - 1) + [0, 0, 0, 0]),
            ("C B + 10→5분 변화", [1] * (1 + len(BANDS) - 1) + [1, 1, 1, 0]),
            ("D C + T-5 카톡 조합", [1] * len(FEATS)),
        ]
        half = len(dte) // 2
        print("  시장 그대로 — 시험 경주당 로그우도 %.4f (정답 조합 평균 확률 %.2f%%)" % (ll0.mean(), 100 * np.exp(ll0).mean()))
        for name, mask in models:
            th = fit(dtr, mask)
            ll = per_race_ll(th, dte)
            d = ll - ll0
            lo, hi = boot_ci(d)
            print("  %-22s Δ로그우도/경주 %+.4f [%+.4f, %+.4f] · 시험 앞/뒤 %+.4f / %+.4f · 정답 확률 %.2f%%"
                  % (name, d.mean(), lo, hi, d[:half].mean(), d[half:].mean(), 100 * np.exp(ll).mean()))
            print("      계수 " + " · ".join("%s %.3f" % (FEATS[i], th[i]) for i in range(len(FEATS)) if mask[i]))
            last = th
        # 참고: 더 늦은 시장(5분 전에는 못 쓰는 값) — 4·3·2·1분 전 틱이 모두 있는 시험 경주만(같은 집합)
        def _ll(q, w):
            Z = sum(1 / o for o in q.values())
            return math.log((1 / q[w]) / Z)
        sub = [(r, m) for r, m in zip(te, dte)
               if all(len(r["later"].get(k) or {}) >= 6 and r["w"] in r["later"][k] for k in (4, 3, 2, 1))]
        if sub:
            l5 = np.array([per_race_ll(base, [m])[0] for r, m in sub])
            print("  참고 더 늦은 시장 — %d경주(4~1분 전 틱 모두 보유) · 5분 전 시장 대비 Δ로그우도/경주:" % len(sub))
            print("    " + " · ".join("%d분 전 %+.4f" % (k, (np.array([_ll(r["later"][k], r["w"]) for r, m in sub]) - l5).mean()) for k in (4, 3, 2, 1)))
        # 돈
        print("  돈(시험 경주 · 모델 D · 확률×T-5배당 ≥ 문턱 · 1조합 1구좌 · 공식 확정 배당 · 정제 없음)")
        for thr in (0.9, 1.0, 1.1, 1.2, 1.3):
            t, h, rc, rc3 = money(last, dte, te, thr)
            print("    문턱 %.1f  구좌 %6d · 적중 %5d · 회수 %5.1f%% · 3제외 %5.1f%%" % (thr, t, h, rc, rc3))
        t, h, rc, rc3 = money(base, dte, te, 0.0)
        print("    (비교) 시장 전 조합 1장씩  구좌 %6d · 적중 %5d · 회수 %5.1f%% · 3제외 %5.1f%%" % (t, h, rc, rc3))


if __name__ == "__main__":
    main()
