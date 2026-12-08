// Robot voice uses SDK-backed app routes exclusively; no browser speech APIs.
(() => {
  const diagnostics = document.getElementById('face').dataset.diagnostics === '1';
  const button = document.getElementById('headRecord');
  const test = document.getElementById('speakerTest');
  const status = document.getElementById('wakeStatus');
  const reply = document.getElementById('wakeReply');
  document.getElementById('wakeToggle').hidden = true;
  document.getElementById('fredVoiceSettings').textContent = 'Recording, transcription and speaker output are managed by HumanFrame Core.';
  status.textContent = '';
  button.hidden = false;
  test.hidden = !diagnostics;
  let busy = false;
  async function request(path, payload) {
    if (busy) return;
    busy = true; button.disabled = test.disabled = true;
    status.textContent = path.endsWith('/voice') ? 'Listening…' : 'Testing the robot speaker…';
    try {
      const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
      const data = await response.json();
      if (!response.ok) throw Error(data.error || 'Core request failed');
      if (data.reply) reply.textContent = data.reply;
      if (data.speech?.error) throw Error(`Core speaker: ${data.speech.error}`);
      status.textContent = !diagnostics ? '' : data.speech?.simulated ? 'Core speaker is simulated; no physical sound.'
        : data.transcript ? `Heard: ${data.transcript}. Reply sent to the robot speaker.` : 'Test sent to the robot speaker.';
    } catch (error) { status.textContent = diagnostics ? error.message : 'FRED could not speak right now. Please try again.'; }
    finally { busy = false; button.disabled = test.disabled = false; }
  }
  button.onclick = () => request('/api/humanframe/voice', {duration: 3});
  test.onclick = () => request('/api/humanframe/speaker-test', {});
  if (!diagnostics) return;
  const watcher = setInterval(async () => {
    try {
      const response = await fetch('/api/robot-state'); const data = await response.json();
      if (data.audio_error) status.textContent = `Core speaker: ${data.audio_error}`;
    } catch (_) {}
  }, 1000);
  addEventListener('pagehide', () => clearInterval(watcher));
})();
