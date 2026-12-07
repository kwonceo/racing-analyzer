# 한국·홍콩의 AI 경마/경륜 예측 서비스 — 운영 주체·채널·사업 모델·방법·법적 한계

> 조사일 2026-12-07 · 도구 호출 약 20회 · 웹 검색 요약과 원문 열람을 구분해 적었다.
> 「(원문 확인)」 = 페이지를 직접 열어 읽음 · 「(검색 요약)」 = 검색 결과 요약만 보고 원문은 열지 못함 → 인용 전에 재확인 필요.
> 베팅 조언이 아니라 사실 정리다.

---

## 1. 한국 공식 기관(KRA·국민체육진흥공단)은 AI/데이터 예측 서비스를 제공하는가

### Takeaway
경륜·경정(국민체육진흥공단)은 **이미 공식 AI 순위 예측 서비스(「AI Pick」)를 운영**한다. 한국마사회(KRA)는 2026년 12월 현재 **공식 AI 경마 예측 서비스를 내놓지 않았고**, AI 전환(AX) 계획과 생성형 AI 경마정보 챗봇은 계획 단계다. 대신 두 기관 모두 공공데이터포털에 경주 데이터를 공개한다.

### Cited Findings
**국민체육진흥공단(경륜·경정)**
- 2025-03-04 경륜·경정 누리집 전면 개편과 함께 AI 기반 「순위 예측 서비스」를 도입. 머신러닝으로 과거 경주 정보·선수별 전력·전법을 분석해 순위를 예측한다고 설명. 정확도 수치는 기사에 없음. 별도 분석 기능은 「스피드온 이용자 상위 5% 수준의 적중률·환급률」이라고 홍보했으나 숫자는 제시하지 않음. (원문 확인) — [쿠키뉴스](https://www.kukinews.com/article/view/kuk202503090063)
- 학술 논문 요약에 따르면 「AI Pick」은 한국스포츠경영전략연구원이 개발해 공단 온라인 채널에 탑재한 경주 승자 예측 서비스. 경륜은 합성곱 신경망(CNN), 경정 플라잉 스타트는 로지스틱 회귀, 온라인 스타트는 다층신경망이 가장 성능이 좋았다고 보고. 출시 후 홈페이지 접속자가 유의하게 늘었다는 내용 포함. (검색 요약) — [교보 스콜라](https://scholar.kyobobook.co.kr/article/detail/4010071001820); [earticle](https://www.earticle.net/Article/A472302)
- 2023년 22회차~2024년 32회차 경륜 58개 회차를 대상으로, AI Pick 조회 수가 회차별 매출과 연관된다는 연구가 있음(조회 수는 공단 경륜경정총괄본부 제공, 매출·적중률·환급률은 스피드온 수집). (검색 요약) — [교보 스콜라](https://scholar.kyobobook.co.kr/article/detail/4010071001820)
- 공공데이터: 경륜 경주 순위 결과(경주일·회차·1~3위·승식별 배당률, 2022년부터 연간 갱신으로 변경), 경정 경주결과순위 API(1~6위), 경정 출주표 데이터 공개. (검색 요약) — [data.go.kr 845582](https://www.data.go.kr/data/845582/linkedData.do); [data.go.kr 15107808](https://www.data.go.kr/data/15107808/openapi.do); [data.go.kr 15124330](https://www.data.go.kr/data/15124330/fileData.do)

**한국마사회(KRA)**
- 2025-08 마사회는 「인공지능 전환(AX)을 위한 정보화전략계획(ISP)」을 추진: 2025-08 컨설팅 사업자 선정, 2025-09~연말 약 3억 원 예산으로 전략 수립, 2026년부터 전사 AI 시스템 구축. 초점은 업무 효율화·고객 서비스·AI 거버넌스. **예측 서비스는 언급 없음.** 현재 AI 활용 분야는 심판(판정)·불법경마 단속·말 건강 진단·재난 예방. (원문 확인) — [스포츠경향 2025-08-16](https://sports.khan.co.kr/article/202508161436003)
- 「생성형 AI 기반 경마정보 제공」(이용자가 챗봇에 질문하면 AI가 실시간 분석해 답함), 2026년 AI 공통 기반, 2027년 경마 특화 AI 모델 개발 로드맵이 보도됨. (검색 요약 · 원문 미열람, 어느 기사인지 특정 못 함) — [경기일보 2025-11-02](https://www.kyeonggi.com/article/20251102580104); [매일신문 2025-12-26](https://www.imaeil.com/page/view/2025122610243530842)
- 마사회는 경주계획·경주성적 등을 「AI 학습용 자료」로 공공데이터포털에 공개. (검색 요약) — [한국마사회_경마성적정보](https://www.data.go.kr/data/15173120/openapi.do?format=md); [한국마사회_경주계획정보](https://www.data.go.kr/data/15173122/openapi.do?format=md)
- 앱스토어의 「모두의 경마 PLUS+」는 마사회 공식 정보를 가공한 **제3자 앱**(마사회 앱 아님) — 최근 3개월 통계·과거 8경기 그래프. (검색 요약) — [App Store](https://apps.apple.com/py/app/%EB%AA%A8%EB%91%90%EC%9D%98-%EA%B2%BD%EB%A7%88-plus/id6469000362?l=en-GB)

### Inferences
- 한국 공공 영역에서 「AI 예측」을 이미 회원에게 보여주는 쪽은 경륜·경정이 먼저다. 정확도 수치를 공개하지 않고 「상위 5% 수준」 같은 상대 표현을 쓰는 점은 민간과 크게 다르지 않다.
- 마사회의 AI는 지금까지 「운영·단속」에 쓰이고, 예측은 「챗봇 정보 제공」 형태로 접근하려는 것으로 보인다(공기업이 직접 「이 말을 사라」고 하기 부담스러운 구조로 추정 — 근거 없음, 추정).

### Gaps
- KRA 생성형 AI 경마정보 챗봇의 출시 여부·시점(2026년 하반기 실제 오픈했는지) 확인 못 함.
- AI Pick의 공개 적중률·회수율, 경정 AI Pick 출시일 원문 미확인.

---

## 2. 한국 민간 예상 생태계 — 예상지·060 ARS·유튜브·리딩방·AI 브랜드 서비스

### Takeaway
민간 예상은 오래된 **「무료 미끼 → 유료 060 ARS/문자/예상지」 깔때기** 구조가 중심이고, 유튜브는 유입 창구, 카톡·텔레그램 방·문자 서비스는 결제 창구다. 적중 표시는 **적중 경주만 나열하고 분모(전체 경주·빗나간 경주·구매 조합 수)를 숨기는 방식**이 일반적이다. AI를 전면에 내건 민간 경마 서비스는 확인된 실체가 적다.

### Cited Findings
**060 전화정보서비스(ARS)의 구조**
- 060 전화정보서비스는 전화정보사업자(CP)가 ARS 장비를 설치하고 기간통신사업자의 060 회선을 임차해 증권·스포츠·**경마**·운세 등의 정보를 제공하는 별정통신 서비스. 방송통신위원회는 한국정보통신진흥협회(KAIT)에 심의기구를 두어 060 번호 부여 전 자격을 심사하게 했다. (검색 요약) — [재경일보](https://news.jkn.co.kr/post/704043)
- 신문 경마 예상 칼럼에 「ARS 060」 번호와 검빛닷컴·스포츠경마 같은 예상 사이트가 함께 실리던 관행이 2006~2011년 기사에 남아 있음(오래된 자료). (검색 요약) — [스포츠경향 2006](https://sports.khan.co.kr/article/200609082218393); [스포츠경향 2010](https://sports.khan.co.kr/article/201010071737563/amp)
- **060 정보이용료를 통신사·CP·플랫폼·전문가가 어떻게 나누는지(분배 비율)는 공개 자료로 확인하지 못했다.** 사업자 간 계약 사항으로 보인다. — 검색 실패 근거: [재경일보](https://news.jkn.co.kr/post/704043)

**사례 — 코리아레이스(korearace, 운영사 (주)지에이엠) 전문가 게시판 「손혁」 (2026-11-28 작성글)**
> ⚠ 출처: 사용자(대표)가 붙여 준 실제 페이지 본문. 조사자가 독립적으로 열람·검증하지 못했다(사이트 직접 접속 시 문자 깨짐으로 내용 판독 불가 — [korearace.com](https://www.korearace.com)). 검색에서도 운영사·060 번호 정보가 나오지 않았다 — [검색 결과 근거 없음](https://isplus.com/article/view/isp202609030020).
- 전문가 프로필: 활동 13년 8개월, 금·토·일 서울/영남(부산·영천)/제주 경주를 다룸. (사용자 제공 페이지)
- 운영 구조(4단):
  ① 무료 게시판 글 = 미끼 — 경주마다 「사라질 馬」(인기마 중 빠질 말)·「놓치지 馬」 한두 마리만 공개.
  ② 핵심 경주(서울 4R 「A급/관리마」, 영천 3R·서울 11R 「메인/하이라이트」)는 **060 유료 ARS 음성 예상 「현장 0번」으로만 공개** — 「최종 찍새는 현장을 통해서만 오픈」.
  ③ 문자 서비스 = 무통장입금 결제.
  ④ 유튜브 채널로 유입(구독·좋아요 요청), 중계 경주 표시. (사용자 제공 페이지)
- 성적 표시 방식: **적중한 경주만 나열**(「관통!!」「축하!!」), 라벨은 고배당/중배당/원틀/투틀/전승식, 쌍승·복승·삼복승 배당을 섞어 표기(예: 서울 8R 인기 7위 축 복승 31.6배, 서울 4R 삼복승 163.2배). **분모(전체 경주 수·빗나간 경주)·구매 조합 수·예상 공개 시각 증빙이 없다.** 「인기 1·2위 완전 삭제」 같은 역발상 서사 사용. (사용자 제공 페이지)
- 페이지 하단에 플랫폼 자체 문구 「사행성 조장 글이나 허위/과장 표현에 현혹되지 않도록 주의」. (사용자 제공 페이지)

**기타 민간 채널**
- 앱스토어에 「경마예상지」를 표방하며 예상지 구매 + 무료 정보 앱을 내건 개인 개발 앱이 있다(개발자 자기 설명). (검색 요약) — [App Store 고배당경마](https://apps.apple.com/us/app/%EA%B3%A0%EB%B0%B0%EB%8B%B9%EA%B2%BD%EB%A7%88-%EA%B2%BD%EB%A7%88%EC%98%88%EC%83%81-%EA%B2%BD%EB%A7%88%EA%B2%B0%EA%B3%BC-%EA%B2%BD%EB%A7%88%EC%A0%95%EB%B3%B4-%EA%B2%BD%EB%A7%88%EC%98%88%EC%83%81%EC%A7%80/id1437357376?uo=4)
- 경마 커뮤니티(다음 카페)에 유료 예상 문자 서비스가 고배당 적중 사례를 올리는 글, 그리고 같은 게시판에 **결제 후 연락 두절·출금 불가(「먹튀」) 제보**가 여러 건 있음. (검색 요약) — [다음 카페 게시글](https://m.cafe.daum.net/hihand/BHh4/2768)
- 재능마켓(크몽)에 경마 예상 관련 상품이 등록돼 있음(내용 미열람). (검색 결과만) — [kmong 344665](https://kmong.com/gig/344665); [kmong 564848](https://kmong.com/gig/564848)
- 유튜브 채널 멤버십(월 결제·회원 전용 혜택)은 예상 채널이 쓸 수 있는 공식 유료화 수단. (원 정책 페이지 검색 요약) — [YouTube 고객센터](https://support.google.com/youtube/answer/7636690?hl=ko)

**리딩방 일반(경마 특정 아님)**
- 경찰청 17개월 리딩방 특별단속 7,232건 적발·피해액 8,949억 원 보도. 2025-09-29 「전기통신금융사기 통합대응단」 출범 후 보이스피싱은 감소했으나 투자 리딩방·로맨스 스캠 피해는 증가했다는 분석. (검색 요약) — [경기일보](https://kyeonggi.com/article/20251105580467); [뉴데일리](https://www.newdaily.co.kr/site/data/html/2025/11/24/2025112400095.amp.html)
- 리딩방 70여 명 대부분이 한통속이고 기망 수법이 매뉴얼화돼 있었다는 밀착취재(주식 리딩방). (검색 요약) — [다음/세계일보 2025-12-20](https://v.daum.net/v/20251220090142597)
- 유튜브 채널에 전화번호를 남기게 해 207억 원을 뜯은 리딩방 사기단 검거(투자). (검색 요약) — [보안뉴스](https://m.boannews.com/html/detail.html?idx=138390)

### Inferences
- 한국 유료 경마 예상의 「정직성 문제」는 공통 패턴으로 정리된다: ⓐ 적중만 나열(생존 편향) ⓑ 분모·구매 조합 수 미공개 ⓒ 승식(쌍승·복승·삼복승) 배당 혼합 표기로 회수율 산출 불가 ⓓ 예상 공개 시각 증빙 없음(사후 끼워 넣기 검증 불가) ⓔ 핵심 정보는 060 음성으로만 공개 → 기록이 남지 않아 사후 검증이 구조적으로 불가능.
- 060 ARS 과금은 「적중 여부와 무관하게 통화 시간만큼 매출」이므로, 전문가·플랫폼의 이해가 회원의 회수율이 아니라 **통화 유입량**에 묶인다(구조적 추론, 분배율 미확인).
- 「경마 리딩방」만 따로 집계한 단속 통계는 찾지 못했다 — 주식·코인 리딩방 통계를 경마에 그대로 옮기면 안 된다.

### Gaps
- 코리아레이스·(주)지에이엠의 사업자 정보, 060 정보이용료 단가(초당/분당), 전문가-플랫폼 분배 비율: 공개 자료로 확인 실패. 확인하려면 해당 사이트 하단 사업자정보·이용약관, KAIT 060 심의 자료, 통신사 정산 안내가 필요.
- 「AI」를 브랜드로 내건 한국 민간 경마 예측 서비스의 구체적 실체(운영사·가격·성적) 확인 못 함.
- 경마 전문 유튜브 채널의 대표 사례·구독자 수·라이브 형식: 이번 조사에서 신뢰할 출처를 못 찾음.

---

## 3. 한국 법적 한계 — 한국마사회법·경륜경정법·해외 베팅·유튜브 정책

### Takeaway
한국에서 합법 마권은 **KRA 발매분뿐**이며, 해외 경마(일본 포함) 베팅은 국내에서 공식 사이트를 써도 불법이다. 해외·사설 베팅을 **홍보**하는 것 자체가 한국마사회법 제48조 위반이 될 수 있다. 유튜브는 2025-03부터 미승인 도박 사이트로 유도하는 모든 표현(링크·이미지·구두 언급)과 「수익 보장」 콘텐츠를 금지했다.

### Cited Findings
- 한국마사회법상 KRA 시행 경주·KRA 발매 마권만 합법. **일본 경마 베팅은 국내에서 일본 공식 사이트(라쿠텐 경마 등)를 이용해도 불법**이고 형법상 도박죄에도 해당. 해외 베팅 홍보는 **제48조(유사행위 금지·홍보)** 위반, 영리로 베팅을 중개하면 도박 방조. 해외 마권 구매자는 제51조로 5년 이하 징역 또는 5천만 원 이하 벌금(2021년 기사 기준 · 오래된 자료). (원문 확인) — [일간스포츠 2021-03-05](https://isplus.com/article/view/isp202103050011)
- 법률 칼럼은 제48조 제3항 제1호 위반 시 제50조 제1항 제1호로 **7년 이하 징역 또는 7천만 원 이하 벌금**을 제시 — 2021년 기사(5년/5천만)와 수치가 달라 **개정 시점 차이 가능성**. 현행 조문은 국가법령정보센터 원문 확인 필요. (검색 요약) — [로톡](https://www.lawtalk.co.kr/posts/202949); 상충: [일간스포츠](https://isplus.com/article/view/isp202103050011)
- 경주 중계화면을 사설 사이트에 송출하거나 경주 화면·음성·배당률을 복제·전송하는 행위도 처벌 대상이 될 수 있다는 법률 상담 설명. (검색 요약) — [로톡](https://www.lawtalk.co.kr/posts/202949)
- 2023년 시행령 개정안: 전자마권 발매 근거 신설에 맞춰 대통령령이 정하는 광고에 경고문구 표기 의무, 장관 승인 없는 광고에 과태료 기준 추가. (검색 요약) — [국민참여입법센터 첨부](https://opinion.lawmaking.go.kr/file/download/9364898/K03ZTVRKT8IHV7Z5NP10)
- 불법경마 시장 규모 2025년 기준 약 7.1조 원 추산, 2026-04 한국마사회·경기남부경찰청 불법경마 근절 업무협약. 2024년 이후 불법경마 사이트 단속이 전체의 41%에 집중됐다는 국회 의원실 분석. (검색 요약) — [스포츠경향 2026-04-12](https://sports.khan.co.kr/article/202604120458003)
- 경마 경기 중계를 틀고 판돈 1,700억 원 규모 도박판을 운영한 일당 검거. (검색 요약) — [헤럴드경제/다음 2025-09-25](https://v.daum.net/v/20250925184651608)
- 경찰청 국가수사본부 사이버도박 특별단속(2024-11~2025-10) 3,544건·5,196명 검거, 314명 구속. (검색 요약) — [경향신문](https://www.khan.co.kr/article/202606111200011)
- **유튜브 정책**: 2025-03-19부터 링크·이미지·텍스트·로고·**구두 언급**으로 미승인 도박 사이트로 유도하는 콘텐츠 금지. 구글 승인 사이트라도 **「수익 보장」을 약속하는 콘텐츠는 삭제 가능**. 온라인 카지노 콘텐츠는 비로그인·18세 미만에게 비공개(스포츠 베팅·대면 도박 묘사는 예외). (검색 요약, 다수 매체 일치) — [ABC7](https://abc7.com/post/youtube-cracks-down-gambling-videos-trying-lure-viewers-unapproved-sites/15976808/); [Gamblinginsider](https://www.gamblinginsider.com/?p=72149)
- 2025-11-17부터 구글 미검증 사이트의 실제 돈 온라인 도박 콘텐츠 업로드 금지·카지노형 게임 연령 제한이라는 보도가 있으나 **단일 출처**. — [Covers](https://www.covers.com/industry/youtube-to-tighten-gambling-content-advertising-rules-nov-1-2025)

### Inferences
- 한국에서 일본 경마·경륜 예측을 공개 방송·유료 판매할 때 가장 큰 위험은 「예측」 자체보다 **해외 베팅을 유도·홍보하는 것으로 해석되는 표현**(구매 권유, 베팅 사이트 언급·링크, 결제 경로 안내)이다(제48조 해석에 기반한 추론 · 법률 자문 필요).
- 유튜브 정책상 「사설판 이름·주소 언급」과 「적중·수익 보장 문구」는 각각 독립적인 삭제 사유가 된다.
- 예상 정보 「유료 판매」 자체를 직접 금지하는 조항(유사투자자문업과 같은 신고제)은 경마 분야에서는 찾지 못했다 — 060·문자 예상 업계가 오래 존속한 배경으로 보이나 확인되지 않음.

### Gaps
- 경륜·경정법(경륜·경정법 제29조 등 유사행위 금지)의 현행 조문과 벌칙 원문 미확인.
- 경마 예상 정보 유료 판매에 대한 직접 규제 여부(표시광고법·전자상거래법 적용 판례 포함) 미확인.
- 「경마 리딩방」 단독 단속 사례 기사 찾지 못함.

---

## 4. 홍콩 — HKJC 공식 분석 도구, 컴퓨터 팀(신디케이트), AI 팁스터

### Takeaway
홍콩은 **Benter 이후 컴퓨터 팀이 토트(패리뮤추얼) 풀을 크게 움직이는 시장**이고, 막판 배당 급락은 「팁」이 아니라 「팀 모델의 가격 교정」으로 설명된다. HKJC는 공식 「AI 팁스터」를 내지는 않았지만 AI 마권 선택 단말기·AI 생성 레이스카드 등 **AI 보조 도구**를 도입·예고했다.

### Cited Findings
**역사(오래된 자료 포함)**
- Bill Benter와 Alan Woods는 1984년 홍콩으로 이주해 수학 모델로 승자를 예측. HKJC는 단일 트랙·많은 경주·긴 과거 데이터가 있어 적합했다. Benter는 1994년 모델을 발표했고, 이후 신디케이트가 늘어 시장이 「효율적」이 됐다. Benter는 경주마당 약 17개 데이터 포인트를 썼다(다른 덜 권위 있는 출처는 120개+). Benter 누적 수익 약 10억 달러. (검색 요약) — [Wikipedia](https://www.Wikipedia.org/wiki/Bill_Benter); [Guinness World Records 2025-08](https://www.guinnessworldrecords.com/news/2025/8/a-billion-dollars-off-the-ponies-how-a-statistician-became-the-most-profitable-gambler); [casino.org](https://www.casino.org/blog/bill-benter/)
- HKJC는 결과와 무관하게 수수료(풀의 18%)를 떼므로 신디케이트 베팅을 환영했고, 신디케이트 이익은 「정보 없는」 일반 베터의 손실에서 나온다. 성공 모델·컴퓨팅 구축 비용 100만 달러 이상. HKJC는 발주 직전 최종 배당으로 지급(조기 가격 고정 불가). (원문 확인 · 2019-11-20 글) — [CDC Gaming Reports](https://cdcgaming.com/commentaries/syndicates-algorithms-and-beating-the-horses-in-hong-kong/)

**현재(2024~2026)**
- 2026-01-19 칼럼(전 기수 Shane Dye): 컴퓨터 팀은 **가능한 한 늦게** 베팅한다(패독·게이트 행동 정보 확보, 일반 자금이 따라붙어 가격이 깎이는 것 방지). 막판 배당 이동은 대부분 「팁이 아니라 가격 교정」. 모델상 고평가된 말이면 **한 경주에 여러 마리**를 산다. 조교사·기수 의견은 무시하고 「가격이 틀렸는가」만 본다. 작업은 폼 분석·리플레이·트랙 패턴 태깅·시험주행·구간 기록·타 지역 정보 수집 → 모델러가 가격화. 팀 규모 200명 이상인 경우도 있음. **리베이트(대형 베팅 할인)** 가 일반 베터 대비 우위. 「brown lamp」 = 배당 50% 하락 표시. 예: Akashvani 조기 40배+ → 발주 17배. (원문 확인) — [Idol Horse](https://idolhorse.com/horse-racing-news/hong-kong/pro-punters-computer-teams-and-what-those-late-price-moves-really-mean/)
- HKJC는 컴퓨터 보조 베팅(CAW) 고객에게 부과하는 요율을 단계적으로 올려 왔고, 그 결과 CAW 매출은 줄었을 수 있으나 수익은 늘었다는 분석. CAW 비중이 너무 커지면 풀을 「잠식」하는 임계가 있다는 논의. (검색 요약) — [Thoroughbred Daily News](https://www.thoroughbreddailynews.com/computer-assisted-wagering-different-worlds-different-fixes/)
- HKJC 디지털 플랫폼의 풀 계산 지연으로 막판 배당 변동이 생긴다는 불만, 동시발매(commingling)·시뮬캐스트가 현지 매출을 끌어내린다는 HKJC CEO 언급. (검색 요약) — [Gambling.com](https://www.gambling.com/news/hong-kong-jockey-club-probes-local-turnover-decline)
- FY24 경마 매출 1,361억 홍콩달러(전년 대비 -3.1%), 축구가 경마 매출 추월. HKJC는 불법 베팅이 홍콩 경마 매출의 약 10%를 갉아먹는다고 언급. 2025/26 시즌 commingling 매출 344억 홍콩달러(+8.3%). (검색 요약) — [ASGAM](https://www.asgam.com/index.php/2024/09/06/higher-football-betting-duty-drags-hong-kong-jockey-club-income-down-by-10-5-in-fy24-pushes-community-contributions-to-record-high/); [SCMP](https://www.scmp.com/news/hong-kong/hong-kong-economy/article/3277230/illegal-betting-saps-10-hong-kong-racing-turnover-jockey-club-says); [RTHK 2026-07-16](https://news.rthk.hk/rthk/en/component/k2/1862494-20260716.htm)

**AI 서비스·팁스터**
- 2024-08 HKJC는 「경마판 ChatGPT」(Andrew Harding 전무)와 AI 생성 레이스카드·AR 경주마 성적 표시 계획을 발표. (검색 요약) — [Gambling Insider](https://www.gamblinginsider.com/news/26609/hong-kong-jockey-club-to-introduce-chatgpt-of-horseracing); [SBC News](https://sbcnews.co.uk/retail/2024/08/30/hkjc-ai-race-cards/)
- 해피밸리 The Beat·Vantage에 기수·조교사·주로 상태 등을 입력해 데이터를 확인하는 「AI 기반 Horse Selection Station」 설치, 2025/26 시즌 디지털 베팅 도구 업그레이드. (검색 요약) — [Gambling Insider](https://www.gamblinginsider.com/news/31057/hkjc-enhances-digital-betting-tools-ahead-of-new-racing-season)
- 미국 Horse Racing Nation이 2025년 「Hong Kong AI play」 칼럼 연재(자체 머신러닝·고급 분석) — 검색 요약상 HKJC 후원 콘텐츠. HKJC 자체 팁스터는 아님. (검색 요약 · 후원 관계 원문 미확인) — [HRN](https://amp.horseracingnation.com/news/Hong_Kong_AI_play_Were_singling_this_price_play_in_the_trifecta_123)
- HKJC 방송팀은 사람 팁스터의 경주별 선택을 공개한다. (검색 요약) — [SEN 2025-11-09](https://www.sen.com.au/news/2025/11/09/hong-kong-racing-sunday-selections-at-sha-tin-9-11)
- HKJC는 특정 말에 갑자기 대량 베팅이 들어오면 이를 알린다(배당 급락 표시). (검색 요약) — [casino.org](https://www.casino.org/blog/bill-benter/); 표시 방식(brown lamp=50% 하락)은 [Idol Horse](https://idolhorse.com/horse-racing-news/hong-kong/pro-punters-computer-teams-and-what-those-late-price-moves-really-mean/)

### Inferences
- 홍콩 사례는 「막판 급락 = 정보」라는 해석이 컴퓨터 팀이 지배적인 토트 시장에서는 「모델들이 이미 가격을 교정한 결과」일 수 있음을 보여준다 — 늦은 급락을 따라 사는 전략의 우위는 풀에 반영된 뒤라 작다는 함의(추론).
- HKJC의 AI 도입은 「예측을 대신 해 주는 팁」보다 **데이터 탐색 보조·팬 경험** 방향이다.

### Gaps
- HKJC 매출 중 컴퓨터 팀(CAW) 비중 공식 수치 — 찾지 못함.
- HKJC 리베이트 프로그램의 공식 내용(대상·요율) — 확인 못 함(리베이트 존재는 칼럼 언급 수준).
- HKJC의 팁스터 규정(유료 팁 판매 규제, 홍콩 도박조례상 불법 베팅 광고 조항) — 이번 조사에서 원문 못 찾음.
- 홍콩의 공개 AI 팁스터 유료 서비스(가격·성적 공개 방식) — 신뢰할 출처 없음.

---

## 5. 분석 방법과 학술·대회 (한국 중심)

### Takeaway
한국 학술 연구는 KRA·공단 공개 데이터로 **그래디언트 부스팅·랭킹 모델(CatBoost·LightGBM·XGBoost·LambdaMART)** 을 비교하는 단계이며, 랭킹 지표가 높아도 베팅 적중률과 일치하지 않는다는 점이 반복 확인된다. 공공데이터 활용 「경마 예측 대회」는 이번 조사에서 확인하지 못했다.

### Cited Findings
- KRA 공개 2024-05~2025-04 경주 9,140건으로 6개 머신러닝 모델의 우승 확률 예측 비교: CatBoost가 순위 정확도(NDCG 0.8895)·상위권 정확도(MAP 0.4204) 최고, **베팅 시뮬레이션에서는 LightGBM·XGBoost가 더 높은 적중률** — 랭킹 지표가 베팅 적중과 직결되지 않음. 주요 변수: 최근 5경주 성적·부담중량·마령. (원문 확인 · 2026-07 보도) — [세계일보](https://www.segye.com/newsView/20260706500126)
- 서울 경주 데이터 연구: LambdaMART·CatBoost Ranker가 Random Forest보다 우수, SHAP 분석상 최근 성적·직전 경주 기록·조교 횟수·질병 이력이 핵심 변수. (원문 확인, 같은 기사) — [세계일보](https://www.segye.com/newsView/20260706500126)
- 경륜 CNN·경정 로지스틱 회귀/다층신경망(AI Pick 관련 연구). (검색 요약) — [교보 스콜라](https://scholar.kyobobook.co.kr/article/detail/4010071001820)
- 2022년 학술대회 경마 예측 논문(koreascience) 존재. 내용 미열람. (검색 결과만) — [koreascience CFKO202232249518440](https://www.koreascience.or.kr/article/CFKO202232249518440.pdf); 2017년 경륜 관련 논문 — [koreascience JAKO201719363358526](https://koreascience.kr/article/JAKO201719363358526.pdf)
- 홍콩 컴퓨터 팀의 입력: 폼·리플레이·트랙 패턴·시험주행·구간 기록·타 지역 정보, 의사결정 기준은 「모델 가격 > 시장 가격」. (원문 확인) — [Idol Horse](https://idolhorse.com/horse-racing-news/hong-kong/pro-punters-computer-teams-and-what-those-late-price-moves-really-mean/)
- Benter 계열 모델의 출발점: Bolton & Chapman(1986) 다항 로짓 → Benter(1994) 발표 논문. (원문 확인) — [CDC Gaming Reports](https://cdcgaming.com/commentaries/syndicates-algorithms-and-beating-the-horses-in-hong-kong/)

### Inferences
- 한국 학술 연구는 대부분 「적중률·순위 지표」를 보고하고 **시장 배당 대비 기대수익(회수율)** 을 핵심 지표로 쓰는 경우가 드물다 — 홍콩 컴퓨터 팀의 「가격이 틀렸는가」 기준과 대비된다(추론, 원문 전수 확인은 안 함).
- 배당 흐름(odds flow)을 입력으로 쓰는 한국 학술 연구는 이번 조사에서 확인하지 못했다.

### Gaps
- 공공데이터 활용 경마·경륜 예측 경진대회(데이콘 등) 개최 여부 — 확인 못 함.
- KCI·RISS 논문의 회수율(ROI) 보고 여부 전수 확인 못 함.
- 기타 아시아(일본·싱가포르·마카오) AI 예측 서비스 — 이번 범위에서 조사하지 않음(일본은 별도 조사자 담당으로 가정).
