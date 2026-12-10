'use strict';
const controls = [...document.querySelectorAll('[data-photo-command]')];
const figure = document.getElementById('session-photo');
const image = document.getElementById('session-image');
const caption = document.getElementById('session-caption');
const prompt = document.getElementById('session-prompt');
const feedback = document.getElementById('session-feedback');
let revision = -1;

function render(state) {
  if (state.revision < revision) return;
  revision = state.revision;
  figure.hidden = !state.photo;
  if (state.photo) {
    image.src = state.photo.uri;
    image.alt = state.photo.description || state.photo.title;
    caption.textContent = state.photo.title;
  } else {
    image.removeAttribute('src');
  }
  prompt.textContent = state.prompt;
  for (const control of controls) {
    control.hidden = control.dataset.photoCommand === 'start' ? state.active : !state.active;
  }
}

async function request(command) {
  try {
    const options = command ? {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({command}),
    } : {};
    const response = await fetch('/api/reminiscence', options);
    const state = await response.json();
    if (!response.ok) {
      feedback.textContent = state.error || 'Please try again.';
      return;
    }
    render(state);
    if (command && state.revision >= revision) {
      feedback.textContent = state.message || (state.sound === false && state.active ? 'You can read the prompt on screen.' : '');
    }
  } catch (error) {
    feedback.textContent = command === 'voice' ? 'Voice is unavailable. You can use the screen.' : 'FRED could not open photos. Please try again.';
  }
}

for (const control of controls) {
  control.addEventListener('click', async () => {
    const command = control.dataset.photoCommand;
    if (command === 'voice') feedback.textContent = 'Listening… Say next, repeat, or stop.';
    for (const button of controls) button.disabled = button.dataset.photoCommand !== 'stop';
    try {
      await request(command);
    } finally {
      for (const button of controls) button.disabled = false;
    }
  });
}
request();
