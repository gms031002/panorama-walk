"""Bake the existing floor geometry into the first HTML paint for static hosting."""
import json
import math
from html import escape
from pathlib import Path

docs = Path(__file__).resolve().parents[1] / "docs"
floors = json.loads((docs / "building-map.json").read_text(encoding="utf-8"))
catalog = json.loads((docs / "scenes.json").read_text(encoding="utf-8"))
index = docs / "index.html"
page = index.read_text(encoding="utf-8")
width, height = 390, 594
bounds = [v["bounds"] for v in floors.values()]
site = bounds + [v["groundBounds"] for v in floors.values() if v.get("groundBounds")]
xmin, ymin = min(b[0] for b in bounds), min(b[1] for b in bounds)
xmax, ymax = max(b[2] for b in bounds), max(b[3] for b in bounds)
west, east, south = min(b[0] for b in site), max(b[2] for b in site), max(b[3] for b in site)
scale = min((width-89)/(xmax-xmin), (width-28)/(east-west), height*.4/(ymax-ymin), height*.57/(south-ymin), 13)
span = max((xmax-xmin)*scale + 57, (east-west)*scale)
left = (width-span)/2
x = left + east*scale
label_x = left + span - 49
margin = max(14, height*.045)
upper, lower = margin-ymin*scale, height-margin-south*scale
frontage = next(iter(floors.values())).get("street", {}).get("frontage")
if frontage:
    (u,v),(end_u,end_v) = frontage
    if end_u != u:
        at_left = v*scale-(end_v-v)/(u-end_u)*(x-u*scale)
        lower = min(lower, height-min(48,5.5*scale)-at_left)
def path(style, d):
    cls = escape(style, quote=True)
    if style in {"furnSide","top","seat","chairBack"}:
        cls += " map-furniture"
    return f'<path class="{cls}" d="{escape(d, quote=True)}" fill-rule="evenodd"/>'
parts = [f'<svg id="map-preview" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" aria-label="층 선택">']
leaders, labels = [], []
for i,(name,data) in enumerate(floors.items()):
    label = escape(name, quote=True)
    active = ' is-current' if name == '3층' else ''
    y = lower + (upper-lower)*i/max(1,len(floors)-1)
    destination = f'#map-level-{i+1}'
    attrs = f'href="{destination}" data-floor="{label}" aria-label="{label} 선택"'
    parts.append(f'<g class="map-rise" style="--map-order:{i}">')
    parts.append(f'<a {attrs} tabindex="-1" class="map-sheet{active}" transform="matrix({-scale:.5f} 0 0 {scale:.5f} {x:.3f} {y:.3f})">')
    street = data.get("street")
    if street:
        parts.extend(['<g class="map-street">', *(path(style,d) for style,d in street["drawing"]), '</g>'])
    footprint = next((d for style,d in data["drawing"] if style == "slab"), None)
    if footprint:
        parts.append(path("map-cast", footprint))
    parts.extend(path(style,d) for style,d in data["drawing"])
    if street and street.get("walk"):
        px,py = street["walk"][0]
        sprite = page.split('<svg x="-12"',1)[1].split('</svg>',1)[0]
        size = max(15,min(25,2.6*scale))/(30*scale)
        parts.append(f'<g class="map-pedestrian" transform="translate({px} {py}) scale({-size:.5f} {size:.5f})"><svg x="-12"{sprite}</svg></g>')
    parts.append('</a></g>')
    ax,ay = data["anchor"]
    ly = height/2+((len(floors)-1)/2-i)*min(85,(height-48)/max(1,len(floors)-1))
    leaders.append(f'<path d="M{x-ax*scale:.1f} {y+ay*scale:.1f}L{label_x+1:.1f} {ly:.1f}" fill="none" stroke="var(--map-line)" stroke-width=".8"/>')
    labels.append(f'<a {attrs} class="floor-label{active}" transform="translate({label_x:.1f} {ly:.1f})"><rect y="-15" width="44" height="30" rx="15"/><text x="22" y="5" text-anchor="middle">{label}</text></a>')
parts.extend(['<g class="map-leaders">',*leaders,'</g>',*labels])
overview = next((s for s in catalog["scenes"] if s.get("overview")), None)
if overview:
    cx, cy = overview["mapPosition"]
    ground_bounds = next(iter(floors.values()))["bounds"]
    px = max(20, min(width-68, x-(cx-cy)*math.sqrt(3)/2*scale))
    py = max(29, min(height-25, lower-(cx+cy)/2*scale, lower+ground_bounds[3]*scale+min(34,2.7*scale)))
    heading = math.radians(overview["mapHeading"])
    dx, dy = math.cos(heading), math.sin(heading)
    angle = math.degrees(math.atan2(-(dx-dy)*math.sqrt(3), dx+dy))
    key = escape(overview["id"], quote=True)
    parts.append(f'<a data-overview="{key}" href="?scene={key}" aria-label="건물 전경 관람" class="entry-overview" transform="translate({px:.2f} {py:.2f})">'
                 '<path d="M-14 -22h57v44h-57z" fill="transparent"/>'
                 f'<g transform="rotate({angle:.2f})"><path d="M0 0 -19 -36 Q0 -45 19 -36Z" fill="currentColor" opacity=".09"/><path d="m-19 -36 19 36 19 -36" stroke="currentColor" opacity=".42" fill="none" stroke-dasharray="3 4"/></g>'
                 '<rect x="-14" y="-14" width="57" height="28" rx="14"/><circle r="4"/><text x="21" y="5" text-anchor="middle">전경</text></a>')
parts.append('</svg>')
lookup = {s["id"]:s["floor"] for s in catalog["scenes"]}
lookup.update({old:lookup[new] for old,new in catalog.get("aliases",{}).items()})
parts.append("""<script>(() => {
  const map = document.getElementById('map-preview');
  map.dataset.riseStarted = performance.now();
  const floors = """+json.dumps(lookup,ensure_ascii=False).replace('<',r'\u003c')+""";
  const exterior = map.querySelector('[data-overview]');
  function highlight(floor, placeId) {
    for (const el of map.querySelectorAll('[data-floor]')) el.classList.toggle('is-current', el.dataset.floor === floor);
    if (exterior && exterior.dataset.overview === placeId) exterior.setAttribute('aria-current', 'location');
    else exterior?.removeAttribute('aria-current');
  }
  const requested = new URL(location.href).searchParams.get('scene');
  highlight(floors[requested] || '3층', requested);
  map.addEventListener('click', event => {
    const panorama = event.target.closest('[data-overview]');
    if (panorama) {
      event.preventDefault();
      map.dataset.visit = panorama.dataset.overview;
      highlight(null, map.dataset.visit);
      return;
    }
    const point = event.target.closest('[data-floor]');
    if (!point) return;
    event.preventDefault();
    delete map.dataset.visit;
    map.dataset.choice = point.dataset.floor;
    highlight(map.dataset.choice);
  });
})();</script>""")
start, end = '<!-- entry-map:start -->', '<!-- entry-map:end -->'
before, after = page.split(start,1)
after = after.split(end,1)[1]
index.write_text(before+start+'\n'+'\n'.join(parts)+'\n          '+end+after,encoding='utf-8')
