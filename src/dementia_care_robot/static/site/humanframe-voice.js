// Robot mode uses Core for recording, transcription and speaker playback.
(() => {
  const talk = document.getElementById('talkButton');
  if (talk?.dataset.humanframe !== '1') return;
  const form = document.getElementById('messageForm'), input = document.getElementById('messageInput');
  const chat = document.getElementById('chat'), status = document.getElementById('voiceStatus');
  const robotMic = document.getElementById('robotMicButton');
  if (robotMic) robotMic.hidden = true; // One clearly labelled SDK microphone button.
  talk.textContent = 'Tap to speak';
  talk.disabled = talk.dataset.serverTranscription !== 'true';
  status.textContent = talk.disabled ? 'Voice is unavailable. You can type a message.' : 'You can also type a message.';
  let busy = false;
  function add(role, text) {
    chat.querySelector('.chat-empty')?.remove();
    const turn = document.createElement('div'); turn.className = `turn ${role}`; turn.textContent = text;
    chat.append(turn); chat.scrollTop = chat.scrollHeight;
  }
  async function send(path, payload, message) {
    if (busy) return;
    busy = true; const wasDisabled = talk.disabled;
    talk.disabled = true; form.querySelector('button').disabled = true;
    if (message) add('user', message);
    status.textContent = message ? 'Thinking…' : 'Listening…';
    try {
      const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
      const data = await response.json();
      if (!response.ok) throw Error(data.error || 'Core request failed');
      if (data.transcript) add('user', data.transcript);
      add('assistant', data.reply);
      status.textContent = data.speech?.error ? 'FRED’s reply is shown below. Sound is unavailable.' : '';
    } catch (error) { status.textContent = 'FRED could not respond right now. Please try again.'; }
    finally { busy = false; talk.disabled = wasDisabled; form.querySelector('button').disabled = false; }
  }
  talk.onclick = () => send('/api/humanframe/voice', {duration: 3});
  form.onsubmit = event => {
    event.preventDefault(); const message = input.value.trim();
    if (message && !busy) { input.value = ''; send('/api/conversation', {message}, message); }
  };
  const watcher = setInterval(async () => {
    try {
      const response = await fetch('/api/robot-state'); const data = await response.json();
      if (data.audio_error) status.textContent = 'Sound is unavailable.';
    } catch (_) {}
  }, 1000);
  addEventListener('pagehide', () => clearInterval(watcher));
})();
