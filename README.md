# Dementia Care Robot

An early, safety-first software foundation for an assistive robot supporting people living with dementia and their caregivers.

This repository now provides a working, hardware-neutral Python prototype for:

- caregiver- or patient-scheduled reminders with SQLite persistence;
- a familiar-photo display;
- guarded, history-aware conversation with a local fallback or optional remote LLM;
- simple wellbeing check-ins;
- caregiver escalation based on explicit safety rules;
- auditable interaction records with minimal personal data;
- replaceable speech, sensor, and notification adapters.

It is **not a medical device or emergency service**. It must not diagnose, recommend medication changes, restrain a person, impersonate a human, or replace professional care. Production use requires clinical, accessibility, privacy, security, and regulatory review.

## Caregiver setup and Raspberry Pi deployment

Open `/caregiver` to schedule reminders, upload familiar media, and configure contacts. The Pi service enables caregiver authentication with `ROBOT_CAREGIVER_AUTH_ENABLED=1`. Local development remains in prototype mode unless that setting is enabled. Complete caregiver onboarding before adding private information.

Personal profile text, conversations, contact destinations, reminder messages, photos, and voice notes are encrypted at rest using a device key stored at `data/.device-key` with owner-only permissions. Back up that key separately: encrypted data cannot be recovered without it. For production, also enable Raspberry Pi OS full-disk encryption, HTTPS, firewalling, automatic security updates, and physical protection of the SD card.

For SMS alerts, configure the three required `ROBOT_TWILIO_*` settings shown in `.env.example`. Push contacts accept an HTTPS endpoint receiving `{title, message}` JSON. Provider acceptance, retries, and failures appear on the caregiver dashboard. To receive carrier delivery status, expose the callback over HTTPS and configure the optional callback URL and a long random callback token. Neither channel is an emergency service.

## Quick start

The Human Frame Robotics website opens at `http://localhost:8080/`.
The saved `HumanFrameRoboticsWebsite` is integrated as the main brand site.
The FRED product website is retained at `/fred`, linked from the main navigation
and a dedicated feature section. Both sites link to the companion and caregiver
spaces, with matching responsive styling. Public assets ship inside the Python
package under `static/site`; no separate frontend server is needed.

Choose **Open your robot** to enter FRED at `/app`; caregiver tools remain at
`/caregiver`. Customer login is not implemented yet: preview access goes
directly into this server's robot app. Future customer accounts will need
purchase verification and a mapping from each customer to their own device;
the existing caregiver password is not a customer account system.

The companion navigation also opens `/activities`. Its large activity choices
lead to one task at a time: favorite music, picture matching with two to four
pairs, familiar phrase completion, a four-piece family-photo puzzle, tap-to-color
art, a simple household sorting task, short everyday facts, photo conversation
prompts, and a quiet moment. Every task is untimed and can be left at any point.
Music and photos are added in `/caregiver`; choose **Favorite music in
Activities** when uploading an audio file. Playback starts only when a track
is selected and pauses when switching activities. Activities work offline and
do not record answers or scores. The puzzle uses a caregiver-uploaded photo.

The two-screen Raspberry Pi build uses `/head` on the head LCD and `/app` on
the body touchscreen. Both are served by the same process and share one robot
state, so listening, thinking, speaking, alert expressions, camera gaze, LED
state, and RP2040 neck motion stay synchronized. See
[docs/HARDWARE.md](docs/HARDWARE.md) for wiring and
[the Pi 5 startup guide](deploy/pi5/README.md) for audio checks and dual-screen boot.
The [Compute Module 5 build record](docs/CM5_BUILD.md) tracks the new camera,
power regulators, servos, connectors, and mechanical parts.

For ROS 2 person tracking, see [ros2/README.md](ros2/README.md). The separate
`fred_hri` package provides MediaPipe perception, neck PID coordination and a
WebSocket display gateway. Open `/head?tracking=ros` to use it with the head UI.

Python 3.11+ is required. The only runtime package is `cryptography`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
dementia-care-robot demo
dementia-care-robot web --open
python -m unittest discover -s tests -v
```

Open `http://127.0.0.1:8080` if the browser does not open automatically. The dashboard lets you schedule reminders, add familiar images by URL, create a caregiver-provided Care Profile, and talk or type to FRED. Profile details such as routines, comforting interests, and usual item locations are used when relevant so FRED can give more familiar, practical answers. Data is stored under `data/`, which is ignored by Git. The console acts as the current caregiver notification hardware.

### Linux setup

On Debian, Ubuntu, or Raspberry Pi OS, install Python's virtual-environment support first:

```bash
sudo apt update
sudo apt install python3 python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
dementia-care-robot web --open
```

Desktop Linux users need a browser with microphone permission. Raspberry Pi hardware checks also use `alsa-utils`; install it with `sudo apt install alsa-utils`. USB Pico access normally requires membership in the `dialout` group. The GitHub Actions workflow runs the complete test suite on Ubuntu with Python 3.11, 3.12, and 3.13 for every push and pull request.

## Optional LLM conversation

Without configuration, conversation uses a predictable local fallback so the model works offline. To enable generated chat and voice transcription, copy the example configuration once:

```bash
cp .env.example .env
# Open .env and replace your-api-key-here with your actual API key.
dementia-care-robot web
```

The local `.env` file is loaded automatically and ignored by Git. Values already exported in the shell take priority. The model and endpoint settings in `.env.example` are optional defaults.

To test without making any paid API calls, keep the saved key and explicitly start in offline mode:

```bash
dementia-care-robot web --offline
```

### On-device AI

FRED can listen, generate replies, and speak using local models. Install [Ollama](https://ollama.com/download) separately and use a Python 3.11 virtual environment for the speech dependencies. Download the models once while connected to the internet.

```bash
python -m pip install -e '.[local-ai]'
hf download Systran/faster-whisper-base.en --local-dir data/models/whisper-base.en
python -m piper_tts.download_voices --data-dir data/models en_US-lessac-medium
```

Start Ollama with cloud features disabled. If Ollama already runs as a desktop app or service, disable cloud features in that installation and restart it instead. [Ollama cloud settings](https://docs.ollama.com/cloud/faq)

```bash
OLLAMA_NO_CLOUD=1 ollama serve
```

In another terminal, with the same Python environment active:

```bash
ollama pull llama3.2:3b
dementia-care-robot web --local-ai
```

Open `http://127.0.0.1:8080/app` and choose **Start speaking**. On the head display, open **Voice settings** and choose **Tap to speak**. Stop recording to send the clip. Local AI uses push-to-talk, with typed chat also available on the companion page. The default transcription model and voice are English.

Faster Whisper transcribes the clip, FRED applies the same safety checks and caregiver profile, Ollama generates the reply, and Piper returns WAV audio to the display. The speech models load on first use. Recorded audio is processed in memory and conversation text follows FRED’s existing history and clearing controls. Separately configured caregiver alerts may still use the network.

Set `ROBOT_LOCAL_MODEL` to another installed Ollama model. Larger models can increase response time and memory usage. Set `ROBOT_LOCAL_WHISPER_PATH` or `ROBOT_LOCAL_PIPER_PATH` to override the default model locations under the selected data directory. The Piper voice needs its adjacent `.onnx.json` file. [Faster Whisper](https://github.com/SYSTRAN/faster-whisper) · [Piper](https://github.com/OHF-Voice/piper1-gpl)

To verify an installation, disconnect internet access while keeping the browser connected to FRED, send a typed greeting, then record a short question and confirm that FRED displays the transcript and plays its reply. For the built-in companion demo, `--offline` uses canned replies and may use browser speech recognition, whose processing location depends on the browser.

## Display on a tablet

### Laptop camera and hands-free test

Start `dementia-care-robot web --offline` and open
`http://127.0.0.1:8080/test` in Chrome. No ROS, Pi or servos are needed.
Click **Start camera** and allow access: a green box marks the selected face,
grey boxes mark other faces, and a dot marks the eye center. The adjacent
head preview follows that target. Move sideways, leave the frame, and bring
another person into view to test selection and target loss. This uses browser
MediaPipe face detection, not the ROS Face Landmarker/PID pipeline, and never
sends physical neck commands. Camera video stays in the browser; initial
library/model downloads require internet access.

In the companion panel (also available directly at `/app`) and the head display,
**Hey FRED** starts automatically. Allow microphone access when prompted. If the
browser requires a click, use the start control (under **Voice settings** on the head). Say
“Hey FRED, how are you?” or “Hey FRED”, then ask your question. A short pause
submits the request; FRED speaks the reply and resumes waiting for its name.
The microphone recognizer pauses during playback to avoid hearing its own
reply. Turn hands-free off to return to typing/manual recording. Hiding the
page pauses camera and hands-free mode; wake listening resumes when you return.

This laptop mode uses browser speech recognition to recognize the wake name;
it is not a dedicated offline wake-word model. The browser may send continuous
audio to its speech provider, including before “FRED”. `--offline` disables
the configured conversation/transcription API, not the browser's recognition
service. Speech availability depends on browser, network and permissions.
Remove `--offline` to use your configured conversation model. Test one
conversation tab at a time. Production on-device wake detection is still a
separate integration, and neither camera tracking nor wake recognition
identifies or authenticates the speaker.

Developer checks: `node --test tests/test_wake_voice.cjs` and
`python -m unittest discover -s tests -v`. Camera permission, recognition
accuracy and speaker/microphone echo must also be checked interactively.

For visual testing on the same computer, `dementia-care-robot web --open` is sufficient. To serve the interface to a tablet on the same trusted Wi-Fi network:

```bash
dementia-care-robot web --host 0.0.0.0 --port 8443 \
  --certfile /path/to/trusted-certificate.pem \
  --keyfile /path/to/private-key.pem
```

Then open `https://DEVICE_IP:8443` on the tablet and allow microphone access. Modern browsers require a secure HTTPS context for microphone capture from another device. The certificate must be trusted by the tablet. This prototype does not authenticate users, so do not expose the server to the public internet or an untrusted network.

## Architecture

```text
browser / speech / buttons / sensors
          |
          v
 web app / scheduler ----> SQLiteStore
          |                    |
          v                    v
 CareCoordinator ------> SafetyPolicy
     |       |                 |
     v       v                 v
 Speaker  CaregiverNotifier  LLM adapter
```

The domain layer contains care behavior, while protocol interfaces in `ports.py` isolate vendor-specific hardware. A Raspberry Pi or robot controller can implement `Speaker`, `MediaDisplay`, and `CaregiverNotifier`; buttons and sensors can call the same coordinator and scheduler methods used by the web interface.

## Caregiver-reviewed learning

The caregiver dashboard lists recent FRED responses for review. A caregiver can rate a response as helpful, confusing, or unsafe, provide a better answer, and optionally approve one verified fact for future conversations. Approved memories are encrypted and added only when their words overlap the resident's current question. Resident statements never become trusted memories automatically.

Reviewed examples can be exported for offline evaluation of new prompts or models. The export contains decrypted conversation text and must be handled as sensitive personal data:

```bash
dementia-care-robot export-feedback --data-dir data --output private-feedback.jsonl
```

The command creates the file with owner-only permissions. Review and de-identify it before moving it off the device or using it with an external service.

For the Raspberry Pi 5 + Pico + two LCD + microphone + speakers + LED-ring build, see [docs/HARDWARE.md](docs/HARDWARE.md). Check attached devices with `dementia-care-robot hardware-check`, then start the bridge with `--pico auto`.

## Current prototype limitations

- Spoken conversation responses use the browser's installed voice. Configured SMS and push-webhook alerts still require end-to-end testing and are not an emergency service.
- Photo URLs may disclose the viewer's IP to the image host. Local upload/copy support is the next privacy milestone.
- The resident page is available without sign-in. The Pi service requires caregiver sign-in, while a manually started development server does not unless `ROBOT_CAREGIVER_AUTH_ENABLED=1` is set. Do not expose either server to a public or untrusted network.
- Reminder times use the device's local timezone at entry.
- Sensitive SQLite fields and uploaded media are encrypted, but metadata and database structure are visible. Do not treat this as a substitute for full-disk encryption.

## Suggested next milestones

1. Co-design conversation flows with people living with dementia and caregivers.
2. Choose one narrow pilot use case, such as hydration reminders.
3. Add explicit consent, identity, quiet-hours, recurring reminders, and caregiver-contact configuration.
4. Add authenticated local media upload plus encrypted persistence, retention, and deletion controls.
5. Implement GPIO adapters for a physical help button, speaker, and status light, with a fail-safe notification service.
6. Add robot-speaker text-to-speech behind the existing port, then run accessibility, failure-mode, and supervised usability testing.

See [docs/SAFETY.md](docs/SAFETY.md) before connecting sensors, language models, health records, or physical actuators.
