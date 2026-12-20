# RoboBrief 0.2 — iPhone 로보틱스 논문 숏폼 브리핑

개인 사용을 위한 iOS 26 이상 SwiftUI 앱과 arXiv → Gemini → 정적 피드 파이프라인의 초기 구현입니다. API 요금, 영상 호스팅, 유료 Apple Developer 계정을 요구하지 않는 구조를 목표로 합니다. iPhone 17/17 Pro에서 SideStore 설치용 IPA를 GitHub Actions로 빌드하도록 구성했습니다.

## 1. 시작하기 (GitHub 웹에서도 가능)

1. **새 Public 저장소**를 GitHub에 생성합니다 (예: `RoboBrief`). Private 저장소의 GitHub-hosted runner는 무료 할당량 이후 과금될 수 있으므로 워크플로가 Private 저장소에서 실행되지 않도록 했습니다.
2. ZIP을 풀고 폴더 안의 파일 및 숨김 폴더 `.github/workflows/`까지 저장소 루트에 업로드/commit합니다. 저장소 루트에 `project.yml`, `Sources/`, `backend/`, `docs/`, `.github/`가 있어야 합니다. CLI 예시:
   ```bash
   cd RoboBrief
   git init -b main
   git add .
   git commit -m "Initial RoboBrief"
   git remote add origin https://github.com/YOUR_USERNAME/RoboBrief.git
   git push -u origin main
   ```
3. Google AI Studio의 [API 키 페이지](https://aistudio.google.com/api-keys)에서 **Free Tier** 프로젝트의 키를 발급합니다. 결제/유료 Tier를 연결하지 않습니다. [활성 한도](https://aistudio.google.com/rate-limit)에서 모델별 RPM/TPM/RPD를 확인하세요.
4. GitHub 저장소 `Settings → Secrets and variables → Actions → New repository secret`에서 이름 `GEMINI_API_KEY`, 값은 발급받은 API 키를 입력합니다. **키를 소스나 앱에 넣거나 공개 저장소에 커밋하지 마세요.** 모델 변경은 같은 화면의 Variables에 `GEMINI_MODEL`을 등록합니다. 기본 `gemini-3.5-flash-lite`. `MAX_AI_CALLS`는 실행당 호출 시도 상한이며 기본 12입니다. 계정의 무료 한도 내에서 조정하세요. API 키가 없어도 논문 메타데이터를 수집합니다.
5. 저장소 `Settings → Pages → Build and deployment → Source`에서 **GitHub Actions**를 선택합니다.
6. 저장소 `Actions → Daily robotics feed → Run workflow` 실행. 성공하면 `docs/feed.json`이 업데이트되고 GitHub Pages에 배포됩니다. GitHub 토큰의 `contents: write` 권한이 조직 정책 등으로 제한된 경우 `Settings → Actions → General`의 정책을 확인하세요.
7. `Actions → Build iPhone IPA → Run workflow` 실행. 성공한 실행의 Artifacts에서 `RoboBrief-IPA` ZIP을 내려받고 압축을 풀어 `RoboBrief.ipa`를 얻습니다. 소스 변경 시에도 자동 빌드합니다. 현재 생성된 ZIP에는 빌드된 IPA가 **포함되지 않습니다**.
8. 이미 설치된 SideStore에서 VPN 연결 상태를 확인하고 `My Apps → +`를 통해 `RoboBrief.ipa`를 선택해 설치합니다. 무료 Apple 계정의 앱 수 제한과 7일 갱신은 기존 SideStore 사용 방식과 동일합니다. [SideStore FAQ](https://docs.sidestore.io/docs/faq).
9. 앱을 열면 빌드 시 저장소 주소를 기반으로 설정된 피드에 연결합니다. 필요한 경우 앱 `설정`에 `https://YOUR_USERNAME.github.io/RoboBrief/feed.json` (실제 저장소의 GitHub Pages 주소) 입력 후 갱신합니다.

## 2. 내 필터 (v0.2)

홈의 **내 필터** 또는 설정 → 내 논문 필터에서 원하는 한국어·영어 키워드를 추가/삭제할 수 있습니다. 쉼표로 여러 키워드를 입력하고 OR(하나 이상) / AND(모두 포함)를 선택하세요. 영상이 있는 논문만 보기도 독립적으로 적용됩니다. 필터는 기기 내에 저장됩니다. 전체 버튼은 필터 적용을 해제하지만 저장된 키워드를 지우지 않습니다. 필터 초기화는 모든 키워드와 조건을 삭제합니다. 기본은 전체입니다. 키워드는 문자열 검색이며 의미 기반 동의어 검색은 아닙니다. 필터는 앱 내 해설 가능 논문에만 적용되며 서버에서 수집·분석하는 논문 범위와 Gemini 호출 순서는 바꾸지 않습니다. 탐색 및 보관함은 기존처럼 전체 목록에서 검색할 수 있습니다.

## 3. 동작

- 매일 11:15 KST에 신규 cs.RO RSS를 수집합니다. arXiv는 주말/휴일에 신규 공개가 없을 수 있고, GitHub의 예약 작업은 지연될 수 있습니다. 수집한 논문 ID로 중복 방지하며, 신규 논문과 cross-list를 기록하고 replacement는 기본 제외합니다.
- arXiv 초록 페이지 및 PDF 처음 4페이지의 링크를 검사하여 프로젝트 후보를 찾고, 후보 페이지의 HTML에서 공개 MP4/MOV/HLS 및 YouTube 링크를 탐색합니다. 동적 JavaScript 페이지, 외부 검색이 필요한 프로젝트, 일부 영상 형식 및 접근 차단 페이지는 지원하지 않을 수 있습니다. 링크 선택은 휴리스틱이므로 잘못 연결될 수 있습니다.
- Gemini 3.5 Flash-Lite에 PDF(다운로드 실패·30MB 초과 시 초록만) 및 발견한 공개 YouTube URL 또는 MP4 URL을 전달하여 원문 기반 한국어 설명, 근거, 한계 및 영상 시작점을 구조화된 JSON으로 생성합니다. 영상 분석 호출이 실패하면 이후 실행에서 PDF/초록만으로 재시도합니다. 영상 입력이 없으면 타임스탬프를 표시하지 않습니다. 모델이 입력을 읽었다고 해서 타임스탬프나 수치가 사실이라고 보장하지 않습니다.
- Gemini가 429/403/402 제한을 반환하면 새 요청을 중지하고 미처리 논문을 유지합니다. 자동으로 유료 계정으로 전환하지 않습니다. 기본 12회는 호출 **시도** 수이며, 매일 논문 수가 이를 초과하면 처리 대기열이 증가할 수 있습니다. 영구적으로 실패하는 항목은 시도 횟수를 이용해 순서를 늦춥니다. 수집 실패 시 다음날 최신 RSS만 보므로 누락일을 자동 백필하지 않습니다.
- 앱은 최신 피드를 자동 로드하고 저장한 피드로 오프라인 텍스트 열람도 지원합니다. 세로 페이징, 네이티브 TabView, Liquid Glass 버튼, SF Symbols, 햅틱, Reduce Motion 설정, 한국어 음성(시스템 AVSpeechSynthesizer), 북마크 및 검색을 사용합니다.
- 직접 영상은 원본 URL을 AVPlayer로 재생합니다. 한국어 음성 해설 중 원본 음성을 일시적으로 음소거하고, Gemini가 반환한 시간대에서 시작하도록 시도합니다. 원본 영상 다운로드나 재배포는 하지 않습니다. 타임스탬프가 없으면 영상과 설명이 정확히 동기화된 것으로 간주하면 안 됩니다.
- YouTube는 GitHub Pages의 `player.html`을 WKWebView로 띄워 공식 임베디드 플레이어를 표시합니다. 플레이어 컨트롤, 브랜딩, 원본 음성은 변경하지 않습니다. **한국어 음성 해설은 별도 모드**로 제공하며, 장면 타임스탬프에서 공식 플레이어를 다시 열 수 있습니다. 임베드 금지·로그인 필요·재생 제한 시 원본 링크를 이용합니다. 프로젝트 페이지에 공개 영상이 있어도 재사용 라이선스가 자동 확인되는 것은 아니므로 원본을 복제하거나 재편집하지 않습니다.
- 별도 MP4 숏폼을 렌더링하거나 내보내는 기능은 아직 없습니다. 영상이 없는 논문은 타이포그래피 및 모션 패널로 설명합니다. Figure 추출·재사용도 현재 버전의 범위 밖입니다.

## 4. 무료 사용 범위

- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits): 무료 Tier 프로젝트의 한도 내에서만 무료입니다. 무료 프로젝트의 접근 조건이나 한도는 변경될 수 있습니다. YouTube URL 입력은 문서상 preview 기능으로 향후 제한·요금이 달라질 수 있습니다. 무료 Tier는 입력/출력이 제품 개선에 활용될 수 있으므로 공개 논문만 사용합니다.
- 공개 GitHub 저장소의 표준 hosted runner 및 Pages를 사용합니다. Actions artifact 보관 기간을 14일로 설정했으며, 비용이 발생할 수 있는 유료 기능이나 Private runner를 사용하지 않습니다. GitHub의 정책, 저장소 용량, 콘텐츠 한도는 별도입니다. 생성된 요약과 메타데이터는 공개 피드에 게시됩니다. 비공개 자료를 추가하지 마세요.
- 무료 SideStore 설치는 서명 만료 갱신이 필요하며, 무료 Apple Account의 앱 슬롯 제한(보통 SideStore 포함 최대 3개)이 적용됩니다.

## 5. 검증 상태 및 로컬 테스트

```bash
python -m pip install -r backend/requirements.txt
python -m unittest discover -s tests -v
python -m py_compile backend/update.py
```

테스트는 RSS parsing, YouTube URL 식별, 프로젝트 미디어 탐색, Gemini 입력의 모의 응답, quota handling, URL validation을 검사합니다. 실제 Google API 키, 네트워크 요청, GitHub Actions 실행, Xcode SDK 및 iPhone 실기기 테스트는 이 ZIP 제작 환경에서 수행하지 않았습니다. 첫 CI 실행 결과에 따라 수정이 필요할 수 있습니다.

### 참고 문서
- [arXiv cs.RO RSS](https://rss.arxiv.org/rss/cs.RO)
- [Gemini video understanding](https://ai.google.dev/gemini-api/docs/video-understanding)
- [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies)
- [GitHub Actions billing](https://docs.github.com/en/actions/concepts/billing-and-usage)
- [Apple Liquid Glass](https://developer.apple.com/documentation/swiftui/applying-liquid-glass-to-custom-views)
