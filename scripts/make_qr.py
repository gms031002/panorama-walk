"""Create print-ready SVG QR codes from the viewer's scene catalogue."""

import argparse
import csv
import io
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from vendor.qrcodegen import QrCode


PROJECT = Path(__file__).resolve().parents[1]


def scene_url(base_url, scene_id):
    parts = urlsplit(base_url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("http:// 또는 https://로 시작하는 배포 주소를 입력하세요.")
    path = parts.path or "/"
    if not path.endswith("/") and not path.lower().endswith((".html", ".htm")):
        path += "/"
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key != "scene"]
    query.append(("scene", scene_id))
    return urlunsplit((parts.scheme, parts.netloc, quote(path, safe="/%:@-._~"), urlencode(query), ""))


def svg_code(url):
    code = QrCode.encode_text(url, QrCode.Ecc.QUARTILE)
    border = 4
    size = code.get_size()
    side = size + border * 2
    runs = []
    for y in range(size):
        x = 0
        while x < size:
            if not code.get_module(x, y):
                x += 1
                continue
            start = x
            while x < size and code.get_module(x, y):
                x += 1
            width = x - start
            runs.append(f"M{start + border},{y + border}h{width}v1h-{width}z")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="40mm" height="40mm" '
        f'viewBox="0 0 {side} {side}" shape-rendering="crispEdges">\n'
        '<rect width="100%" height="100%" fill="#fff"/>\n'
        f'<path d="{"".join(runs)}" fill="#000"/>\n</svg>\n'
    )


def generate(base_url, catalog, output):
    scenes = json.loads(catalog.read_text(encoding="utf-8-sig"))["scenes"]
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("scenes.json에 장소를 한 개 이상 넣어 주세요.")
    files = {}
    index = io.StringIO(newline="")
    rows = csv.writer(index)
    rows.writerow(["층", "장소", "SVG", "URL"])
    for scene in scenes:
        scene_id = scene["id"]
        if not isinstance(scene_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", scene_id):
            raise ValueError(f"장소 ID를 확인하세요. {scene_id!r}")
        filename = f"{scene_id}.svg"
        if filename in files:
            raise ValueError(f"중복된 장소 ID가 있습니다. {scene_id}")
        url = scene_url(base_url, scene_id)
        files[filename] = svg_code(url).encode("utf-8")
        rows.writerow([scene["floor"], scene["name"], filename, url])
    files["links.csv"] = index.getvalue().encode("utf-8-sig")
    output.mkdir(parents=True, exist_ok=True)
    for filename, content in files.items():
        (output / filename).write_bytes(content)
    return len(scenes)


def main():
    parser = argparse.ArgumentParser(description="장소별 인쇄용 QR(SVG)과 URL 목록을 생성합니다.")
    parser.add_argument("base_url", help="브라우저에서 확인한 사이트 주소")
    parser.add_argument("--scenes", type=Path, default=PROJECT / "docs" / "scenes.json")
    parser.add_argument("--out", type=Path, default=PROJECT / "qrcodes")
    args = parser.parse_args()
    try:
        count = generate(args.base_url, args.scenes, args.out)
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.exit(1, f"QR 생성 오류: {error}\n")
    print(f"{count}개 장소의 QR과 links.csv를 저장했습니다. {args.out.resolve()}")


if __name__ == "__main__":
    main()
