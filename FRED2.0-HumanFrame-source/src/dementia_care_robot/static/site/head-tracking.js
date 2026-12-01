// FRED renders gaze only. Capture and detection belong to HumanFrame Core.
const face = document.getElementById('face');
const video = document.getElementById('camera');
const canvas = document.getElementById('trackingOverlay');
const context = canvas.getContext('2d');
const preview = document.getElementById('trackingPreview');
const toggle = document.getElementById('trackingToggle');
const status = document.getElementById('trackingStatus');
let timer, stopped = false;
toggle.onclick = () => {
  preview.hidden = !preview.hidden;
  toggle.textContent = preview.hidden ? 'Show tracking' : 'Hide tracking';
  toggle.setAttribute('aria-expanded', String(!preview.hidden));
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
  // Core owns camera capture. Process one SDK snapshot at a time on the server.
  video.hidden = true;
  let request;
  async function sample() {
    if (stopped) return;
    if (document.hidden) { timer = setTimeout(sample, 1000); return; }
    try {
      request = new AbortController();
      const response = await fetch('/api/humanframe/tracking', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({preview: !preview.hidden}), signal: request.signal,
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.error || 'SDK camera capture failed');
      if (stopped) return;
      if (!Number.isFinite(data.u) || !Number.isFinite(data.v)) throw Error('Invalid gaze coordinates');
      displayGaze(data.u, data.v);
      status.textContent = data.boxes.length ? `Tracking ${data.boxes.length} face(s) via Core camera.` : 'Core camera on. No face detected.';
      if (data.image && !preview.hidden) {
        const frame = new Image();
        frame.src = data.image;
        await frame.decode();
        if (stopped) return;
        canvas.width = data.width; canvas.height = data.height;
        context.drawImage(frame, 0, 0);
        data.boxes.forEach((box, index) => {
          context.strokeStyle = index ? '#b3bdc6' : '#43ff99'; context.lineWidth = 3;
          context.strokeRect(box.x, box.y, box.width, box.height);
        });
      }
    } catch (error) {
      if (stopped) return;
      displayGaze();
      status.textContent = `Core camera tracking: ${error.message}. Retrying…`;
    }
    timer = setTimeout(sample, 1000);
  }
  addEventListener('pagehide', () => request?.abort());
  sample();
 } else {
  status.textContent = 'Camera tracking is available when FRED runs under HumanFrame Core.';
  toggle.hidden = true;
}
addEventListener('pagehide', () => { stopped = true; clearTimeout(timer); displayGaze(); });
