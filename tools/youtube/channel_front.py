# -*- coding: utf-8 -*-
"""유튜브 채널 첫 화면 그림 — 배너 · 프로필 · 썸네일 · 적중 내역 · 소개 영상(2027-01-01 대표 「대문부터 싹다 변경해봐」).

사용  python tools/youtube/channel_front.py 자료.json 출력폴더 [banner profile thumb wall cards trailer]
자료  {"month","races","hit","cases":[kakao_cards.collect() 결과…],"hits":[{"md","venue","no","combo","pay"}…]}

방향  다른 경마 채널은 사람 사진·말·남색과 금색·「1위」 문구가 대부분이고, 맞았다는 말을 경주가 끝난 뒤에 한다.
      우리는 경주 5분 전에 실제로 나간 카톡이 있다. 그래서 「맞아도 공개, 빗나가도 공개」를 앞에 세운다.
      썸네일은 실제 경주 사진 아래 빨간 면에 사람들이 찾는 말(토요경마 · 일본경마 · 일본경륜)이나 배당 하나를 아주 크게 쓰고, 날짜와 경마장을 함께 적는다.
      노란 바탕은 쓰지 않는다(2027-01-01 대표 「썸네일이 너무 구려서」). 색은 검정 · 흰색 · 빨강, 카톡 카드만 대화방 회청색.
      카카오톡 로고는 쓰지 않는다. 그림에 나오는 조합·시각·배당은 모두 실제 기록이다.
"""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kakao_cards import page, shoot, card, bubble, ampm, is_hit, rk_name, E, ROOM, RED, FOOT   # noqa: E402


def _md(x):
    return "%d/%d" % tuple(int(v) for v in x.split("_")[-2:])


def _plus(x):
    return x.replace("-", "+")


PH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos")   # 사진 출처는 photos/출처.txt (CC BY 2.0)


def _ph(n):
    return "file:///" + os.path.join(PH, n + ".jpg").replace("\\", "/").lstrip("/")


def banner(D):
    """2560x1440. 휴대폰에서도 보이는 가운데 1546x423(왼쪽 507, 위 508) 안에 글을 모두 넣는다. 사진 하나, 문장 하나."""
    css = """body{background:#08090b}.ph{position:absolute;left:1010px;top:330px;width:1550px;height:1034px;background:url('%s') center/cover}
.ph:after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,#08090b 0,rgba(8,9,11,.55) 28%%,transparent 55%%),linear-gradient(180deg,#08090b 0,transparent 14%%,transparent 80%%,#08090b 100%%)}
h1{position:absolute;left:540px;top:522px;font-size:158px;line-height:1.06;color:#fff;text-shadow:0 4px 30px rgba(0,0,0,.7)}h1 i{font-style:normal;color:#FF3B30}
p{position:absolute;left:546px;top:874px;color:#fff;font-weight:700;font-size:42px;line-height:1;white-space:nowrap}""" % _ph("night")
    return page(2560, 1440, css, "<div class=ph></div><h1>맞아도 공개\n<i>빗나가도 공개</i></h1><p>한국경마 · 일본경마 · 일본경륜 예상</p>")


def profile(D):
    css = """body{background:%s}p{position:absolute;left:0;right:0;top:285px;text-align:center;color:#fff;font:400 252px/1 BH;letter-spacing:-.05em;white-space:nowrap}""" % RED
    return page(800, 800, css, "<p>적중왕</p>")


# ── 썸네일: 위는 실제 경주 사진, 아래는 빨간 면에 아주 큰 흰 글자 ──
# 2027-01-01 대표가 보낸 검색 화면에 같은 크기로 끼워 보고 정했다: 다른 채널은 남색·금색 바탕이 대부분이고
# 날짜와 경마장을 크게 쓴다. 그래서 날짜·경마장을 크게 넣고, 바탕은 빨간 면 하나로 구별한다.
# 오른쪽 아래는 유튜브가 영상 길이를 덮어쓰는 자리라 비워 둔다.
TH = """body{background:%s}.ph{position:absolute;left:0;top:0;right:0;height:%dpx;background:linear-gradient(0deg,rgba(0,0,0,.72) 0,transparent 42%%),url('%s') %s/%s no-repeat;%s}
.dt{position:absolute;left:0;top:0;background:#111;color:#fff;font:400 %dpx/1 BH;padding:.23em .32em .15em;white-space:nowrap;letter-spacing:-.02em}
.wh{position:absolute;left:0;top:%dpx;background:#fff;color:#111;font:400 %dpx/1 BH;padding:.23em .46em .14em;white-space:nowrap}
.bg{position:absolute;left:%dpx;top:%dpx;color:#fff;font:400 %dpx/1 BH;letter-spacing:-.035em;white-space:nowrap;text-shadow:0 8px 0 rgba(0,0,0,.3)}
.ln{position:absolute;left:40px;bottom:%dpx;color:#fff;font:400 %dpx/1.12 BH;white-space:pre-line}
.bub{position:absolute;text-align:center}.bub p{font-weight:700;font-size:38px;line-height:1.2;white-space:nowrap}.bub .k{font:400 104px/1.1 BH}"""
MISS = "#111"


def _kdate(x, day=True):
    """'2027_01_02' → '1월 2일 토'"""
    import datetime
    d = datetime.date(*(int(v) for v in x.split("_")[:3]))
    return "%d월 %d일" % (d.month, d.day) + (" " + "월화수목금토일"[d.weekday()] if day else "")


def thumb(photo, date, where, big, line, size=372, pos="50% 50%", zoom="1280px auto", slab=RED, fx="", bub=""):
    """가로 1280x720."""
    css = TH % (slab, 340, _ph(photo), pos, zoom, fx, 112, 155, 80, 28, 282, size, 20, 76) + ".bub{right:36px;top:44px;padding:18px 30px 16px}"
    return page(1280, 720, css, "<div class=ph></div><span class=dt>%s</span><span class=wh>%s</span>%s<p class=bg>%s</p><p class=ln>%s</p>" % (date, where, bub, big, line))


def short(photo, date, where, big, line, size=366, pos="50% 50%", zoom="auto 100%", slab=RED, fx="", bub=""):
    """쇼츠 표지 1080x1920. 위아래 끝은 검색 목록에서 잘리고 「새 동영상」 글자가 덮으므로 글을 안쪽에 둔다."""
    css = TH % (slab, 1180, _ph(photo), pos, zoom, fx, 150, 388, 128, 30, 1050, size, 225, 124) + ".dt{top:180px}.bub{right:50px;top:680px;padding:28px 44px 24px}.bub p{font-size:54px}.bub .k{font-size:170px}"
    return page(1080, 1920, css, "<div class=ph></div><span class=dt>%s</span><span class=wh>%s</span>%s<p class=bg>%s</p><p class=ln>%s</p>" % (date, where, bub, big, line))


LIVE = {"korea": ("dirt", "70% 12%", None, "배당이 뚝 떨어진 말은?"),
        "japan": ("night", "50% 12%", "일본경마", "막판에 돈 몰린 말은?"),
        "keirin": ("keirin", "100% 42%", "일본경륜", "앞에 설 선수는?")}


def thumb_live(kind, date, where):
    """한국은 사람들이 찾는 말이 「토요경마」처럼 요일이라 날짜에서 요일을 뽑아 크게 쓴다."""
    ph, pos, big, line = LIVE[kind]
    return thumb(ph, _kdate(date), E(where), big or _kdate(date)[-1] + "요경마", line, pos=pos)


def _hit_parts(c):
    """맞은 경주는 배당을, 빗나간 경주는 「빗나감」을 가장 크게. 흰 상자는 회원이 받은 카톡의 그 조합이다."""
    hit = is_hit(c)
    k = "+".join(str(x) for x in (sorted(c["order"][:2]) if hit else c["picks"][0]))
    bub = "<div class=bub><p>%s 카톡</p><p class=k>%s</p></div>" % (ampm(c["sent"]), k)
    return hit, _kdate(c["ymd"]), E(rk_name(c)), bub


def thumb_hit(c):
    hit, d, w, bub = _hit_parts(c)
    if hit:
        return thumb("corner", d, w, "%.1f배" % c["pay"], "경주 %d분 전 카톡에 있었다" % round(c["gap"] / 60), size=390, pos="50% 20%", bub=bub)
    return thumb("pack", d, w, "빗나감", "%.1f배, 왜 놓쳤나" % c["pay"], pos="50% 45%", slab=MISS, fx="filter:grayscale(1) contrast(1.1)", bub=bub)


def short_hit(c):
    hit, d, w, bub = _hit_parts(c)
    if hit:
        return short("corner", d, w, "%.1f배" % c["pay"], "경주 %d분 전\n카톡에 있었다" % round(c["gap"] / 60), size=372, bub=bub)
    return short("pack", d, w, "빗나감", "%.1f배\n왜 놓쳤나" % c["pay"], slab=MISS, fx="filter:grayscale(1) contrast(1.1)", bub=bub)


def wall(D, per=46):
    """10배 이상 적중을 하나도 빼지 않고 배당 순으로 싣는다."""
    H = sorted(D["hits"], key=lambda h: (-h["pay"], h["md"]))
    P = [H[i:i + per] for i in range(0, len(H), per)]
    out = []
    for n, p in enumerate(P):
        cell = lambda h: "<div class='x%s'><em>%s</em><span>%s %d</span><b>%s</b><u>%.1f배</u></div>" % (" g" if h["pay"] >= 20 else "", _md(h["md"]), E(h["venue"]), h["no"], _plus(h["combo"]), h["pay"])
        half = (len(p) + 1) // 2
        css = """body{background:#fff;padding:48px 52px 0}h1{font-size:76px}.s{font-size:27px;margin:14px 0 20px}.g2{display:flex;gap:26px}.g2>div{flex:1}
.x{display:flex;align-items:center;height:40px;border-top:2px solid rgba(0,0,0,.28);font-size:23px;white-space:nowrap}.x em{font-style:normal;width:80px}.x span{flex:1}.x b{width:76px;font-weight:700}
.x u{text-decoration:none;font:400 29px/1 BH;width:104px;text-align:right}.g u{color:%s}.ft{position:absolute;left:52px;right:52px;bottom:26px;font-size:21px}.pg{position:absolute;right:52px;top:60px;font-weight:700;font-size:28px}""" % RED
        if len(H) <= 16:                                 # 몇 줄 안 되면 한 줄로 크게
            half = len(p)
            css += ".x{height:58px;font-size:33px}.x em{width:170px}.x b{width:210px}.x u{font-size:46px;width:190px}"
        out.append(page(1080, 1350, css, "<span class=pg>%d / %d</span><h1>%s 카톡,\n10배 이상 맞은 %d경주</h1><p class=s>카톡을 보낸 %s경주 가운데 %s경주는 맞고 <b>%s경주는 빗나갔습니다.</b><br>한 경주에 여러 조합을 보냅니다. %s</p><div class=g2><div>%s</div>%s</div><p class=ft>%s</p>" % (
            n + 1, len(P), D["month"], len(H), format(D["races"], ","), format(D["hit"], ","), format(D["races"] - D["hit"], ","),
            E(D.get("scope") or "일본 지방경마와 경륜, 공식 복승 배당 기준입니다."), "".join(map(cell, p[:half])), "<div>%s</div>" % "".join(map(cell, p[half:])) if p[half:] else "", FOOT)))
    return out


# ── 소개 영상 30초 ────────────────────────────────────────────────────────────
def trailer_html(D):
    c, m = D["cases"][0], next(x for x in D["cases"] if not is_hit(x))
    body = bubble(c)[0]
    k = "+".join(str(x) for x in sorted(c["order"][:2]))
    top = [x for x in D["cases"] if is_hit(x)][1:6]
    tot = "<div class=tot><p class=b>%s, 10배 이상 %d경주</p><p>카톡을 보낸 %s경주 가운데 %s경주는 빗나갔습니다</p></div>" % (D["month"], len(D["hits"]), format(D["races"], ","), format(D["races"] - D["hit"], ","))
    pops = "".join("<div class='bub pop' id=p%d style='left:%dpx;top:%dpx'><p class=a>%s · %s 보냄</p><p class=b>%s <small>%.1f배 적중</small></p></div>" % (
        i, 130 + (i % 2) * 850, 250 + (i // 2) * 250, E(rk_name(x)), ampm(x["sent"]), "+".join(str(v) for v in sorted(x["order"][:2])), x["pay"]) for i, x in enumerate(top))
    css = """body{background:%(y)s}section{position:absolute;inset:0;opacity:0}h1{font-size:150px;line-height:1.12}.mid{position:absolute;left:130px;top:330px}
#s2 .bub{position:absolute;left:150px;top:120px;width:1010px;padding:36px 44px;font-size:33px;line-height:1.46}#s2 .gap{height:16px}#s2 .bub p{opacity:0}mark{background:transparent;color:inherit;border-radius:8px;padding:2px 10px;font-weight:700}mark.on{background:%(r)s;color:#fff}
.side{position:absolute;left:1240px;top:150px;width:600px}.side .l{font-weight:700;font-size:38px}.side .t{font:400 150px/1.15 BH;white-space:nowrap}.side .o{font:400 150px/1.15 BH;white-space:nowrap}
#res{position:absolute;left:1240px;top:480px}#res .stamp{font-size:92px;border-width:11px;margin-top:20px}
.pop{position:absolute;width:780px;padding:26px 36px;opacity:0}.pop .a{font-weight:700;font-size:30px;white-space:nowrap}.pop .b{font:400 92px/1.15 BH;white-space:nowrap}.pop small{font-size:54px;color:%(r)s}
#s3 .tot{position:absolute;left:986px;top:770px;font-weight:700;font-size:33px;white-space:nowrap}.tot .b{font:400 66px/1.3 BH}
#s4{background:#D9D9D6}#s4 .bub{position:absolute;left:150px;top:470px;width:880px;padding:34px 42px;font-size:36px}#s4 h1{position:absolute;left:130px;top:110px;font-size:130px}#s4 .stamp{position:absolute;left:1180px;top:540px;font-size:130px;border-width:14px}#s4 .q{position:absolute;left:1180px;top:760px;font-weight:700;font-size:38px}
#s5{background:#08090b url('%(n)s') right center/auto 100%%}#s5:before{content:'';position:absolute;inset:0;background:linear-gradient(90deg,#08090b 30%%,rgba(8,9,11,.2) 75%%)}#s5 *{color:#fff}#s5 .f{position:absolute;left:134px;bottom:60px;font-size:30px}#s5 .d{font-weight:700;font-size:52px;margin-top:40px}
""" % {"y": ROOM, "r": RED, "n": _ph("night")}
    picks = "".join("<p>%s</p>" % E(" · ".join("+".join(map(str, p)) for p in m["picks"][i:i + 3])) for i in range(0, len(m["picks"]), 3))
    b = """<section id=s0><h1 class=mid>맞았다는 말은\n경주가 끝나면\n누구나 합니다</h1></section>
<section id=s1><h1 class=mid>그래서\n경주 전에 보낸 카톡을\n그대로 보여 드립니다</h1></section>
<section id=s2><div class=bub>%s</div><div class=side><p class=l>%s</p><p class=t id=clk></p><p class=l id=lbl></p></div><div id=res><p class=l style='font-weight:700;font-size:38px'>공식 결과</p><p style="font:400 130px/1.15 BH;white-space:nowrap">%s</p><span class=stamp id=st>%.1f배 적중</span></div></section>
<section id=s3><h1 style='position:absolute;left:130px;top:70px;font-size:110px'>5분 전 카톡에 그대로 있었습니다</h1>%s</section>
<section id=s4><h1>빗나간 카톡도\n숨기지 않습니다</h1><div class=bub><p style='font-weight:700'>%s · %s 보냄</p>%s</div><span class='stamp no' id=no>빗나감</span><p class=q>공식 결과 %s</p></section>
<section id=s5><div class=mid style='top:270px'><h1>맞아도 공개\n빗나가도 공개</h1><p class=d>경주 5분 전에 보낸 카톡, 끝나면 그대로 보여 드립니다</p></div><p class=f>%s</p></section>""" % (
        body, E(rk_name(c)), " - ".join(map(str, c["order"])), c["pay"], pops + tot, E(rk_name(m)), ampm(m["sent"]), picks, " - ".join(map(str, m["order"])), FOOT)
    sec = lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60 + int(s[6:])
    js = """<script>
const A=%d,B=%d,$=i=>document.getElementById(i),cl=x=>Math.max(0,Math.min(1,x)),eo=x=>1-Math.pow(1-cl(x),3);
const T=[[0,3.2],[3.2,6.6],[6.6,17],[17,22],[22,26],[26,30]];
const pop=(e,x)=>{const k=eo(x/.22);e.style.opacity=cl(x/.1);e.style.transform='scale('+(.7+.3*k)+')'};
const slam=(e,x)=>{e.style.opacity=x>0?1:0;e.style.transform='rotate(-7deg) scale('+(1+1.4*(1-eo(x/.18)))+')'};
window.draw=t=>{T.forEach(([a,b],i)=>{$('s'+i).style.opacity=(t>=a&&t<b)||(i==5&&t>=b)?1:0});
 let u=t-6.6,P=document.querySelectorAll('#s2 .bub p');P.forEach((p,i)=>p.style.opacity=u>.15+i*.09?1:0);
 const run=cl((u-3)/3.2),s=Math.round(A+(B-A)*run),f=x=>String(x).padStart(2,'0');
 $('clk').textContent=(Math.floor(s/3600)>12?Math.floor(s/3600)-12:Math.floor(s/3600))+':'+f(Math.floor(s/60)%%60)+':'+f(s%%60);
 $('lbl').textContent=run<=0?'카톡을 보낸 시각':run<1?'발주까지 '+Math.floor((B-s)/60)+'분 '+f((B-s)%%60)+'초':'발주';
 $('res').style.opacity=u>7?1:0;document.querySelectorAll('mark').forEach(m=>m.className=u>7.5?'on':'');slam($('st'),u-7.9);
 for(let i=0;i<%d;i++)pop($('p'+i),t-17.5-i*.55);slam($('no'),t-23.3)}
</script>""" % (sec(c["sent"]), sec(c["post"]), len(top))
    return page(1920, 1080, css, b + js)


def trailer(D, out, fps=30, dur=30):
    """프레임을 그려 mp4 로 묶는다. node 의 playwright 와 ffmpeg 가 필요하다(운영 PC 에서는 만들지 않는다)."""
    import math, struct, tempfile, wave
    t = tempfile.mkdtemp(prefix="trailer_")
    with open(os.path.join(t, "a.html"), "w", encoding="utf-8") as f:
        f.write(trailer_html(D))
    js = ("const{chromium}=require('playwright');(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1920,height:1080}});"
          "await p.goto('file://%s/a.html');await p.evaluate(()=>document.fonts.ready);for(let i=0;i<%d;i++){await p.evaluate(t=>draw(t),i/%d);"
          "await p.screenshot({path:'%s/f'+String(i).padStart(4,'0')+'.jpg',type:'jpeg',quality:92})}await b.close()})()" % (t, fps * dur, fps, t))
    subprocess.run(["node", "-e", js], check=True)
    sr = 44100
    S = [0.0] * (sr * dur)

    def tone(at, freqs, ln, vol, decay):
        for i in range(int(ln * sr)):
            j = int(at * sr) + i
            if j < len(S):
                x = i / sr
                S[j] += vol * math.exp(-x * decay) * sum(math.sin(2 * math.pi * f * x) for f in freqs) / len(freqs)
    for at in (0.1, 3.3):
        tone(at, [196], .5, .25, 7)
    tone(6.7, [880], .16, .3, 22), tone(6.84, [1174], .3, .3, 14)
    for i in range(16):
        tone(9.6 + i * .2, [1400], .03, .12, 120)
    for at in (14.5, 23.3):
        tone(at, [62, 93, 124], .5, .8, 11)
    for i in range(5):
        tone(17.5 + i * .55, [880 + 110 * i, 1320 + 165 * i], .25, .28, 16)
    tone(26.1, [392, 494, 587], 1.6, .35, 2.4)
    with wave.open(os.path.join(t, "a.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 30000)) for s in S))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", t + "/f%04d.jpg", "-i", t + "/a.wav", "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
    return out


def main(a):
    if len(a) < 2:
        raise SystemExit(__doc__)
    D, out, want = json.load(open(a[0], encoding="utf-8")), a[1], a[2:] or ["banner", "profile", "thumb", "wall", "cards", "trailer"]
    o = lambda n: os.path.join(out, n)
    if "banner" in want:
        shoot(banner(D), o("1_배너.png"), 2560, 1440)
    if "profile" in want:
        shoot(profile(D), o("2_프로필.png"), 800, 800)
    if "thumb" in want:
        L = D.get("live") or {}      # {"korea": ["2027_01_02", "서울 · 제주"], "japan": […], "keirin": […]}
        for n, k in (("한국경마", "korea"), ("일본경마", "japan"), ("일본경륜", "keirin")):
            if L.get(k):
                shoot(thumb_live(k, *L[k]), o("3_썸네일_%s.png" % n), 1280, 720)
        for n, c in (("적중", D["cases"][0]), ("빗나감", D["cases"][-1])):
            shoot(thumb_hit(c), o("3_썸네일_%s.png" % n), 1280, 720)
            shoot(short_hit(c), o("3_쇼츠표지_%s.png" % n), 1080, 1920)
    if "wall" in want:
        for i, p in enumerate(wall(D)):
            shoot(p, o("5_적중내역_%d.png" % (i + 1)), 1080, 1350)
    if "cards" in want:
        for i, c in enumerate(D["cases"]):
            shoot(card(c), o("4_카톡_%d_%s_%s.png" % (i + 1, c["rk"].replace(" ", "_"), "적중" if is_hit(c) else "빗나감")), 1080, 1350)
    if "trailer" in want:
        trailer(D, o("6_채널소개영상.mp4"))


if __name__ == "__main__":
    main(sys.argv[1:])
