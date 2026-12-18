# 미드타운 매드니스 3 (Midtown Madness 3, Xbox 미국판) 한글 패치

Midtown Madness 3(Xbox)의 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Midtown Madness 3 (USA).xiso.iso
- 원본 md5: `C2011E795EDE8D58ACEA5AC651C24100`

## 방식

- 바탕: 미국판입니다. 음성은 영어 그대로 두고, 번역도 영어 원문을 바탕으로 했습니다.
- 글: `Data_hd.zip` 의 `menu/locale*/english.pus`(허프만 압축 UTF-16)를 한글로 다시 만듭니다. `XGetLanguage` 를 영어로 고정해 본체 지역·언어와 상관없이 한글이 나옵니다. 인증서 지역은 전 지역(7)입니다.
- 글꼴: `menu/font` 의 `.cdds`(고정 허프만+LZ 압축 DDS)와 `.dif` 글자표 6벌에 한글을 더합니다.
- 그림: 로딩 화면 120장에 박힌 설명·꿀팁을 지우고 한글로 다시 그립니다(영·불·일판 다수결로 빈 판 복원).
- 동영상: 커리어 브리핑·도그쇼 장면·보너스 영상 21편(Bink 1)에 자막을 구워 RAD Bink 1 로 다시 압축합니다. 소리 트랙 6개(언어별)는 트랙 ID 그대로 붙입니다.
- 하드 사본: 게임은 `Data_hd.zip` 을 본체 하드에 복사해 두고 크기만 비교하므로, 빌드마다 크기를 바꿉니다(zip 주석은 쓰면 안 되어 채움 항목 사용).

## 폴더

- `data/` — 게임 글 한글(`pub/mm3_ko.tsv`)·로딩 그림 꿀팁 한글(`pub/load_hints_ko.tsv`)·동영상 자막(`movie_ko.tsv`, 문장 번호 → 한글). 원문 대사는 넣지 않았습니다.
- `tools/` — 빌드(`build.py`)·글(`pus.py`)·글꼴(`cdds.py`·`font.py`)·로딩 그림(`plate.py`·`load_render.py`)·동영상(`movsub.py`)·디스크(`xiso.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

빌드: `python tools/movsub.py`(동영상, 바뀔 때만) → `python tools/build.py <출력 ISO>`

원본 게임 데이터(디스크·글·그림·동영상)와 글꼴 파일은 들어 있지 않습니다.
