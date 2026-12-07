# 서구(영국·아일랜드·미국·호주) 경마 데이터·예측 사업과 전문 모델러의 분석 방법

> 조사일 2026-12-07 · 웹 검색·원문 열람 기준. 각 항목에 출처 URL을 붙였다. 출처가 없는 것은 「Gaps」로 옮겼다.
> ⚠ 원문을 직접 열어 확인한 것과 검색 요약만 본 것을 구분했다(「요약만」 표기).

## (a) 상용 레이팅·예측 상품 — Timeform · Racing Post · 미국 숫자(Beyer·Thoro-Graph·Ragozin) · Betfair · 호주

### Takeaway
서구 상용 상품의 핵심은 「AI 예측」이 아니라 **사람(핸디캐퍼)이 확정하는 파운드·속도 단위 레이팅**(Timeform·RPR·Beyer)과 그 원자료(시간·구간기록·GPS)다. 거래소(Betfair)는 **모델이 낸 「rated price」를 시장 가격과 나란히 놓고 차이(value gap)를 보여주는 방식**으로 모델을 내놓는다 — 승자를 「맞힌다」가 아니라 「시장보다 싼지 비싼지」를 보여주는 형식이다.

### Cited Findings
**Timeform (영국)**
- Timeform Master Rating = 그 말이 **최적 조건에서 현재 보여줄 수 있다고 보는 수준**을 파운드(lb) 단위로 나타낸 것. 모든 말을 포함하는 이론상의 「universal handicap」 위에 놓이며 「계속 재검토」된다 (원문 열람) — [How Timeform handicaps horses](https://www.timeform.com/horse-racing/features/timeform-ratings/how_timeform_handicaps_horses)
- 제작 절차: 공식 결과 → **컴퓨터가 「difference at the weights」 1차 산출**(거리·주파시간·주로·부담중량·나이·착차 등) → **Timeform 핸디캐퍼가 정확한 수준을 확정** → 새 결과가 나오면 과거 평가도 소급 수정(최근 출주가 없어도 레이팅이 바뀔 수 있음) — [How Timeform handicaps horses](https://www.timeform.com/horse-racing/features/timeform-ratings/how_timeform_handicaps_horses)
- 착차→파운드 환산은 거리·속도에 따라 다름: 빠른 5펀롱은 1마신당 4lb 초과, 그랜드내셔널은 1lb 훨씬 미만. 북미 더트는 별도 환산 — [How Timeform handicaps horses](https://www.timeform.com/horse-racing/features/timeform-ratings/how_timeform_handicaps_horses)
- 사전 정보가 적은 경주는 조교사·혈통·그 경주의 통상 수준·같은 날 다른 경주 대비 시간 같은 **통계적 요인**으로 레이팅을 낸다 — [How Timeform handicaps horses](https://www.timeform.com/horse-racing/features/timeform-ratings/how_timeform_handicaps_horses)
- Timeform 레이팅과 영국경마청(BHA) 공식 레이팅(실제 부담중량을 정하는 값)은 같은 수준이 아닐 수 있다 — [How Timeform handicaps horses](https://www.timeform.com/horse-racing/features/timeform-ratings/how_timeform_handicaps_horses)
- 레이팅 척도: 5펀롱 1마신≈3lb 초과, 10펀롱 2lb, 2마일 1lb. 나이·거리·시기별 Timeform Weight-For-Age(TWFA)로 보정 (요약만) — [How the ratings for a race are calculated](https://www.timeform.com/horse-racing/features/timeform-ratings/How_the_ratings_for_a_race_are_calculated)
- 「Race standardisation」: 같은(또는 유사) 경주의 과거 회차 수준을 기준으로 두수·착차를 보정해 이번 경주 레이팅을 낸다 (요약만) — [Timeform knowledge: race standardisation](https://www.timeform.com/horse-racing/features/rowley/the-timeform-knowledge-race-standardisation-2752015)
- 가격: Timeform Race Passes 월 **£30**(종전 £70에서 인하), 큰 경주일 24시간 £5 — 기사 날짜 불명 (요약만) — [Sporting Life](https://sportinglife.com/racing/news/ultimate-form-guide-for-only-pound30/192190); 인하(£70→£30)는 포럼 글로도 확인되나 날짜 불명 — [The Racing Forum](https://theracingforum.co.uk/forums/topic/timeform-ups-its-prices)

**Racing Post (영국)**
- 디지털 구독 이름이 「Members' Club」에서 **「Racing Post+」**로 바뀜 — [Racing Post](https://racingpost.com/news/introducing-racing-post-the-new-name-for-our-digital-subscriptions-aIrF57G4GouN)
- 최상위 「Ultimate」: 팁·분석·디지털 신문·영상 리플레이 + **RPR(Racing Post Rating)·Topspeed**(속도 기반) + 개인 메모·개인 레이팅 (요약만) — [Help: What is Members Club](https://help.racingpost.com/hc/en-us/articles/209269705-What-is-Members-Club); RPR/Topspeed 표는 「그 주로 상태·거리·경마장에서 누가 최고인가」로 분류해 보여준다 (요약만) — [Racing Post Ultimate](https://view.ceros.com/spotlight/rp-ultimate)
- 가격은 프로모션 중심(첫 3개월 £10/월, 첫 3회 £24.98 등) · 정가 미확인 — [Racing Post 프로모션](https://www.racingpost.com/news/racing-post-members-club-10-a-month-for-three-months-aMzWW5q2HaXY/)

**미국 — 속도 숫자**
- **Beyer Speed Figure**: 최종 주파시간·거리 → **track variant**(그날 주로가 par time 대비 얼마나 빠른가)로 보정. 착차는 beaten-lengths 차트로 환산. 말들의 과거 숫자가 쌓이면 par 대신 「예상 숫자」로 variant를 잡는다 — [Wikipedia: Beyer Speed Figure](https://en.wikipedia.org/wiki/Beyer_Speed_Figure)
- Beyer 척도: 미국·캐나다 정상급 스테이크스 마는 100대, 예외적으로 120대. 기록 133(Groovy, 1987). 1975년 책으로 공개, **Daily Racing Form이 1992년부터 past performances에 게재** — [Wikipedia](https://en.wikipedia.org/wiki/Beyer_Speed_Figure)
- Beyer 한계(문서 기재): 초반 페이스·진로 방해를 반영 안 함, 잔디는 느린 초반으로 신뢰도 낮음, Beyer 본인도 「과거 얼마나 빨리 달렸나」이지 다음 성적 예측은 아니라고 함 — [Wikipedia](https://en.wikipedia.org/wiki/Beyer_Speed_Figure)
- Ragozin·Brown 「sheets」는 Donaldson의 1936년 방법론을 계보로 한다고 Jerry Brown이 밝힘 — [Wikipedia](https://en.wikipedia.org/wiki/Beyer_Speed_Figure)
- **Thoro-Graph 가격**: 전체 데이터 다운로드 일일 상한 — 월·화 $30 · 수~금 $60 · 주말·공휴일·주요 경주일 $85(개별 시트 요청 별도) (원문 열람) — [Thoro-Graph](https://thorograph.com/)

**Betfair (거래소) — 공개 모델과 튜토리얼**
- Betfair Data Scientists 허브(호주)는 **선택된 호주 서러브레드 개최의 전 출주마에 「rated price」를 제공**하고, 고객이 거래소 가격과 비교해 가치 있는 말을 찾도록 한다 (요약만) — [betfair-datascientists.github.io hubPredictionsModel](https://betfair-datascientists.github.io/wagering/hubPredictionsModel) (⚠ 직접 열었을 때 404 — 페이지가 이동/삭제됐을 수 있음)
- 이 모델(검색 결과상 「Kash」 레이팅 모델)의 value gap = **(1 / 모델 배당) − (1 / 시장 가격)**. 최신 버전 기록은 2021-02-28부터, 이전은 데이터 덤프 (요약만) — [Backtesting ratings tutorial](https://betfair-datascientists.github.io/tutorials/backtestingRatingsTutorial)
- 튜토리얼 범위: Betfair 스트림(JSON) 데이터로 레이팅 백테스트(Python/pandas), 허브 레이팅 스크래핑 후 자동 베팅(How to Automate III), Gruss·Cymatic Trader 연동, BSP 분석·예측, flumine 시뮬레이션, Topaz(그레이하운드)·FastTrack 모델링, Spring Racing Datathon — [Betfair Data Scientists 검색 결과 목록](https://betfair-datascientists.github.io/tutorials/How_to_Automate_3), [BSP](https://betfair-datascientists.github.io/tutorials/analysingAndPredictingBSP), [Spring Racing Datathon](https://betfair-datascientists.github.io/modelling/SpringRacingDatathon/)
- 「Intro to modelling」은 먼저 백·레이 베팅과 거래소 시장 읽기 기초를 다지라고 권한다 — [Intro to modelling](https://betfair-datascientists.github.io/modelling/howToModel)

**영국 구간기록·GPS**
- **Total Performance Data(TPD)**: 번호천(number cloth)에 센서를 넣어 **GPS만으로** 구간기록·경주 내 데이터를 수집·배포. ARC 소속 및 독립 경마장 24곳 담당, RMG 경마장은 Coursetrack 담당, 두 데이터는 영국 전 경마장 단일 DB로 통합(2024) — [SBC News 2024](https://sbcnews.co.uk/retail/2024/07/10/tpd-data-single-database/), [ARC: TPD tracking rollout](https://www.arenaracingcompany.co.uk/media-centre/news/innovation/total-performance-data-completes-arc-tracking-rollout)
- 산출물(애스콧 Longines 사례): 각 지점 주행 순서, 주행 거리, 펀롱별 구간기록, 최고 속도, 최속 펀롱, 마지막 3펀롱 — [Ascot Longines sectional timing](https://www.ascot.com/longines-sectional-timing-at-ascot)
- **Finishing speed %** = 마지막 구간 속도 ÷ 경주 전체 평균 속도(예 102.0%) — [Geegeez finishing speed](https://www.geegeez.co.uk/tag/finishing-speed/), [At The Races sectional](https://www.attheraces.com/blogs/sectional-spotlight/16-February-2017)

**AI 브랜드 팁 상품**
- 검색된 AI 팁 앱(예 Jan Horse Racing Tips: 「최신 AI로 결과와 배당 불균형을 예측」)은 **공개 성적이 없다**. Horse Racing Tracker 앱은 팁을 모아 7·30·365일 수익을 보여주나 독립 검증 없음 — [App Store: Jan Horse Racing Tips](https://apps.apple.com/app/id1591617242), [App Store: Horse Racing Tracker](https://apps.apple.com/gb/app/horse-racing-tracker-ai-picks/id642052714)
- 자체 공개 사례: The Horse's Mouth 「Simulator」 2025년 10월 107유닛 투입·+20유닛·ROI 18.7%·적중률 35%(9월 출시) · Tomptin(Patreon) 2024.6~2025.6 적중 32%·+82.5pt·ROI +18% — 둘 다 자기 보고 — [The Horse's Mouth](https://thehorsesmouth.co.uk/blog/simulator-horse-racing-tips-september-roundup7wtmpw8xgmp7tw94), [Patreon Tomptin](https://www.patreon.com/c/Tomptin)

### Inferences
- 서구 레이팅은 「착차를 파운드로 바꾸는 표 + 그날 주로 보정(variant) + 사람의 확정」이라는 같은 뼈대를 쓴다. 차이는 단위(lb vs 속도 숫자)와 보정 항목이다.
- Betfair의 공개 모델 형식(「모델 배당 vs 시장 가격」과 확률 차이)은 우리 서비스가 「추천 조합」 대신 **「우리가 매긴 배당 ↔ 현재 배당」**으로 보여줄 수 있는 선례다.
- AI 팁 앱은 시장이 「AI」라는 이름은 쓰지만 독립 검증 성적을 내놓는 곳은 찾지 못했다 — 검증 성적 자체가 차별점이 될 수 있다.

### Gaps
- Timeform의 기호(p, P, ?, squiggle)·Timeform 「Timefigure」 계산식은 원문을 못 열었다(Computer Timefigures 기사 링크만 확인: https://www.timeform.com/Racing/Articles/Timeform_Computer_Timefigures_explained).
- Racing Post+ Ultimate 현재 정가, RPR 산출 절차(핸디캐퍼 팀 구성)는 확인 못 함.
- Thoro-Graph·Ragozin의 산출 방식(ground loss·부담중량·바람 보정, 「낮을수록 좋다」 척도)은 출처를 못 찾았다 — 일반적으로 알려진 내용이나 미검증이라 적지 않는다.
- Equibase·Brisnet(Prime Power 등) 상품 상세, DRF 구독 가격 미조사.
- 호주 Punters.com.au·Racing.com·Proform·Inform 상품 상세 미확인. 「Kash」 모델은 Betfair 허브의 서러브레드 레이팅 모델로 보이나 내부 구조·정확도·현재 운영 여부는 공개 자료에서 못 찾았다(허브 페이지 404).

## (b) 전문가·연구자의 정량 모델링 — 펀더멘털과 시장 배당을 어떻게 합치나

### Takeaway
고전 해법은 **Bolton & Chapman(1986)의 다항(조건부) 로짓 → Benter(1994)의 2단계 결합**이다: 펀더멘털 모델 확률을 따로 만든 뒤 **시장(대중) 배당이 내포한 확률과 로짓으로 다시 합친다.** Benter 본인이 「처음부터 배당을 만드는 것보다 대중 배당에서 출발해 다듬는 것이 압도적으로 더 수익적」이라고 했고, 학계(Sung & Johnson 2007)도 2단계가 1단계보다 수익이 크다고 보고했다. 시장은 매우 효율적이며 차이는 작다.

### Cited Findings
**Benter (1994) — Computer Based Horse Race Handicapping and Wagering Systems**
- 펀더멘털 핸디캡 모델과 **대중의 내포 확률을 결합하는 로짓 기반 기법**과 그 개선도 측정법을 제시. 모델은 **Bolton & Chapman(1986)의 다항 로짓** — 출력이 경주 안에서 합이 1인 확률 집합이라 편리 (요약만) — [Benter 1994, Gwern PDF](https://www.Gwern.net/doc/statistics/decision/1994-benter.pdf), [IDEAS/RePEc](https://ideas.repec.org/h/wsi/wschap/9789812819192_0019.html)
- 대중 배당은 「정교한 승률 추정치」이며, 펀더멘털 모델은 대중과 겨룰 수 있어야 한다는 입장. **5년 실전 운영에서 유의한 양(+)의 결과** → 파리뮤추얼 시장 비효율의 증거로 해석 (요약만) — [Benter 1994](https://www.Gwern.net/doc/statistics/decision/1994-benter.pdf)
- 2008년 Hausch·Lo·Ziemba 편 『Efficiency of Racetrack Betting Markets』 19장으로 재수록 — [World Scientific](https://worldscientific.com/doi/abs/10.1142/9789812819192_0019)
- Bloomberg(2018) 기사(원문 사본 열람): 초기 입력 **약 20개 → 가장 복잡할 때 말당 120개 이상**. 휴식일 수는 도움, 영국 기온 자료는 효과 없음. **홍콩 자키클럽 공개 배당에서 출발해 자기 알고리즘으로 다듬는 것이 「극적으로 더 수익적」 — 본인이 꼽은 가장 중요한 혁신**. Kelly 기준으로 확신도에 비례해 베팅. 홍콩 파리뮤추얼 공제 약 17%. 첫 시즌(1985–86) 15만 달러 중 12만 달러 손실 → 복귀 첫해 약 60만 달러 → 1990–91 약 300만 → 한 시즌(1997) 5,000만 달러 이상 → 누적 약 10억 달러 추정. 결과 원장을 수작업 입력하는 데 9개월 — [Bloomberg 2018 사본(oxy.edu)](https://sites.oxy.edu/lengyel/m150/Horse%20race%20betting%20%282018%29/The%20Gambler%20Who%20Cracked%20the%20Horse-Racing%20Code%20-%20Bloomberg.htm), [Bloomberg 원문](https://www.bloomberg.com/news/features/2018-05-03/the-gambler-who-cracked-the-horse-racing-code)
- 베팅은 첫 경주 약 15분 전 패키지로 내려받아 「Betting closed」가 뜰 때까지 단말에 투입(1997년 전화베팅 금지 이후) — [Bloomberg 사본](https://sites.oxy.edu/lengyel/m150/Horse%20race%20betting%20%282018%29/The%20Gambler%20Who%20Cracked%20the%20Horse-Racing%20Code%20-%20Bloomberg.htm)
- Benter가 읽은 출발점 논문: 「Searching for Positive Returns at the Track: A Multinomial Logit Model for Handicapping Horse Races」(Bolton & Chapman) — [검색 요약(Bloomberg 기반)](https://www.bloomberg.com/news/features/2018-05-03/the-gambler-who-cracked-the-horse-racing-code)

**학계 2단계 모델**
- Sung & Johnson(2007, Journal of Prediction Markets): 1단계·2단계 조건부 로짓 모두 양의 수익이 가능한 확률을 내지만 **2단계가 훨씬 높은 수익** (요약만) — [EconBiz](https://www.econbiz.de/Record/comparing-the-effectiveness-of-one-and-two-step-conditional-logit-models-for-predicting-outcomes-in-a-speculative-market-sung-ming-chien/10005256297), [RePEc](https://econpapers.repec.org/RePEc:buc:jpredm:v:1:y:2007:i:1:p:43-59)
- Lessmann·Sung·Johnson(2007, JPM 「Adapting Least-Square Support Vector Regression Models to Forecast the Outcome of Horseraces」): **시장 배당은 너무 강한 예측변수라 다른 변수의 영향을 가린다 → 1단계에서 펀더멘털만으로 점수를 만들고 2단계에서 배당과 결합**. 1단계를 LS-SVR로 바꿔 전통 조건부 로짓 2단계보다 개선 가능하다고 보고 (요약만 · 수치 미확인) — [UBPLJ](https://www.ubplj.org/index.php/jpm/article/view/427), [RePEc](https://econpapers.repec.org/RePEc:buc:jpredm:v:1:y:2007:i:3:p:169-187)
- Borowski & Chlebus(2021, 바르샤바대 WP): 폴란드 평지 경주에서 XGBoost 등 분류기 6종으로 단승·복승 전략 — 분류 문제로 접근 (요약만) — [WNE WP361](https://www.wne.uw.edu.pl/files/2616/2436/3658/WNE_WP361.pdf)
- Colle(2022) 「What AI can do for horse-racing?」 — ML이 경마 베팅 시장을 바꾸는 방식에 대한 포지션 페이퍼 — [arXiv 2207.04981](https://arxiv.org/abs/2207.04981v1)
- 스포츠 베팅 ML 체계적 리뷰(2024) — [arXiv 2410.21484](https://arxiv.org/pdf/2410.21484)

**시장 효율·favourite-longshot bias(FLB)·마감 직전 돈**
- 2003년 영국 평지 시즌 연구(Shing, 2005): **거래소 등장 후에도 평지 FLB의 성격은 그대로** (요약만) — [Shing 2005 PDF](https://econwpa.ub.uni-muenchen.de/econ-wp/fin/papers/0412/0412010.PDF)
- 뉴질랜드 파리뮤추얼(Massey, 1998): **FLB가 토트 마감 30분 전에는 존재하나 마지막 30분 베팅으로 사실상 사라진다** (요약만) — [Massey University](https://mro.massey.ac.nz/bitstreams/f59655e6-3f82-4a5f-8ed3-edcb00ad28a3/download)
- FLB 원인: Green·Lee·Rothschild는 위험선호·심리 편향이 아니라 **「수익성 있는 기만(profitable deception)」**이라 주장 (요약만) — [Wharton PDF](https://jacobslevycenter.wharton.upenn.edu/wp-content/uploads/2018/08/The-Favorite-Longshot-Midas.pdf)
- Brown & Yang(UEA): 2013–14년 영국 9,560경주 가격 데이터로 거래소가 광범위한 승부조작을 가능하게 했다는 증거 없음 (요약만) — [UEA](https://ueaeprints.uea.ac.uk/id/eprint/56841/1/Corrupted_Horse_Racing_Revised.pdf)
- Betfair 영국 경마 시계열(Tondapu, 2024): **높은 정보 효율** — 자기상관이 매우 빨리 사라지고 장기기억 없음, Hurst 지수가 평균회귀 시사(새 정보에 빠르게 반응). 단 마감 시점별 효율·FLB는 다루지 않음 (원문 열람) — [arXiv 2402.02623](https://arxiv.org/abs/2402.02623)

### Inferences
- 서구 전문가 표준과 우리 서버 원칙이 겹친다: ① 시장 확률이 기준선(우리 원칙 14 「포함률 최대화 = 시장 복사」) ② 펀더멘털은 **시장과 따로 만든 뒤 결합**해야 의미가 있다(Lessmann 등의 「배당이 다른 변수를 가린다」는 우리가 9/09 「전적 축 엣지 1.0」으로 본 현상과 같은 구조) ③ 마감 직전 정보가 시장에 빠르게 반영된다(Massey 결과 ↔ 우리 9/18 「급락 알림 발송 중앙 발주 34초 전」).
- Benter 결합식은 흔히 c_i ∝ exp(α·log f_i + β·log π_i)(f=펀더멘털 확률, π=대중 내포 확률)로 소개되나, **이번 조사에서 원문 텍스트로 확인하지 못했다**(스캔 PDF) — 인용 시 원문 대조 필요.
- 우리 데이터에 2단계 조건부 로짓을 그대로 적용하는 것이 서구 문헌에서 가장 검증된 출발점으로 보인다(1단계=전적·전개, 2단계=T-5 시장 확률).

### Gaps
- Benter 논문의 구체 수치(펀더멘털·대중·결합 모델의 pseudo-R², 계수 α·β, 표본 경주 수, fractional Kelly 비율)는 PDF가 스캔 이미지라 텍스트 추출 실패 → 미확인.
- Bolton & Chapman(1986) 원문(Management Science) 미열람.
- LambdaRank 등 learning-to-rank를 경마에 적용해 시장을 이긴 동료심사 결과는 찾지 못했다. 그래디언트 부스팅·딥러닝이 시장 배당 위에 무엇을 더하는지에 대한 「문헌 합의」를 정리한 리뷰도 원문 미열람(arXiv 2410.21484는 링크만).
- 스팀 무브(steam move)·late money의 정보 가치에 대한 정량 연구는 위 Massey(1998) 외에 확보 못 함.
- Kelly 기준 경마 적용 실증(fractional Kelly 성과)은 Bloomberg 서술 외 원자료 없음.

## (c) 정당한 상품의 성적 보고 방식 — 적중률·ROI·레벨스테이크·독립 검증

### Takeaway
서구 시장의 표준 지표는 **적중률(strike rate) + 레벨스테이크 수익(LSP) + ROI**이며, 신뢰를 주는 장치는 **사전 기록(proofing)을 제3자에게 맡기는 것**(Smart Betting Club, Besttipping, Tipstrr 등)이다. 적중률만으로는 수익을 말할 수 없다는 점이 널리 강조된다.

### Cited Findings
- Smart Betting Club(SBC): 2006년 5월 설립, 베팅 자문을 보고·검토·감시하는 「100% 독립」 기관을 표방, 정기 Tipster Profit Report 발간 (요약만) — [SBC 자료(Scribd)](https://www.scribd.com/document/458751954/SmartBettingClubFree1-pdf)
- 사례: cdsystems는 모든 베팅을 **사전에 SBC·Besttipping에 proofing**한다고 밝히고, ProBets를 £50 레벨스테이크 기준 2018년 ROI 20.85%(327베팅)로 표시 — 자기 홍보 페이지 (요약만) — [cdsystems](https://www.cdsystems.uk.com/portfolio.htm)
- SBC 팟캐스트: Quentin Franks 서비스 2014년 이후 약 10,000베팅 ROI 16%, 2023년 SBC 합류 (요약만) — [Goodpods: SBC podcast ep.49](https://goodpods.com/podcasts/the-smart-betting-club-podcast-190483/episode-49-quentin-franks-9-years-as-a-winning-tipster-and-joining-sbc-27209051)
- OLBG 팁스터 표는 최근 6·12개월 **LSP(레벨스테이크 수익)·ROI·적중률·수익 월 수**로 정렬 가능 — [OLBG Horse Racing tipsters](https://olbg.com/best-tipsters/Horse_Racing/2)
- Tipstrr는 월별·분기별 경마 서비스 순위를 공개(언론 보도) — [Planet Sport: Tipstrr best services Oct 2023](https://www.planetsport.com/horse-racing/tips/meet-tipstrr-best-horse-racing-services-last-three-months-october-2023)
- Betfair 허브는 모델 출력을 「rated price ↔ 거래소 가격」으로 내고, 사용자가 **거래소 스트림 데이터로 직접 백테스트**하도록 코드를 공개 — [Backtesting ratings tutorial](https://betfair-datascientists.github.io/tutorials/backtestingRatingsTutorial)

### Inferences
- 서구 표준 표기(레벨스테이크·ROI·베팅 수·기간·검증처)는 우리 CLAUDE.md 원칙 26(표본·정제·구좌·명단 병기)과 거의 같다. 회원 대상 성적 표기에 **「베팅 수 · 기간 · 1구좌 정액 · 사전 기록 시각」**을 함께 쓰면 서구 수준의 형식이 된다.
- 우리 3층(발주 전 시각 기록)·카톡 발송 원장은 「사전 proofing」과 같은 역할을 할 수 있으나 제3자 검증은 아니다.

### Gaps
- Racing Post Naps Table의 산정 규칙(1포인트 레벨스테이크·SP 기준 여부)은 확인 못 함.
- SBC·Tipstrr의 검증 절차 세부(타임스탬프 방식, 가격 기준 — 팁 시점 가격 vs SP), 2024–2026 최신 프로핏 리포트 수치 미확인.
- 「Betfair verified P/L」 형태의 공식 검증 서비스 존재 여부 미확인.
