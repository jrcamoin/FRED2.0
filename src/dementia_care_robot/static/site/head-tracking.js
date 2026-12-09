// FRED renders gaze only. Capture and detection belong to HumanFrame Core.
const face = document.getElementById('face');
const video = document.getElementById('camera');
const videoContext = video.getContext('2d');
const canvas = document.getElementById('trackingOverlay');
const context = canvas.getContext('2d');
const preview = document.getElementById('trackingPreview');
const toggle = document.getElementById('trackingToggle');
const status = document.getElementById('trackingStatus');
let snapshot = false;
let timer, stopped = false, streamActive = false, streamController;
let streamMetrics = {fps: 0, latency: null, drops: 0}, pendingFrame = null;
let displayedFrames = 0, displayWindow = performance.now();
const delimiter = new TextEncoder().encode('\r\n\r\n');
function findBytes(haystack, needle) {
  outer: for (let i = 0; i <= haystack.length - needle.length; i++) {
    for (let j = 0; j < needle.length; j++) if (haystack[i + j] !== needle[j]) continue outer;
    return i;
  }
  return -1;
}
function appendBytes(a, b) { const c = new Uint8Array(a.length + b.length); c.set(a); c.set(b, a.length); return c; }
function consumeFrames(buffer) {
  let skipped = 0;
  while (true) {
    if (buffer[0] === 13 && buffer[1] === 10) buffer = buffer.subarray(2);
    const split = findBytes(buffer, delimiter);
    if (split < 0) break;
    const headers = new TextDecoder().decode(buffer.subarray(0, split));
    const size = Number(headers.match(/Content-Length:\s*(\d+)/i)?.[1]);
    const captured = Number(headers.match(/X-Captured-Unix-Ms:\s*(\d+)/i)?.[1]);
    if (!Number.isSafeInteger(size) || size <= 0 || size > 2_000_000) { buffer = buffer.subarray(split + 4); continue; }
    if (buffer.length < split + 4 + size) break;
    const jpeg = buffer.slice(split + 4, split + 4 + size);
    buffer = buffer.subarray(split + 4 + size);
    if (pendingFrame) skipped++;
    pendingFrame = {jpeg, captured};
  }
  streamMetrics.drops += skipped;
  return buffer;
}
async function readMjpeg(signal) {
  const response = await fetch('/api/humanframe/camera.mjpg', {signal, cache: 'no-store'});
  if (!response.ok || !response.body) throw Error('Camera stream unavailable');
  const reader = response.body.getReader(); let buffer = new Uint8Array(0);
  while (!signal.aborted) {
    const {value, done} = await reader.read();
    if (done) break;
    buffer = consumeFrames(appendBytes(buffer, value));
    if (buffer.length > 2_100_000) buffer = buffer.subarray(buffer.length - 2_000_000);
  }
}
async function renderLoop() {
  if (stopped) return;
  if (pendingFrame) {
    const frame = pendingFrame; pendingFrame = null;
    try {
      const bitmap = await createImageBitmap(new Blob([frame.jpeg], {type: 'image/jpeg'}));
      video.width = bitmap.width; video.height = bitmap.height;
      videoContext.drawImage(bitmap, 0, 0); bitmap.close();
      displayedFrames++;
      const now = performance.now(), elapsed = now - displayWindow;
      if (elapsed >= 1000) { streamMetrics.fps = Math.round(displayedFrames * 1000 / elapsed); displayedFrames = 0; displayWindow = now; }
      streamMetrics.latency = Number.isFinite(frame.captured) ? Math.max(0, Date.now() - frame.captured) : null;
    } catch (_) {}
  }
  requestAnimationFrame(renderLoop);
}
requestAnimationFrame(renderLoop);
function setPreviewStream() {
  if (preview.hidden) {
    streamController?.abort(); streamController = null; streamActive = false;
    videoContext.clearRect(0, 0, video.width, video.height);
  } else if (!snapshot && !streamActive) {
    streamActive = true;
    streamController = new AbortController();
    readMjpeg(streamController.signal).catch(() => {
      if (!preview.hidden && !stopped) { streamActive = false; setTimeout(setPreviewStream, 700); }
    });
  }
}
toggle.onclick = () => {
  preview.hidden = !preview.hidden;
  toggle.textContent = preview.hidden ? 'Show tracking' : 'Hide tracking';
  toggle.setAttribute('aria-expanded', String(!preview.hidden));
  setPreviewStream();
};
function displayGaze(u = 0, v = 0) {
  const x = Math.max(-1, Math.min(1, u * 1.8));
  const y = Math.max(-1, Math.min(1, v * 1.8));
  face.style.setProperty('--gx', `${x * 22}px`);
  face.style.setProperty('--gy', `${y * 14}px`);
  face.style.setProperty('--px', `${x * 80}%`);
  face.style.setProperty('--py', `${y * 65}%`);
}
if (face.dataset.humanframe === '1') {
  // One continuous Core MJPEG stream supplies preview frames; SDK tracking only polls
  // the lower-frequency cached YuNet result, never a JPEG for every displayed frame.
  let request;
  async function sample() {
    if (stopped) return;
    if (document.hidden) { timer = setTimeout(sample, 1000); return; }
    try {
      request = new AbortController();
      const response = await fetch('/api/humanframe/tracking', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({preview: snapshot && !preview.hidden}), signal: request.signal,
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.error || 'SDK camera capture failed');
      if (stopped) return;
      if (!Number.isFinite(data.u) || !Number.isFinite(data.v)) throw Error('Invalid gaze coordinates');
      snapshot = data.mode === 'snapshot';
      if (snapshot && streamActive) {
        streamController?.abort();
        streamActive = false;
      }
      if (snapshot && data.image && !preview.hidden) {
        const image = new Image();
        image.onload = () => {
          if (stopped || preview.hidden) return;
          video.width = image.naturalWidth;
          video.height = image.naturalHeight;
          videoContext.drawImage(image, 0, 0);
        };
        image.src = data.image;
      }
      if (data.neck_controls_gaze) displayGaze();
      else displayGaze(data.u, data.v);
      const m = data.metrics || {};
      const display = `${streamMetrics.fps} displayed fps · ${streamMetrics.latency ?? '—'} ms frame age`;
      status.textContent = `${data.neck_controls_gaze ? 'Neck controls gaze · ' : ''}${data.boxes.length ? `Tracking ${data.boxes.length} face(s)` : 'No face detected'} · ${Math.round(m.capture_fps || 0)} capture fps · ${Math.round(m.detection_fps || 0)} YuNet fps · ${display}`;
      canvas.width = data.width; canvas.height = data.height;
      context.clearRect(0, 0, canvas.width, canvas.height);
      data.boxes.forEach((box, index) => {
        context.strokeStyle = index ? '#b3bdc6' : '#43ff99'; context.lineWidth = 3;
        context.strokeRect(box.x, box.y, box.width, box.height);
      });
    } catch (error) {
      if (stopped) return;
      displayGaze();
      status.textContent = `Core camera tracking: ${error.message}. Retrying…`;
    }
    timer = setTimeout(sample, 150);
  }
  addEventListener('pagehide', () => { request?.abort(); streamController?.abort(); });
  sample();
 } else {
  status.textContent = 'Camera tracking is available when FRED runs under HumanFrame Core.';
  toggle.hidden = true;
}
addEventListener('pagehide', () => { stopped = true; clearTimeout(timer); displayGaze(); });
