import { Panorama } from './panorama.js?v=dd764a163d';
import { BuildingMap } from './building-map.js?v=9c81d6c909';

const byId = id => document.getElementById(id);
const navigation = byId('navigation');
const picker = byId('picker');
const placeButton = byId('place-button');
const mapButton = byId('map-button');
const stage = byId('stage');
const errorCard = byId('error-card');
const plannedNotice = byId('planned-view');
const nightChoice = byId('map-night');
const timeControl = nightChoice.closest('.map-time');
const mapToolbar = timeControl.parentElement;
const entry = byId('entry-loading');
const entryBar = byId('entry-progress');
const entryStatus = byId('entry-status');
const entryPercent = byId('entry-percent');
const entryPhases = { download: '파노라마 받는 중', decode: '화면 준비 중' };
const IDLE_MS = 6500;
const sceneIdPattern = /^[a-z0-9][a-z0-9_-]*$/;
let scenes = [];
let aliases = new Map();
let startId;
let selected;
let pending;
let idleTimer;
let spinnerTimer;
let keyboardInput = false;
let retryAction;
let returningHome = false;

const panorama = new Panorama(stage, scene => {
  if (pending || stage.hidden || selected?.id !== scene.id || selected.timeMode !== scene.timeMode) return;
  showError("360° 화면이 중단되었습니다.", "다시 시도", () => navigate(scene.id, 'replace', true));
});
const buildingMap = new BuildingMap(byId('building-map'), scene => navigate(scene.id), () => {
  if (navigation.hidden) return;
  moveTimeControl(navigation);
  wakeControls();
  mapButton.focus({ preventScroll: true });
  // A map pin can close the dialog and select a different scene in the same turn.
  queueMicrotask(() => {
    if (buildingMap.isOpen || !selected) return;
    const interrupted = !pending && plannedNotice.hidden && errorCard.hidden && !isShowing(selected);
    if (interrupted || selected.timeMode !== currentTimeMode()) navigate(selected.id, 'replace');
  });
});

function currentTimeMode() {
  return nightChoice.checked ? 'night' : 'day';
}

function moveTimeControl(host) {
  if (timeControl.parentElement === host) return;
  timeControl.setAttribute('aria-label', host === navigation ? '파노라마 시간대' : '지도 시간대');
  host.append(timeControl);
}

function openMap(target, landing = false) {
  moveTimeControl(mapToolbar);
  buildingMap.open(scenes, target, { landing });
}

function isShowing(scene) {
  const current = panorama.current;
  return current && !current.lost && current.scene.id === scene.id && current.scene.timeMode === scene.timeMode;
}

function closePicker(restoreFocus = false) {
  if (picker.hidden) return;
  picker.hidden = true;
  picker.replaceChildren();
  placeButton.setAttribute('aria-expanded', 'false');
  if (restoreFocus) placeButton.focus({ preventScroll: true });
}

function wakeControls() {
  navigation.removeAttribute('data-idle');
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => {
    if (buildingMap.isOpen || !errorCard.hidden || !plannedNotice.hidden || pending || (keyboardInput && navigation.contains(document.activeElement))) return;
    closePicker();
    navigation.setAttribute('data-idle', '');
  }, IDLE_MS);
}

function setThumbnail(container, scene) {
  container.replaceChildren();
  if (!scene.thumbnail) return;
  const image = new Image();
  image.alt = '';
  image.decoding = 'async';
  const night = nightChoice.checked;
  image.addEventListener('error', () => {
    if (night) {
      image.addEventListener('error', () => image.remove(), { once: true });
      image.src = scene.thumbnail;
    } else image.remove();
  }, { once: true });
  image.src = night ? 'thumbs/night/' + scene.id + '.jpg' : scene.thumbnail;
  container.append(image);
}

function setSelection(scene) {
  selected = scene;
  moveTimeControl(navigation);
  byId('floor-name').textContent = scene.floor;
  byId('place-name').textContent = scene.name;
  placeButton.disabled = Boolean(scene.overview);
  placeButton.setAttribute('aria-label', scene.overview ? '현재 건물 전경' : scene.floor + ' 뷰 선택, 현재 ' + scene.name);
  setThumbnail(byId('place-image'), scene);
  navigation.hidden = !entry.hidden;
}

function openPicker() {
  const wasOpen = !picker.hidden;
  closePicker();
  wakeControls();
  if (wasOpen || !selected) return;
  picker.setAttribute('aria-label', selected.floor + ' 뷰 목록');
  for (const scene of scenes.filter(item => item.floor === selected.floor)) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'option';
    const active = selected.id === scene.id;
    if (active) button.setAttribute('aria-current', 'true');
    const thumb = document.createElement('span');
    thumb.className = 'thumb';
    thumb.setAttribute('aria-hidden', 'true');
    setThumbnail(thumb, scene);
    const label = document.createElement('span');
    label.textContent = scene.name;
    button.append(thumb, label);
    button.addEventListener('click', () => {
      closePicker(keyboardInput);
      if (!active || !errorCard.hidden || (!plannedNotice.hidden && selected.timeMode === 'night')) navigate(scene.id);
    });
    picker.append(button);
  }
  placeButton.setAttribute('aria-expanded', 'true');
  picker.hidden = false;
  if (keyboardInput) (picker.querySelector('[aria-current]') || picker.firstChild).focus();
}

function updateEntry(phase, percent = null) {
  entry.hidden = false;
  stage.inert = true;
  navigation.hidden = true;
  if (entryStatus.textContent !== entryPhases[phase]) entryStatus.textContent = entryPhases[phase];
  if (percent === null) {
    entryBar.removeAttribute('aria-valuenow');
    entryPercent.textContent = '';
  } else {
    entryBar.setAttribute('aria-valuenow', String(percent));
    entryBar.style.setProperty('--received', percent + '%');
    entryPercent.textContent = percent + '%';
  }
}

function dismissEntry() {
  entry.hidden = true;
  stage.inert = false;
  navigation.hidden = !selected;
}

function setBusy(busy) {
  clearTimeout(spinnerTimer);
  byId('spinner').hidden = true;
  stage.setAttribute('aria-busy', String(busy));
  if (busy && entry.hidden) spinnerTimer = setTimeout(() => { byId('spinner').hidden = false; }, 240);
}

function showPlanned(scene) {
  dismissEntry();
  setBusy(false);
  stage.hidden = true;
  byId('announcement').textContent = '';
  const notice = scene.timeMode === 'night' ? '야간 파노라마 준비 중' : '파노라마를 준비하고 있습니다.';
  plannedNotice.textContent = scene.floor + ' ' + scene.name + ' ' + notice;
  plannedNotice.hidden = false;
}

function showError(message, label, action) {
  byId('building-map').removeAttribute('data-preview');
  setBusy(false);
  dismissEntry();
  byId('error-message').textContent = message;
  byId('retry').textContent = label;
  retryAction = action;
  const previous = panorama.current;
  byId('return-scene').hidden = !previous || previous.lost || previous.scene.id === selected?.id;
  errorCard.hidden = false;
  wakeControls();
}

function updateAddress(id, mode, view = 'panorama') {
  const url = new URL(location.href);
  if (url.searchParams.get('scene') === id) {
    if (history.state?.tourView === view) return;
  } else if (id === null) url.searchParams.delete('scene');
  else url.searchParams.set('scene', id);
  const tourDepth = view === 'map' ? 0 : (history.state?.tourDepth ?? 0) + Number(mode === 'push');
  const state = { ...history.state, tourView: view, tourDepth };
  if (mode === 'push') history.pushState(state, '', url);
  else history.replaceState(state, '', url);
}

function showEntryMap(target) {
  pending?.abort();
  pending = null;
  closePicker();
  selected = null;
  errorCard.hidden = true;
  plannedNotice.hidden = true;
  stage.hidden = true;
  byId('announcement').textContent = '';
  setBusy(false);
  dismissEntry();
  updateAddress(target?.id ?? null, 'replace', 'map');
  openMap(target, true);
}

function returnHome() {
  if (returningHome) return;
  const steps = history.state?.tourDepth;
  if (Number.isSafeInteger(steps) && steps > 0 && steps < history.length) {
    // Return to the entry map even when the visitor has opened several panoramas.
    returningHome = true;
    history.go(-steps);
  } else {
    showEntryMap(null);
  }
}

async function navigate(id, mode = 'push', force = false) {
  pending?.abort();
  pending = null;
  if (buildingMap.isOpen) buildingMap.close();
  closePicker();
  errorCard.hidden = true;
  plannedNotice.hidden = true;
  stage.hidden = false;
  wakeControls();
  const place = scenes.find(item => item.id === id);
  if (!place) {
    showError("등록되지 않은 장소 주소입니다.", "시작 장소 지도 열기", () => showEntryMap(scenes.find(item => item.id === startId)));
    return;
  }
  const timeMode = currentTimeMode();
  const photo = timeMode === 'night' ? localJpg('panoramas/night/' + place.id + '.jpg', 'panoramas/night') : place.panorama;
  const scene = { ...place, timeMode, panorama: photo };
  updateAddress(id, mode);
  setSelection(scene);
  byId('announcement').textContent = '';
  if (scene.available === false) {
    showPlanned(scene);
    return;
  }
  if (isShowing(scene) && !force) {
    dismissEntry();
    setBusy(false);
    return;
  }
  const previous = panorama.current?.scene;
  if (previous && previous.id !== id && previous.timeMode !== timeMode) stage.hidden = true;
  const controller = new AbortController();
  pending = controller;
  const atEntry = !panorama.current;
  if (atEntry) updateEntry('download');
  const timer = setTimeout(() => controller.abort(), 35000);
  setBusy(true);
  byId('announcement').textContent = scene.name + ' 불러오는 중';
  try {
    const report = atEntry ? (phase, percent) => {
      if (pending === controller) updateEntry(phase, percent);
    } : undefined;
    const ready = await panorama.show(scene, controller.signal, report);
    if (pending === controller) {
      if (!ready) return showPlanned(scene);
      dismissEntry();
      byId('announcement').textContent = scene.floor + ', ' + scene.name;
    }
  } catch (error) {
    if (pending !== controller) return;
    const message = controller.signal.aborted ? "불러오기가 지연되었습니다. 연결을 확인해 주세요."
      : error instanceof TypeError ? "사진을 불러오지 못했습니다. 연결을 확인해 주세요." : error.message;
    byId('announcement').textContent = '';
    showError(scene.name + ' 관람을 열 수 없습니다. ' + message, "다시 시도", () => navigate(id, 'replace', true));
  } finally {
    clearTimeout(timer);
    if (pending === controller) {
      pending = null;
      setBusy(false);
      wakeControls();
    }
  }
}

function localJpg(path, folder) {
  if (typeof path !== 'string' || !path.startsWith(folder + '/') || !/\.jpe?g$/i.test(path)) {
    throw new Error('JPG 경로 오류');
  }
  const parts = path.split('/');
  if (parts.some(part => !part || part === '.' || part === '..' || part.includes('\\'))) throw new Error('경로 오류');
  return parts.map(encodeURIComponent).join('/');
}

function readCatalog(data) {
  if (!Array.isArray(data.scenes) || !data.scenes.length) throw new Error('장소 목록 오류');
  const ids = new Set();
  const entries = data.scenes.map(scene => {
    if (typeof scene.id !== 'string' || !sceneIdPattern.test(scene.id) || ids.has(scene.id)) {
      throw new Error('장소 ID 오류');
    }
    ids.add(scene.id);
    if (typeof scene.name !== 'string' || !scene.name.trim() || typeof scene.floor !== 'string' || !scene.floor.trim()) {
      throw new Error('장소 이름 또는 층 누락');
    }
    const { yaw = 0, pitch = 0, vfov = 72 } = scene;
    if (![yaw, pitch, vfov].every(Number.isFinite) || pitch < -90 || pitch > 90 || vfov < 28 || vfov > 100) {
      throw new Error('초기 시야 설정 오류');
    }
    if (scene.available === false) return { ...scene, yaw, pitch, vfov, panorama: null, thumbnail: null };
    return { ...scene, yaw, pitch, vfov, panorama: localJpg(scene.panorama, 'panoramas'),
      thumbnail: scene.thumbnail ? localJpg(scene.thumbnail, 'thumbs') : null };
  });
  const first = data.startScene ?? entries[0].id;
  if (!ids.has(first)) throw new Error('시작 장소 ID 오류');
  const previousAddresses = new Map(Object.entries(data.aliases ?? {}));
  for (const [oldId, currentId] of previousAddresses) {
    if (!sceneIdPattern.test(oldId) || ids.has(oldId) || !ids.has(currentId)) {
      throw new Error('이전 관람 주소 설정 오류');
    }
  }
  scenes = entries;
  aliases = previousAddresses;
  startId = first;
}

function followAddress(firstVisit = false) {
  const requested = new URL(location.href).searchParams.get('scene');
  const id = aliases.get(requested) ?? requested;
  if (id === null) return showEntryMap(null);
  const target = scenes.find(scene => scene.id === id);
  if (target && (firstVisit || history.state?.tourView === 'map')) return showEntryMap(target);
  return navigate(id, 'replace');
}

async function start() {
  errorCard.hidden = true;
  byId('building-map').setAttribute('data-preview', '');
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch('./scenes.json?v=c04d4d9732', { signal: controller.signal, cache: 'no-cache' });
    if (!response.ok) throw new Error('목록 다운로드 오류');
    readCatalog(await response.json());
    await buildingMap.load();
    return followAddress(true);
  } catch {
    showError("장소 목록을 읽을 수 없습니다. 연결과 scenes.json 파일을 확인해 주세요.", "다시 시도", start);
  } finally {
    clearTimeout(timer);
  }
}

placeButton.addEventListener('click', openPicker);
byId('home-button').addEventListener('click', returnHome);
timeControl.addEventListener('change', () => {
  if (timeControl.parentElement === navigation && selected) {
    navigate(selected.id, 'replace');
    return;
  }
  if (!pending) return;
  pending.abort();
  pending = null;
  setBusy(false);
});
mapButton.addEventListener('click', () => {
  closePicker();
  wakeControls();
  const visible = !stage.hidden && panorama.current && !panorama.current.lost;
  openMap(visible ? panorama.current.scene : selected);
});
byId('retry').addEventListener('click', () => retryAction?.());
byId('return-scene').addEventListener('click', () => navigate(panorama.current.scene.id, 'replace'));
window.addEventListener('popstate', () => {
  if (returningHome) {
    returningHome = false;
    showEntryMap(null);
  } else if (buildingMap.data) followAddress();
});
document.addEventListener('pointerdown', event => {
  keyboardInput = false;
  if (!navigation.contains(event.target)) closePicker();
  wakeControls();
}, { capture: true, passive: true });
for (const type of ['pointermove', 'pointerup', 'wheel']) {
  document.addEventListener(type, wakeControls, { passive: true });
}
document.addEventListener('keydown', event => {
  keyboardInput = true;
  wakeControls();
  if (event.key === 'Escape') closePicker(true);
  if (!picker.hidden && ['ArrowDown', 'ArrowUp'].includes(event.key) && picker.contains(document.activeElement)) {
    event.preventDefault();
    const options = [...picker.children];
    const index = options.indexOf(document.activeElement) + (event.key === 'ArrowDown' ? 1 : -1);
    options[(index + options.length) % options.length].focus();
  }
});
navigation.addEventListener('focusin', wakeControls);
navigation.addEventListener('focusout', event => {
  if (keyboardInput && !navigation.contains(event.relatedTarget)) {
    closePicker();
    wakeControls();
  }
});
document.addEventListener('visibilitychange', () => { if (!document.hidden) wakeControls(); });
start();
