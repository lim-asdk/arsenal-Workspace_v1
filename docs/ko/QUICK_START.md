# 빠른 시작

## 1. 저장소 받기

저장소를 복제하거나 릴리스 패키지를 내려받습니다.

## 2. 비밀값 설정

`.env.example`을 `.env`로 복사한 다음, 본인 API 키를 넣습니다.

`.env`에는 주로 다음 값을 둡니다.

- AI 제공자 API 키
- 개인 토큰
- 민감한 엔드포인트 값

## 3. AI 프로필 설정

공개 템플릿은 `config/profiles/*.json`에 있고, 로컬 실행 파일은 `user_data/profiles/*.json`에 있습니다.

주로 수정하는 항목은 다음과 같습니다.

- 프로필 이름
- 제공자
- 모델
- 시스템 프롬프트
- `api_key` 또는 `api_key_env`

## 4. MCP 서버 설정

공개 템플릿은 `config/mcp/*.json`에 있고, 로컬 실행 파일은 `user_data/mcp/*.json`에 있습니다.

주로 수정하는 항목은 다음과 같습니다.

- 서버 이름
- 전송 방식
- 실행 명령 또는 URL
- 필요한 경우 환경 변수 참조

## 5. 앱 실행

공개 런처는 `ui_launchers/`에 모아 두었습니다.

- `ui_workspace_desktop_gui_launcher.py`: 데스크톱 창 실행
- `ui_workspace_browser_mode_launcher.py`: 브라우저 모드 실행 및 로컬 UI 열기
- `ui_workspace_web_server_launcher.py`: 로컬 HTTP/API 서버만 실행
- `ui_workspace_smoke_test_launcher.py`: 워크스페이스 스모크 테스트 실행

## 6. 첫 실행 검증

UI가 뜨면 아래 순서로 확인합니다.

1. 활성 AI 프로필이 보이는지 확인
2. MCP 서버 패널의 상태와 툴 개수가 맞는지 확인
3. AI 연결 테스트 실행
4. MCP 연결 테스트 실행
5. `Setup Studio`에서 AI JSON과 MCP JSON 저장
6. MCP 툴을 쓰는 채팅을 한 번 보내보기

이 순서대로 보면 런처, 설정, AI 런타임, MCP 연결, 공용 UI가 같이 잘 동작하는지 빠르게 확인할 수 있습니다.

## 중요한 규칙

- 비밀값은 `.env` 또는 로컬 전용 `user_data` JSON에 둡니다
- 일반 설정은 JSON으로 관리합니다
- 기본 사용을 위해 소스 코드를 직접 수정하게 하면 안 됩니다
