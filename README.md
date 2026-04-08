# waifu.pics-downloader

## 소개

**waifu.pics-downloader**는 `waifu.pics` API에서 이미지를 비동기적으로 받아와 로컬에 저장하는 간단한 파이썬 스크립트입니다. `httpx`, `asyncio`, `aiofiles`를 사용해 여러 카테고리의 이미지를 병렬로 다운로드하며, SFW와 NSFW 타입을 모두 지원합니다. 기본 저장 경로는 `img`이며, API 베이스 URL은 `WAIFU_PICS_API` 환경 변수로 변경할 수 있습니다.

AI 학습용 이미지를 다운로드 하기위해서 만들었습니다.

## 사용법

요구사항:
- uv
- 의존 패키지: `httpx`, `aiofiles`

실행 예:
- 한 번만 실행: `uv run main.py --once`
- 연속 실행(예: SFW에서 3개 카테고리를 60초 간격으로 반복): `uv run main.py -t sfw -c 3 -i 60`
- NSFW에서 동시 다운로드 5로 실행: `uv run main.py -t nsfw -C 5`

주요 옵션:
- `-t`, `--type` : `sfw` (기본) 또는 `nsfw`
- `-c`, `--count` : 반복당 요청할 카테고리 수 (기본 `1`)
- `-i`, `--interval` : 연속 실행 시 반복 간격(초) (기본 `60`)
- `--once` : 한 번만 실행하고 종료
- `-C`, `--concurrent` : 최대 동시 다운로드 수 (기본 `10`)

저장 경로:
- 기본적으로 `img` 디렉토리에 파일을 저장합니다.
