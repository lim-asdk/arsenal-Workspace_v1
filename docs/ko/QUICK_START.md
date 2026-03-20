# 빠른 시작

이 저장소는 AI 프로필과 MCP 서버를 하나의 워크스페이스로 묶는 개발자용 뼈대입니다.

## 1. 프로젝트 받기

저장소를 clone 하거나 릴리스 패키지를 내려받습니다.

## 2. 비밀값 설정

`.env.example`를 `.env`로 복사한 뒤, API 키나 사설 엔드포인트를 넣습니다.

비밀값은 공개 JSON에 넣지 않는 것이 원칙입니다.

## 3. AI 프로필 설정

공용 템플릿은 `config/profiles/*.json`에 있고, 로컬 런타임 파일은 `user_data/profiles/*.json`에 있습니다.

주요 항목은 다음과 같습니다.

- 프로필 이름
- provider
- model
- system prompt
- API key 또는 API key 참조

## 4. MCP 서버 설정

공용 템플릿은 `config/mcp/*.json`에 있고, 로컬 런타임 파일은 `user_data/mcp/*.json`에 있습니다.

주요 항목은 다음과 같습니다.

- 서버 이름
- transport 유형
- 실행 command 또는 URL
- 필요한 경우 환경 변수 참조

## 5. 앱 실행

`ui_launchers/` 안의 공개 런처를 사용합니다.

- `ui_workspace_desktop_gui_launcher.py`: 데스크톱 셸 실행
- `ui_workspace_browser_mode_launcher.py`: 브라우저 모드 실행
- `ui_workspace_web_server_launcher.py`: 로컬 HTTP/API 서버만 실행
- `ui_workspace_smoke_test_launcher.py`: 스모크 테스트 실행

## 6. 첫 실행 확인

UI가 뜬 뒤에는 아래 순서로 보면 됩니다.

1. 활성 AI 프로필이 보이는지 확인
2. MCP 서버 패널에 상태와 도구 수가 보이는지 확인
3. AI 연결 테스트 실행
4. MCP 연결 테스트 실행
5. `Setup Studio`에서 AI JSON과 MCP JSON을 한 번씩 저장
6. MCP 도구를 한 번 호출하는 채팅 요청 실행

## 중요한 원칙

- 비밀값은 `.env` 또는 로컬 전용 `user_data` JSON에 둡니다
- 일반 설정은 JSON으로 관리합니다
- 기본 사용을 위해 소스 코드를 직접 편집할 필요는 없게 유지합니다
