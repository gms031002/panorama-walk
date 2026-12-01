"""Exercise the published tour over local HTTP under a project subpath."""

import argparse
import csv
import io
import json
import math
import subprocess
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import zxingcpp
from PIL import Image, ImageStat
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "docs" / "scenes.json").read_text(encoding="utf-8"))
SCENES = CATALOG["scenes"]
FIRST = next(scene for scene in SCENES if scene["id"] == CATALOG["startScene"])
OTHER = next(scene for scene in SCENES if scene["floor"] != FIRST["floor"])
THIRD = next(scene for scene in SCENES if scene["floor"] == OTHER["floor"] and scene != OTHER)
CAMERA = """() => {
  const canvas = [...document.querySelectorAll('#stage canvas')].at(-1);
  const gl = canvas.getContext('experimental-webgl');
  const program = gl.getParameter(gl.CURRENT_PROGRAM);
  return ['u_psi', 'u_theta', 'u_f'].map(key => gl.getUniform(program, gl.getUniformLocation(program, key)));
}"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def loaded(page, scene):
    expect(page.locator("#stage")).to_have_attribute("data-scene", scene["id"])
    expect(page.locator("#stage")).to_have_attribute("aria-busy", "false")
    expect(page.locator("#error-card")).to_be_hidden()


def check_view(page, scene):
    if scene.get("available", True):
        loaded(page, scene)
        expect(page.locator("#planned-view")).to_be_hidden()
    else:
        expect(page.locator("#planned-view")).to_contain_text(scene["floor"] + " " + scene["name"])
        expect(page.locator("#stage")).to_be_hidden()
        expect(page.locator("#error-card")).to_be_hidden()
        expect(page.locator("#navigation")).to_be_visible()
    assert page.locator("#place-name").evaluate("el => el.clientWidth + 1 >= el.scrollWidth"), scene["name"]


def tap_page(page):
    page.touchscreen.tap(32, 90)


def pick(page, scene):
    tap_page(page)
    if page.locator("#floor-name").inner_text() != scene["floor"]:
        page.locator("#floor-button").tap()
        page.get_by_role("button", name=scene["floor"], exact=True).tap()
        if page.locator("#place-name").inner_text() == scene["name"]:
            return
    page.locator("#place-button").tap()
    page.locator("#picker").get_by_role("button", name=scene["name"], exact=True).tap()


def test_floor_views(page, base):
    groups = {}
    for scene in SCENES:
        groups.setdefault(scene["floor"], []).append(scene)
    assert list(groups) == ["1층", "2층", "3층", "4층", "5층"]
    assert [s["name"] for s in groups["1층"]] == ["주차장", "건물 입구"]
    assert [s["name"] for s in groups["2층"]] == ["카페", "명예 전시장"]
    previous_size = page.viewport_size
    page.set_viewport_size({"width": 320, "height": 568})
    page.goto(base)
    loaded(page, FIRST)
    for floor, entries in groups.items():
        tap_page(page)
        page.locator("#floor-button").tap()
        expect(page.locator("#picker button")).to_have_text(list(groups))
        page.locator("#picker").get_by_role("button", name=floor, exact=True).tap()
        if floor != FIRST["floor"]:
            check_view(page, entries[0])
        page.locator("#place-button").tap()
        expect(page.locator("#picker")).to_have_attribute("aria-label", floor + " 뷰 목록")
        expect(page.locator("#picker button")).to_have_text([s["name"] for s in entries])
        page.locator("#picker").get_by_role("button", name=entries[-1]["name"], exact=True).tap()
        check_view(page, entries[-1])
        expect(page.locator("#floor-name")).to_have_text(floor)
        tap_page(page)
        page.locator("#place-button").tap()
        expect(page.locator("#picker [aria-current]")).to_have_text(entries[-1]["name"])
        page.locator("#place-button").tap()
    pick(page, FIRST)
    check_view(page, FIRST)
    page.set_viewport_size(previous_size)


def test_navigation(page, base):
    photos = []
    page.on("request", lambda req: photos.append(urlsplit(req.url).path) if "/panoramas/" in req.url else None)
    page.goto(base)
    loaded(page, FIRST)
    assert photos == ["/docs/" + FIRST["panorama"]], photos
    yaw, pitch, focal = page.evaluate(CAMERA)
    assert math.isclose(yaw, math.radians(FIRST["yaw"]), abs_tol=1e-5)
    assert math.isclose(pitch, math.radians(FIRST["pitch"]), abs_tol=1e-5)
    assert math.isclose(focal, 1 / math.tan(math.radians(FIRST["vfov"]) / 2), rel_tol=1e-3)
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    assert max(ImageStat.Stat(shot.crop((30, 60, 350, 640))).stddev) > 18
    expect(page.locator("#navigation")).to_be_hidden(timeout=11000)
    tap_page(page)
    expect(page.locator("#navigation")).to_be_visible()
    page.evaluate("""() => {
      window.fadeLayers = 0;
      document.querySelector('#stage').addEventListener('animationstart', event => {
        if (event.animationName === 'reveal-view') window.fadeLayers = document.querySelectorAll('.projection').length;
      });
    }""")
    page.locator("#floor-button").tap()
    page.locator("#picker button").filter(has_text=OTHER["floor"]).tap()
    loaded(page, OTHER)
    page.wait_for_function("window.fadeLayers === 2")
    expect(page.locator(".projection")).to_have_count(1, timeout=2000)
    pick(page, THIRD)
    loaded(page, THIRD)
    page.go_back()
    loaded(page, OTHER)
    page.go_forward()
    loaded(page, THIRD)
    photos.clear()
    page.reload()
    loaded(page, THIRD)
    assert photos == ["/docs/" + THIRD["panorama"]], photos
    for w, h in [(844, 390), (320, 568)]:
        page.set_viewport_size({"width": w, "height": h})
        tap_page(page)
        page.wait_for_function("([w,h]) => { const stage = document.querySelector('#stage'); "
                               "return stage.clientWidth === w && stage.clientHeight === h; }", arg=[w, h])
        assert page.locator("#stage canvas").last.bounding_box()["width"] == w
        for selector in ("#floor-name", "#place-name"):
            assert page.locator(selector).evaluate("el => el.clientWidth + 1 >= el.scrollWidth"), selector
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.set_viewport_size({"width": 390, "height": 844})


def test_gestures(page, engine):
    before = page.evaluate(CAMERA)
    if engine == "chromium":
        cdp = page.context.new_cdp_session(page)
        def touch(kind, points):
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [
                {"x": x, "y": y, "id": i + 1} for i, (x, y) in enumerate(points)]})
        touch("touchStart", [(110, 300)])
        touch("touchMove", [(195, 310)])
        touch("touchEnd", [])
        touch("touchStart", [(145, 360), (245, 360)])
        touch("touchMove", [(90, 360), (300, 360)])
        touch("touchEnd", [])
        cdp.detach()
    else:
        # WebKit's Playwright transport has no multi-touch dispatch. Use its real
        # mouse capture path for pan and the zoom key for the rendering check.
        page.mouse.move(110, 300)
        page.mouse.down()
        page.mouse.move(195, 310, steps=6)
        page.mouse.up()
        page.locator("#stage").focus()
        page.keyboard.press("+")
    page.wait_for_function("old => { const now = (" + CAMERA + ")(); return "
                           "Math.abs(now[0]-old[0]) > .03 && now[2] > old[2]*1.1; }", arg=before)


def test_failures(page, base):
    page.goto(base + "?scene=" + FIRST["id"])
    loaded(page, FIRST)
    resource = "**/" + OTHER["panorama"]
    page.route(resource, lambda route: route.fulfill(status=404))
    pick(page, OTHER)
    expect(page.locator("#error-card")).to_be_visible()
    expect(page.locator("#stage")).to_have_attribute("data-scene", FIRST["id"])
    expect(page.locator("#return-scene")).to_be_visible()
    page.unroute(resource)
    page.locator("#retry").tap()
    loaded(page, OTHER)
    square = io.BytesIO()
    Image.new("RGB", (32, 32)).save(square, "JPEG")
    page.route(resource, lambda route: route.fulfill(content_type="image/jpeg", body=square.getvalue()))
    page.reload()
    expect(page.locator("#error-message")).to_contain_text("2:1")
    page.unroute(resource)
    page.locator("#retry").tap()
    loaded(page, OTHER)
    page.route(resource, lambda route: route.fulfill(status=200, content_type="image/jpeg", body=b"\xff\xd8bad-image"))
    page.reload()
    expect(page.locator("#error-message")).to_contain_text("JPG")
    page.unroute(resource)
    page.locator("#retry").tap()
    loaded(page, OTHER)
    page.goto(base + "?scene=unknown-sample-id")
    expect(page.locator("#error-message")).to_contain_text("등록되지")
    page.locator("#retry").tap()
    loaded(page, FIRST)
    page.route("**/scenes.json", lambda route: route.fulfill(content_type="application/json", body="{"))
    page.reload()
    expect(page.locator("#error-message")).to_contain_text("scenes.json")
    page.unroute("**/scenes.json")
    page.locator("#retry").tap()
    loaded(page, FIRST)


def test_fast_switch(page):
    held = []
    path = "**/" + OTHER["panorama"]
    page.route(path, lambda route: held.append(route))
    pick(page, OTHER)
    expect(page.locator("#stage")).to_have_attribute("aria-busy", "true")
    pick(page, THIRD)
    loaded(page, THIRD)
    assert held, "The slow image request was not intercepted"
    for route in held:
        route.abort()
    page.unroute(path)
    expect(page.locator("#stage")).to_have_attribute("data-scene", THIRD["id"])
    assert page.url.endswith("?scene=" + THIRD["id"])


def test_qr(page, base):
    with TemporaryDirectory() as temp:
        out = Path(temp)
        subprocess.run([sys.executable, str(ROOT / "scripts/make_qr.py"), base.rstrip("/"), "--out", temp],
                       check=True, capture_output=True)
        with (out / "links.csv").open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))[1:]
        assert len(rows) == len(SCENES)
        for scene, (floor, name, filename, url) in zip(SCENES, rows):
            assert (floor, name, filename) == (scene["floor"], scene["name"], scene["id"] + ".svg")
            svg = (out / filename).read_text(encoding="utf-8")
            page.goto("about:blank")
            page.set_content('<style>svg{width:420px;height:420px}</style>' + svg)
            image = Image.open(io.BytesIO(page.locator("svg").screenshot())).convert("RGB")
            decoded = zxingcpp.read_barcode(image)
            assert decoded and decoded.text == url == base + "?scene=" + scene["id"]
            page.goto(decoded.text)
            check_view(page, scene)


def test_previous_addresses(page, base):
    for old_id, current_id in CATALOG.get("aliases", {}).items():
        scene = next(item for item in SCENES if item["id"] == current_id)
        page.goto(base + "?utm_source=panel&scene=" + old_id)
        loaded(page, scene)
        assert parse_qs(urlsplit(page.url).query) == {"utm_source": ["panel"], "scene": [current_id]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", choices=("chromium", "webkit"), default="chromium")
    parser.add_argument("--channel", help="Installed Chromium channel, for example chrome")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/docs/"
        try:
            with sync_playwright() as playwright:
                engine = getattr(playwright, args.browser)
                options = {"args": ["--enable-unsafe-swiftshader"]} if args.browser == "chromium" else {}
                if args.channel:
                    options["channel"] = args.channel
                browser = engine.launch(**options)
                page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                        is_mobile=True, has_touch=True)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                print(args.browser, browser.version, flush=True)
                for check, params in [(test_navigation, (base,)), (test_gestures, (args.browser,)),
                                      (test_failures, (base,)), (test_fast_switch, ()), (test_floor_views, (base,)), (test_qr, (base,)),
                                      (test_previous_addresses, (base,))]:
                    check(page, *params)
                    print("PASS", check.__name__, flush=True)
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
