# 직접 빌드하기

## 준비물
- 원본 디스크 이미지 `Omega Boost (Japan) (En,Ja).bin/.cue` (README의 해시와 일치), 저장소 루트에
- Python 3.12 이상, `pip install pillow numpy`
- 글꼴: `docs/FONT_CREDITS.md` 참고
- 번역 대본 `tools/strings_ko.py`(UI 문자열), `tools/text_ko.py`(자막·그림 글자) (저장소 미포함)

## 순서
1. 파일 추출·확인: `python tools/extract.py`, `python tools/dumpomt.py` (OMT 그림 묶음 확인용)
2. 빌드: `python tools/build.py`
   - 실행 파일·TITLE/TU/BRI 오버레이 문자열과 한글 글꼴, 동영상 자막(OMM)·자막 시간표(MOVIE.BIN), OMT 그림 글자를 제자리에서 바꾸고 섹터 EDC/ECC를 다시 계산해 `Omega Boost (Korean).bin/.cue` 를 만듭니다. 파일 크기와 위치는 원본과 같습니다.
3. xdelta: `xdelta3 -e -0 -s "Omega Boost (Japan) (En,Ja).bin" "Omega Boost (Korean).bin" Omega_Boost_KO_v1.0.xdelta`

## 검수 도구
- `tools/host.py` — 헤드리스 libretro(mednafen PSX) 호스트. `GAME` 환경 변수에 cue 경로를 넣고 실행합니다. 코어 DLL 경로는 파일 안 `CORE` 값을 고치세요.
- `tools/emu.py` — 위 호스트를 조작하는 클라이언트(버튼, RAM 읽기·쓰기, 스크린샷, 상태저장)
- `tools/nav.py`, `tools/ktour.py` — 메뉴를 돌며 스크린샷을 찍는 스크립트
