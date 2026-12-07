# 일본 AI 경마·경륜·보트레이스 예측 서비스 — 운영 방식과 분석 방법

> 조사일 2026-12-07 · 웹 검색 약 15회. 출처는 대부분 공식 페이지·앱스토어 설명·보도자료이고, 일부는 비교·제휴 사이트다(품질 낮음 — 해당 줄에 표시).
> 몇몇 수치는 검색 요약에서 가져왔다. 원문(oddspark 경륜 AI 페이지)이 403으로 막혀 직접 확인하지 못한 경우는 그렇게 적었다.
> 베팅 조언이 아니라 사실 정리다.

## 어떤 서비스가 있고 규모는 어떤가

### Takeaway
일본의 AI 예측은 크게 네 부류다. ① 정보 포털·미디어(netkeiba, SPAIA, umanity) ② 공식 데이터 사업자(JRA-VAN) ③ **베팅 사이트가 직접 운영하는 AI**(oddspark, 楽天競馬, 楽天Kドリームス, WINTICKET, チャリロト, TIPSTAR) ④ 경기장 공식(보트레이스 비와코). 경륜·지방경마에서는 「AI 예측 = 투표 앱의 무료 부가 기능」이 일반적이다. 사용자 수 같은 규모 수치는 공개된 것을 찾지 못했다.

### Cited Findings
**JRA 중앙·NAR 지방 경마**
- netkeiba: 「AI」 메뉴에서 여러 도구를 제공한다 — AIレース相性度(사용자 베팅 이력과 맞는 경주 추천 · My収支 기록 필요), 勝ち馬サーチ(그 경주 조건에서 기대값 높은 말 · 「1,000パターン以上の切り口」), 調子偏差値(말 상태 편차값), AI展開予測(페이스·주파 시간·말별 전후반 3F 랩 예측 + AI 해설), 個別ラップ, AI総合スコア(앞의 요소 종합), AIアドバイザー(馬券診断·みんなの馬券比較) — [netkeiba AI](https://race.netkeiba.com/AI/AI.html)
- netkeiba는 「AI競馬マスターズ2023」 대회를 열었다(AI 예측가끼리 겨루는 행사) — [ITmedia 2025-06](https://www.itmedia.co.jp/news/articles/2506/16/news118.html)
- SPAIA競馬(운영 주식회사 グラッドキューブ): 자체 개발 AI 엔진 「KAIBA」로 **AI 예측가 17체**가 매주 예측을 낸다. 예측 표시·추천 마권·적중률·회수율 실적·데이터 분석 기능·칼럼을 싣는다. 같은 회사가 다른 스포츠의 AI 승패 예측 미디어 「SPAIA」도 운영한다 — [dreamnews 보도자료](https://www.dreamnews.jp/press/0000353221)
- ウマニティ(umanity): 독자 지수 「U指数」 · 사용자가 자기 예측 스타일을 넣어 AI 예측 로봇을 만드는 「ROBOTIP」 · 지방경마 전용 앱도 따로 있다 — [App Store 중앙](https://apps.apple.com/jp/app/id1335464835), [App Store 지방](https://apps.apple.com/us/app/%E5%9C%B0%E6%96%B9%E7%AB%B6%E9%A6%AC%E4%BA%88%E6%83%B3%E3%82%A6%E3%83%9E%E3%83%8B%E3%83%86%E3%82%A3/id1582135617)
- JRA-VAN(JRA 공식 데이터): 「データマイニング予想」을 운영한다. 2010년 4월부터 두 모델(주파 속도를 예측하는 타임형 · 승패를 예측하는 対戦型)을 쓰고, 둘 다 신경망(BPN) 기반이다 — [JRA-VAN 대전형 마이닝](https://jra-van.jp/fun/dm/game_mining.html), [JRA-VAN 데이터마이닝](https://jra-van.jp/fun/dm/index.html)
- JRA-VAN DataLab용 서드파티 소프트 「おうち de AI競馬」(제작 표기 Syuuei Network): 사용자가 직접 모델을 학습시키는 도구 — [JRA-VAN DataLab](https://jra-van.jp/dlb/sft/lib/ouctiai.html)
- UMADAN 「競馬AI予想」 앱처럼 독립 앱도 있다 — [App Store](https://apps.apple.com/jp/app/id1510134641)
- 楽天競馬(지방경마 투표): AI 캐릭터 「福来エマ」의 예측이 소개된다 — [비교 사이트 smallppt(품질 낮음)](https://smallppt.com/ja/blog/basics/ai-horse-racing-prediction-site-ja)
- オッズパーク(지방경마·경륜·오토 투표): 공식 가이드에 혈통·기수 성적·조교사(厩舎) 성적 등 **과거 2년치 경주 결과**를 반영한 AI 예측과, 大穴狙い·回収率重視·直前重視 같은 유형별 AI 예측이 있다고 적혀 있다 — [oddspark 이용 가이드](https://www.oddspark.com/member/beginner/yosou_keiba.html)

**경륜(競輪)**
- WINTICKET(CyberAgent 그룹): 경륜·오토 인터넷 투표. 「AI予想」과 「PROユーザー予想」을 함께 보여 준다. ABEMA 등과 연동 — [app-liv(리뷰 사이트)](https://app-liv.jp/5302973/)
- 楽天Kドリームス: 「AI予想」과 기자 예측(推しメン) 기능. 차권 구매 시 楽天 포인트 적립 — [app-liv 기사](https://app-liv.jp/articles/146711/)
- チャリロト: 앱 기능에 「AI競輪予想情報閲覧」. 일부 기능은 チャリカ 회원만 쓸 수 있다는 주석이 있다 — [smartlog(비교)](https://smartlog.jp/291826)
- TIPSTAR(MIXI · 東証プライム): AI 예측과, 다른 사용자 예측을 그대로 따라 투표하는 「のっかり」 기능 — [App Store](https://apps.apple.com/jp/app/id1521454264); 비교 기사는 「北海道大学와 공동 개발한 『AI競輪』」이라고 쓰지만 MIXI·홋카이도대 1차 발표는 찾지 못했다 — [smartlog](https://smartlog.jp/291826)
- オッズパーク 경륜 AI: **的中率重視 · 回収率重視 · 大穴的中重視** 세 유형 중에서 고르고, **최근 90일 예측 실적**을 공개한다고 한다 — [oddspark keirin_ai](https://www.oddspark.com/service/keirin_ai/) (⚠ 직접 열면 403 · 내용은 검색 요약)

**보트레이스**
- ボートレースびわこ(시가현 주최) 「AI予想サイト」: 2024-02-13 운영 시작 · 무료 · AI 제공 주식회사 ほくつう · URL ai.boatrace-biwako.jp — [AIsmiley](https://aismiley.co.jp/ai_news/ai-prediction-boat-race-biwako/), [시가현](https://www.pref.shiga.lg.jp/kensei/koho/e-shinbun/oshirase/336245.html)
- 報知新聞 「BOATNAVI 報知」: 경주 직전 전시(展示) 정보 등을 쓴 AI 추천 마권(민간) — [AIsmiley](https://aismiley.co.jp/ai_news/boatnavi-hochi-ai/)

### Inferences
- 경륜·보트·지방경마에서는 AI 예측이 **베팅 플랫폼이 회원을 끌어들이고 붙잡아 두는 수단**으로 쓰인다(별도 과금보다 투표 매출이 목적). 중앙경마는 포털(netkeiba·umanity·SPAIA)의 유료 회원제와 JRA-VAN 데이터 판매가 중심이다.
- 「AI 예측가 여러 명」(SPAIA 17체 · umanity ROBOTIP · oddspark 3유형)처럼 **성향이 다른 여러 AI를 나란히 보여 주는** 방식이 흔하다.

### Gaps
- 서비스별 사용자 수·매출은 찾지 못했다. netkeiba·umanity 회원 수, WINTICKET AI 이용률 모두 공개 자료를 확인하지 못했다.
- 「競輪予想AI」라는 이름의 독립 서비스, 「AI競馬」·「競馬AI」 스타트업(예: 주식회사 형태의 전업 AI 예측사), 스포츠 신문의 AI 예측은 이번 검색에서 구체적인 1차 자료를 못 찾았다.
- 보트레이스 공식(BOATRACE 본부) 차원의 AI 예측은 확인하지 못했다(찾은 것은 비와코 경기장 단위).

## 비즈니스 모델 — 무료/유료, 가격, 베팅 앱 소속

### Takeaway
중앙경마 포털은 **월정액 구독**(umanity VIP 월 1,080엔 · netkeiba 「マスターコース」 14일 무료 체험 후 유료) 중심이다. 베팅 사이트 소속 AI(oddspark·WINTICKET·TIPSTAR·Kドリームス·チャリロト)와 경기장 공식(비와코)은 **무료**이고 투표 매출이나 신규 가입 포인트(1,000엔 상당)로 수익을 낸다.

### Cited Findings
- ウマニティ VIPクラブ 월 1,080엔(세금 포함) · 자동 갱신 구독 · 특전 「U指数 전체 기능 개방」 등 · 지방경마 앱도 같은 가격 — [App Store](https://apps.apple.com/jp/app/id1335464835), [지방판](https://apps.apple.com/us/app/%E5%9C%B0%E6%96%B9%E7%AB%B6%E9%A6%AC%E4%BA%88%E6%83%B3%E3%82%A6%E3%83%9E%E3%83%8B%E3%83%86%E3%82%A3/id1582135617)
- netkeiba AI 도구는 대부분 「マスターコース」에 묶여 있고 「14日間無料でお試し」를 내건다. 페이지에 가격은 적혀 있지 않다 — [netkeiba AI](https://race.netkeiba.com/AI/AI.html), [netkeiba 체험 캠페인](https://race.sp.netkeiba.com/advisor/shindan.html)
- JRA-VAN 체험 페이지: 「月額330円(税込)→1ヶ月間無料」 — [JRA-VAN try](https://jra-van.jp/try/)
- 「おうち de AI競馬」: 무료판(1R·메인 경주) · Pro판 1,650엔(전 경주·WIN5·PAT 연동) · 30일 무료 체험 · JV-Link와 DataLab 구독 필요(페이지 일부 깨짐) — [JRA-VAN DataLab](https://jra-van.jp/dlb/sft/lib/ouctiai.html)
- WINTICKET: 가입 무료 · 신규 등록 1,000엔 포인트(캠페인에 따라 변동) — [app-liv](https://app-liv.jp/5302973/)
- チャリロト 신규 등록 1,000엔 상당 · TIPSTAR 기본 무료 · 신규 1,000엔으로 바로 투표 — [smartlog](https://smartlog.jp/291826)
- 楽天Kドリームス: 차권 구매에 楽天 포인트 적립 — [app-liv](https://app-liv.jp/articles/146711/)
- ボートレースびわこ AI 예측 사이트: 무료 — [AIsmiley](https://aismiley.co.jp/ai_news/ai-prediction-boat-race-biwako/)
- netkeiba 「AIアドバイザー」는 사용자 자신의 베팅 기록(My収支)을 분석해 조언하는 기능이다(예측 판매가 아니라 회원 잠금형 기능) — [netkeiba 체험 캠페인](https://race.sp.netkeiba.com/advisor/shindan.html)

### Inferences
- 「AI가 베팅 사이트에 소속된」 구조(oddspark·WINTICKET·TIPSTAR·Kドリームス·チャリロト)가 경륜에서는 주류다. 이 경우 AI 성적과 상관없이 투표가 늘면 운영자가 돈을 번다 — 성적 공개 동기가 약할 수 있다.
- 경주당 포인트를 받고 파는 방식은 공식·대형 서비스에서는 확인하지 못했다(유료 「予想サイト」 업계에는 있다는 것이 일반적인 인식이나 근거 자료는 이번에 수집하지 못함).

### Gaps
- netkeiba マスターコース 정확한 월 요금, SPAIA 유료 여부, 楽天Kドリームス AI 무료 여부는 1차 자료로 확인하지 못했다.

## 채널 — 웹, 앱, LINE, YouTube 라이브, X

### Takeaway
확인된 채널은 웹사이트와 iOS/Android 앱이 중심이다. AI 예측을 붙여 **경주 라이브 방송**을 하는 사례는 이번 조사에서 1차 자료로 확인하지 못했다.

### Cited Findings
- netkeiba·umanity(중앙·지방 앱 2종)·UMADAN·WINTICKET·TIPSTAR·チャリロト는 앱으로 배포된다 — [umanity App Store](https://apps.apple.com/jp/app/id1335464835), [UMADAN](https://apps.apple.com/jp/app/id1510134641), [TIPSTAR](https://apps.apple.com/jp/app/id1521454264)
- WINTICKET은 CyberAgent의 ABEMA 등과 연동된다(ABEMA는 경륜 방송을 하는 동영상 플랫폼) — [app-liv](https://app-liv.jp/5302973/)
- 보트레이스 공식 「BOATCAST」는 영상 중계 서비스이고 AI 예측이 아니다 — [검색 요약, AIsmiley 계열 결과](https://aismiley.co.jp/ai_news/boatnavi-hochi-ai/)
- SPAIA는 예측과 함께 칼럼 기사를 싣는 미디어형이다 — [dreamnews](https://www.dreamnews.jp/press/0000353221)

### Inferences
- 투표 앱이 중계 영상과 AI 예측을 한 화면에 두는 구성(WINTICKET+ABEMA 같은 그룹 연동)이 「AI 픽 + 라이브」에 가장 가까운 형태로 보인다. 단 AI 예측을 화면에 얹어 방송하는지는 확인 못 했다.

### Gaps
- LINE 공식 계정·X 자동 투고·YouTube 라이브 운영 여부는 서비스별로 확인하지 못했다(검색 시간 부족). 다음 조사 우선 항목.

## 성적 표시 — 적중률·회수율, 기간, 전 경주인가, 독립 검증

### Takeaway
공식 서비스 중 일부는 적중률·회수율을 공개한다(SPAIA, oddspark 경륜 AI 최근 90일). JRA-VAN은 기간을 나눈 표본 밖 검증 방법을 공개했다. 그러나 **제3자 독립 검증은 찾지 못했고**, 비교 사이트의 수치는 출처가 불분명하다.

### Cited Findings
- SPAIA: AI 예측 표시·추천 마권과 「それらの的中率と回収率実績」을 싣는다 — [dreamnews](https://www.dreamnews.jp/press/0000353221)
- oddspark 경륜 AI: 최근 90일 예측 실적 공개(3유형별) — [oddspark keirin_ai](https://www.oddspark.com/service/keirin_ai/) (⚠ 검색 요약 · 원문 403)
- JRA-VAN 데이터마이닝 검증: 2001~2006년 데이터로 만든 모델로 **2007-01~2008-06 전 경주(한신 제외)**를 예측해 실제와 비교(표본 밖 검증) — [JRA-VAN 검증 결과](https://jra-van.jp/fun/dm/mining_s8.html), [대전형](https://jra-van.jp/fun/dm/game_mining.html)
- netkeiba 페이지의 「回収率」은 **AI 성적이 아니라 사용자 자신의 베팅 회수율**(My収支 기준 · 주 단위 갱신 · 지방·해외 경주 제외)이다. AI 예측의 평균 회수율은 공개하지 않는 것으로 보인다 — [netkeiba 체험 캠페인](https://race.sp.netkeiba.com/advisor/shindan.html)
- 비교 기사 한 곳은 「최근 10전 기준 楽天競馬 적중률 30%·회수율 70%, オッズパーク 적중률 40%·회수율 60%」라고 쓰지만 산출 방법이 없다 — [smallppt(품질 낮음)](https://smallppt.com/ja/blog/basics/ai-horse-racing-prediction-site-ja)
- AI 예측 20년 경력자(「ヤナシ社長」, 게이오대 대학원 통계 분석 · AI競馬マスターズ2023 3위): 신문·예측 사이트 정보만 쓰면 「恐らく回収率は80%を切る」 — [ITmedia 2025-06](https://www.itmedia.co.jp/news/articles/2506/16/news118.html)
- 민간 AI 예측의 적중률·회수율은 서비스마다 차이가 크다 — [AIsmiley 계열 검색 요약](https://aismiley.co.jp/ai_news/ai-prediction-boat-race-biwako/)

### Inferences
- 중앙경마 공제율(마권 종류에 따라 약 20~30%)을 생각하면, 시장 정보만으로 만든 AI가 장기적으로 회수율 80% 안팎에 머문다는 업계 인터뷰는 이 프로젝트의 실측(판정 명단 회수 ~73%)과 같은 방향이다.
- 성적을 공개하는 곳도 「전 경주인지 선택 경주인지」, 「확정 배당 기준인지」를 밝히는지는 확인하지 못했다 — 표본 정의가 없으면 서로 비교할 수 없다.

### Gaps
- SPAIA·oddspark 실제 회수율 수치와 집계 기간, 대상 경주 범위(전 경주/추천 경주)는 원문을 못 열어 확인하지 못했다.
- 제3자(언론·학계)가 상용 AI 예측 성적을 독립 검증한 자료는 찾지 못했다.

## 분석 방법 — 입력 데이터, 모델, 시장 배당과의 결합

### Takeaway
공개된 기술 정보는 적다. 확인된 것은 JRA-VAN(신경망 BPN · 타임형/대전형 · 기수 교체·각질 전개 플래그 · 마체중 발표 후 직전 갱신), おうち de AI競馬(LightGBM·FastTree·MLP 등 8종 · 배당·조교·혈통 데이터), SPAIA(KAIBA · 17개 AI), 비와코(최대 10년 데이터 · 당일 기상 반영 · 本命/中穴/大穴 3종). 실무자 인터뷰와 개인 개발 사례는 **알고리즘보다 특징량(데이터)이 승부**라는 데 의견이 모인다.

### Cited Findings
**공식·상용**
- JRA-VAN 대전형: 신경망(BPN) · 학습 플래그에 「乗り替わりフラグ」(기수 교체 영향), 같은 경주 출주마 각질과의 관계(전개 유불리) · 배포 시점 3단계 — 전날(출마 발표 후) / 당일(날씨·마장 상태 발표 후) / 직전(마체중 발표 후) — [JRA-VAN 대전형](https://jra-van.jp/fun/dm/game_mining.html), [JRA-VAN NEXT 예측](https://jra-van.jp/nx/yosoku_data.html)
- JRA-VAN 타임형은 「データマイニングや統計の処理上扱いやすい」 주파 속도를 예측한다 — [JRA-VAN 데이터마이닝 해설](https://jra-van.jp/fun/dm/mining_s3.html)
- おうち de AI競馬: 학습 방법 8종(LightGBM · FastTree · 다층 신경망 MLP 등) · 하이퍼파라미터 조정 · NVIDIA GPU · 경주 결과·출마표·**배당**·조교·혈통 데이터를 로컬 DB로 · 사용자가 특징량을 직접 만든다(예: 「최근 3전 평균 상3F」) · 과거 경주 백테스트 — [JRA-VAN DataLab](https://jra-van.jp/dlb/sft/lib/ouctiai.html) (⚠ 페이지 일부 글자 깨짐 · 배당을 모델 입력으로 쓰는지는 불명)
- SPAIA KAIBA: 몇 년치 훈련 데이터 + 평가 데이터로 정확도를 높이고, 17개 AI 예측가별로 전개 예측을 낸다 — [dreamnews](https://www.dreamnews.jp/press/0000353221)
- netkeiba: 勝ち馬サーチ 「1,000パターン以上の切り口」 · AI展開予測(페이스·주파 시간·전후반 3F 랩) · 調子偏差値 · 이들을 합친 AI総合スコア. 모델 종류는 공개하지 않음 — [netkeiba AI](https://race.netkeiba.com/AI/AI.html)
- oddspark 지방경마 AI: 혈통·기수 성적·조교사 성적 등 과거 2년치 · 직전 정보 중시형 유형 — [oddspark 가이드](https://www.oddspark.com/member/beginner/yosou_keiba.html)
- 비와코 보트 AI: 최대 과거 10년 데이터를 기계학습 · 전날 예측 생성 후 당일 기상 정보를 더해 각 경주 전 3連単 「本命」「中穴」「大穴」 3종 제공 · 선수 전적·모터 성적·기상 조건을 그래프로 보여 근거 확인 가능 — [AIsmiley](https://aismiley.co.jp/ai_news/ai-prediction-boat-race-biwako/), [시가현](https://www.pref.shiga.lg.jp/kensei/koho/e-shinbun/oshirase/336245.html)
- BOATNAVI 報知: 경주 직전 전시 정보 사용 — [AIsmiley](https://aismiley.co.jp/ai_news/boatnavi-hochi-ai/)

**실무자 견해·개인 개발(기술 블로그)**
- ヤナシ社長(ITmedia 2025-06): 일반적 접근은 과거 데이터로 각 말의 승리 확률을 추정하는 기계학습. 같은 데이터면 LLM이든 중회귀든 「マシンの性能差くらいしか出ない」 · 회수율 100% 초과에는 마구(馬具)·방목지(放牧先)·조교 방식처럼 경마 신문에 없는 특징량이 필요 · 경기장 입장객 수를 초보자 비율의 대리 변수로 · 많은 사람이 같은 데이터를 쓰면 정보가 낡아 배당이 내려간다 · 생성형 AI는 분석 모델 제작 장벽을 낮춘 「分析手法における革命」이지만 예측에 직접 쓰는 사람은 아직 적다 — [ITmedia](https://www.itmedia.co.jp/news/articles/2506/16/news118.html)
- issoh 기술 기사: 정확도는 「どの列を特徴量にするか」로 정해지고, 회귀·분류보다 랭킹 학습(LGBMRanker / lambdarank)을 권한다 · 예측 시점에 실제로 얻을 수 있는 데이터인지(누수 방지)가 중요 — [issoh](https://www.issoh.co.jp/tech/details/2321/)
- Zenn 개인 개발: SQLite 축적 → 특징량 → LightGBM(LambdaRank) → Platt scaling 확률 보정 → 매주 ROI 검증 · launchd 자동 운영 — [Zenn](https://zenn.dev/mocha_lily/articles/504ab859882e9d)
- 보트레이스 예측 AI 제작 연재(note) — [note](https://note.com/surugawannoebi/n/n3346f2f8ce7f)

### Inferences
- 공개 정보로 보면 **시장 배당 자체를 입력으로 쓰는지, 배당 급변(막판 자금 유입)을 신호로 쓰는지 밝힌 상용 서비스는 없다.** 「直前重視」(oddspark)·「직전(마체중 발표 후)」(JRA-VAN)은 직전 정보 반영을 뜻하지만 배당 흐름인지는 불명이다. 이 프로젝트의 배당 이상감지 축은 공개 서비스와 겹치지 않는 영역으로 보인다(확인된 반증 없음 · 확인된 근거도 없음).
- 실무자들이 말하는 「모델보다 데이터」 결론은 이 프로젝트 실측(전적 축 20종 엣지 1.0 — 시장이 이미 반영)과 같은 방향이다.

### Gaps
- netkeiba·umanity(U指数 산식)·SPAIA·WINTICKET·楽天의 모델 종류(GBDT/딥러닝/LLM)는 공개 자료를 찾지 못했다.
- 상용 서비스가 LLM으로 해설문을 만드는지(netkeiba 「AI 해설」 등)는 확인하지 못했다.

## 경륜 특유 — 라인(並び) 예측과 決まり手 데이터

### Takeaway
상용 경륜 AI의 내부 방식은 공개되지 않았다. 학술 발표 두 건이 **라인 정보를 입력 특징량으로** 쓴 사례를 보여 준다. 決まり手를 특징량으로 쓴 공개 자료는 거의 없다.

### Cited Findings
- DEIM2023 발표: 각 선수의 승률·並び順(라인 내 순서) 등을 차번 순으로 나열하고 결과를 태그로 붙여 fastText로 학습 · 약 15,000경주 · 적중률·회수율로 평가 · 파라미터 조정으로 회수율 향상 보고 — [DEIM2023 5b-6-4](https://proceedings-of-deim.github.io/DEIM2023/5b-6-4.pdf)
- FIT2019(전자정보통신학회): 3連単 적중 확률 추정 · 1착·2착·3착 예측기를 나누고 분류기는 다층 퍼셉트론 · 입력에 라인 정보 포함 — [FIT2019 CI-003](https://www.ieice.org/publications/conference-FIT-DVDs/FIT2019/data/pdf/CI-003.pdf)
- 경륜 읽는 법 해설: 라인 전체의 힘으로 「スジ決着」(같은 라인 선수끼리 1·2착)인지 「スジ違い」인지 추리하는 것이 핵심 · 경주 득점이 높은 선수가 있는 라인이 인기를 모으지만 반드시 스지 결착이 되지는 않는다 — [app-liv 기사](https://app-liv.jp/articles/156361/)
- oddspark 경륜 AI: 3유형(적중률·회수율·대穴) · 최근 90일 실적 · 라인 사용 여부는 확인 불가 — [oddspark keirin_ai](https://www.oddspark.com/service/keirin_ai/) (⚠ 검색 요약)

### Inferences
- 라인 정보는 학술 모델에서도 「입력 열 하나」로 다뤄진다. 라인을 먼저 예측하고 그 구조로 착순을 추론하는 2단계 모델을 공개한 사례는 찾지 못했다.

### Gaps
- WINTICKET·Kドリームス·チャリロト·TIPSTAR AI의 라인·決まり手 활용 여부는 공개 자료가 없다.
- 「北海道大学와 공동 개발한 AI競輪」 주장의 1차 근거를 찾지 못했다(비교 기사에만 있음).
