# 건축 공간 360° 관람

설계 패널의 QR로 특정 관람 지점을 여는 모바일 파노라마 뷰어다. 손가락으로 끌어 둘러보고 두 손가락으로 확대·축소한다. 하단의 층·장소 버튼은 6.5초 뒤에 숨겨지며 화면을 터치하면 다시 나타난다.

[공개 360° 관람 열기](https://gms031002.github.io/panorama-walk/)

## 로컬 실행

저장소 루트에서 아래 명령을 실행하고 `http://127.0.0.1:8000/`을 연다. Windows에서는 `python` 대신 `py`도 사용할 수 있다. 이 주소는 서버를 실행한 컴퓨터에서 사용한다.

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

## 관람 지점 편집

Twinmotion에서 내보낸 단안 360°×180° JPG(가로세로 2:1)를 `docs/panoramas/`에 넣고 `docs/scenes.json`에 등록한다. `id`는 QR에 들어가는 고정 식별자다. `name`과 `floor`는 메뉴에 표시할 이름이며, `yaw`·`pitch`·`vfov`는 도 단위 초기 시선과 세로 화각이다. `startScene`은 기본 장소를 정한다. 작은 JPG를 `docs/thumbs/`에 넣으면 `thumbnail` 필드로 선택 메뉴에 표시할 수 있다. [장소 설정](docs/scenes.json)

## 공개와 QR 생성

GitHub 저장소의 **Settings → Pages → Deploy from a branch**에서 `main`과 `/docs`를 선택한다. 코드와 사진을 같은 경로에 두기 때문에 별도 빌드나 서버 프로그램이 필요하지 않다. [GitHub Pages 배포 안내](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#publishing-from-a-branch)

아래 명령을 실행하면 이 사이트에 연결되는 장소별 인쇄용 SVG와 주소 목록 `links.csv`가 `qrcodes/`에 생성된다. 사진을 교체할 때 사이트 주소와 `id`를 유지하면 기존 인쇄물을 계속 쓸 수 있다. [QR 생성 스크립트](scripts/make_qr.py)

```sh
python scripts/make_qr.py "https://gms031002.github.io/panorama-walk/"
```

## 예시 사진과 라이선스

예시 사진은 Andreas Mischok이 촬영한 실제 공간이다. 각 원본 페이지의 **8K Tonemapped JPG**를 축소한 4096×2048 JPG를 사용한다. ‘보행층’과 ‘옥상층’은 예시 메뉴의 구분이며, 원본에는 정확한 촬영 층 번호가 없다. [Poly Haven의 Asset License](https://polyhaven.com/license)

| 관람 지점 | 원본 |
| --- | --- |
| 연결교 | [Adams Place Bridge](https://polyhaven.com/a/adams_place_bridge) |
| 수변 테라스 | [Canary Wharf](https://polyhaven.com/a/canary_wharf) |
| 옥상 정원 | [Roof Garden](https://polyhaven.com/a/roof_garden) |

구면 투영은 Pannellum 2.5.7, QR 인코딩은 Project Nayuki QR Code generator v1.8.0을 사용한다. [Pannellum 라이선스](docs/vendor/pannellum/COPYING) · [QR 인코더와 라이선스](scripts/vendor/qrcodegen.py)
