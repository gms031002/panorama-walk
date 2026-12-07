# C07 건축 공간 360° 관람

일반 주소나 장소별 QR로 접속하면 1~5층을 펼친 아이소메트릭 건물 지도가 먼저 보인다. 기본 주소에서는 3층을, 설계 패널의 QR에서는 해당 장소의 층을 강조한다. 이름표나 원을 누르면 파노라마가 전체 화면으로 열린다. 손가락으로 끌어 둘러보고 두 손가락으로 확대·축소한다. 파노라마 오른쪽 위의 **낮 / 밤**을 누르면 같은 시선과 배율로 현재 장소의 다른 시간대를 볼 수 있다. 하단 왼쪽 **뒤로**는 선택한 시간대를 유지하며 전체 건물 지도(홈)로 돌아간다. 오른쪽 **지도**에서는 현재 위치를 확인하고 보던 시야로 복귀할 수 있다. 관람 버튼은 6.5초 동안 조작이 없으면 사라지고 화면을 터치하면 다시 나타난다. [모바일 관람 열기](https://gms031002.github.io/panorama-walk/)

## 층별 관람과 모델 출처

지도는 낮으로 열린다. **밤**을 누르면 왼쪽 위의 해가 타원 궤도를 따라 지고 오른쪽에서 달이 떠오른다. 같은 광원의 위치로 볼록한 바닥의 명암, 슬래브 위의 빛, 벽 측면과 층 바닥이 드리우는 그림자를 계산한다. **낮**을 누르면 같은 경로를 거슬러 돌아온다. 전체 전환은 1,280ms이며 사인 곡선으로 가속·감속한다. 바닥광은 미리 계산한 96×96개의 표면 방향을 사용해 움직이는 동안 초당 최대 30회 갱신한다. [궤도·광원·전환 시간](docs/map-world.js) · [도면 재질과 그림자](docs/map.css)

선택한 시간대 `timeMode`는 열린 페이지에서 유지된다. 다른 층을 고르거나 파노라마에서 지도로 돌아와도 같은 시간대로 보인다. 전환 중 반대 버튼을 누르면 현재 궤도 위치에서 역방향으로 이어지고, 끝나면 조명 갱신이 멈춘다. [시간대 상태와 재생](docs/map-world.js)

건물 전체 지도는 1층부터 44ms 간격으로 차례로 올라온다. 각 층은 20px 아래에서 540ms 동안 상승하고, 마지막에 1px를 가볍게 정착한다. 다섯 층이 모두 자리 잡기까지는 716ms가 걸린다. 개별 층을 누르면 340ms 안에 확대와 정착이 끝난다. 상승 구간의 감속 곡선은 `cubic-bezier(.2,.76,.26,1)`이다. ‘동작 줄이기’를 켜면 도면과 시간대가 즉시 표시된다. [지도 등장 설정](docs/map.css) · [층 이동 설정](docs/building-map.js)

해·달이 교대하는 궤도와 건물들이 시차를 두고 상승하는 흐름은 두 레퍼런스를 참고했다. 서비스에서 사용하는 아이콘과 모션은 기존 지도에 맞추어 구현했다. [Day Night Cycle](https://lottiefiles.com/free-animation/day-night-cycle-XDQiaM4Nfl) · [City Building Construction](https://lottiefiles.com/free-animation/city-building-construction-I2wUm11CqF)

하단 **뷰**에는 현재 층의 관람 지점이 표시된다. 다른 층을 보려면 **지도**를 열고 도면이나 층 이름을 누른 뒤, 원 또는 장소 이름표를 누른다. 첫 화면에서 층을 고르면 해당 층의 관람 지점이 나타난다. QR로 들어와 강조된 층을 누르면 채운 원과 이름표가 QR 위치를 가리킨다. [층·뷰·초기 시야 설정](docs/scenes.json)

전체 지도에는 층을 펼쳐 놓은 흑백 도면과 간단한 가구 배치가 보인다. 층을 선택하면 해당 도면이 부드럽게 확대된다. 채운 원은 현재 뷰, 빈 원은 다른 뷰다. 지도 하단 왼쪽 **뒤로**를 누르면 층 상세에서 건물 전체로 돌아간다. 파노라마에서 지도를 열었을 때는 전체 지도에서 한 번 더 눌러 보던 시야로 돌아갈 수 있다. 모든 층의 도형·가구·관람 위치는 좌우로 반전한 투영을 공유한다. 이름표와 층 버튼은 바로 읽을 수 있다. 건물 전체와 1층 상세에서 옅은 도로와 보도가 건물 앞 모서리를 따라 지도 끝까지 이어진다. 작은 보행자는 건물 앞 보도를 왕복한다. ‘동작 줄이기’를 켜면 보행자가 정지하고 층이 즉시 전환된다. [지도 표시와 이동](docs/building-map.js)

층 외곽과 벽·계단은 C07 모델의 Datasmith 자료 `C07_Community_38/current.udatasmith`를, 가구 배치는 `C07_Interior_Furniture_and_Elevators_2026-12-05.tm`과 그 안에 배치한 가구 모델을 기준으로 작성했다. 관람 지점은 아래 표에 적힌 촬영 카메라의 평면 좌표를 사용한다. 도로는 같은 모델에 배치된 차도, 보도와 연석을 바탕으로 그렸다. C07 외부 모델 내보내기 파일의 보도·연석 형상은 `vehicle_placement.udatasmith` 9119행과 9127행, 건물 쪽 차도·차선·분리대 형상은 14319~14423행에서 확인할 수 있다. 지도에서는 사용자가 빨간 선으로 표시한 1층 전면 모서리에 보도 안쪽 경계를 맞추고, 모델에서 읽은 도로 단면과 차선 간격을 화면 가장자리까지 이어 그렸다. 현장 실측과 주변 도로망은 조사 범위 밖이다. [층별 도형과 1층 도로](docs/building-map.json) · [관람 위치](docs/scenes.json)

## 낮·밤 파노라마와 전경

전체 지도에서 건물 앞 **전경**을 누르면 선택한 시간대의 외관이 열린다. 점 위의 옅은 부채꼴은 카메라가 바라보는 방향이다. 먼 외부 촬영 위치는 전면 보도 가까이에 표시한다. 보이드와 심화 전시실 추가뷰는 각각 4층·5층을 골라 들어간다. [전경 진입 주소](https://gms031002.github.io/panorama-walk/?scene=exterior-overview)

촬영 모델은 작업 폴더의 `C07-twinmotion-exports/C07_Studio_Grid_Windows_and_Tour_2026-12-07.tm`이다. 각 장소의 낮과 밤은 같은 위치와 방향에서 촬영했다. 시간대 표기가 있는 저장 뷰를 우선했고, 한쪽 시간대만 있는 곳은 모델에 저장된 낮 또는 밤의 하늘과 노출 설정을 같은 카메라에 적용했다. 회화실과 소묘실의 외벽에는 기존 기둥 사이로 격자 통창이 들어갔다. 4층 공동 미술 작업실의 낮·밤 파노라마는 `C07_4F_Community_Studio_Lighting_2026-12-07.tm`에서 다시 촬영했다. 통로에 프레임 펜던트를 달고 작품 벽과 계단참에 스폿 조명을 배치했다. [웹 촬영 위치와 초기 시야](docs/scenes.json)

| 위치 | 관람 지점 | Twinmotion 기준 뷰 | 장소 ID |
| --- | --- | --- | --- |
| 1층 | [주차장](https://gms031002.github.io/panorama-walk/?scene=parking) | `주차장(night)` | `parking` |
| 1층 | [건물 입구](https://gms031002.github.io/panorama-walk/?scene=entrance) | `건물 입구(night)` | `entrance` |
| 2층 | [카페](https://gms031002.github.io/panorama-walk/?scene=cafe-lounge) | `카페(night)` | `cafe-lounge` |
| 2층 | [명예 전시장](https://gms031002.github.io/panorama-walk/?scene=honors-gallery) | `전시장(night)` | `honors-gallery` |
| 3층 | [소묘실](https://gms031002.github.io/panorama-walk/?scene=drawing-studio) | `소묘실(Day)` | `drawing-studio` |
| 3층 | [회화실](https://gms031002.github.io/panorama-walk/?scene=painting-studio) | `회화실(DAY)` | `painting-studio` |
| 4층 | [공동 미술 작업실](https://gms031002.github.io/panorama-walk/?scene=shared-art-studio) | `4F_Community_Tables` | `shared-art-studio` |
| 4층 | [외부공간](https://gms031002.github.io/panorama-walk/?scene=open-terrace) | `Panorama11` | `open-terrace` |
| 4층 | [보이드](https://gms031002.github.io/panorama-walk/?scene=fourth-floor-void) | `4층 보이드뷰(Day)` | `fourth-floor-void` |
| 5층 | [심화 실기·전시](https://gms031002.github.io/panorama-walk/?scene=advanced-studio) | `5F_Gallery_Window` | `advanced-studio` |
| 5층 | [디지털 디자인실](https://gms031002.github.io/panorama-walk/?scene=digital-design-studio) | `5F_Digital_Overview` | `digital-design-studio` |
| 5층 | [심화 전시실 추가뷰](https://gms031002.github.io/panorama-walk/?scene=gallery-additional-view) | `5층 추가뷰(Day)` | `gallery-additional-view` |
| 외부 | [전경](https://gms031002.github.io/panorama-walk/?scene=exterior-overview) | `전경 뷰 (day)` | `exterior-overview` |

Twinmotion의 **Media → Panorama**에서 `DAY_<장소 ID>`와 `NIGHT_<장소 ID>`를 찾을 수 있다. 원본 PNG는 `C07-twinmotion-exports/day-night-360-20261207/`에 있다. 웹에서 사진을 교체할 때는 낮 JPG를 기존 장소 목록에 적힌 경로에, 밤 JPG를 `docs/panoramas/night/<장소 ID>.jpg`에 넣는다. 야간 썸네일은 `docs/thumbs/night/<장소 ID>.jpg`에 둔다. [장소별 낮 사진 경로](docs/scenes.json) · [야간 사진](docs/panoramas/night)

## 첫 접속 화면

첫 화면에는 건물 전체 지도가 바로 표시된다. 초기 도면은 HTML에 포함되며 원본 도면이나 층 구성이 바뀌면 저장소에서 `py scripts/build_entry_map.py`로 갱신한다. 그림마중 로고와 다운로드 진행 바는 첫 관람 지점을 눌러 사진을 받는 동안 표시된다. [로고 원본](docs/brand/geurim-majung.gif) · [완성된 로고 정지 화면](docs/brand/geurim-majung-still.png) · [다운로드 측정](docs/panorama.js)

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
3. `docs/scenes.json`의 `scenes` 배열에 항목을 추가한다. `id`는 영문 소문자·숫자로 시작하는 고유 식별자다. `name`과 `floor`는 메뉴 이름, `panorama`와 선택 항목 `thumbnail`은 `docs/` 기준 상대 경로다. `yaw`·`pitch`는 도 단위의 수평·수직 시선이고 `vfov`는 세로 화각이다. `yaw`의 양수는 오른쪽, `pitch`의 양수는 위쪽이다. `startScene`이 등록되지 않은 주소에서 안내하는 기본 관람 지점을 정한다. [실제 설정 예시](docs/scenes.json)

같은 층의 지점은 `scenes` 배열에서 이웃하게 배치하고 원하는 메뉴 순서대로 적는다. 지도에 원과 이름표를 놓을 때는 `mapPosition`에 Twinmotion 카메라의 수평 좌표 `[x, y]`를 미터 단위로 넣는다. 좌표가 아직 없는 곳도 해당 층의 장소 목록에서 열 수 있다. 지도는 접속할 때 불러오고, 고화질 사진은 장소를 선택할 때 불러온다. 사진이 준비되면 페이드로 전환한다. 사진 누락·손상·잘못된 비율에는 재시도와 복구 버튼이 표시된다. [지도 위치 설정](docs/scenes.json) · [장면 이동과 오류 처리](docs/tour.js) · [구면 투영과 터치 조작](docs/panorama.js)

새 관람 지점의 QR을 미리 인쇄할 때는 그 지점에 `"available": false`를 넣으면 지도에서 그 장소를 선택했을 때 준비 중 안내가 뜬다. JPG를 올린 뒤 이 항목을 지우면 같은 QR로 사진을 볼 수 있다. [층과 뷰 설정 파일](docs/scenes.json)

## GitHub Pages 배포

1. 공개 저장소에 `docs/index.html`, `docs/scenes.json`, `docs/.nojekyll`, 뷰어 코드, 사진과 라이브러리를 포함한 `docs/`를 올린다.
2. 저장소의 **Settings → Pages → Build and deployment**에서 **Deploy from a branch**를 선택하고 `main`, `/docs`로 저장한다. 같은 브랜치에서 사이트 파일을 갱신하면 재배포된다. [GitHub 공식 배포 안내](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#publishing-from-a-branch)
3. Pages의 **Visit site**에서 기본 주소와 `?scene=장소ID` 주소를 연다. 관람에 필요한 코드는 정적 HTML·CSS·JavaScript이며 별도 빌드, 백엔드, 데이터베이스가 필요하지 않다. [현재 공개 저장소](https://github.com/gms031002/panorama-walk)

## 비공개 방문 통계

Umami Cloud의 개인 계정에서 `gms031002.github.io`를 등록하고 공유 링크를 비워 둔다. 발급된 **Website ID**를 [관람 페이지](docs/index.html)의 `data-umami-website-id`에 넣어 배포하면 집계가 시작된다. 빈 값은 집계를 끈다. PC에서 같은 계정으로 로그인하면 기간별 방문자 추정치와 방문 횟수를 볼 수 있다. [대시보드](https://cloud.umami.is/) · [공유 설정](https://docs.umami.is/docs/enable-share-url)

공개 사이트가 열릴 때 관람 페이지 경로를 한 번 전송한다. 층·장소·낮밤 이동은 추가 전송을 일으키지 않는다. 로컬 미리보기, 브라우저의 추적 거부 설정, 통계 서버의 응답은 관람 동작에 영향을 주지 않는다. [Umami 수집 API](https://docs.umami.is/docs/api/sending-stats)

## 설계 패널용 QR

현재 공개 주소용 ZIP에는 열 곳의 인쇄용 SVG, 미리보기용 PNG와 층·뷰·주소 대응표가 들어 있다. [패널용 QR 10개 다운로드](https://gms031002.github.io/panorama-walk/downloads/panorama-panel-qr.zip)

프로젝트 폴더에서 실행하면 `qrcodes/`에 장소별 인쇄용 SVG와 장소·주소 대응표 `links.csv`가 생성된다. 벡터 QR은 가로세로 비율과 흰 여백을 유지해 패널에 배치한다. `--out 경로`로 출력 위치를 정할 수 있다. [QR 생성 스크립트](scripts/make_qr.py)

```powershell
py scripts/make_qr.py "https://gms031002.github.io/panorama-walk/"
```

이전 패널 QR도 열린다. `street-facade`와 `roof-garden`은 건물 입구, `piloti`와 `adams-bridge`는 주차장, `cafe-terraces`와 `wharf-terrace`는 2층 카페로 연결된다. `cafe-lounge`와 `honors-gallery` 주소도 계속 사용할 수 있다. [이전 주소 대응표](docs/scenes.json)

## 테스트

로컬 HTTP 서버에서 다섯 층의 관람 목록, 지도 하단 뒤로가기와 원래 시야 복귀, 1층 도로와 건물 경계의 정렬, 보행자의 보도 위 이동, 반전된 도면과 관람 지점의 좌표 일치, 동작 줄이기, 지도 로딩 실패와 재시도를 확인한다. 일반 주소에서 전체 지도가 먼저 뜨고, 장소별 QR의 전체 지도에 해당 층이 강조되며, 관람 지점을 고르기 전 사진 요청이 없는지 확인한다. 첫 사진을 절반 받았을 때 50%가 표시되는지, 총용량이 없으면 단계를 표시하는지 검사한다. 파노라마에서는 모바일 세로·가로 화면, 자동 로딩, 첫 시야, 터치 조작, 메뉴 자동 숨김, 페이드, 빠른 장소 전환, 손상된 이미지와 이전 주소 복구를 확인한다. QR은 각 SVG를 렌더링해 ZXing으로 판독한 뒤, 복원된 URL에서 해당 층의 표시를 눌러 해당 장소가 열리는지 검사한다. Chrome은 드래그와 두 손가락 터치를, WebKit은 드래그와 줌 키를 검사한다. 실물 iPhone·Android와 인쇄물 카메라 스캔은 이번 자동 테스트 범위 밖이다. [브라우저 테스트](tests/check_tour.py)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install playwright pillow zxing-cpp
.venv\Scripts\python -m playwright install chromium webkit
.venv\Scripts\python tests/check_tour.py --browser chromium
.venv\Scripts\python tests/check_tour.py --browser webkit
```

구면 투영에는 Pannellum 2.5.7, QR에는 Project Nayuki QR Code generator v1.8.0을 사용한다. [Pannellum 라이선스](docs/vendor/pannellum/COPYING) · [QR 인코더와 라이선스](scripts/vendor/qrcodegen.py)
