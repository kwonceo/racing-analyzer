# -*- coding: utf-8 -*-
"""배당 레이스 — 마감 10분 동안 돈이 몰리는 말이 앞으로 치고 나가는 세로 영상 30초(2027-01-01 견본).

사용  python tools/youtube/odds_race.py 2026_12_20 "미즈사와 10경주" 2 출력.mp4     (마지막 숫자 = 주인공 말)
      python tools/youtube/odds_race.py 자료.json 출력.mp4                          (--dump 로 만들어 둔 자료)
      python tools/youtube/odds_race.py 2026_12_20 "미즈사와 10경주" 2 자료.json --dump

말의 위치 = 공식 복승 배당에서 계산한 인기 비율(그 말이 든 조합의 1/배당 합 ÷ 전체 합). 상상한 전개가 아니라 저장된 배당이다.
공식 출처 틱만, 발주 뒤 틱은 쓰지 않는다. 카톡 추천이나 사설 배당판은 읽지 않는다. 경주가 끝난 뒤에만 만든다.
"""
import gzip, json, math, os, struct, subprocess, sys, tempfile, wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kakao_cards import page, E, RED, FOOT   # noqa: E402
from channel_front import _ph, _kdate        # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
SRC_OK = ("oddspark", "keiba.go.jp", "netkeiba")
SPAN = 10.0      # 분


def collect(day, rk, hero, root=ROOT):
    base = os.path.join(root, "data", "%s", "%s_%s.json" % (day, rk.replace(" ", "_")))
    p = base % "odds_history"
    d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else json.load(gzip.open(p + ".gz", "rt", encoding="utf-8"))
    res = (json.load(open(base % "analysis_log", encoding="utf-8")).get("result") or {})
    order = [res.get(k) for k in ("1st", "2nd", "3rd")]
    dl = float(d.get("deadline_epoch") or 0)
    dl = dl / 1000 if dl > 1e11 else dl
    if not dl or not all(order):
        raise SystemExit("발주 시각이나 결과가 없습니다: " + rk)
    S = {}
    for s in (d.get("archive_snapshots") or []) + (d.get("snapshots") or []):
        m = (dl - (s.get("t") or 0)) / 60
        if s.get("src") not in SRC_OK or not 0 <= m <= SPAN + 2:
            continue
        h = {}
        for k, v in (s.get("quinella") or {}).items():
            if v and float(v) > 1:
                for x in k.split("+"):
                    h[x] = h.get(x, 0) + 1 / float(v)
        if len(h) > 3:
            t = sum(h.values())
            S[round(m, 2)] = {k: round(v / t * 100, 2) for k, v in h.items()}
    T = [[m, S[m]] for m in sorted(S, reverse=True)]
    if len(T) < 6 or T[0][0] < 7 or T[-1][0] > 1.5:
        raise SystemExit("마감 10분의 공식 배당이 모자랍니다: " + rk)
    return {"day": day, "rk": rk, "hero": int(hero), "order": [int(x) for x in order], "s": T}


def rank(h, k):
    return sorted(h, key=lambda x: -h[x]).index(str(k)) + 1


def html(D):
    H, S = str(D["hero"]), D["s"]
    nos = sorted({k for _, h in S for k in h}, key=int)
    r0, r1 = rank(S[0][1], H), rank(S[-1][1], H)
    pos = D["order"].index(D["hero"]) + 1 if D["hero"] in D["order"] else 0
    LH = min(98, 1080 // len(nos))
    lanes = "".join("<div class='ln%s' style='top:%dpx'><i></i><div class=h id=h%s><span class=e>🏇</span><b>%s</b></div></div>" % (" me" if n == H else "", 330 + i * LH, n, n) for i, n in enumerate(nos))
    css = """body{background:#B98F62}section{position:absolute;inset:0;opacity:0}
.top{position:absolute;left:0;right:0;top:0;height:330px;background:#111;color:#fff}.top p{position:absolute;white-space:nowrap}
.top .a{left:44px;top:110px;font-weight:700;font-size:44px}.top .c{left:40px;top:172px;font:400 128px/1 BH}
.top .u{right:40px;top:112px;font-weight:700;font-size:38px;text-align:right;line-height:1.35}
.ln{position:absolute;left:0;right:0;height:%(lh)dpx;border-bottom:3px solid rgba(255,255,255,.34);overflow:visible}
.ln i{position:absolute;inset:0;background:repeating-linear-gradient(90deg,rgba(0,0,0,.055) 0 46px,transparent 46px 190px);background-position:var(--g,0) 0}
.ln.me i{background-color:%(r)s}
.h{position:absolute;left:0;top:0;height:100%%;display:flex;align-items:center;flex-direction:row-reverse}
.h b{font:400 %(nf)dpx/1 BH;background:#fff;color:#111;min-width:%(nw)dpx;text-align:center;padding:.16em .18em .06em;border-radius:10px}.me .h b{background:#111;color:#fff}
.e{font-size:%(ef)dpx;line-height:1;display:inline-block;margin-left:10px}
.sl{position:absolute;left:0;right:0;top:%(st)dpx;bottom:0;background:%(r)s;color:#fff}.sl p{position:absolute;left:40px;white-space:nowrap}
.sl .b{top:40px;font:400 150px/1 BH;letter-spacing:-.03em}.sl .s{top:214px;font:400 64px/1.2 BH}
.sl .f{top:330px;font-size:30px;font-weight:700}
#in{background:%(r)s;color:#fff}#in .ph,#end .ph{position:absolute;left:0;right:0;top:0;height:900px;background:linear-gradient(0deg,rgba(0,0,0,.75),transparent 45%%),url('%(ph)s') 50%% 50%%/auto 100%%}
.dt{position:absolute;left:0;top:180px;background:#111;color:#fff;font:400 120px/1 BH;padding:.23em .32em .15em}.wh{position:absolute;left:0;top:346px;background:#fff;color:#111;font:400 100px/1 BH;padding:.23em .4em .14em}
#in h1{position:absolute;left:36px;top:800px;font-size:178px;line-height:1.1;letter-spacing:-.035em}
#end{background:#111;color:#fff}#end h1{position:absolute;left:40px;top:770px;font-size:250px;line-height:1.1;letter-spacing:-.03em}#end .o{position:absolute;left:44px;top:1080px;font:400 110px/1.2 BH}
#end .w{position:absolute;left:44px;top:1260px;font:400 76px/1.3 BH;white-space:pre-line}#end .f{position:absolute;left:44px;top:1560px;font-size:30px;font-weight:700;color:#ddd}
""" % {"lh": LH, "r": RED, "nf": LH * .56, "nw": LH * .86, "ef": LH * .92, "st": 330 + LH * len(nos), "ph": _ph("corner")}
    hook = "인기 %d위 말이\n경주 직전\n%d위로" % (r0, r1)
    b = """<section id=run><div class=top><p class=a>%s %s</p><p class=c id=clk></p><p class=u>앞에 있을수록<br>돈이 많이 몰린 말<br>공식 배당 기준</p></div>%s
<div class=sl><p class=b id=cap></p><p class=s id=sub></p><p class=f>%s</p></div></section>
<section id=in><div class=ph></div><span class=dt>%s</span><span class=wh>%s</span><h1>%s</h1></section>
<section id=end><div class=ph></div><h1>%s</h1><p class=o>결과 %s</p><p class=w>돈이 몰려도\n늘 들어오지는 않습니다</p><p class=f>%s</p></section>""" % (
        _kdate(D["day"]), E(D["rk"]), lanes, E(FOOT), _kdate(D["day"]), E(D["rk"]), hook,
        "%s번 %d착" % (H, pos) if pos else "%s번은<br>3착 밖" % H, " - ".join(map(str, D["order"])), E(FOOT))
    js = """<script>
const S=%s,N=%s,H=%s,$=i=>document.getElementById(i),cl=x=>Math.max(0,Math.min(1,x)),es=x=>{x=cl(x);return x*x*(3-2*x)};
const MAX=Math.max(...S.flatMap(s=>Object.values(s[1])));
// 영상 3~22초 = 마감 10분 전~발주. 마지막 2분을 길게 보여 준다
const mins=t=>{const u=cl((t-3)/19);return u<.45?S0-(S0-2)*u/.45:2-2*(u-.45)/.55},S0=Math.min(10,S[0][0]);
const at=m=>{let i=0;while(i+1<S.length&&S[i+1][0]>=m)i++;const c=S[i],p=S[i-1]||c,k=es((c[0]-m)/(m<2?.16:.5)),o={};N.forEach(n=>{const a=p[1][n]||0,b=c[1][n]||0;o[n]=a+(b-a)*k});return [o,c[1]]};
window.draw=t=>{$('in').style.opacity=t<2.8?1:0;$('run').style.opacity=t>=2.8&&t<24?1:0;$('end').style.opacity=t>=24?1:0;
 const m=mins(t),[o,c]=at(m),go=es((t-2.8)/1.2);
 N.forEach((n,i)=>{const e=$('h'+n),x=(12+ (1080-250)*(o[n]/MAX)*go);e.style.transform='translateX('+x+'px)';
  e.firstChild.style.transform='scaleX(-1) translateY('+(t<22?Math.sin(t*19+i*1.7)*%d:0)+'px) rotate('+(t<22?Math.sin(t*19+i*1.7+1)*5:0)+'deg)'});
 document.body.style.setProperty('--g',(-t*900%%190)+'px');
 const s=Math.round(m*60);$('clk').textContent=t>=22?'출발':Math.floor(s/60)+':'+String(s%%60).padStart(2,'0')+' 전';
 const r=N.slice().sort((a,b)=>o[b]-o[a]).indexOf(H)+1;$('cap').textContent=H+'번 인기 '+r+'위';
 $('sub').textContent=m>7?'마감까지 누가 앞으로 나올까?':m>1.5?'배당이 바뀌면 자리도 바뀝니다':r==1?'막판에 돈이 몰렸습니다':'곧 마감입니다'}
</script>""" % (json.dumps(S), json.dumps(nos), json.dumps(H), max(3, LH // 20))
    return page(1080, 1920, css, b + js)


def sound(path, dur, sr=44100):
    """말발굽 소리(발주가 가까울수록 빨라진다)와 시작·출발 신호."""
    import random
    rnd, S = random.Random(7), [0.0] * (sr * dur)

    def hit(at, f, ln, vol, dec, noise=0.0):
        y = 0.0
        for i in range(int(ln * sr)):
            j = int(at * sr) + i
            if j < len(S):
                x = i / sr
                y = y * .82 + rnd.uniform(-1, 1) * .18
                S[j] += vol * math.exp(-x * dec) * (math.sin(2 * math.pi * f * x) * (1 - noise) + y * noise * 2)
    hit(0.05, 62, .6, .8, 9)
    t = 2.9
    while t < 22:
        step = .5 - .17 * (t - 2.9) / 19
        for k, off in enumerate((0, .1, .2)):
            hit(t + off * step / .5 * 1.3, 88 - 9 * k, .09, .42, 46, .55)
        t += step
    for f in (392, 494, 587):
        hit(22, f, 1.3, .2, 2.6)
    hit(24, 62, .6, .8, 9)
    with wave.open(path, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 30000)) for s in S))


def render(D, out, fps=30, dur=30, only=None, jobs=3):
    """node 의 playwright 와 ffmpeg 가 필요하다(지금은 클라우드에서만 만든다). only=[초…] 면 그 장면만 png 로."""
    t = tempfile.mkdtemp(prefix="odds_race_")
    with open(os.path.join(t, "a.html"), "w", encoding="utf-8") as f:
        f.write(html(D))
    times = [(i, x) for i, x in enumerate(only)] if only else [(i, i / fps) for i in range(fps * dur)]
    js = ("const{chromium}=require('playwright');(async()=>{const b=await chromium.launch(),A=%s;await Promise.all([...Array(%d).keys()].map(async w=>{"
          "const p=await b.newPage({viewport:{width:1080,height:1920}});await p.goto('file://%s/a.html');await p.evaluate(()=>document.fonts.ready);"
          "for(const[i,t]of A.filter((_,i)=>i%%%d==w)){await p.evaluate(t=>draw(t),t);await p.screenshot({path:'%s/f'+String(i).padStart(4,'0')+'.jpg',type:'jpeg',quality:92})}}));await b.close()})()"
          % (json.dumps(times), jobs, t, jobs, t))
    subprocess.run(["node", "-e", js], check=True)
    if only:
        return t
    sound(t + "/a.wav", dur)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", t + "/f%04d.jpg", "-i", t + "/a.wav", "-c:v", "libx264", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
    return out


def main(a):
    dump = "--dump" in a
    a = [x for x in a if x != "--dump"]
    if len(a) == 2:
        D, out = json.load(open(a[0], encoding="utf-8")), a[1]
    elif len(a) == 4:
        D, out = collect(*a[:3]), a[3]
    else:
        raise SystemExit(__doc__)
    if dump:
        json.dump(D, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        render(D, out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1:])
