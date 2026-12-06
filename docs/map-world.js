// Runs independently of the panorama download and the live floor geometry.
(() => {
  const fullTurnMs = 1280;
  const lightIntervalMs = 1000 / 30;
  const orbitAngle = .82;
  const peakElevation = Math.sin(orbitAngle);
  const horizon = { x: .475, y: .195, radiusX: .43, radiusY: .19 };
  const map = document.getElementById('building-map');
  const controls = map.querySelector('.map-time');
  const night = document.getElementById('map-night');
  const sun = map.querySelector('.world-sun');
  const moon = map.querySelector('.world-moon');
  const slabLight = document.getElementById('world-slab-light');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');

  function smooth(value) {
    const t = Math.max(0, Math.min(1, value));
    return t * t * (3 - 2 * t);
  }

  function channels(hex) {
    const n = parseInt(hex.trim().slice(1), 16);
    return [n >> 16, (n >> 8) & 255, n & 255];
  }

  const nightMaterials = {
    '--map-paper': '#101419', '--map-line': '#89949d', '--slab-lit': '#414e5b',
    '--slab-shade': '#252d35', '--selected-lit': '#566777', '--selected-shade': '#34414c',
    '--slab-rim': '#94a2ac', '--wall-cap': '#e5edf2', '--wall-rim': '#899aa6',
    '--detail-top': '#687683', '--detail-side': '#48545f', '--detail-line': '#adb8c0',
    '--road-bed': '#59616a', '--road-walk': '#383f47', '--road-mark': '#bfc6cb',
    '--cast-ink': '#010409',
  };
  const dayStyle = getComputedStyle(map);
  // At grazing angles a slab catches warm light on one edge and cooler ambient light on the other.
  const duskTints = {
    '--slab-lit': [29, 23, 12], '--slab-shade': [-28, -20, -12],
    '--selected-lit': [23, 18, 10], '--selected-shade': [-30, -24, -17],
    '--wall-rim': [-63, -60, -56], '--slab-rim': [-24, -23, -22],
    '--detail-line': [-38, -35, -32],
  };
  const materials = Object.entries(nightMaterials).map(([name, colour]) => ({
    name, day: channels(dayStyle.getPropertyValue(name)), night: channels(colour), tint: duskTints[name],
  }));

  // Sample the normals of a shallow dome once. Only its diffuse light is redrawn.
  function makeGroundLight(canvas) {
    const ctx = canvas.getContext('2d');
    if (!ctx) return () => {};
    const { width, height } = canvas;
    const image = ctx.createImageData(width, height);
    const nx = new Float32Array(width * height);
    const nz = new Float32Array(width * height);
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const i = y * width + x;
        const u = x / (width - 1), v = y / (height - 1);
        const slope = (v - .49) * 1.12;
        nx[i] = (u - .48) * 1.34 + .62 * slope * slope - .19 * slope;
        nz[i] = Math.sqrt(Math.max(.08, 1 - nx[i] * nx[i] - slope * slope));
        image.data[4*i + 3] = 248 * Math.sin(Math.PI*u) * Math.sin(Math.PI*v);
      }
    }
    return (sunX, sunZ, dusk) => {
      for (let i = 0; i < nx.length; i++) {
        const dot = nx[i] * sunX + nz[i] * sunZ;
        const daylight = smooth((dot + .35) / .74);
        const bounce = dusk * daylight * (1 - daylight);
        const cool = Math.max(0, -dot), warm = Math.max(0, dot);
        const r = 18 + 13*cool, g = 24 + 17*cool, b = 33 + 22*cool;
        image.data[4*i]     = r + daylight * (243 + 10*warm - r) + 32*bounce;
        image.data[4*i + 1] = g + daylight * (239 + 11*warm - g) + 12*bounce;
        image.data[4*i + 2] = b + daylight * (231 + 12*warm - b);
      }
      ctx.putImageData(image, 0, 0);
    };
  }
  const lightGround = makeGroundLight(map.querySelector('.world-air'));

  function placeBody(body, x, y, strength) {
    body.style.left = (100 * x).toFixed(3) + '%';
    body.style.top = (100 * y).toFixed(3) + '%';
    body.style.opacity = strength.toFixed(4);
  }

  let timeMode = night.checked ? 'night' : 'day';
  let playhead = night.checked ? 1 : 0;
  let lastTick = 0, lastLight = -Infinity, frame = 0;

  function draw(now, final = false) {
    const phase = (1 - Math.cos(Math.PI * playhead)) / 2;
    const hour = orbitAngle * (1 - 2 * phase);
    const azimuth = Math.cos(hour), elevation = Math.sin(hour);
    const altitude = elevation / peakElevation;
    const sunlight = smooth((altitude + .36) / .84);
    const moonlight = smooth((.36 - altitude) / .84);
    const moonFlux = .44 * moonlight;
    const keyX = azimuth * (moonFlux - sunlight) / (moonFlux + sunlight);
    const grazing = 1 - Math.abs(altitude);
    controls.style.setProperty('--night-fraction', phase.toFixed(5));
    placeBody(sun, horizon.x - horizon.radiusX * azimuth, horizon.y - horizon.radiusY * elevation, sunlight);
    placeBody(moon, horizon.x + horizon.radiusX * azimuth, horizon.y + horizon.radiusY * elevation, moonlight);

    if (!final && now - lastLight < lightIntervalMs) return;
    lastLight = now;
    const ambient = (1 - altitude) / 2;
    for (const { name, day, night: dark, tint } of materials) {
      const blend = name === '--wall-cap' ? smooth(ambient / .72) : ambient;
      const rgb = day.map((channel, i) => Math.round(channel + (dark[i] - channel) * blend + (tint ? tint[i] * grazing : 0)));
      map.style.setProperty(name, 'rgb(' + rgb.join(',') + ')');
    }
    // The source model is mirrored in X. Both its light pool and cast shadows follow that projection.
    const face = [185 - 108 * ambient, 188 - 100 * ambient, 185 - 85 * ambient];
    const faceColour = bias => 'rgb(' + face.map(c => Math.round(c + bias - 28 * grazing)).join(',') + ')';
    map.style.setProperty('--face-a', faceColour(-19 * keyX));
    map.style.setProperty('--face-b', faceColour(19 * keyX));
    map.style.setProperty('--cast-x', (keyX * (.72 + .54 * grazing)).toFixed(3) + 'px');
    map.style.setProperty('--cast-y', (.58 + .54 * grazing).toFixed(3) + 'px');
    map.style.setProperty('--cast-opacity', (.16 + .23 * ambient - .08 * grazing).toFixed(3));
    map.style.setProperty('--wall-stroke', (.45 + .34 * grazing).toFixed(2) + 'px');
    slabLight.setAttribute('cx', (.5 - .48 * keyX).toFixed(3));
    slabLight.setAttribute('cy', (.16 + .45 * grazing).toFixed(3));
    map.toggleAttribute('data-night-ink', ambient > .55);
    lightGround(-azimuth, elevation, grazing);
  }

  function finish() {
    cancelAnimationFrame(frame);
    frame = 0;
    playhead = timeMode === 'night' ? 1 : 0;
    controls.dataset.timeMode = timeMode;
    controls.removeAttribute('data-orbiting');
    draw(performance.now(), true);
  }

  function tick(now) {
    const step = Math.max(0, now - lastTick) / fullTurnMs;
    lastTick = now;
    playhead = timeMode === 'night' ? Math.min(1, playhead + step) : Math.max(0, playhead - step);
    if (playhead === (timeMode === 'night' ? 1 : 0)) return finish();
    draw(now);
    frame = requestAnimationFrame(tick);
  }

  controls.addEventListener('change', () => {
    const next = night.checked ? 'night' : 'day';
    if (next === timeMode) return;
    timeMode = next;
    cancelAnimationFrame(frame);
    if (!map.contains(controls) || matchMedia(motion.media).matches) return finish();
    controls.dataset.timeMode = next;
    controls.setAttribute('data-orbiting', '');
    lastTick = performance.now();
    frame = requestAnimationFrame(tick);
  });
  motion.addEventListener?.('change', event => { if (event.matches && frame) finish(); });
  map.addEventListener('close', () => { if (!map.open && frame) finish(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden && frame) finish(); });
  finish();
})();
