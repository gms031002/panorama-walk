const RAD = Math.PI / 180;
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const wrapYaw = value => ((value + 180) % 360 + 360) % 360 - 180;

export async function downloadBlob(response, onProgress) {
  const total = Number(response.headers.get('Content-Length'));
  const encoding = response.headers.get('Content-Encoding');
  if (!onProgress || !response.body?.getReader || !Number.isSafeInteger(total) || total <= 0 ||
      (encoding && encoding.toLowerCase() !== 'identity')) return response.blob();

  const reader = response.body.getReader();
  const chunks = [];
  let received = 0;
  let lastPercent = 0;
  onProgress(0);
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      chunks.push(value);
      received += value.byteLength;
      const percent = received <= total ? Math.floor(100 * received / total) : null;
      if (percent !== lastPercent) {
        onProgress(percent);
        lastPercent = percent;
      }
    }
  } finally {
    reader.releaseLock();
  }
  return new Blob(chunks, { type: response.headers.get('Content-Type') || '' });
}

async function readPhoto(scene, signal, report) {
  const night = scene.timeMode === 'night';
  const response = await fetch(scene.panorama, { signal, cache: night ? 'no-cache' : 'default' });
  // Some static hosts return their HTML fallback for an unregistered JPG.
  if (night && (response.status === 404 || response.status === 410 ||
      (response.ok && /^text\/html\b/i.test(response.headers.get('Content-Type') || '')))) {
    await response.body?.cancel();
    return null;
  }
  if (!response.ok) throw new Error("사진을 불러오지 못했습니다. 파일 경로와 연결을 확인해 주세요.");
  const blob = await downloadBlob(response, report && (percent => report('download', percent)));
  report?.('decode');
  const signature = new Uint8Array(await blob.slice(0, 2).arrayBuffer());
  if (signature[0] !== 255 || signature[1] !== 216) throw new Error("올바른 JPG 파일을 연결해 주세요.");
  const url = URL.createObjectURL(blob);
  try {
    const image = new Image();
    image.src = url;
    try {
      await image.decode();
    } catch {
      throw new Error("JPG 사진을 읽을 수 없습니다. 파일을 확인해 주세요.");
    }
    if (image.naturalWidth !== image.naturalHeight * 2) {
      throw new Error("가로와 세로 비율이 2:1인 전체 구면 JPG가 필요합니다.");
    }
    return image;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function dispose(layer) {
  if (!layer) return;
  layer.renderer?.destroy();
  layer.element.remove();
}

// One pointer pans. The midpoint and span of two pointers control pan and zoom.
function gesture(points) {
  const [a, b] = points.values();
  if (!b) return { x: a.x, y: a.y, span: 0 };
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, span: Math.hypot(b.x - a.x, b.y - a.y) };
}

export class Panorama {
  constructor(stage, onContextLost) {
    this.stage = stage;
    this.onContextLost = onContextLost;
    this.current = null;
    this.retiring = null;
    this.frame = 0;
    this.installGestures();
    const resize = () => {
      if (this.current && stage.clientWidth && stage.clientHeight) {
        this.current.renderer.resize();
        this.requestDraw();
      }
    };
    if ('ResizeObserver' in window) new ResizeObserver(resize).observe(stage);
    else window.addEventListener('resize', resize);
    window.addEventListener('pageshow', resize);
  }

  async show(scene, signal, report) {
    const image = await readPhoto(scene, signal, report);
    if (signal.aborted) throw new DOMException('Aborted', 'AbortError');
    if (!image) return false;
    if (!window.libpannellum) throw new Error("360° 뷰어 파일을 불러오지 못했습니다. 페이지를 다시 열어 주세요.");

    // Finish any previous crossfade before allocating another GPU context.
    this.finishFade();
    const element = document.createElement('div');
    element.className = 'projection';
    element.setAttribute('aria-hidden', 'true');
    this.stage.hidden = false;
    this.stage.append(element);
    const previous = this.current;
    const view = previous?.scene.id === scene.id && previous.scene.timeMode !== scene.timeMode ? previous : scene;
    const layer = { element, scene, yaw: view.yaw, pitch: view.pitch, vfov: view.vfov, lost: false };
    try {
      layer.renderer = window.libpannellum.renderer(element);
      layer.renderer.init(image, 'equirectangular', false, 2 * Math.PI, Math.PI, 0, () => {}, {});
      this.draw(layer);
    } catch (error) {
      dispose(layer);
      if (error?.type === 'webgl size error') {
        throw new Error("이 기기의 이미지 한도를 넘었습니다. 작은 해상도의 파노라마가 필요합니다.");
      }
      throw new Error("이 브라우저에서 360° 화면을 열 수 없습니다. WebGL을 사용할 수 있는지 확인해 주세요.");
    }
    layer.renderer.getCanvas().addEventListener('webglcontextlost', () => {
      layer.lost = true;
      if (this.current === layer) this.onContextLost(scene);
    });
    this.retiring = this.current;
    this.current = layer;
    this.stage.dataset.scene = scene.id;
    this.stage.dataset.timeMode = scene.timeMode;
    this.stage.setAttribute('aria-label', scene.floor + ' ' + scene.name + ' 파노라마');
    if (this.retiring && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      element.classList.add('arriving');
      this.fadeTimer = setTimeout(() => this.finishFade(), 400);
    } else {
      this.finishFade();
    }
    return true;
  }

  finishFade() {
    clearTimeout(this.fadeTimer);
    this.current?.element.classList.remove('arriving');
    dispose(this.retiring);
    this.retiring = null;
  }

  draw(layer) {
    const aspect = this.stage.clientWidth / Math.max(1, this.stage.clientHeight);
    const hfov = 2 * Math.atan(Math.tan(layer.vfov * RAD / 2) * aspect);
    layer.renderer.render(layer.pitch * RAD, layer.yaw * RAD, hfov);
  }

  requestDraw() {
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      if (this.current && !this.current.lost) this.draw(this.current);
    });
  }

  zoom(scale) {
    const view = this.current;
    if (!view) return;
    view.vfov = clamp(2 * Math.atan(Math.tan(view.vfov * RAD / 2) * scale) / RAD, 28, 100);
    this.requestDraw();
  }

  installGestures() {
    const stage = this.stage;
    const points = new Map();
    stage.addEventListener('pointerdown', event => {
      if (event.button !== 0 || points.size >= 2) return;
      points.set(event.pointerId, { x: event.clientX, y: event.clientY });
      stage.setPointerCapture(event.pointerId);
      stage.classList.add('is-dragging');
    });
    stage.addEventListener('pointermove', event => {
      if (!points.has(event.pointerId)) return;
      const before = gesture(points);
      points.set(event.pointerId, { x: event.clientX, y: event.clientY });
      const after = gesture(points);
      const view = this.current;
      if (!view || view.lost) return;
      const focal = stage.clientHeight / (2 * Math.tan(view.vfov * RAD / 2));
      view.yaw = wrapYaw(view.yaw - Math.atan((after.x - before.x) / focal) / RAD);
      view.pitch = clamp(view.pitch + Math.atan((after.y - before.y) / focal) / RAD, -90, 90);
      if (before.span > 2 && after.span > 2) this.zoom(before.span / after.span);
      this.requestDraw();
    });
    const release = event => {
      points.delete(event.pointerId);
      if (!points.size) stage.classList.remove('is-dragging');
    };
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) stage.addEventListener(type, release);
    stage.addEventListener('wheel', event => {
      event.preventDefault();
      const delta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaY;
      this.zoom(Math.exp(clamp(delta, -240, 240) * .0018));
    }, { passive: false });
    stage.addEventListener('keydown', event => {
      const view = this.current;
      if (!view) return;
      switch (event.key) {
        case 'ArrowLeft':  view.yaw = wrapYaw(view.yaw - 5); break;
        case 'ArrowRight': view.yaw = wrapYaw(view.yaw + 5); break;
        case 'ArrowUp':    view.pitch = clamp(view.pitch + 5, -90, 90); break;
        case 'ArrowDown':  view.pitch = clamp(view.pitch - 5, -90, 90); break;
        case '+': case '=': this.zoom(.85); break;
        case '-': this.zoom(1 / .85); break;
        default: return;
      }
      event.preventDefault();
      this.requestDraw();
    });
  }
}
