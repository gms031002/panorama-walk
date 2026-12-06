import { downloadBlob } from './panorama.js?v=dd764a163d';

const svgNS = 'http://www.w3.org/2000/svg';
const markerColor = 'var(--map-marker)';
const paper = 'var(--map-chip)';
const furnitureStyles = new Set(['furnSide', 'top', 'seat', 'chairBack']);
const floorMotion = {
  duration: 340,
  approachDepth: 12,
  settle: 1,
  approachEnd: .62,
  riseEnd: .88,
  ease: 'cubic-bezier(.2,.76,.26,1)',
};

function svgElement(tag, attributes = {}) {
  const element = document.createElementNS(svgNS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}

function validPoint(p) {
  return Array.isArray(p) && p.length === 2 && p.every(Number.isFinite);
}

function project([x, y]) {
  return [(x - y) * Math.sqrt(3) / 2, -(x + y) / 2];
}

function boundsOf(rows) {
  return [Math.min(...rows.map(r => r[0])), Math.min(...rows.map(r => r[1])),
    Math.max(...rows.map(r => r[2])), Math.max(...rows.map(r => r[3]))];
}

function button(text, className, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = className;
  const face = document.createElement('span');
  face.textContent = text;
  b.append(face);
  b.addEventListener('click', onClick);
  return b;
}

function matrix(s, x, y) {
  return 'matrix(' + [-s, 0, 0, s, x, y].join(',') + ')';
}

// Reflect the drawing and camera positions together. Text stays in screen coordinates.
function screenPoint([x, y], pose) {
  return [pose.x - x * pose.scale, pose.y + y * pose.scale];
}

// Keep the names readable while leaving each circle on its camera position.
function labelSlots(points, height) {
  const sides = [[], []];
  const ordered = [...points].sort((a, b) => a.x - b.x);
  ordered.forEach((p, i) => sides[i < Math.ceil(ordered.length / 2) ? 0 : 1].push(p));
  const overflow = [];
  const slots = [];
  const capacity = Math.max(1, Math.floor((height - 16) / 52));
  for (const [side, list] of sides.entries()) {
    list.sort((a, b) => a.y - b.y);
    overflow.push(...list.splice(capacity));
    let previous = -28;
    const middle = points.reduce((sum, p) => sum + p.y, 0) / points.length;
    list.forEach((p, i) => {
      const below = p.y === middle ? side === 0 : p.y > middle;
      const preferred = p.y + (below ? 1 : -1) * Math.min(height * .16, 62);
      const ymax = height - 27 - (list.length - i - 1) * 52;
      const y = Math.min(ymax, Math.max(27, previous + 52, preferred));
      slots.push({ p, side, y });
      previous = y;
    });
  }
  return { slots, overflow };
}

export class BuildingMap {
  constructor(dialog, chooseScene, onClose) {
    this.dialog = dialog;
    this.chooseScene = chooseScene;
    this.onClose = onClose;
    const el = id => dialog.querySelector('#' + id);
    this.field = el('map-field');
    this.svg = el('map-drawing');
    this.personTemplate = el('map-person-template');
    this.targets = el('map-targets');
    this.overviewButton = el('map-overview-button');
    this.overviewButton.addEventListener('click', () => this.visit(this.overview));
    this.extra = el('map-extra');
    this.message = el('map-message');
    this.retry = el('map-retry');
    this.back = el('map-back');
    this.title = el('map-title');
    this.hint = el('map-hint');
    this.key = el('map-key');
    this.currentLabel = el('map-current-label') || this.key.firstElementChild.lastChild;
    this.status = el('map-status');
    this.sheets = new Map();
    this.motion = matchMedia('(prefers-reduced-motion: reduce)');
    this.back.addEventListener('click', () => this.goBack());
    this.retry.addEventListener('click', () => this.load());
    dialog.addEventListener('cancel', event => { event.preventDefault(); this.goBack(); });
    dialog.addEventListener('close', () => { if (!this.isOpen) this.onClose(); });
    if (!dialog.showModal) dialog.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.preventDefault(); this.goBack(); }
    });
    let resizeFrame = 0;
    const resize = () => {
      if (!this.isOpen || !this.data || resizeFrame) return;
      resizeFrame = requestAnimationFrame(() => {
        resizeFrame = 0;
        const size = this.field.clientWidth + '/' + this.field.clientHeight;
        if (this.isOpen && size !== this.fieldSize) this.render();
      });
    };
    if ('ResizeObserver' in window) new ResizeObserver(resize).observe(this.field);
    else window.addEventListener('resize', resize);
    this.motion.addEventListener?.('change', () => {
      this.svg.classList.remove('map-arriving');
      if (this.isOpen && this.data) this.render();
    });
  }

  get isOpen() { return this.dialog.open || this.dialog.hasAttribute('open'); }

  open(scenes, current, { landing = false } = {}) {
    this.scenes = scenes;
    this.current = current;
    this.overview = scenes.find(scene => scene.overview);
    this.floors = [...new Set(scenes.filter(scene => !scene.overview).map(scene => scene.floor))];
    this.landing = landing;
    const preview = this.dialog.querySelector('#map-preview');
    const requestedOverview = this.overview && preview?.dataset.visit === this.overview.id;
    this.floor = this.floors.includes(preview?.dataset.choice) ? preview.dataset.choice : null;
    this.overviewFloor = current?.overview ? null : current?.floor ?? (landing && this.floors.includes('3층') ? '3층' : null);
    if (!this.isOpen || preview) {
      // Continue the first-paint reveal at the same time when the live SVG replaces it.
      const now = performance.now();
      const started = !this.floor && preview?.dataset.riseStarted ? Number(preview.dataset.riseStarted) : now;
      this.svg.style.setProperty('--map-intro-age', Math.max(0, now - started) + 'ms');
      this.svg.toggleAttribute('data-arrive-together', Boolean(this.floor));
      this.svg.classList.toggle('map-arriving', !this.motion.matches);
    }
    this.dialog.removeAttribute('data-preview');
    preview?.remove();
    this.updateHeader();
    if (!this.isOpen) {
      if (this.dialog.showModal) this.dialog.showModal();
      else this.dialog.setAttribute('open', '');
    }
    this.dialog.setAttribute('aria-modal', 'true');
    if (this.data) {
      this.render();
      if (landing) this.title.focus({ preventScroll: true });
      else this.focusSelection();
    } else {
      this.load();
    }
    if (requestedOverview) this.visit(this.overview);
  }

  close() {
    if (!this.isOpen) return;
    this.svg.classList.remove('map-arriving');
    if (this.dialog.close) this.dialog.close();
    else { this.dialog.removeAttribute('open'); this.onClose(); }
  }

  goBack() {
    if (this.floor) this.showFloor(null);
    else if (!this.landing) this.close();
  }

  updateHeader() {
    this.dialog.dataset.mode = this.floor ? 'views' : 'floors';
    this.title.textContent = this.floor ? this.floor + ' 관람 지점' : '건물 지도';
    this.targets.setAttribute('aria-label', this.floor ? this.floor + ' 관람 지점' : '층 선택');
    this.extra.setAttribute('aria-label', this.floor ? '관람 지점 목록' : '층 목록');
    this.back.hidden = this.landing && !this.floor;
    this.back.setAttribute('aria-label', this.floor ? '뒤로, 건물 전체로' : '뒤로, 파노라마로');
    const showKey = Boolean(this.floor && (!this.landing || this.current?.floor === this.floor));
    this.hint.textContent = this.floor ? '관람할 장소를 선택하세요' : '층 또는 전경을 선택하세요';
    this.hint.hidden = showKey;
    this.key.hidden = !showKey;
    this.currentLabel.textContent = this.landing ? 'QR 위치' : '현재 뷰';
  }

  async load(onProgress) {
    if (this.loading) return;
    this.loading = true;
    this.retry.disabled = true;
    this.extra.hidden = true;
    this.extra.replaceChildren();
    this.setMessage('지도를 불러오는 중입니다.');
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch('./building-map.json?v=db4d220050', { signal: controller.signal });
      if (!response.ok) throw new Error('map download');
      const blob = await downloadBlob(response, onProgress);
      const data = JSON.parse(await blob.text());
      const entries = Object.entries(data);
      if (!entries.length || entries.some(([, f]) => !Array.isArray(f.bounds) || f.bounds.length !== 4
        || !f.bounds.every(Number.isFinite) || f.bounds[2] <= f.bounds[0] || f.bounds[3] <= f.bounds[1]
        || !Array.isArray(f.drawing))) throw new Error('map geometry');
      this.makeSheets(entries);
      this.data = new Map(entries);
    } catch {
      this.makeSheets([]);
      this.data = new Map();
    } finally {
      clearTimeout(timeout);
      this.loading = false;
      this.retry.disabled = false;
      if (this.isOpen) {
        this.render();
        this.focusSelection();
      }
    }
  }

  setMessage(text, retry = false) {
    this.message.hidden = !text;
    this.message.querySelector('p').textContent = text;
    this.retry.hidden = !retry;
  }

  makeSheets(entries) {
    this.svg.replaceChildren();
    this.sheets.clear();
    for (const [floor, data] of entries) {
      const wrapper = svgElement('g', { class: 'map-rise' });
      wrapper.style.setProperty('--map-order', this.sheets.size);
      const g = svgElement('g', { class: 'map-sheet', 'data-floor': floor });
      if (data.street) {
        const street = svgElement('g', { class: 'map-street' });
        for (const [style, d] of data.street.drawing) street.append(svgElement('path', {class: style, d}));
        g.append(street);
      }
      const footprint = data.drawing.find(([style]) => style === 'slab');
      if (footprint) g.append(svgElement('path', { class: 'map-cast', d: footprint[1], 'fill-rule': 'evenodd' }));
      for (const [style, d] of data.drawing) {
        const path = svgElement('path', { class: style, d, 'fill-rule': 'evenodd' });
        if (furnitureStyles.has(style)) path.classList.add('map-furniture');
        g.append(path);
      }
      if (data.street?.walk) {
        const [start, end] = data.street.walk;
        const person = this.personTemplate.content.querySelector('.map-pedestrian').cloneNode(true);
        person.setAttribute('transform', 'translate(' + start.join(' ') + ')');
        person.style.setProperty('--stride-x', (end[0] - start[0]) + 'px');
        person.style.setProperty('--stride-y', (end[1] - start[1]) + 'px');
        g.append(person);
      }
      g.addEventListener('click', () => { if (!this.floor) this.showFloor(floor); });
      this.sheets.set(floor, g);
      wrapper.append(g);
      this.svg.append(wrapper);
    }
    this.leaders = svgElement('g', { class: 'map-leaders' });
    this.pins = svgElement('g');
    this.svg.append(this.leaders, this.pins);
  }

  showFloor(floor) {
    if (floor === this.floor) return;
    const moved = floor || this.floor;
    this.floor = floor;
    this.render(moved);
    this.svg.classList.remove('map-arriving');
    this.focusSelection(moved);
    this.status.textContent = floor ? floor + ' 관람 지점' : '전체 층';
  }

  focusSelection(previousFloor) {
    const wanted = this.floor ? this.current?.id : previousFloor || (this.current?.overview ? this.current.id : this.current?.floor);
    const buttons = [...this.targets.children, ...this.extra.children];
    if (!this.overviewButton.hidden) buttons.push(this.overviewButton);
    (buttons.find(b => b.dataset.choice === wanted) || buttons[0] || this.back).focus({ preventScroll: true });
  }

  visit(scene) {
    this.floor = scene.overview ? null : scene.floor;
    this.close();
    this.chooseScene(scene);
  }

  render(moved = null) {
    const width = this.field.clientWidth, height = this.field.clientHeight;
    if (!width || !height) return;
    this.fieldSize = width + '/' + height;
    const oldFocus = this.dialog.contains(document.activeElement) ? document.activeElement.dataset.choice : null;
    this.updateHeader();
    for (const el of [this.pins, this.leaders, this.targets]) {
      el.getAnimations?.().forEach(animation => animation.cancel());
    }
    this.setMessage('');
    this.svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
    this.targets.replaceChildren();
    this.extra.replaceChildren();
    this.extra.hidden = true;
    this.leaders.replaceChildren();
    this.pins.replaceChildren();
    this.overviewButton.hidden = true;
    const levels = this.floors.filter(level => this.data.has(level));
    const bounds = levels.length ? boundsOf(levels.map(level => this.data.get(level).bounds)) : null;
    const poses = new Map();
    if (bounds) {
      const [x1,y1,x2,y2] = bounds;
      const site = boundsOf([bounds, ...levels.map(level => this.data.get(level).groundBounds).filter(Boolean)]);
      const labelSpace = 57;
      const scale = Math.min((width - labelSpace - 32) / (x2-x1),
        (width-28)/(site[2]-site[0]), height*.40/(y2-y1), height*.57/(site[3]-y1), 13);
      const drawnWidth = (x2-x1)*scale;
      const totalWidth = Math.max(drawnWidth + labelSpace, (site[2]-site[0])*scale);
      const left = (width - totalWidth) / 2;
      const originX = left + site[2]*scale;
      const labelX = left + totalWidth - labelSpace + 8;
      const margin = Math.max(14, height*.045);
      const lastY = margin-y1*scale;
      let firstY = height-margin-site[3]*scale;
      const frontage = this.data.get(levels[0]).street?.frontage;
      if (frontage && height >= width) {
        const [[u, v], [endU, endV]] = frontage;
        if (u !== endU) {
          const slope = (endV - v) / (u - endU);
          const atLeft = v * scale - slope * (originX - u * scale);
          // Leave the near lane visible where the diagonal reaches the left edge.
          firstY = Math.min(firstY, height - Math.min(48, 5.5 * scale) - atLeft);
        }
      }
      const gap = levels.length > 1 ? (firstY-lastY)/(levels.length-1) : 0;
      levels.forEach((level,i) => {
        const offsetY = levels.length === 1 ? (height-(y1+site[3])*scale)/2 : firstY - i*gap;
        poses.set(level, {scale, x:originX, y:offsetY});
      });
      if (!this.floor) {
        const canFit = levels.length === 1 || (height - 48) / (levels.length-1) >= 44;
        if (canFit) levels.forEach((level,i) => {
          const pose = poses.get(level), data = this.data.get(level);
          const step=Math.min(85,(height-48)/Math.max(1,levels.length-1));
          const y=height/2+((levels.length-1)/2-i)*step;
          const b=button(level,'map-floor-button',()=>this.showFloor(level));
          b.dataset.choice=level;
          if (level===this.overviewFloor) b.setAttribute('aria-current','true');
          b.style.left=labelX+'px'; b.style.top=y+'px'; this.targets.append(b);
          const anchor = data.anchor || [data.bounds[0], (data.bounds[1] + data.bounds[3]) / 2];
          this.line(screenPoint(anchor, pose),
            [labelX+1,y], 'var(--map-line)');
        });
        this.addList(this.floors.filter(level=>!canFit || !this.data.has(level)), level=>this.showFloor(level));
      }
    }
    let positions = [];
    if (this.floor) {
      const places = this.scenes.filter(scene => scene.floor === this.floor);
      const floorData = this.data.get(this.floor);
      positions = places.filter(scene => floorData && validPoint(scene.mapPosition))
        .map(scene => ({ scene, position: project(scene.mapPosition) }));
      if (floorData) {
        const frame = [floorData.bounds, ...positions.map(({position:[x,y]})=>[x,y,x,y])];
        if (floorData.groundBounds) frame.push(floorData.groundBounds);
        const [x1,y1,x2,y2] = boundsOf(frame);
        const scale = Math.min((width-42)/(x2-x1),(height-Math.min(105,height*.29))/(y2-y1),29);
        const pose = { scale, x:(width+(x1+x2)*scale)/2, y:(height-(y1+y2)*scale)/2 };
        poses.set(this.floor, pose);
        const points = positions.map(({scene, position}) => {
          const [x, y] = screenPoint(position, pose);
          return {scene, x, y};
        });
        this.drawPlaces(points, width, height, Boolean(moved));
      } else {
        this.setMessage('이 층의 도면은 준비 중입니다.');
      }
      this.addList(places.filter(scene => !positions.some(p=>p.scene===scene)), scene=>this.visit(scene));
    } else if (!bounds) {
      this.addList(this.floors, level=>this.showFloor(level));
    }
    if (!this.floor && this.overview) {
      if (bounds) this.positionOverview(poses.get(levels[0]), this.data.get(levels[0]), width, height);
      else this.addList([this.overview], scene => this.visit(scene));
    }
    if (!this.data.size) this.setMessage('도면을 불러오지 못했습니다. 아래 목록에서 선택할 수 있습니다.', true);
    for (const [level, g] of this.sheets) {
      const pose = poses.get(level);
      const visible = Boolean(pose && (!this.floor || level===this.floor));
      g.classList.toggle('is-visible', visible);
      const person = g.querySelector('.pedestrian-size');
      if (person && pose) {
        const size = Math.max(15, Math.min(25, 2.6 * pose.scale)) / (30 * pose.scale);
        person.setAttribute('transform', 'scale(' + (-size) + ' ' + size + ')');
      }
      const target = pose && matrix(pose.scale,pose.x,pose.y);
      this.positionSheet(g,target,visible,moved && level===moved,Boolean(moved));
      g.classList.toggle('is-current', level===this.overviewFloor);
    }
    if (!moved && oldFocus) [...this.targets.children,...this.extra.children]
      .find(b=>b.dataset.choice===oldFocus)?.focus({preventScroll:true});
  }

  positionOverview(pose, ground, width, height) {
    const scene = this.overview;
    if (!validPoint(scene.mapPosition)) return;
    const [x, y] = screenPoint(project(scene.mapPosition), pose);
    // The exterior camera is across the road. Keep its marker close to the building at every zoom.
    const nearEdge = pose.y + ground.bounds[3] * pose.scale + Math.min(34, 2.7 * pose.scale);
    const b = this.overviewButton;
    b.style.left = Math.max(20, Math.min(width - 68, x)) + 'px';
    b.style.top = Math.max(29, Math.min(height - 25, nearEdge, y)) + 'px';
    const heading = (scene.mapHeading ?? 0) * Math.PI / 180;
    const [dx, dy] = project([Math.cos(heading), Math.sin(heading)]);
    b.style.setProperty('--bearing', Math.atan2(-dx, -dy) + 'rad');
    b.dataset.choice = scene.id;
    if (this.current?.id === scene.id) b.setAttribute('aria-current', 'location');
    else b.removeAttribute('aria-current');
    b.hidden = false;
  }

  positionSheet(g, target, visible, lift, animate) {
    const previous = getComputedStyle(g);
    const wasAt = previous.transform;
    const oldOpacity = Number(previous.opacity);
    g.getAnimations?.().forEach(animation => animation.cancel());
    if (target) g.style.transform = target;
    g.style.opacity = visible ? '1' : '0';
    g.style.pointerEvents = visible && !this.floor ? 'auto' : 'none';
    if (!animate || this.motion.matches || !g.animate || !target || wasAt==='none') return;
    if (lift) {
      const from = new DOMMatrix(wasAt);
      const wrapper = getComputedStyle(g.parentElement);
      if (wrapper.transform !== 'none') from.f += new DOMMatrix(wrapper.transform).f;
      const below = new DOMMatrix(target);
      below.f += floorMotion.approachDepth;
      const settled = new DOMMatrix(target);
      settled.f -= floorMotion.settle;
      g.animate([
        { transform: from.toString(), opacity: oldOpacity * Number(wrapper.opacity), easing: floorMotion.ease },
        { transform: below.toString(), opacity: 1, offset: floorMotion.approachEnd, easing: floorMotion.ease },
        { transform: settled.toString(), opacity: 1, offset: floorMotion.riseEnd, easing: 'ease-out' },
        { transform: target, opacity: 1 },
      ], { duration: floorMotion.duration });
    } else if (oldOpacity !== Number(visible)) {
      g.animate([{opacity:oldOpacity},{opacity:visible?1:0}],{duration:visible?220:150});
    }
  }

  line(start, end, color, elbow) {
    const points = [start, ...(elbow ? [elbow] : []), end];
    this.leaders.append(svgElement('path',{d:points.map(([x,y],i)=>(i?'L':'M')+x.toFixed(1)+','+y.toFixed(1)).join(''),
      fill:'none', stroke:color,'stroke-width':elbow?1.4:.8}));
  }

  drawPlaces(points, width, height, entering) {
    const {slots,overflow} = labelSlots(points,height);
    const inset = Math.max(8, Math.min(24,width*.035));
    for (const {p,side,y} of slots) {
      const b=button(p.scene.name,'map-tag',()=>this.visit(p.scene));
      const active=p.scene.id===this.current?.id;
      if (active) b.setAttribute('aria-current','location');
      b.dataset.choice=p.scene.id;
      b.setAttribute('aria-label',p.scene.name+(active?', '+this.currentLabel.textContent:'')+' 관람');
      b.style.top=y+'px';
      this.targets.append(b);
      const gap = Math.min(58, width * .14);
      const desired = side ? p.x + gap : p.x - gap - b.offsetWidth;
      const left = Math.max(inset, Math.min(width - inset - b.offsetWidth, desired));
      b.style.left = left + 'px';
      const x = left + b.offsetWidth * (side ? .42 : .58);
      const sign=y>p.y?1:-1;
      const end=y-sign*b.firstElementChild.offsetHeight/2;
      this.line([p.x,p.y],[x,end],markerColor,[x,end-sign*8]);
    }
    for (const p of points) {
      const pin=svgElement('g',{class:'map-pin','data-place':p.scene.id,transform:'translate('+p.x+' '+p.y+')'});
      pin.append(svgElement('circle',{r:9,fill:paper}),svgElement('circle',{r:6,fill:p.scene.id===this.current?.id?markerColor:paper,
        stroke:markerColor,'stroke-width':2.3}),svgElement('circle',{r:17,fill:'transparent'}));
      pin.addEventListener('click',()=>this.visit(p.scene));
      this.pins.append(pin);
    }
    this.addList(overflow.map(p=>p.scene),scene=>this.visit(scene));
    if (entering && !this.motion.matches && this.pins.animate) {
      for (const el of [this.pins,this.leaders,this.targets]) {
        el.animate([{opacity:0},{opacity:0,offset:.4},{opacity:1}],{duration:floorMotion.duration});
      }
    }
  }

  addList(items, action) {
    for (const item of items) {
      const b=button(typeof item==='string'?item:item.name,'',()=>action(item));
      b.dataset.choice=typeof item==='string'?item:item.id;
      if (typeof item !== 'string' && item.id === this.current?.id) b.setAttribute('aria-current', 'location');
      this.extra.append(b);
    }
    this.extra.hidden=!this.extra.childElementCount;
  }
}
