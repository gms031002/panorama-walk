# C07 건축 공간 360° 관람

설계 패널의 QR을 스캔하면 해당 위치의 파노라마가 전체 화면으로 열린다. 손가락으로 끌어 둘러보고 두 손가락으로 확대·축소한다. 하단의 층·장소 버튼은 6.5초 동안 조작이 없으면 사라지고 화면을 터치하면 다시 나타난다. [모바일 관람 열기](https://gms031002.github.io/panorama-walk/)

## 관람 위치와 모델 출처

Twinmotion 2026.1-Revit에서 **C07_v36_Facade_Grid_4K**의 `C07 본관`을 살펴보고, 거리에서 실내로 들어가는 순서로 다섯 지점을 골랐다. 아래의 `Image` 이름은 원본 모델의 **Media → Image**에 저장된 카메라다. 같은 위치에서 **Media → Panorama**로 구면 카메라를 만들었다. 오른쪽의 번호는 관람용 작업 사본 `C07_360_Tour.tm`의 **Media → Panorama**에서 확인할 수 있다. [관람 지점과 초기 시야 설정](docs/scenes.json)

| 관람 위치 | 처음 보이는 공간 | 원본 Image | Panorama |
| --- | --- | --- | --- |
| [거리 전경](https://gms031002.github.io/panorama-walk/?scene=street-facade) | 거리 건너편에서 본 곡면 입면, 유리 너머로 보이는 층들과 1층 필로티 | `C07_BlueHour_Facade_Grid` | `Panorama5` |
| [필로티 앞](https://gms031002.github.io/panorama-walk/?scene=piloti) | 보도와 만나는 모서리의 기둥, 천장과 주차 공간 | `C07_Piloti_Stone_A_Closeup` | `Panorama1` |
| [카페 계단 좌석](https://gms031002.github.io/panorama-walk/?scene=cafe-terraces) | 목재 계단형 좌석의 단차와 거리 쪽 전면창 | `C07_Cafe_1F_Oak_Terraces` | `Panorama2` |
| [카페 라운지](https://gms031002.github.io/panorama-walk/?scene=cafe-lounge) | 창가 테이블과 목재 벽면을 마주 보는 좌석 | `C07_Cafe_2F_Oak_Lounge` | `Panorama3` |
| [명예 작품전](https://gms031002.github.io/panorama-walk/?scene=honors-gallery) | 상부 계단참의 전시 벽과 조명을 받은 작품 세 점 | `C07_Honors_Gallery_Upper_Landing` | `Panorama4` |

다섯 지점 모두 Twinmotion에서 4096×2048 픽셀의 단안 구면 PNG로 출력했다. 웹용 JPG는 같은 해상도를 유지하며, 장당 약 0.70~1.37 MB다. [웹용 파노라마 파일](docs/panoramas/)

카페의 층 표시는 원본 카메라 이름의 `1F`와 `2F`를 따랐다. 전시 공간의 메뉴는 벽면에 적힌 ‘명예 작품전’과 카메라 이름의 ‘Upper Landing’을 근거로 ‘계단참’으로 표시했다. 검토 범위는 열린 모델의 저장 카메라와 그 위치에서 촬영한 구면 이미지다. 별도 층별 도면과 측량 자료는 확인 범위 밖이다.

## 로컬 실행

압축을 풀고 `README.md`와 `docs`가 함께 있는 프로젝트 폴더에서 다음 명령을 실행한다. Windows에서는 `py`, macOS·Linux에서는 `python3`를 사용한다.

```powershell
py -m http.server 8000 --bind 127.0.0.1 --directory docs
```

컴퓨터에서는 [로컬 뷰어](http://127.0.0.1:8000/)를 연다. 휴대폰에서 같은 Wi-Fi로 테스트하려면 서버를 `Ctrl+C`로 종료하고 아래 명령으로 시작한다. 휴대폰 브라우저에 `http://컴퓨터의Wi-Fi용IPv4주소:8000/`을 입력한다. Windows에서 이 주소는 `ipconfig`로 확인할 수 있다. 외부 관람자는 공개 HTTPS 주소를 사용한다. [공개 뷰어](https://gms031002.github.io/panorama-walk/)

```powershell
py -m http.server 8000 --bind 0.0.0.0 --directory docs
```

## 이미지 교체와 관람 지점 추가

1. Twinmotion에서 눈높이로 이동하거나 기존 카메라를 선택한다. **Media → Panorama → Add pano**로 위치를 추가한다. **Export → Local → Panorama**에서 내보낼 지점을 선택하고 전체 구면을 단안으로 내보낸다. 이번 작업에서는 렌더 PNG에서 웹용 JPG와 메뉴용 썸네일을 만들었다. [Epic Games의 관람점 생성 안내](https://dev.epicgames.com/documentation/en-us/twinmotion/creating-images-and-panoramas) · [출력 해상도와 3D Mode](https://dev.epicgames.com/documentation/en-us/twinmotion/export-settings-for-images-and-panoramas-in-twinmotion)
2. 가로 360°·세로 180°, 가로세로 비율 2:1인 JPG를 `docs/panoramas/`에 넣는다. 메뉴 이미지는 `docs/thumbs/`에 둔다. 현재 썸네일은 각 지점의 첫 시선을 정사각형으로 투영한 144×144 JPG다.
3. `docs/scenes.json`의 `scenes` 배열에 항목을 추가한다. `id`는 영문 소문자·숫자로 시작하는 고유 식별자다. `name`과 `floor`는 메뉴 이름, `panorama`와 선택 항목 `thumbnail`은 `docs/` 기준 상대 경로다. `yaw`·`pitch`는 도 단위의 수평·수직 시선이고 `vfov`는 세로 화각이다. `yaw`의 양수는 오른쪽, `pitch`의 양수는 위쪽이다. `startScene`이 첫 화면을 정한다. [실제 설정 예시](docs/scenes.json)

층 버튼은 해당 층의 첫 지점으로 이동하고, 장소 버튼에서는 전체 지점을 고를 수 있다. 고화질 이미지는 해당 지점을 선택할 때만 불러온다. 새 사진이 준비되면 페이드로 전환한다. 사진 누락·손상·잘못된 비율에는 재시도와 복구 버튼이 표시된다. [장면 이동과 오류 처리](docs/tour.js) · [구면 투영과 터치 조작](docs/panorama.js)

## GitHub Pages 배포

1. 공개 저장소에 `docs/index.html`, `docs/scenes.json`, `docs/.nojekyll`, 뷰어 코드, 사진과 라이브러리를 포함한 `docs/`를 올린다.
2. 저장소의 **Settings → Pages → Build and deployment**에서 **Deploy from a branch**를 선택하고 `main`, `/docs`로 저장한다. 같은 브랜치에서 사이트 파일을 갱신하면 재배포된다. [GitHub 공식 배포 안내](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#publishing-from-a-branch)
3. Pages의 **Visit site**에서 기본 주소와 `?scene=장소ID` 주소를 연다. 관람에 필요한 코드는 정적 HTML·CSS·JavaScript이며 별도 빌드, 백엔드, 데이터베이스가 필요하지 않다. [현재 공개 저장소](https://github.com/gms031002/panorama-walk)

## 설계 패널용 QR

프로젝트 폴더에서 실행하면 `qrcodes/`에 장소별 인쇄용 SVG와 장소·주소 대응표 `links.csv`가 생성된다. 벡터 QR은 가로세로 비율과 흰 여백을 유지해 패널에 배치한다. `--out 경로`로 출력 위치를 정할 수 있다. [QR 생성 스크립트](scripts/make_qr.py)

```powershell
py scripts/make_qr.py "https://gms031002.github.io/panorama-walk/"
```

이미 인쇄한 예시 QR 세 개도 계속 사용할 수 있다. `roof-garden`은 거리 전경, `adams-bridge`는 필로티 앞, `wharf-terrace`는 카페 계단 좌석으로 열린다. 앞으로 주소를 변경할 때도 최상위 `aliases`에 이전 ID와 현재 ID를 기록한다. [주소 대응 설정](docs/scenes.json)

## 테스트

로컬 HTTP 서버에서 모바일 세로·가로 화면, 자동 로딩, 첫 시야, 터치 조작, 메뉴 자동 숨김, 페이드, 빠른 장소 전환, 손상된 이미지와 이전 주소 복구를 확인한다. QR은 각 SVG를 렌더링해 ZXing으로 판독한 뒤, 복원된 URL이 해당 장소를 여는지 검사한다. Chrome은 드래그와 두 손가락 터치를, WebKit은 드래그와 줌 키를 검사한다. 실물 iPhone·Android와 인쇄물 카메라 스캔은 이번 자동 테스트 범위 밖이다. [브라우저 테스트](tests/check_tour.py)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install playwright pillow zxing-cpp
.venv\Scripts\python -m playwright install chromium webkit
.venv\Scripts\python tests/check_tour.py --browser chromium
.venv\Scripts\python tests/check_tour.py --browser webkit
```

구면 투영에는 Pannellum 2.5.7, QR에는 Project Nayuki QR Code generator v1.8.0을 사용한다. [Pannellum 라이선스](docs/vendor/pannellum/COPYING) · [QR 인코더와 라이선스](scripts/vendor/qrcodegen.py)
