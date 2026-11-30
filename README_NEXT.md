# 영상 수집 및 상품 추출

GitHub Actions의 `Collect YouTube channels and videos` 워크플로는 채널 발견,
최근 영상 동기화, 후보 점수화 후 OpenRouter 상품 추출까지 실행합니다.
워크플로 입력 `extract_limit`은 수동 실행 시 기본 5개이므로 먼저 샘플을 안전하게
검증할 수 있습니다. 예약 실행은 입력 없이 실행되어 매 회 최대 25개를 처리합니다.

필요한 GitHub Actions secrets: `YOUTUBE_API_KEY`, `SUPABASE_URL`,
`SUPABASE_SERVICE_ROLE_KEY`, `OPENROUTER_API_KEY`.

로컬에서 대기 영상 5개만 추출하려면 저장소 루트에서 환경변수를 설정한 뒤 실행합니다:

```bash
python -m collector.extract_products --limit 5
```

수동 실행에서는 `extract_limit`을 조정하고, 전체 대기열은 한 번에 실행하기보다
기본 배치 크기(25개)로 나누어 처리하는 것을 권장합니다. 추출 결과는 승인·공개
상태와 추천 근거를 충족할 때 홈 목록에 표시되며, 홈 카탈로그 캐시는 60초입니다.
