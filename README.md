# 오메가 부스트 (PS1) 비공식 한글패치

PS1 일본판 **オメガブースト (오메가 부스트, SCPS-10020)** 비공식 한국어 패치입니다. 이 저장소에는 제작 도구와 기술 문서만 있고, 패치 파일(xdelta)은 [Releases](../../releases)에서 받을 수 있습니다. 게임 원본·원문·번역 대본은 포함하지 않습니다.

![타이틀](docs/images/02_title.png)

## 게임 소개

『오메가 부스트』는 그란 투리스모의 폴리포니 디지털이 1999년에 만든 3D 슈팅 게임입니다. 인류 문명을 지배하려는 기계 생명체 「알파 코어」에 맞서, 시간을 거슬러 올라가는 「타임 샤프트」를 통해 과거로 뛰어든 인간형 전투기 오메가 부스트의 싸움을 그립니다. 360도 어느 방향으로든 기체를 돌려 적을 록온해 쓸어 버리는 시원한 전투와, 실사 동영상으로 연출한 오프닝·엔딩이 특징입니다. 일본판은 메뉴가 영어, 동영상 자막이 일본어로 되어 있습니다.

## 적용 방법
1. 아래 해시와 일치하는 **원본 `.bin`/`.cue`** (Redump 형식 `Omega Boost (Japan) (En,Ja)`, 단일 트랙)를 준비합니다. (CHD·PBP·ECM 등으로 변환한 이미지에는 적용할 수 없습니다.)
   - PowerShell: `Get-FileHash -Algorithm MD5 -LiteralPath '.\Omega Boost (Japan) (En,Ja).bin'`
2. xdeltaUI 같은 도구로 xdelta를 적용합니다. (Patch = xdelta, Source File = 원본 BIN, Output File = 새 파일명)
   - 명령줄:
     ```
     xdelta3 -d -s "Omega Boost (Japan) (En,Ja).bin" Omega_Boost_KO_v1.0.xdelta "Omega Boost (Korean).bin"
     ```
3. 원본 `.cue` 를 복사해 이름을 바꾸고 `FILE "..."` 줄을 새 `.bin` 파일명으로 고칩니다.
4. 만들어진 `.cue` 를 DuckStation 등 PS1 에뮬레이터나 ODE 장치에서 실행합니다.

| 항목 | 값 |
| --- | --- |
| 원본 BIN 크기 | 612,604,272 바이트 |
| 원본 BIN MD5 | `bf606cd4237e8f6ce013d17974508b6f` |
| 원본 BIN SHA-1 | `5387a5436f38fa9c6e4755862307ac7c1aa1da2e` |
| xdelta 크기 | 261,329 바이트 |
| xdelta SHA-256 | `9b413f41416fb3f6301f76f5063887e646651b787821320c41d70c8e09ccab5c` |
| 결과 BIN MD5 | `2bf0ca1f8511b9509bf733bd1aa2bbd1` |
| 결과 BIN SHA-256 | `32165c11f588f5c45b3a23777669594c747642d700cd7720faad36d7877df7ed` |

## 주의
- 원본에서 만든 **상태저장(세이브 스테이트)** 은 불러오지 마세요. 글꼴 배치가 달라 글자가 깨집니다. 메모리 카드 세이브는 그대로 쓸 수 있습니다.
- xdelta는 압축하지 않은 형식입니다.

## 한글화 내용
- 메뉴·옵션·랭킹·로드/세이브·메모리 카드 메시지·브리핑·트레이닝 화면 등 영어 문자열 **229개 전체** 직접 번역
- 오프닝 동영상 자막 31줄, 엔딩 동영상 자막 11줄 번역
- 영상 속 영어 문구에 자막 추가: 「Alpha core dumped」(알파 코어 덤프 완료), 「MODE: READY」(모드: 준비), ENIAC 명판(에니악 펜실베이니아 대학 무어 전기공학부 1944) — 자막 수가 고정이라 이어지는 두 줄을 합쳐 자리를 만들었습니다
- 그림 글자: 메뉴 버튼, 메뉴 제목 로고, 옵션 항목, 브리핑 LED 문자·축 표시, 트레이닝 화면, 버튼 안내, 존 번호, 제작사 로고 화면 문구 — 원래 글자 위치·크기를 측정해 맞춰 그림
- 타이틀 화면: 로고를 가리지 않도록 아래 빈 줄에 작은 「오메가 부스트」 표기 (로고와 함께 색이 바뀜)
- 글꼴: 자막·제목 나눔스퀘어네오, 작은 글씨 갈무리7·갈무리9

## 그대로 둔 것
- 원래 영어 로고 그림(OMEGA BOOST, omegaboost 등)과 저작권 문구
- 오프닝의 장식용 문자 화면, 엔딩의 MODE: SEARCH·COORDINATES 화면(기존 자막과 겹침), 작은 도로 표지판
- 동영상 음성(일본어)

## 검증 범위
mednafen(libretro) PSX 코어에서 로고 화면, 오프닝 동영상과 자막, 타이틀, 메뉴 전체, 옵션, 랭킹, 로드/세이브, 트레이닝, 캠페인 브리핑과 1존 시작, 엔딩 동영상 자막을 확인했습니다. 전체 클리어 플레이 검증은 하지 않았습니다. 문제를 발견하면 Issues에 알려 주세요.

## 스크린샷
| | |
| --- | --- |
| ![로고](docs/images/01_logo.png) | ![오프닝](docs/images/03_opening.png) |
| ![동영상 자막](docs/images/04_movie.png) | ![메뉴](docs/images/05_menu.png) |
| ![옵션](docs/images/06_options.png) | ![브리핑](docs/images/07_briefing.png) |
| ![타깃 정보](docs/images/08_target.png) | ![존 시작](docs/images/09_zone.png) |
| ![게임 화면](docs/images/10_game.png) | |

## 문서
- [CHANGELOG.md](CHANGELOG.md) — 변경 기록
- [docs/TECHNICAL.md](docs/TECHNICAL.md) — 파일 형식과 한글화 방법
- [docs/BUILD.md](docs/BUILD.md) — 직접 빌드하는 방법
- [docs/FONT_CREDITS.md](docs/FONT_CREDITS.md) — 글꼴
- [RIGHTS.md](RIGHTS.md) — 권리 및 외부 자료
