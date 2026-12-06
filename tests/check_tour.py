"""Exercise the published tour over local HTTP under a project subpath."""

import argparse
import csv
import io
import json
import math
import re
import subprocess
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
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


def enter_from_map(page, scene, *, overview=False):
    expect(page.locator("#building-map")).to_be_visible()
    expect(page.locator("#map-back")).to_be_hidden()
    if scene.get("overview"):
        target = page.get_by_role("button", name="건물 전경 관람")
        expect(target).to_have_attribute("aria-current", "location")
        target.tap()
        return
    if not overview:
        expect(page.locator(".map-floor-button[aria-current]")).to_have_text(scene["floor"])
    page.locator(f'.map-floor-button[data-choice="{scene["floor"]}"]').tap()
    if not overview:
        expect(page.locator(".map-tag[aria-current]")).to_have_text(scene["name"])
        expect(page.locator("#map-current-label")).to_have_text("QR 위치")
    page.locator(f'.map-tag[data-choice="{scene["id"]}"]').tap()


def pick(page, scene):
    tap_page(page)
    if page.locator("#floor-name").inner_text() != scene["floor"]:
        page.locator("#map-button").tap()
        page.locator(".map-floor-button").get_by_text(scene["floor"], exact=True).tap()
        page.locator(".map-tag").get_by_text(scene["name"], exact=True).tap()
        return
    page.locator("#place-button").tap()
    page.locator("#picker").get_by_role("button", name=scene["name"], exact=True).tap()


def test_floor_views(page, base):
    groups = {}
    for scene in SCENES:
        if not scene.get("overview"):
            groups.setdefault(scene["floor"], []).append(scene)
    assert list(groups) == ["1층", "2층", "3층", "4층", "5층"]
    assert [s["name"] for s in groups["1층"]] == ["주차장", "건물 입구"]
    assert [s["name"] for s in groups["2층"]] == ["카페", "명예 전시장"]
    previous_size = page.viewport_size
    page.set_viewport_size({"width": 320, "height": 568})
    page.goto(base)
    enter_from_map(page, FIRST, overview=True)
    loaded(page, FIRST)
    for floor, entries in groups.items():
        tap_page(page)
        page.locator("#map-button").tap()
        expect(page.locator(".map-floor-button")).to_have_text(list(groups))
        page.locator(".map-floor-button").get_by_text(floor, exact=True).tap()
        expect(page.locator(".map-tag")).to_have_count(len(entries))
        assert page.evaluate("""({floor, entries}) => {
          const sheet = document.querySelector('.map-sheet[data-floor="' + floor + '"]');
          const view = new DOMMatrix(sheet.style.transform);
          return entries.every(({id, mapPosition: [x,y]}) => {
            const p = new DOMPoint((x-y)*Math.sqrt(3)/2, -(x+y)/2).matrixTransform(view);
            const pin = document.querySelector('.map-pin[data-place="' + id + '"]').transform.baseVal.consolidate().matrix;
            const tag = document.querySelector('.map-tag[data-choice="' + id + '"]');
            return view.a < 0 && view.d > 0 && Math.hypot(p.x-pin.e, p.y-pin.f) < .05 &&
              new DOMMatrix(getComputedStyle(tag).transform).a > 0;
          });
        }""", {"floor": floor, "entries": entries})
        page.locator(".map-tag").get_by_text(entries[0]["name"], exact=True).tap()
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
    expect(page.locator(".map-floor-button")).to_have_count(5)
    expect(page.locator(".map-floor-button[aria-current]")).to_have_text("3층")
    expect(page.locator("#stage")).to_be_hidden()
    expect(page.locator("#navigation")).to_be_hidden()
    page.keyboard.press("Escape")
    expect(page.locator("#building-map")).to_be_visible()
    assert page.url == base and not photos
    enter_from_map(page, FIRST, overview=True)
    loaded(page, FIRST)
    assert photos == ["/docs/" + FIRST["panorama"]], photos
    page.go_back()
    expect(page.locator(".map-floor-button")).to_have_count(5)
    expect(page.locator("#stage")).to_be_hidden()
    assert page.url == base
    page.go_forward()
    expect(page.locator("#building-map")).to_be_hidden()
    loaded(page, FIRST)
    yaw, pitch, focal = page.evaluate(CAMERA)
    assert math.isclose(yaw, math.radians(FIRST["yaw"]), abs_tol=1e-5)
    assert math.isclose(pitch, math.radians(FIRST["pitch"]), abs_tol=1e-5)
    assert math.isclose(focal, 1 / math.tan(math.radians(FIRST["vfov"]) / 2), rel_tol=1e-3)
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    assert max(ImageStat.Stat(shot.crop((30, 60, 350, 640))).stddev) > 18
    expect(page.locator("#navigation")).to_be_hidden(timeout=11000)
    expect(page.get_by_role("radiogroup", name="파노라마 시간대")).to_be_hidden()
    tap_page(page)
    expect(page.locator("#navigation")).to_be_visible()
    expect(page.get_by_role("radiogroup", name="파노라마 시간대")).to_be_visible()
    page.evaluate("""() => {
      window.fadeLayers = 0;
      document.querySelector('#stage').addEventListener('animationstart', event => {
        if (event.animationName === 'reveal-view') window.fadeLayers = document.querySelectorAll('.projection').length;
      });
    }""")
    pick(page, OTHER)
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
    expect(page.locator(".map-floor-button[aria-current]")).to_have_text(THIRD["floor"])
    assert not photos
    enter_from_map(page, THIRD)
    loaded(page, THIRD)
    assert photos == ["/docs/" + THIRD["panorama"]], photos
    for w, h in [(844, 390), (320, 568)]:
        page.set_viewport_size({"width": w, "height": h})
        tap_page(page)
        page.wait_for_function("([w,h]) => { const stage = document.querySelector('#stage'); "
                               "return stage.clientWidth === w && stage.clientHeight === h; }", arg=[w, h])
        assert page.locator("#stage canvas").last.bounding_box()["width"] == w
        time_button = page.locator('#navigation label[for="map-night"]')
        bounds = time_button.bounding_box()
        assert bounds["y"] < h / 4 and bounds["x"] > w / 2
        assert bounds["width"] >= 44 and bounds["height"] >= 44
        assert time_button.evaluate("el => { const r = el.getBoundingClientRect(); return "
                                    "el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)); }")
        for selector in ("#floor-name", "#place-name"):
            assert page.locator(selector).evaluate("el => el.clientWidth + 1 >= el.scrollWidth"), selector
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.set_viewport_size({"width": 390, "height": 844})


def test_map_motion(page, base):
    # Stop the animation clock at repeatable frames, including on a mobile WebKit viewport.
    with page.context.browser.new_page(viewport={"width": 390, "height": 780}, device_scale_factor=1,
                                       is_mobile=True, has_touch=True, color_scheme="dark") as motion:
        motion.goto(base + "?scene=honors-gallery")
        expect(motion.locator(".map-floor-button[aria-current]")).to_have_text("2층")
        group = motion.get_by_role("radiogroup", name="지도 시간대")
        sun, moon = motion.locator(".map-world .world-sun"), motion.locator(".map-world .world-moon")
        expect(group.get_by_role("radio", name="낮")).to_be_checked()
        expect(sun).to_have_css("opacity", "1")
        expect(moon).to_have_css("opacity", "0")
        motion.clock.install(time="2026-01-01T12:00:00Z")
        motion.clock.pause_at("2026-01-01T12:00:02Z")

        def choose(mode):
            group.locator(f'label[for="map-{mode}"]').evaluate("label => label.click()")

        def light_state():
            return motion.locator("#map-field").evaluate("""field => {
              const position = name => {
                const rect = field.querySelector(name).getBoundingClientRect();
                return [rect.x + rect.width / 2, rect.y + rect.height / 2];
              };
              const sky = field.querySelector('.world-air').getContext('2d');
              const red = x => sky.getImageData(x, 48, 1, 1).data[0];
              const shadow = field.querySelector('#map-drawing .map-cast');
              return {sun: position('.world-sun'), moon: position('.world-moon'), light: [red(20), red(48), red(76)],
                shadow: new DOMMatrix(getComputedStyle(shadow).transform).e,
                surface: Number(field.querySelector('#world-slab-light').getAttribute('cx')),
                pose: field.querySelector('#map-drawing .map-sheet.is-current').style.transform};
            }""")

        day = light_state()
        assert min(day["light"]) > 230 and day["shadow"] < 0
        choose("night")
        motion.clock.run_for(640)
        dusk = light_state()
        left, middle, right = dusk["light"]
        assert left > middle + 35 and middle > right + 35
        assert dusk["sun"][0] < day["sun"][0] and dusk["sun"][1] > day["sun"][1]
        assert dusk["moon"][1] < day["moon"][1] and dusk["pose"] == day["pose"]
        assert 0 < float(sun.evaluate("el => getComputedStyle(el).opacity")) < 1
        assert 0 < float(moon.evaluate("el => getComputedStyle(el).opacity")) < 1
        choose("day")
        assert light_state() == dusk
        motion.clock.run_for(750)
        assert light_state() == day

        choose("night")
        motion.clock.run_for(1400)
        expect(moon).to_have_css("opacity", "1")
        expect(sun).to_have_css("opacity", "0")
        night = light_state()
        assert max(night["light"]) < 45 and night["shadow"] > 0 and night["surface"] < day["surface"]
        assert night["moon"][0] > day["sun"][0] and night["moon"][1] == day["sun"][1]
        assert night["pose"] == day["pose"]
        motion.clock.run_for(2000)
        assert group.get_attribute("data-orbiting") is None and light_state() == night
        motion.locator('.map-floor-button[data-choice="2층"]').evaluate("el => el.click()")
        expect(motion.locator('.map-tag[aria-current]')).to_have_text("명예 전시장")
        expect(group.get_by_role("radio", name="밤")).to_be_checked()
        assert light_state()["moon"] == night["moon"]
        choose("day")
        motion.clock.run_for(1400)
        assert light_state()["light"] == day["light"]
        motion.clock.resume()
        motion.emulate_media(reduced_motion="reduce")
        motion.wait_for_function("matchMedia('(prefers-reduced-motion: reduce)').matches")
        choose("night")
        assert group.get_attribute("data-orbiting") is None and light_state()["light"] == night["light"]


def test_map(page, base):
    cafe = next(scene for scene in SCENES if scene["id"] == "cafe-lounge")
    page.goto(base + "?scene=" + cafe["id"])
    enter_from_map(page, cafe)
    loaded(page, cafe)
    initial = page.evaluate(CAMERA)
    page.locator("#stage").focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("+")
    page.wait_for_function("before => { const now = (" + CAMERA + ")(); return "
                           "Math.abs(now[0] - before[0]) > .03 && now[2] > before[2] * 1.1; }", arg=initial)
    camera, address = page.evaluate(CAMERA), page.url
    photos = []
    def record(request):
        if "/panoramas/" in request.url:
            photos.append(request.url)
    page.on("request", record)
    back, dialog = page.locator("#map-back"), page.locator("#building-map")
    ground = page.locator(".map-sheet[data-floor='1층']")
    road = ground.locator(".roadSurface")
    walker = ground.locator(".map-pedestrian")
    expect(page.locator("#floor-button")).to_have_count(0)
    expect(back).to_be_hidden()
    page.locator("#map-button").tap()
    expect(page.locator(".map-floor-button")).to_have_count(5)
    expect(page.locator(".map-toolbar button")).to_have_count(0)
    expect(page.locator(".map-floor-button[aria-current]")).to_have_text(cafe["floor"])
    expect(back).to_have_accessible_name("뒤로, 파노라마로")
    expect(road).to_be_visible()
    expect(ground.locator(".roadCurb")).to_have_count(1)
    expect(ground.locator(".roadMark")).to_have_count(1)
    expect(road).to_have_css("pointer-events", "none")
    expect(ground.locator(".map-street")).to_have_css("opacity", "0.45")
    expect(walker).to_be_visible()
    back_box = back.bounding_box()
    assert back_box["y"] > .75 * page.viewport_size["height"]
    assert back_box["x"] + back_box["width"] < page.viewport_size["width"] / 2
    road_box = road.bounding_box()
    field = page.locator("#map-field").bounding_box()
    assert road_box["x"] < field["x"] and road_box["x"] + road_box["width"] > field["x"] + field["width"]
    expect(page.locator("#map-drawing")).to_have_css("overflow", "hidden")
    ground_data = json.loads((ROOT / "docs/building-map.json").read_text(encoding="utf-8"))["1층"]
    def corners(d):
        return [(float(x), float(y)) for x, y in re.findall(r"[ML](-?[\d.]+),(-?[\d.]+)", d)]
    slab = corners(dict(ground_data["drawing"])["slab"])
    walk = corners(dict(ground_data["street"]["drawing"])["roadWalk"])
    a, b = walk[0], walk[-1]
    for x, y in ground_data["street"]["frontage"]:
        assert min(math.dist((x, y), p) for p in slab) < .02
        assert abs((b[0]-a[0])*(a[1]-y) - (a[0]-x)*(b[1]-a[1])) / math.dist(a, b) < .02
    assert walker.evaluate("""person => {
      const trip = person.querySelector('.pedestrian-trip'), motion = trip.getAnimations()[0];
      const paving = person.closest('.map-sheet').querySelector('.roadWalk');
      motion.pause();
      const feet = [0, 3800, 7580].map(t => {
        motion.currentTime = t;
        const p = new DOMPoint(0, 0).matrixTransform(trip.getCTM());
        return {x:p.x, y:p.y, onWalk:paving.isPointInFill(p.matrixTransform(paving.getCTM().inverse()))};
      });
      motion.play();
      return feet.every(p => p.onWalk) && feet[2].x > feet[0].x + 2 && feet[2].y < feet[0].y - 2;
    }""")
    assert page.locator(".map-sheet").evaluate_all("""sheets => sheets.every(el => {
      const matrix = new DOMMatrix(el.style.transform);
      return matrix.a < 0 && matrix.d > 0 && matrix.b === 0 && matrix.c === 0;
    })""")
    expect(page.locator(".map-sheet[data-floor='2층'] .map-furniture").first).to_be_attached()
    page.locator(".map-floor-button[data-choice='2층']").tap()
    expect(page.locator(".map-tag[aria-current]")).to_have_text(cafe["name"])
    expect(ground).to_have_css("opacity", "0")
    expect(back).to_have_accessible_name("뒤로, 건물 전체로")
    assert back.bounding_box() == back_box
    # Reverse one transition and start another before the previous one settles.
    page.evaluate("""() => {
      document.querySelector('#map-back').click();
      document.querySelector('.map-floor-button[data-choice="4층"]').click();
      const sheet = document.querySelector('.map-sheet[data-floor="4층"]');
      window.mapLift = sheet.getAnimations().some(a => {
        const frames = a.effect.getKeyframes();
        if (a.effect.getTiming().duration !== 340 || frames.length !== 4) return false;
        const [approach, settle, end] = frames.slice(1).map(f => new DOMMatrix(f.transform).f);
        return approach > end && settle < end;
      });
    }""")
    assert page.evaluate("window.mapLift")
    expect(page.locator("#map-title")).to_have_text("4층 관람 지점")
    expect(page.locator(".map-sheet[data-floor='4층']")).to_have_css("opacity", "1")
    expect(page.locator(".map-sheet[data-floor='2층']")).to_have_css("opacity", "0")
    assert page.url == address
    page.keyboard.press("Escape")
    expect(dialog).to_have_attribute("data-mode", "floors")
    expect(page.locator(".map-floor-button[data-choice='4층']")).to_be_focused()
    back.tap()
    expect(dialog).to_be_hidden()
    expect(page.locator("#map-button")).to_be_focused()
    assert page.url == address and page.evaluate(CAMERA) == camera
    assert not photos, photos
    page.emulate_media(reduced_motion="reduce")
    page.locator("#map-button").tap()
    expect(road).to_be_visible()
    assert walker.evaluate("el => el.getAnimations({subtree: true}).length") == 0
    page.locator(".map-floor-button[data-choice='5층']").tap()
    assert page.locator("#map-drawing").evaluate("el => el.getAnimations({subtree: true}).length") == 0
    back.tap()
    back.tap()
    expect(dialog).to_be_hidden()
    page.emulate_media(reduced_motion="no-preference")
    page.remove_listener("request", record)

    page.route("**/building-map.json*", lambda route: route.fulfill(status=503))
    page.reload()
    expect(page.locator("#map-retry")).to_be_visible()
    page.locator("#map-extra").get_by_role("button", name=cafe["floor"], exact=True).tap()
    page.locator("#map-extra").get_by_role("button", name=cafe["name"], exact=True).tap()
    loaded(page, cafe)
    page.locator("#map-button").tap()
    expect(page.locator("#map-retry")).to_be_visible()
    back.tap()
    expect(dialog).to_be_hidden()
    page.locator("#map-button").tap()
    expect(page.locator("#map-retry")).to_be_visible()
    page.unroute("**/building-map.json*")
    page.locator("#map-retry").tap()
    expect(page.locator(".map-floor-button")).to_have_count(5)
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()


def test_entry_loading(page):
    photo = (ROOT / "docs" / FIRST["panorama"]).read_bytes()
    geometry = (ROOT / "docs" / "building-map.json").read_bytes()
    for known_size in (True, False):
        motion = "no-preference" if known_size else "reduce"
        logo_file = "geurim-majung.gif" if known_size else "geurim-majung-still.png"
        page.emulate_media(reduced_motion=motion)
        catalog_gate, map_gate, photo_gate = Event(), Event(), Event()
        class SlowRequest(QuietHandler):
            def do_GET(self):
                path = urlsplit(self.path).path
                if path == "/docs/scenes.json":
                    catalog_gate.wait(12)
                if path == "/docs/building-map.json":
                    payload, mime, gate = geometry, "application/json", map_gate
                elif path == "/docs/" + FIRST["panorama"]:
                    payload, mime, gate = photo, "image/jpeg", photo_gate
                else:
                    return super().do_GET()
                halfway = (len(payload) + 1) // 2
                self.send_response(200)
                self.send_header("Content-Type", mime)
                if known_size:
                    self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload[:halfway])
                self.wfile.flush()
                gate.wait(12)
                self.wfile.write(payload[halfway:])

        with ThreadingHTTPServer(("127.0.0.1", 0), partial(SlowRequest, directory=str(ROOT))) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                page.goto(f"http://127.0.0.1:{server.server_port}/docs/", wait_until="domcontentloaded")
                expect(page.locator("#map-preview .floor-label")).to_have_count(5)
                expect(page.locator("#map-preview")).to_be_visible()
                delays = page.locator("#map-preview .map-rise").evaluate_all("""layers => layers.map(el => {
                  const style = getComputedStyle(el);
                  return style.animationName === 'map-assemble' ? parseFloat(style.animationDelay) : null;
                })""")
                if motion == "reduce":
                    assert delays == [None] * 5
                else:
                    assert len(set(delays)) == 5 and delays == sorted(delays)
                expect(page.locator("#entry-loading")).to_be_hidden()
                catalog_gate.set()
                expect(page.locator("#map-preview")).to_be_visible()
                map_gate.set()
                enter_from_map(page, FIRST, overview=True)
                expect(page.locator("#entry-status")).to_have_text("파노라마 받는 중")
                expect(page.locator(".entry-brand")).to_be_visible()
                page.wait_for_function("name => document.querySelector('.entry-brand img').currentSrc.endsWith(name)", arg=logo_file)
                if known_size:
                    expect(page.locator("#entry-progress")).to_have_attribute("aria-valuenow", "50")
                    expect(page.locator("#entry-percent")).to_have_text("50%")
                else:
                    expect(page.locator("#entry-progress[aria-valuenow]")).to_have_count(0)
                    expect(page.locator("#entry-percent")).to_be_empty()
                expect(page.locator("#navigation")).to_be_hidden()
                photo_gate.set()
                loaded(page, FIRST)
                expect(page.locator("#entry-loading")).to_be_hidden()
                expect(page.locator("#navigation")).to_be_visible()
            finally:
                catalog_gate.set()
                map_gate.set()
                photo_gate.set()
                server.shutdown()
                page.emulate_media(reduced_motion="no-preference")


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
    enter_from_map(page, FIRST)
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
    enter_from_map(page, OTHER)
    expect(page.locator("#error-message")).to_contain_text("2:1")
    page.unroute(resource)
    page.locator("#retry").tap()
    loaded(page, OTHER)
    page.route(resource, lambda route: route.fulfill(status=200, content_type="image/jpeg", body=b"\xff\xd8bad-image"))
    page.reload()
    enter_from_map(page, OTHER)
    expect(page.locator("#error-message")).to_contain_text("JPG")
    page.unroute(resource)
    page.locator("#retry").tap()
    loaded(page, OTHER)
    page.goto(base + "?scene=unknown-sample-id")
    expect(page.locator("#error-message")).to_contain_text("등록되지")
    page.locator("#retry").tap()
    enter_from_map(page, FIRST)
    loaded(page, FIRST)
    page.route("**/scenes.json*", lambda route: route.fulfill(content_type="application/json", body="{"))
    page.reload()
    expect(page.locator("#error-message")).to_contain_text("scenes.json")
    expect(page.locator("#entry-loading")).to_be_hidden()
    page.unroute("**/scenes.json*")
    page.locator("#retry").tap()
    enter_from_map(page, FIRST)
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


def test_panorama_time(page, base):
    cafe, honors, fourth = [next(s for s in SCENES if s["id"] == key)
                            for key in ("cafe-lounge", "honors-gallery", "shared-art-studio")]
    requests, held = [], []
    registered = {fourth["id"]}
    sample = io.BytesIO()
    Image.new("RGB", (128, 64), (30, 36, 48)).save(sample, format="JPEG")

    def night_file(route):
        key = Path(urlsplit(route.request.url).path).stem
        if key == honors["id"]:
            held.append(route)
        elif key in registered:
            route.fulfill(content_type="image/jpeg", body=sample.getvalue())
        else:
            route.fulfill(status=404, body="")

    def record(request):
        path = urlsplit(request.url).path
        if "/panoramas/" in path:
            requests.append(path.split("/panoramas/", 1)[1])

    stage, notice = page.locator("#stage"), page.locator("#planned-view")
    page.route("**/panoramas/night/*.jpg", night_file)
    page.on("request", record)
    try:
        page.goto(base + "?scene=cafe-terraces")
        expect(page.locator("#map-day")).to_be_checked()
        page.locator('label[for="map-night"]').tap()
        assert not requests
        enter_from_map(page, cafe)
        expect(notice).to_contain_text("야간 파노라마 준비 중")
        expect(stage).to_be_hidden()
        expect(stage).to_have_attribute("aria-busy", "false")
        for selector in ("#entry-loading", "#spinner", "#error-card"):
            expect(page.locator(selector)).to_be_hidden()
        assert requests == ["night/cafe-lounge.jpg"] and page.url.endswith("?scene=cafe-lounge")

        page.locator("#map-button").tap()
        expect(page.locator("#map-night")).to_be_checked()
        page.locator('label[for="map-day"]').tap()
        page.locator("#map-back").tap()
        loaded(page, cafe)
        expect(stage).to_have_attribute("data-time-mode", "day")
        initial = page.evaluate(CAMERA)
        for key in ("ArrowRight", "ArrowUp", "+"):
            stage.press(key)
        page.wait_for_function("before => (" + CAMERA + ")().every((v,i) => Math.abs(v-before[i]) > .01)", arg=initial)
        camera = page.evaluate(CAMERA)

        registered.add(cafe["id"])
        page.locator("#map-button").tap()
        page.locator('label[for="map-night"]').tap()
        assert len(requests) == 2
        page.locator("#map-back").tap()
        expect(stage).to_have_attribute("data-time-mode", "night")
        loaded(page, cafe)
        assert page.evaluate(CAMERA) == camera
        pick(page, honors)
        expect(stage).to_have_attribute("aria-busy", "true")
        pick(page, fourth)
        loaded(page, fourth)
        assert len(held) == 1
        held.pop().fulfill(content_type="image/jpeg", body=sample.getvalue())
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        expect(stage).to_have_attribute("data-scene", fourth["id"])
        expect(stage).to_have_attribute("data-time-mode", "night")
        expect(notice).to_be_hidden()
        page.locator("#map-button").tap()
        expect(page.locator("#map-night")).to_be_checked()
        assert requests == ["night/cafe-lounge.jpg", cafe["panorama"].removeprefix("panoramas/"),
                            "night/cafe-lounge.jpg", "night/honors-gallery.jpg", "night/shared-art-studio.jpg"]
    finally:
        page.remove_listener("request", record)
        page.unroute("**/panoramas/night/*.jpg", night_file)


def test_viewer_time_switch(page, base):
    exterior = next(scene for scene in SCENES if scene.get("overview"))
    room = next(scene for scene in SCENES if scene["id"] == "fourth-floor-void")
    stage = page.locator("#stage")
    viewer_time = page.get_by_role("radiogroup", name="파노라마 시간대")
    night = viewer_time.locator('label[for="map-night"]')
    day = viewer_time.locator('label[for="map-day"]')
    requests = []

    def record(request):
        path = urlsplit(request.url).path
        if "/panoramas/" in path:
            requests.append("panoramas/" + path.split("/panoramas/", 1)[1])

    page.on("request", record)
    try:
        page.goto(base + "?utm_source=panel&scene=" + exterior["id"])
        enter_from_map(page, exterior)
        loaded(page, exterior)
        address = page.url
        history_length = page.evaluate("history.length")
        initial = page.evaluate(CAMERA)
        for key in ("ArrowRight", "ArrowUp", "+"):
            stage.press(key)
        page.wait_for_function("before => (" + CAMERA + ")().every((v,i) => Math.abs(v-before[i]) > .01)", arg=initial)
        camera = page.evaluate(CAMERA)

        night.tap()
        expect(stage).to_have_attribute("data-time-mode", "night")
        loaded(page, exterior)
        expect(page.locator("#place-image img")).to_have_attribute("src", "thumbs/night/" + exterior["id"] + ".jpg")
        assert page.evaluate(CAMERA) == camera
        night.tap()
        assert requests == [exterior["panorama"], "panoramas/night/" + exterior["id"] + ".jpg"]
        assert page.url == address and page.evaluate("history.length") == history_length

        page.locator("#map-button").tap()
        expect(page.get_by_role("radiogroup", name="지도 시간대").get_by_role("radio", name="밤")).to_be_checked()
        expect(page.locator("#building-map")).to_have_attribute("data-night-ink", "")
        page.locator('.map-floor-button').get_by_text(room["floor"], exact=True).tap()
        page.locator('.map-tag').get_by_text(room["name"], exact=True).tap()
        loaded(page, room)
        expect(stage).to_have_attribute("data-time-mode", "night")
        day.tap()
        expect(stage).to_have_attribute("data-time-mode", "day")
        loaded(page, room)
        expect(page.locator("#place-image img")).to_have_attribute("src", room["thumbnail"])

        # Reversing a pending switch keeps the existing projection active.
        held = []
        pattern = "**/panoramas/night/" + room["id"] + ".jpg"
        page.route(pattern, lambda route: held.append(route))
        try:
            with page.expect_request(pattern):
                night.tap()
            expect(stage).to_have_attribute("aria-busy", "true")
            expect(stage).to_be_visible()
            day.tap()
            loaded(page, room)
            held.pop().fulfill(status=404, body="")
            expect(stage).to_have_attribute("data-time-mode", "day")
            expect(page.locator("#planned-view")).to_be_hidden()
            with page.expect_request(pattern):
                night.tap()
            held.pop().fulfill(status=404, body="")
            expect(page.locator("#planned-view")).to_contain_text("야간 파노라마 준비 중")
            day.tap()
            loaded(page, room)
            expect(stage).to_be_visible()
            expect(page.locator("#planned-view")).to_be_hidden()
        finally:
            page.unroute(pattern)
        page.locator("#home-button").tap()
        expect(page.get_by_role("radiogroup", name="지도 시간대").get_by_role("radio", name="낮")).to_be_checked()
    finally:
        page.remove_listener("request", record)


def test_exterior_overview(page, base):
    exterior = next(s for s in SCENES if s.get("overview"))
    stage = page.locator("#stage")
    marker = page.locator("#map-overview-button")

    # A tap on the first-paint map must survive the handoff to the interactive map.
    held = []
    page.route("**/scenes.json*", lambda route: held.append(route))
    try:
        page.goto(base, wait_until="domcontentloaded")
        page.locator('label[for="map-night"]').tap()
        page.locator("#map-preview .entry-overview text").tap()
        expect(page.locator("#map-preview")).to_have_attribute("data-visit", exterior["id"])
        assert len(held) == 1
        held[0].continue_()
        loaded(page, exterior)
        expect(stage).to_have_attribute("data-time-mode", "night")
        expect(page.locator("#place-image img")).to_have_attribute("src", "thumbs/night/" + exterior["id"] + ".jpg")
    finally:
        page.unroute("**/scenes.json*")

    original = page.viewport_size
    try:
        for size in ({"width": 320, "height": 568}, {"width": 740, "height": 360}):
            page.set_viewport_size(size)
            page.goto(base + "?scene=" + exterior["id"])
            expect(marker).to_have_attribute("aria-current", "location")
            expect(page.locator(".map-floor-button")).to_have_count(5)
            assert marker.evaluate("""b => {
              const r = b.getBoundingClientRect(), x = r.x + r.width/2, y = r.y + r.height/2;
              return r.height >= 44 && b.contains(document.elementFromPoint(x,y)) &&
                ![...document.querySelectorAll('.map-floor-button')].some(f => {
                  const p = f.getBoundingClientRect();
                  return r.left < p.right && r.right > p.left && r.top < p.bottom && r.bottom > p.top;
                });
            }""")
            page.locator('.map-floor-button[data-choice="4층"]').tap()
            expect(marker).to_be_hidden()
            expect(page.locator('.map-tag[data-choice="fourth-floor-void"]')).to_be_visible()
            page.locator("#map-back").tap()
            marker.tap()
            loaded(page, exterior)
            expect(stage).to_have_attribute("data-time-mode", "day")
    finally:
        page.set_viewport_size(original)


def test_panorama_home(page, base):
    exterior = next(scene for scene in SCENES if scene.get("overview"))
    home = page.get_by_role("button", name="뒤로, 건물 전체 지도로")
    map_view = page.locator("#building-map")
    marker = page.locator("#map-overview-button")

    # A direct QR may be the visitor's first page. Keep the return inside the tour.
    origin = base + "scenes.json"
    page.goto(origin)
    page.goto(base + "?utm_source=panel&scene=" + exterior["id"] + "#tour")
    expect(home).to_be_hidden()
    page.locator('label[for="map-night"]').tap()
    enter_from_map(page, exterior)
    loaded(page, exterior)
    expect(page.locator("#stage")).to_have_attribute("data-time-mode", "night")
    assert home.bounding_box()["width"] >= 44 and home.bounding_box()["height"] >= 44
    home.tap()
    expect(map_view).to_be_visible()
    expect(map_view).to_have_attribute("data-mode", "floors")
    expect(page.locator(".map-floor-button")).to_have_count(5)
    expect(page.locator("#map-back")).to_be_hidden()
    expect(page.locator("#map-night")).to_be_checked()
    expect(page.locator("#stage")).to_be_hidden()
    expect(home).to_be_hidden()
    assert page.url == base + "?utm_source=panel#tour"

    # Visiting several rooms must not turn the Home button into a previous-room button.
    marker.tap()
    loaded(page, exterior)
    pick(page, OTHER)
    loaded(page, OTHER)
    pick(page, THIRD)
    loaded(page, THIRD)
    home.focus()
    page.keyboard.press("Enter")
    expect(map_view).to_be_visible()
    expect(map_view).to_have_attribute("data-mode", "floors")
    expect(page.locator("#map-title")).to_be_focused()
    expect(page.locator("#map-back")).to_be_hidden()
    expect(page.locator("#map-night")).to_be_checked()
    assert page.url == base + "?utm_source=panel#tour"
    page.go_back()
    expect(page).to_have_url(origin)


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
            enter_from_map(page, scene)
            check_view(page, scene)


def test_previous_addresses(page, base):
    for old_id, current_id in CATALOG.get("aliases", {}).items():
        scene = next(item for item in SCENES if item["id"] == current_id)
        page.goto(base + "?utm_source=panel&scene=" + old_id)
        enter_from_map(page, scene)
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
                                      (test_failures, (base,)), (test_fast_switch, ()), (test_floor_views, (base,)),
                                      (test_map, (base,)), (test_map_motion, (base,)), (test_entry_loading, ()), (test_qr, (base,)),
                                      (test_previous_addresses, (base,)), (test_panorama_time, (base,)), (test_viewer_time_switch, (base,)),
                                      (test_exterior_overview, (base,)), (test_panorama_home, (base,))]:
                    check(page, *params)
                    print("PASS", check.__name__, flush=True)
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
