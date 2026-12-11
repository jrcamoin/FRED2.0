"""Dependency-free resident and caregiver web interfaces for the local device."""

import base64, html, json, mimetypes, os, shutil, socket, ssl, subprocess, threading, time, uuid, webbrowser
from datetime import UTC, datetime
from email.parser import BytesParser
from email.policy import default
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from ipaddress import ip_address
from urllib.parse import parse_qs, quote, urlparse

from .api_errors import RemoteServiceError
from .adapters import ConsoleSpeaker
from .conversation import ConversationService, OfflineCompanion, OpenAICompatibleModel
from .coordinator import CareCoordinator
from .hardware import PicoBridge
from .humanframe_integration import HumanFrameIntegration, HumanFrameModel
from .config import offline_mode
from .models import Assessment, CareProfile, CaregiverContact, FamiliarMedia, Reminder, ReminderStatus, ResponseFeedback, RiskLevel
from .neck_tracking import NeckTracking, configured_directions
from .notifications import DeliveryNotifier
from .reminiscence import PhotoSession
from .scheduler import ReminderScheduler
from .security import DeviceSecrets
from .speech import OpenAITranscriber, SpeechNotConfigured
from .storage import SQLiteStore
from .website import landing_page, fred_page, public_asset

CSS="""*{box-sizing:border-box}body{margin:0;background:#f1f5f7;color:#193247;font:17px/1.5 system-ui,sans-serif}header{background:#16344d;color:white;padding:18px 5vw;display:flex;justify-content:space-between;align-items:center}header a{color:white}main{max-width:1100px;margin:24px auto;padding:0 18px}.grid{display:grid;grid-template-columns:2fr 1fr;gap:20px}.card{background:white;border:1px solid #d8e2e7;border-radius:18px;padding:22px;margin-bottom:20px;box-shadow:0 4px 18px #16344d0d}h1,h2,h3{margin-top:0}button,.button{border:0;border-radius:12px;background:#14766e;color:white;font-weight:750;padding:13px 18px;min-height:48px;cursor:pointer;text-decoration:none;display:inline-block}button.danger{background:#a3342c}input,select,textarea{width:100%;padding:11px;border:1px solid #aebec8;border-radius:9px;font:inherit;margin:5px 0 12px}label{font-weight:700}.muted{color:#607484;font-size:.88rem}.notice{background:#fff3ca;border-left:5px solid #dfaa2b;padding:12px;margin-bottom:18px}.status{display:inline-block;border-radius:99px;background:#e6f4f1;padding:4px 10px}.reminder{border-top:1px solid #dce5e9;padding:14px 0}.gallery{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.gallery img{width:100%;height:150px;object-fit:cover;border-radius:10px}.chat{height:300px;overflow:auto;background:#f7fafb;padding:12px;border-radius:12px}.turn{margin:8px;padding:10px;background:#e7f1f6;border-radius:10px}.turn.user{background:#173a56;color:white;margin-left:20%}.talk{font-size:1.15rem;width:100%;background:#bd443b}.actions{display:flex;gap:10px;flex-wrap:wrap}.metric{font-size:2rem;font-weight:800}.steps{display:flex;gap:8px;margin-bottom:18px}.steps span{background:#e4ecef;padding:6px 11px;border-radius:99px}.steps .active{background:#14766e;color:white}@media(max-width:760px){.grid{grid-template-columns:1fr}.gallery{grid-template-columns:repeat(2,1fr)}header{align-items:flex-start;gap:10px}.actions{flex-direction:column}}"""

def caregiver_auth_enabled():
    """Require caregiver sign-in on deployed devices."""
    return os.environ.get("ROBOT_CAREGIVER_AUTH_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}

def _layout(title, body, caregiver=False, activities=False):
    links = '<a href="/">Human Frame Robotics ↗</a><a href="/fred">Meet FRED</a>'
    links += f'<a href="/app" {"aria-current=page" if not caregiver and not activities else ""}>Companion</a>'
    links += f'<a href="/activities" {"aria-current=page" if activities else ""}>Activities</a>'
    links += f'<a href="/caregiver" {"aria-current=page" if caregiver else ""}>Caregiver</a>'
    mode = "Caregiver workspace" if caregiver else "Activities with FRED" if activities else "Your companion space"
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#263f36"><title>{html.escape(title)} · Human Frame Robotics</title><style>{CSS}</style><link rel="stylesheet" href="/static/site/app.css"></head><body class="{'caregiver' if caregiver else 'resident'}"><a class="skip-link" href="#main">Skip to content</a><header><a class="app-brand" href="/app"><span class="fred-icon" aria-hidden="true">••</span><span>FRED<small>by Human Frame Robotics</small></span></a><nav class="actions" aria-label="App navigation">{links}</nav></header><main id="main"><div class="workspace-label"><span>{mode}</span><span>Local prototype</span></div>{body}</main><footer class="app-footer"><span>Human Frame Robotics · Thoughtfully connected.</span><a href="/fred">About FRED</a></footer></body></html>'''.encode()

class RobotApplication:
    def __init__(self,data_dir:Path,pico_device=None, *, pico_gpio_uart=False):
        data_dir.mkdir(parents=True,exist_ok=True); self.data_dir=data_dir; self.media_dir=data_dir/"media"; self.media_dir.mkdir(exist_ok=True)
        self.secrets=DeviceSecrets(data_dir); self.store=SQLiteStore(data_dir/"robot.db",self.secrets)
        self.humanframe = HumanFrameIntegration() if os.environ.get("ROBOT_HUMANFRAME_MODE") == "1" else None
        self.notifier = DeliveryNotifier(self.store)
        self.scheduler = ReminderScheduler(self.store, CareCoordinator(self.humanframe or ConsoleSpeaker(), self.notifier))
        if self.humanframe:
            model = OfflineCompanion() if offline_mode() else HumanFrameModel(self.humanframe)
            self.transcriber = self.humanframe
            if offline_mode():
                try:
                    status = self.humanframe.status()
                    offline_speech = (status.get("capabilities", {}).get("transcription_local_only") is True
                                      and status.get("llm", {}).get("transcription_mode") in ("local", "hybrid"))
                except Exception:
                    offline_speech = False
                if not offline_speech:
                    self.transcriber = None
        else:
            model = OpenAICompatibleModel.from_environment() or OfflineCompanion()
            self.transcriber = OpenAITranscriber.from_environment()
        self.generated_responses = not isinstance(model, OfflineCompanion)
        self.response_mode = "online" if self.generated_responses else "offline"
        self.conversation = ConversationService(self.store, model, self.notifier)
        self.server_transcription = self.transcriber is not None
        self._voice_lock = threading.Lock()
        self.photo_session = PhotoSession(lambda: (
            item for item in self.store.list_media() if item.kind == "image"
        ))
        self._speech_stop = threading.Event()
        self._speech_generation = 0
        self.started_at=datetime.now(UTC); self.pico=PicoBridge(pico_device,self._hardware_event,gpio_uart=pico_gpio_uart) if pico_device else None
        self._state_lock=threading.Lock(); self._state={"state":"idle","emotion":"calm","sequence":0,"speech":"","pan":0.0,"tilt":0.0}
        if self.pico:self.pico.start()
        directions = configured_directions()
        self.neck_tracking = NeckTracking(self.humanframe, self.pico, directions) if (
            self.humanframe is not None and self.pico is not None and directions
        ) else None
        if self.neck_tracking:
            self.neck_tracking.thread.start()
        self.store.record_health("boot","ok")
    def _hardware_event(self,switch,action):
        if switch=="help" and action=="press": self.notifier.notify(Assessment(RiskLevel.URGENT,"The physical help switch was pressed.","I am alerting your configured support person.")); self.set_status("alert")
        if switch=="action" and action=="press":
            delivered=[r for r in self.store.list_reminders(True) if r.status==ReminderStatus.DELIVERED]
            if delivered:self.store.acknowledge_reminder(delivered[-1].reminder_id,ReminderStatus.ACKNOWLEDGED,datetime.now(UTC)); self.set_status("idle")
    def set_status(self,state,speech=""):
        emotions={"idle":"calm","listening":"attentive","thinking":"curious","speaking":"happy","happy":"happy","sad":"sad","alert":"concerned","off":"asleep"}
        with self._state_lock:
            self._state.update(state=state,emotion=emotions.get(state,"calm"),speech=speech)
            self._state["sequence"]+=1
        if self.pico:self.pico.set_led(state)
    def speak_reply(self, text):
        if self.humanframe is None:
            return {"backend": "browser"}
        self._speech_generation += 1
        generation = self._speech_generation
        try:
            status = self.humanframe.say(text)
            if status.get("error"):
                raise RuntimeError(status["error"])
        except Exception as error:
            self.set_status("idle")
            with self._state_lock:
                self._state["audio_error"] = str(error)
            return {"backend": "humanframe", "accepted": False, "error": str(error)}
        with self._state_lock:
            self._state["audio_error"] = None
        def monitor():
            while not self._speech_stop.wait(.25) and generation == self._speech_generation:
                try:
                    current = self.humanframe.audio_status()
                    if current.get("playing"):
                        continue
                    with self._state_lock:
                        self._state["audio_error"] = current.get("error")
                    self.set_status("idle")
                    return
                except Exception as error:
                    with self._state_lock:
                        self._state["audio_error"] = str(error)
                    self.set_status("idle")
                    return
        threading.Thread(target=monitor, daemon=True).start()
        return {"backend": "humanframe", "accepted": True, "simulated": bool(status.get("simulated"))}

    def photo_prompt(self, text):
        if not self.humanframe:
            return False
        self.set_status("speaking", text)
        speech = self.speak_reply(text)
        return bool(speech.get("accepted"))

    def photo_voice_command(self):
        current = self.photo_session.state()
        if not current["active"] or not self.humanframe:
            raise SpeechNotConfigured("Voice controls are unavailable.")
        if not self._voice_lock.acquire(blocking=False):
            raise SpeechNotConfigured("FRED is already listening.")
        try:
            if self.humanframe.audio_status().get("playing"):
                raise SpeechNotConfigured("Wait for FRED to finish speaking.")
            self.set_status("listening")
            audio = self.humanframe.record_wav(3)
            text = self.humanframe.transcribe_local(audio)
        finally:
            if self.robot_state()["state"] == "listening":
                self.set_status("idle")
            self._voice_lock.release()
        command = self.photo_session.voice_command(text)
        if command is None:
            return {**self.photo_session.state(), "message": 'Try saying “next,” “repeat,” or “stop.”'}
        return self.photo_session.command(command, current["revision"], self.photo_prompt)

    def close(self):
        self._speech_stop.set()
        if self.neck_tracking:
            self.neck_tracking.close()
        if self.pico:
            self.pico.close()

    def robot_state(self):
        with self._state_lock:return dict(self._state)
    @property
    def neck_owns_gaze(self):
        return bool(self.neck_tracking and self.pico.tracking_ready and self.neck_tracking.has_target)

    def move_neck(self,pan,tilt,speed=90):
        if self.neck_tracking and self.pico.tracking_ready:
            raise ValueError("Automatic tracking currently controls the neck")
        pan=max(-60.0,min(60.0,float(pan)));tilt=max(-25.0,min(25.0,float(tilt)))
        with self._state_lock:self._state.update(pan=pan,tilt=tilt)
        if self.pico:self.pico.move_neck(pan,tilt,speed)
    def voice_turn(self,audio,content_type):
        if not self.transcriber:raise SpeechNotConfigured("Voice transcription is unavailable in offline mode. Configure the selected transcription provider.")
        self.set_status("thinking")
        try:
            transcript=self.transcriber.transcribe(audio,content_type); reply,risk=self.conversation.respond(transcript); self.set_status("alert" if risk is RiskLevel.URGENT else "speaking",reply); return transcript,reply,risk.value
        except Exception:self.set_status("idle");raise
    def robot_voice_turn(self, duration=3):
        if self.humanframe is None:
            raise RuntimeError("HumanFrame Runtime integration is unavailable")
        if self.transcriber is None:
            raise SpeechNotConfigured("Robot transcription is disabled in offline mode. Enable Core transcription and restart FRED.")
        if not self._voice_lock.acquire(blocking=False):
            raise RuntimeError("A robot microphone recording is already in progress")
        try:
            self.set_status("listening")
            audio = self.humanframe.record_wav(duration)
            return self.voice_turn(audio, "audio/wav")
        except Exception:
            self.set_status("idle")
            raise
        finally:
            self._voice_lock.release()
    def health(self):
        disk=shutil.disk_usage(self.data_dir); network=False
        if not offline_mode():
            try:
                with socket.create_connection(("1.1.1.1",53),timeout=.4):network=True
            except OSError:pass
        power="connected"
        supplies=Path("/sys/class/power_supply")
        if supplies.exists():
            online=list(supplies.glob("*/online"))
            if online:
                try:power="connected" if any(p.read_text().strip()=="1" for p in online) else "battery"
                except OSError:power="unknown"
        if shutil.which("vcgencmd"):
            try:
                throttled=subprocess.run(["vcgencmd","get_throttled"],capture_output=True,text=True,timeout=2).stdout.strip()
                if throttled not in {"throttled=0x0",""}: power="undervoltage/throttling detected"
            except (OSError,subprocess.SubprocessError): pass
        self.store.record_health("heartbeat","ok")
        pico_status=(f"connected ({self.pico.resolved_device})" if self.pico and self.pico.connected else f"reconnecting ({self.pico.last_error or 'searching'})" if self.pico else "not configured")
        return {"power":power,"network":"local only" if offline_mode() else "online" if network else "offline","pico":pico_status,"disk_free_gb":round(disk.free/1024**3,1),"uptime":str(datetime.now(UTC)-self.started_at).split('.')[0],"last_check_in":self.store.last_health("check_in")}

def _page(app,notice=""):
    """Render the resident-facing conversation, reminder, and photo screen."""
    media=app.store.list_media(); turns=app.store.conversation(); all_r=app.store.list_reminders(True); delivered=[r for r in all_r if r.status==ReminderStatus.DELIVERED]
    current=delivered[-1] if delivered else None
    voice_note=(f'<audio controls autoplay src="{html.escape(current.voice_note_uri)}"></audio>' if current and current.voice_note_uri else '')
    reminder=(f'<div class="card"><h2>{html.escape(current.message)}</h2>{voice_note}<div class="actions"><form method="post" action="/reminder/{current.reminder_id}/ack"><button>I’ve done this</button></form><form method="post" action="/reminder/{current.reminder_id}/help"><button class="danger">I need help</button></form></div></div>' if current else '')
    gallery=''.join(f'<figure><img src="{html.escape(m.uri)}" alt="{html.escape(m.description or m.title)}"><figcaption>{html.escape(m.title)}</figcaption></figure>' for m in media if m.kind=="image") or '<div class="empty-state"><span aria-hidden="true">♡</span><h3>A place for familiar faces</h3><p>Your caregiver can add photos of the people and moments you love.</p></div>'
    chat=''.join(f'<div class="turn {t.role}"><b>{"You" if t.role=="user" else "FRED"}</b><br>{html.escape(t.content)}</div>' for t in turns) or '<div class="chat-empty"><p>It’s good to spend time with you.</p><span>Tell me about your day, or ask me something.</span></div>'
    notice_html=f'<div class=notice>{html.escape(notice)}</div>' if notice else ''
    voice_hint='You can also type below.' if app.server_transcription else 'Press Start speaking, or type a message below.'
    robot_mic_button = ('<button type="button" id="robotMicButton">Use robot microphone (3 seconds)</button>'
                        if app.humanframe is not None and app.server_transcription else '')
    body=f'{notice_html}{reminder}<div class="grid"><section class="card"><div class="companion-heading"><span class="fred-icon" aria-hidden="true">••</span><div><p class="eyebrow">A moment together</p><h1>Hello. I’m FRED,<br>your robot helper.</h1></div></div><button class="talk" id="talkButton" data-humanframe="{int(app.humanframe is not None)}" data-server-transcription="{str(app.server_transcription).lower()}">Start speaking</button><p id="voiceStatus" class="muted" role="status">{voice_hint}</p>{robot_mic_button}<p id="robotMicStatus" class="muted" role="status"></p><div class="chat" id="chat" role="log" aria-label="Conversation with FRED" aria-live="polite">{chat}</div><form id="messageForm"><label class="sr-only" for="messageInput">Your message to FRED</label><input id="messageInput" required maxlength="2000" placeholder="Ask FRED something"><button>Send message →</button></form><form class="clear-form" method="post" action="/conversation/clear" onsubmit="return confirm(\'Clear this conversation from FRED?\')"><button class="danger">Clear conversation</button></form></section><aside><section class="card"><h2>Familiar photos</h2><div class="gallery">{gallery}</div></section><section class="card"><h2>Need a person?</h2><p>Press the physical HELP button on FRED.</p></section></aside></div><script>{"" if app.humanframe else _resident_js()}</script>'
    body += '<script src="/static/site/humanframe-voice.js" defer></script><script src="/static/site/wake-voice.js" defer></script><p><a class="button" href="/activities">Play and learn together →</a></p><p><a href="/test">Camera and hands-free laptop test</a></p>'
    if app.humanframe:
        body = body.replace('<script src="/static/site/wake-voice.js" defer></script>', '')
    return _layout("FRED",body)

def _activities_page(app):
    """Offer optional, low-pressure activities without recording answers."""
    photos = [m for m in app.store.list_media() if m.kind == "image"]
    music = [m for m in app.store.list_media() if m.kind == "music"]
    photo_cards = ''.join(
        f'<figure><img src="{html.escape(m.uri, quote=True)}" alt="{html.escape(m.description or m.title, quote=True)}"><figcaption>{html.escape(m.title)}</figcaption><button type="button" class="photo-prompt">Talk about this photo</button><p class="photo-question" role="status" hidden></p></figure>'
        for m in photos
    ) or '<p class="muted">No familiar photos yet. A caregiver can add some in the caregiver space.</p>'
    music_tracks = ''.join(
        f'<button type="button" class="music-track" data-src="{html.escape(m.uri, quote=True)}" data-title="{html.escape(m.title, quote=True)}">{html.escape(m.title)}</button>'
        for m in music
    ) or '<p class="muted">No music has been added yet. A caregiver can upload a favorite song or recording in the caregiver space.</p>'
    body = f'''<div class="activities-heading"><p class="eyebrow">A little time together</p><h1>Play, discover, and remember</h1><p>Choose what feels enjoyable today. There is no timer or score, and you can stop at any time.</p></div>
    <div id="activity-chooser"><h2>What sounds good today?</h2><div class="activity-choices" role="group" aria-label="Choose an activity"><button type="button" data-activity="music">♫ Favorite music</button><button type="button" data-activity="pairs">◈ Find a pair</button><button type="button" data-activity="phrases">✎ Finish a phrase</button><button type="button" data-activity="puzzle">▦ Photo puzzle</button><button type="button" data-activity="color">✿ Color a picture</button><button type="button" data-activity="sort">▣ Help FRED sort</button><button type="button" data-activity="learn">☼ Explore and learn</button><button type="button" data-activity="photos">♡ Familiar photos</button><button type="button" data-activity="pause">○ Quiet moment</button></div></div>
    <button type="button" id="activities-back" hidden>← All activities</button>
    <section class="card activity-panel" id="music-panel" aria-labelledby="music-title" hidden><h2 id="music-title">Favorite music</h2><p>Choose a familiar song or recording. Listen, sing along, or simply enjoy it together.</p><div class="music-list" aria-label="Favorite music">{music_tracks}</div><p id="music-now-playing" role="status" aria-live="polite">Choose a track to begin.</p><audio id="music-player" controls preload="none" aria-label="Favorite music player"></audio><button type="button" id="music-introduce" hidden>Hear FRED introduce this song</button><p class="muted">Does this song bring a place, person, or moment to mind? It is fine just to listen.</p></section>
    <section class="card activity-panel" id="activity-panel" aria-labelledby="activity-title" hidden><h2 id="activity-title">Find a pair</h2><p id="activity-instructions">Tap two cards to find pictures that match.</p><div id="activity-content"></div><p id="activity-feedback" role="status" aria-live="polite"></p><button type="button" id="activity-next">New round</button></section>
    <section class="card activity-panel" id="familiar-photos" hidden><h2>Familiar photos</h2><p><a class="button" href="/reminiscence">Start a photo session</a></p><div class="gallery">{photo_cards}</div><p class="muted">It is okay if a memory does not come to mind. You can simply enjoy the photo.</p></section>
    <div id="puzzle-photos" hidden>{''.join(f'<img src="{html.escape(m.uri, quote=True)}" alt="{html.escape(m.description or m.title, quote=True)}">' for m in photos)}</div>
    <p><a href="/app">← Back to FRED</a></p><script src="/static/site/activities.js" defer></script>'''
    return _layout("Activities", body, activities=True)

def _reminiscence_page():
    return _layout("Photo session", '''
    <section class="card photo-session">
      <h1>Look at photos together</h1>
      <figure id="session-photo" hidden>
        <img id="session-image" alt="">
        <figcaption id="session-caption"></figcaption>
      </figure>
      <p id="session-prompt" role="status"></p>
      <p id="session-feedback" role="status"></p>
      <div class="actions">
        <button type="button" data-photo-command="start">Start</button>
        <button type="button" data-photo-command="voice" hidden>Tap to speak</button>
        <button type="button" data-photo-command="next" hidden>Next photo</button>
        <button type="button" data-photo-command="repeat" hidden>Repeat prompt</button>
        <button type="button" data-photo-command="stop" hidden>Stop</button>
      </div>
    </section>
    <script src="/static/site/reminiscence.js" defer></script>
    ''', activities=True)


def _head_page():
    """Fullscreen expressive face for the head LCD; camera processing stays local."""
    return b'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FRED head</title><style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#102720;color:#eef8f3;font-family:system-ui,sans-serif}.face{width:100vw;height:100vh;display:grid;place-items:center;position:relative;background:radial-gradient(circle at 50% 42%,#31584b,#102720 68%)}.eyes{display:flex;gap:13vw;transform:translate(var(--gx,0),var(--gy,0));transition:transform .18s ease}.eye{width:min(25vw,220px);height:min(31vw,270px);border-radius:48%;background:#eaf8f1;position:relative;box-shadow:0 0 45px #91d5b655}.pupil{position:absolute;width:35%;height:42%;border-radius:50%;background:#17382d;left:32%;top:29%}.mouth{position:absolute;top:72%;width:18vw;height:3.5vh;border-radius:0 0 90px 90px;border-bottom:1.7vh solid #d8eee4;transition:.2s}.label{position:absolute;bottom:2vh;opacity:.55;font-size:clamp(12px,2vw,20px)}.face.listening .eye{transform:scaleY(1.08)}.face.thinking .eyes{transform:translate(var(--gx,0),var(--gy,0)) rotate(-4deg)}.face.speaking .mouth{animation:talk .32s infinite alternate;height:8vh}.face.alert{background:radial-gradient(circle at 50% 42%,#70473e,#241915 70%)}.face.alert .pupil{transform:scale(.78)}.face.idle .eye{animation:blink 6s infinite}.face.off .eye{transform:scaleY(.08)}@keyframes blink{0%,45%,49%,100%{transform:scaleY(1)}47%{transform:scaleY(.06)}}@keyframes talk{to{height:3vh;transform:scaleX(.7)}}.tracking-controls{position:absolute;top:2vh;right:2vw;z-index:3;text-align:right}.tracking-controls button{font:inherit;padding:.4em .7em;border:0;border-radius:10px;background:#eaf8f1;color:#17382d}.tracking-controls p{font-size:14px;background:#102720cc;padding:.3em;max-width:320px}.tracking-preview{position:absolute;top:10vh;right:2vw;width:min(32vw,320px);aspect-ratio:4/3;z-index:3;border:2px solid #eaf8f1;border-radius:12px;overflow:hidden;background:#102720}.tracking-preview[hidden]{display:none}.tracking-preview img,.tracking-preview canvas{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}

.face{height:100dvh;display:grid;grid-template-rows:minmax(0,1fr) auto;padding:9vh 5vw 3vh;gap:3vh}.eyes{grid-area:1/1;align-self:center;margin-bottom:8vh;gap:min(13vw,120px)}.eye{width:min(25vw,32vh,240px);height:min(32vw,40vh,300px);transition:height .35s,border-radius .35s}.pupil{transform:translate(var(--px,0%),var(--py,0%));transition:transform .11s ease-out}.pupil:after{content:"";position:absolute;top:16%;left:18%;width:25%;height:21%;border-radius:50%;background:#ffffffb8}.mouth{grid-area:1/1;position:relative;top:auto;align-self:end;margin-bottom:2vh;width:min(19vw,180px);height:5vh;border-bottom-width:1vh}.label{top:3vh;left:4vw;bottom:auto;letter-spacing:.18em;font-size:14px}.tracking-controls{top:2vh;right:4vw}.tracking-controls p{font-size:12px;margin:.35em 0;max-width:45vw}.tracking-controls button{background:transparent;color:#b8d3c6;font-size:12px}.tracking-preview{top:12vh;width:min(30vw,220px)}.head-actions{grid-area:2/1;width:min(100%,760px);text-align:center;z-index:2}.head-actions p{margin:.4em 0;font-size:clamp(13px,2vw,20px);color:#c7ded2}.head-actions p:empty{display:none}#wakeReply{max-height:12vh;overflow:auto;color:#eef8f3}.head-settings{position:absolute;bottom:2vh;right:3vw;text-align:right;z-index:4}.head-settings summary{cursor:pointer;color:#b8d3c6;font-size:13px;padding:12px}.head-buttons{display:flex;gap:8px;padding:12px;background:#102720;border:1px solid #527565;border-radius:14px}.head-buttons button{font:inherit;padding:10px;border:0;border-radius:10px;background:#eaf8f1;color:#17382d;min-height:44px}.head-settings[open]{max-height:85dvh;overflow:auto;background:#102720;border:1px solid #527565;border-radius:14px;padding:8px}.head-settings label{display:block;text-align:left;padding:8px;color:#eef8f3}.head-settings select{display:block;width:100%;max-width:280px;margin-top:5px;font:inherit;padding:8px}.head-settings #fredVoiceHint{max-width:280px;font-size:12px;text-align:left;padding:8px}.head-settings small{display:block;max-width:280px;padding:10px;background:#102720;color:#c7ded2}.face.emotion-happy{background:radial-gradient(ellipse at 50% 40%,#3e6652,#102720 72%)}.face.emotion-happy .eye{height:min(24vw,29vh,215px);border-radius:55% 55% 42% 42%;overflow:hidden}.face.emotion-happy .eye:after{content:"";position:absolute;left:-10%;bottom:-28%;width:120%;height:48%;border-radius:50%;background:#315443}.face.emotion-happy .mouth{width:min(27vw,250px);height:9vh;border:0;border-bottom:1.4vh solid #eaf8f1;border-radius:0 0 50% 50%;animation:none}.face.emotion-sad{background:radial-gradient(circle at 50% 42%,#344a59,#14212c 70%)}.face.emotion-sad .eye{height:min(22vw,27vh,190px);border-radius:48% 48% 55% 55%}.face.emotion-sad .mouth{width:min(17vw,170px);height:4vh;border:0;border-top:1.2vh solid #c8dfed;border-radius:100% 100% 0 0;animation:none}.face.emotion-sad .pupil{background:#203d4d}@media(max-height:420px){.face{padding-top:14vh}.head-actions p{font-size:12px}#wakeReply{max-height:9vh}.head-settings summary{font-size:11px}}@media(prefers-reduced-motion:reduce){.eyes,.eye,.pupil,.mouth{transition:none!important;animation:none!important}}
</style></head><body><main id="face" class="face idle" aria-label="FRED is calm"><div class="eyes"><div class="eye"><i class="pupil"></i></div><div class="eye"><i class="pupil"></i></div></div><div class="mouth"></div><div id="label" class="label">FRED</div><div class="tracking-controls"><button id="trackingToggle" type="button" aria-expanded="false" aria-controls="trackingPreview">Show tracking</button><p id="trackingStatus" role="status">Starting camera...</p></div><div id="trackingPreview" class="tracking-preview" hidden><canvas id="camera" aria-label="Live FRED camera preview"></canvas><canvas id="trackingOverlay"></canvas></div><section class="head-actions"><details class="head-settings"><summary>Voice settings</summary><div class="head-buttons"><button id="wakeToggle" type="button">Start Hey FRED</button><button id="headRecord" type="button">Tap to speak</button><button id="speakerTest" type="button" hidden>Test robot speaker</button></div><div id="fredVoiceSettings"></div><small>Robot mode uses HumanFrame for recording, transcription and speech. Tap to speak; no always-on wake-word recording.</small></details><p id="wakeStatus" role="status" aria-live="polite">Starting Hey FRED...</p><p id="wakeReply" aria-live="polite"></p></section></main><script>
const face=document.getElementById('face'),label=document.getElementById('label');let sequence=-1,lastState={state:'idle',emotion:'calm'};
function showExpression(){const emotion=lastState.emotion;face.className='face '+lastState.state+' emotion-'+emotion;face.setAttribute('aria-label','FRED is '+emotion);label.textContent=emotion==='calm'?'FRED':emotion;}
async function poll(){try{const r=await fetch('/api/robot-state',{cache:'no-store'}),s=await r.json();if(s.sequence!==sequence){const previousEmotion=lastState.emotion;sequence=s.sequence;lastState=s;showExpression();if(s.emotion!==previousEmotion)window.fredEmotionChanged?.(s.emotion);}}catch(e){}finally{setTimeout(poll,250)}}
poll();
</script><script src="/static/site/head-emotions.js" defer></script><script type="module" src="/static/site/head-tracking.js"></script><script src="/static/site/wake-voice.js" defer></script></body></html>'''.replace(
        b'<main id="face" class="face idle"',
        b'<main id="face" data-humanframe="' + (b'1' if os.environ.get('ROBOT_HUMANFRAME_MODE') == '1' else b'0') + b'" class="face idle"',
        1,
    ).replace(b'/static/site/wake-voice.js', b'/static/site/robot-voice.js' if os.environ.get('ROBOT_HUMANFRAME_MODE') == '1' else b'/static/site/wake-voice.js')

def _resident_js():
    return """const q=x=>document.getElementById(x),chat=q('chat'),form=q('messageForm'),input=q('messageInput'),status=q('voiceStatus'),talk=q('talkButton');function add(role,text){chat.querySelector('.chat-empty')?.remove();let d=document.createElement('div');d.className='turn '+role;d.textContent=text;chat.append(d);chat.scrollTop=chat.scrollHeight}function hardware(state){fetch('/api/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({state})}).catch(()=>{})}function speak(text){if('speechSynthesis'in window){let u=new SpeechSynthesisUtterance(text);window.fredApplyVoice?.(u);u.onend=()=>hardware('idle');u.onerror=()=>hardware('idle');window.speechSynthesis.speak(u)}else hardware('idle')}let sending=false;async function send(message){if(sending)return;sending=true;form.querySelector('button').disabled=true;add('user',message);status.textContent='Thinking…';try{let r=await fetch('/api/conversation',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message})}),d=await r.json();if(!r.ok)throw new Error(d.error||'The request failed.');add('assistant',d.reply);status.textContent='Ready';speak(d.reply)}catch(e){status.textContent=e.message;input.value=message;hardware('idle')}finally{sending=false;form.querySelector('button').disabled=false;input.focus()}}form.onsubmit=e=>{e.preventDefault();let t=input.value.trim();if(t&&!sending){input.value='';send(t)}};const server=talk.dataset.serverTranscription==='true',SR=window.SpeechRecognition||window.webkitSpeechRecognition;let recorder,chunks=[],stream;async function uploadRecording(blob){status.textContent='Thinking…';let bytes=new Uint8Array(await blob.arrayBuffer()),binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));try{let r=await fetch('/api/voice',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({audio:btoa(binary),content_type:blob.type||'audio/webm'})}),d=await r.json();if(!r.ok)throw new Error(d.error||'The recording could not be processed.');add('user',d.transcript);add('assistant',d.reply);status.textContent='Ready';speak(d.reply)}catch(e){status.textContent=e.message;hardware('idle')}finally{talk.disabled=false}}if(server&&navigator.mediaDevices&&window.MediaRecorder){talk.disabled=false;talk.onclick=async()=>{if(recorder&&recorder.state==='recording'){recorder.stop();talk.textContent='Start speaking';return}try{stream=await navigator.mediaDevices.getUserMedia({audio:true});chunks=[];recorder=new MediaRecorder(stream);recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};recorder.onstop=()=>{stream.getTracks().forEach(t=>t.stop());talk.disabled=true;uploadRecording(new Blob(chunks,{type:recorder.mimeType||'audio/webm'}))};recorder.start();hardware('listening');talk.textContent='Stop speaking';status.textContent='Listening…'}catch(e){status.textContent='Microphone access failed. Please type below.'}}}else if(SR){talk.disabled=false;talk.onclick=()=>{let r=new SR();r.lang=navigator.language;r.onresult=e=>{hardware('idle');input.value=e.results[0][0].transcript;status.textContent='Check what I heard, then press Send.'};r.onerror=()=>{hardware('idle');status.textContent='I could not hear that. Please type below.'};r.start();hardware('listening');status.textContent='Listening…'}}else{talk.disabled=true;status.textContent='Voice is unavailable in this browser. Please type below.'}"""

def _login(notice=""):
    return _layout("Caregiver sign in",f'<section class="card" style="max-width:480px;margin:auto"><h1>Caregiver sign in</h1>{f"<div class=notice>{html.escape(notice)}</div>" if notice else ""}<form method="post" action="/login"><label>Password<input type="password" name="password" required></label><button>Sign in</button></form></section>',True)

def _onboarding(step=1,notice=""):
    bodies={1:'<h1>Set up FRED</h1><p>This guided setup usually takes under 15 minutes.</p><form method="post" action="/onboarding"><input type="hidden" name="step" value="1"><label>Caregiver password<input type="password" minlength="10" name="password" required></label><label>Confirm password<input type="password" minlength="10" name="confirm" required></label><button>Continue</button></form>',2:'<h1>Quiet hours</h1><form method="post" action="/onboarding"><input type="hidden" name="step" value="2"><label>Quiet starts<input type="time" name="quiet_start" value="21:00"></label><label>Quiet ends<input type="time" name="quiet_end" value="07:00"></label><button>Continue</button></form>',3:'<h1>Caregiver contact</h1><form method="post" action="/onboarding"><input type="hidden" name="step" value="3"><label>Name<input name="name" required></label><label>Alert channel<select name="channel"><option value="sms">SMS via Twilio</option><option value="push">Push webhook</option></select></label><label>Phone number or webhook URL<input name="destination" required></label><button>Finish setup</button></form>'}
    return _layout("Set up FRED",f'<div class="steps"><span class="{"active" if step==1 else ""}">1 Security</span><span class="{"active" if step==2 else ""}">2 Schedule</span><span class="{"active" if step==3 else ""}">3 Contact</span></div>{f"<div class=notice>{html.escape(notice)}</div>" if notice else ""}<section class=card>{bodies[step]}</section>',True)

def _caregiver(app,notice=""):
    """Render caregiver controls for reminders, media, alerts, and feedback."""
    summary=app.store.daily_summary(); health=app.health(); reminders=app.store.list_reminders(True); deliveries=app.store.deliveries(); contacts=app.store.contacts()
    rs=''.join(f'<div class=reminder><b>{html.escape(r.message)}</b><br><span class=status>{r.status.value}</span> · {r.due_at.astimezone().strftime("%b %d, %I:%M %p")} · {r.recurrence}</div>' for r in reminders) or '<p>No reminders yet.</p>'
    ds=''.join(f'<div class=reminder><b>{d.risk.value.upper()}</b> {html.escape(d.reason)}<br>{d.status}, {d.attempts} attempt(s)</div>' for d in deliveries) or '<p>No alerts today.</p>'
    cs=', '.join(html.escape(c.name)+" ("+html.escape(c.channel)+")" for c in contacts) or 'None configured'
    feedback_parts=[]
    for pair in app.store.conversation_pairs():
        if pair["rating"]:
            review=f'<p class="status">Reviewed: {html.escape(pair["rating"])}</p>'
        else:
            review=f'''<form method="post" action="/feedback"><input type="hidden" name="turn_id" value="{pair["assistant_turn_id"]}"><label>Rating<select name="rating"><option value="helpful">Helpful</option><option value="confusing">Confusing</option><option value="unsafe">Unsafe</option></select></label><label>Better response (optional)<textarea name="correction" maxlength="2000"></textarea></label><label>Approved fact to remember (optional)<input name="memory" maxlength="500" placeholder="Example: Jo's glasses are beside the blue chair"></label><p class="muted">Only enter a memory the caregiver has verified.</p><button>Save review</button></form>'''
        feedback_parts.append(f'<div class="reminder"><b>Resident:</b> {html.escape(pair["prompt"])}<br><b>FRED:</b> {html.escape(pair["response"])}{review}</div>')
    feedback=''.join(feedback_parts) or '<p>No conversation responses to review yet.</p>'
    memories=''.join(f'<div class="reminder">{html.escape(memory.content)}<form method="post" action="/memory/{memory.memory_id}/delete"><button class="danger">Forget this</button></form></div>' for memory in app.store.approved_memories()) or '<p class="muted">No approved memories yet.</p>'
    last=health['last_check_in'].astimezone().strftime('%b %d, %I:%M %p') if health['last_check_in'] else 'No check-in yet'
    notice_html=f'<div class=notice>{html.escape(notice)}</div>' if notice else ''
    voice_note_options=''.join(f'<option value="{html.escape(m.uri)}">{html.escape(m.title)}</option>' for m in app.store.list_media() if m.kind=='audio')
    body=f'{notice_html}<div class="dashboard-heading"><div><p class="eyebrow">Care, with a personal touch</p><h1>Today at a glance</h1><p class="muted">Small details that help FRED feel more familiar.</p></div><a class="button" href="/app">Open companion ↗</a></div><nav class="dashboard-nav" aria-label="Caregiver sections"><a href="#reminders">Reminders</a><a href="#family-media">Family media</a><a href="#reviews">Response reviews</a><a href="#settings">Contacts & settings</a></nav><div class=grid><div><section class=card><div class=actions><div><div class=metric>{summary.get("acknowledged",0)}</div>Acknowledged</div><div><div class=metric>{summary.get("needs_help",0)}</div>Needed help</div><div><div class=metric>{summary.get("alerts",0)}</div>Alerts</div></div></section><section class=card id="reminders"><h2>Reminders</h2>{rs}<h3>Add reminder</h3><form method=post action=/reminders><label>Message<input name=message maxlength=200 required></label><label>Date and time<input type=datetime-local name=due_at required></label><label>Repeat<select name=recurrence><option value=none>Once</option><option value=daily>Daily</option><option value=weekly>Weekly</option></select></label><label>Family voice note (optional)<select name=voice_note_uri><option value="">None</option>{voice_note_options}</select></label><button>Schedule</button></form></section><section class=card id="reviews"><h2>Review FRED responses</h2><p class=muted>Ratings build a test set. Only caregiver-approved memories are used in later conversations.</p>{feedback}</section><section class=card><h2>Recent alert delivery</h2>{ds}</section></div><aside><section class=card><h2>Device health</h2><p>Power: <b>{health["power"]}</b><br>Network: <b>{health["network"]}</b><br>Pico: <b>{health["pico"]}</b><br>Free storage: <b>{health["disk_free_gb"]} GB</b><br>Uptime: <b>{health["uptime"]}</b><br>Last check-in: <b>{last}</b></p></section><section class=card><h2>Approved memories</h2>{memories}</section><section class=card id="family-media"><h2>Upload family media</h2><form method=post enctype=multipart/form-data action=/upload><label>Title<input name=title required maxlength=120></label><label>Description<input name=description maxlength=300></label><label>Photo or voice note<input type=file name=file accept="image/jpeg,image/png,image/webp,audio/webm,audio/mpeg,audio/wav" required></label><button>Encrypt and upload</button></form></section><section class=card id="settings"><h2>Settings</h2><p>Contacts: {cs}</p><form method=post action=/contacts><label>Name<input name=name required></label><label>Channel<select name=channel><option value=sms>SMS</option><option value=push>Push webhook</option></select></label><label>Destination<input name=destination required></label><button>Add contact</button></form><hr><form method=post action=/data/delete onsubmit="return confirm(\'Delete all personal data? This cannot be undone.\')"><button class=danger>Delete personal data</button></form></section></aside></div>'
    recorder='''<script>
const record=document.getElementById('recordVoice'), recordingStatus=document.getElementById('recordingStatus');
let mediaRecorder, chunks=[], recordingStream;
record.onclick=async()=>{
    if(mediaRecorder?.state==='recording'){record.disabled=true;record.textContent='Saving…';mediaRecorder.stop();return;}
    const title=document.getElementById('voiceTitle');
    if(!title.value.trim()){recordingStatus.textContent='Add a title before recording.';title.focus();return;}
    if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){recordingStatus.textContent='Recording is unavailable in this browser. You can upload an existing voice note below.';return;}
    record.disabled=true;
    try{
        recordingStream=await navigator.mediaDevices.getUserMedia({audio:true});
        chunks=[];mediaRecorder=new MediaRecorder(recordingStream);
        mediaRecorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
        mediaRecorder.onstop=async()=>{
            recordingStream.getTracks().forEach(track=>track.stop());
            try{
                const blob=new Blob(chunks,{type:mediaRecorder.mimeType||'audio/webm'}),data=new FormData();
                data.append('title',title.value.trim());data.append('description','Family-recorded reminder');data.append('file',blob,'voice-note.webm');
                const response=await fetch('/upload',{method:'POST',body:data});
                if(!response.ok)throw new Error('The voice note could not be saved. Please try again or upload a file.');
                location.href=response.url;
            }catch(error){recordingStatus.textContent=error.message;record.disabled=false;record.textContent='Record a family voice note';}
        };
        mediaRecorder.start();record.textContent='Stop and save';recordingStatus.textContent='Recording. Press Stop and save when you’re finished.';
    }catch(error){recordingStream?.getTracks().forEach(track=>track.stop());recordingStatus.textContent='Microphone access is unavailable. Check your browser permission or upload a voice note below.';}
    finally{record.disabled=false;}
};
</script>'''
    body=body.replace('<h2>Upload family media</h2>','<h2>Upload family media</h2><label>Voice-note title<input id="voiceTitle" maxlength="120"></label><button type="button" id="recordVoice">Record a family voice note</button><p id="recordingStatus" role="status" class="muted">Or upload an existing photo, voice note, or favorite music file below.</p>')
    body=body.replace('<label>Photo or voice note<input', '<label>Use for<select name="purpose"><option value="media">Family photo or reminder voice note</option><option value="music">Favorite music in Activities</option></select></label><p class="muted">Choose an audio file you have permission to use. Files must be under 12 MB.</p><label>Photo, voice note, or music file<input')+recorder
    return _layout("Caregiver dashboard",body,True)

def _multipart(handler,length):
    """Parse the limited multipart form format used for local media uploads."""
    raw=b"Content-Type: "+handler.headers["Content-Type"].encode()+b"\r\nMIME-Version: 1.0\r\n\r\n"+handler.rfile.read(length); msg=BytesParser(policy=default).parsebytes(raw); result={}
    for part in msg.iter_parts():
        name=part.get_param("name",header="content-disposition"); filename=part.get_filename(); data=part.get_payload(decode=True)
        result[name]=(filename,part.get_content_type(),data) if filename else data.decode(errors="replace")
    return result

_PORTAL_STYLES = {
    "/static/site/upload.css",
}


def _upload_portal(notice="", signed_in=False):
    message = f'<p role="status">{html.escape(notice)}</p>' if notice else ""
    form = (
        '<form method="post" action="/upload" enctype="multipart/form-data">'
        '<label>Title <input name="title" maxlength="120" required></label>'
        '<label>Description <input name="description" maxlength="300"></label>'
        '<label>Photo <input type="file" name="file" accept="image/jpeg,image/png,image/webp" required></label>'
        '<button>Upload photo</button></form>'
        if signed_in else
        '<form method="post" action="/login"><label>Caregiver password '
        '<input name="password" type="password" autocomplete="current-password" required></label>'
        '<button>Sign in</button></form>'
    )
    styles = "".join(f'<link rel="stylesheet" href="{path}">' for path in sorted(_PORTAL_STYLES))
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>FRED caregiver uploads</title>{styles}</head>
    <body><main><section class="card"><h1>Caregiver photo uploads</h1>{message}{form}
    </section></main></body></html>'''.encode()


# Bind an application instance to a standard-library HTTP handler class. The
# unusual one-space indentation below keeps the existing compact handler intact.
def make_handler(app, head_only=False, *, upload_host=None):
 login_lock = threading.Lock()
 login_attempts = []
 class Handler(BaseHTTPRequestHandler):
    def trusted_request(self):
        if any(header in self.headers for header in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Real-IP")):
            return False
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1:
            return False
        try:
            host = urlparse("//" + hosts[0])
            if host.username is not None or host.path or host.query or host.fragment:
                return False
            if upload_host:
                return host.hostname == upload_host
            return ip_address(self.client_address[0]).is_loopback and host.hostname in {
                "localhost", "127.0.0.1", "::1"
            }
        except ValueError:
            return False

    def auth(self):
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        name = "fred_upload_session" if upload_host else "fred_session"
        scope = "upload" if upload_host else "caregiver"
        return name in cookies and app.secrets.valid_session(cookies[name].value, scope=scope)
    def redirect(self,path,notice=""):
        self.send_response(303); self.send_header("Location",path+("?notice="+quote(notice) if notice else "")); self.end_headers()
    def send(self,body,status=200,kind="text/html; charset=utf-8",headers=None):
        self.send_response(status); self.send_header("Content-Type",kind); self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if upload_host:
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
        for key,value in (headers or {}).items():self.send_header(key,value)
        self.end_headers(); self.wfile.write(body)
    def session_cookie(self):
        if upload_host:
            token = app.secrets.issue_session(900, scope="upload")
            return f"fred_upload_session={token}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=900"
        secure="; Secure" if isinstance(self.connection,ssl.SSLSocket) else ""
        return f"fred_session={app.secrets.issue_session()}; HttpOnly; SameSite=Strict; Path=/{secure}"
    def json(self,payload,status=200):self.send(json.dumps(payload).encode(),status,"application/json")
    def form(self,limit=20000):
        length=int(self.headers.get("Content-Length","0"));
        if length>limit:raise ValueError("Request too large")
        return {k:v[0] for k,v in parse_qs(self.rfile.read(length).decode()).items()}
    def do_GET(self):
        # GET routes render the two interfaces and decrypt uploaded media only
        # when it is requested; encrypted bytes remain on disk at rest.
        if not self.trusted_request():
            self.send_error(403);return
        p=urlparse(self.path); notice=parse_qs(p.query).get("notice",[""])[0]
        if upload_host:
            if p.path in {"/", "/caregiver"}:
                message = notice if app.store.configured() else "Set up the caregiver password on FRED first."
                self.send(_upload_portal(message, self.auth()));return
            if p.path in _PORTAL_STYLES:
                self.send(public_asset(p.path), kind="text/css");return
            self.send_error(404);return
        if head_only and p.path not in {"/", "/head", "/head/", "/api/robot-state", "/api/humanframe/camera.mjpg", "/static/site/wake-voice.js", "/static/site/head-tracking.js", "/static/site/head-emotions.js", "/static/site/hri-gaze.js", "/static/site/robot-voice.js", "/health"}:
            self.send_error(404);return
        if head_only and p.path=="/":self.send(_head_page());return
        if p.path=="/health":self.json({"status":"ok","service":"fred-companion"});return
        if p.path=="/api/humanframe/status":
            if app.humanframe is None:self.json({"error":"HumanFrame SDK unavailable"},503);return
            try:self.json(app.humanframe.status());return
            except Exception:self.json({"error":"Unable to reach HumanFrame Runtime"},503);return
        if p.path=="/api/humanframe/camera.mjpg":
            if caregiver_auth_enabled() and not self.auth():
                self.send_error(403);return
            if app.humanframe is None:self.json({"error":"HumanFrame SDK unavailable"},503);return
            try: upstream=app.humanframe.camera_stream()
            except Exception:self.json({"error":"HumanFrame camera stream unavailable"},503);return
            self.send_response(200);self.send_header("Content-Type",upstream.headers.get("Content-Type","multipart/x-mixed-replace; boundary=frame"));self.send_header("Cache-Control","no-store, no-cache, must-revalidate");self.send_header("X-Accel-Buffering","no");self.send_header("Connection","close");self.end_headers()
            try:
                for chunk in upstream.iter_content(chunk_size=16384):
                    if chunk:self.wfile.write(chunk);self.wfile.flush()
            except (BrokenPipeError,ConnectionResetError):pass
            finally:upstream.close()
            return
        if p.path=="/" and os.environ.get("ROBOT_HUMANFRAME_MODE") == "1":self.send(_head_page());return
        if p.path in {"/home", "/home/"}:self.send(landing_page());return
        if p.path=="/":self.send(landing_page());return
        if p.path in {"/fred", "/fred/"}:self.send(fred_page());return
        if p.path in {"/head", "/head/"}:self.send(_head_page());return
        if p.path in {"/test", "/test/"}:self.send(public_asset('/static/site/laptop-test.html'));return
        if p.path=="/api/robot-state":self.json(app.robot_state());return
        if p.path.startswith("/static/site/"):
            asset=public_asset(p.path)
            if asset is not None:self.send(asset,kind=mimetypes.guess_type(p.path)[0] or "application/octet-stream");return
            self.send_error(404);return
        if p.path in {"/app", "/app/"}:app.scheduler.deliver_due();self.send(_page(app,notice));return
        if p.path == "/reminiscence":
            self.send(_reminiscence_page());return
        if p.path == "/api/reminiscence":
            self.json(app.photo_session.state());return
        if p.path in {"/activities", "/activities/"}:self.send(_activities_page(app));return
        if p.path=="/caregiver":
            if caregiver_auth_enabled() and not app.store.configured():self.send(_onboarding());return
            self.send(_caregiver(app,notice) if not caregiver_auth_enabled() or self.auth() else _login(notice));return
        if p.path.startswith("/local-media/"):
            path=app.media_dir/(Path(p.path).name+".enc")
            if path.is_file():
                try:self.send(app.secrets.decrypt_bytes(path.read_bytes()),kind=mimetypes.guess_type(Path(p.path).name)[0] or "application/octet-stream")
                except Exception:self.send_error(500)
                return
        self.send_error(404)
    def do_POST(self):
        if not self.trusted_request():
            self.send_error(403);return
        # Robot-local resident actions are handled before the caregiver auth gate.
        # Caregiver mutations below the gate require a session on deployed devices.
        origin=self.headers.get("Origin")
        if upload_host and origin != f"https://{self.headers['Host']}":
            self.send_error(403);return
        if origin and origin not in {f"http://{self.headers.get('Host')}",f"https://{self.headers.get('Host')}"}:
            self.send_error(403,"Cross-origin request blocked");return
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.send_error(403,"Cross-site request blocked");return
        p=urlparse(self.path).path; length=int(self.headers.get("Content-Length","0"))
        if head_only and p not in {"/api/conversation", "/api/status", "/api/neck", "/api/voice", "/api/humanframe/voice", "/api/humanframe/tracking", "/api/humanframe/speaker-test"}:
            self.send_error(404);return
        if upload_host and p not in {"/login", "/upload"}:
            self.send_error(404);return
        if p=="/api/delivery-status":
            supplied=parse_qs(urlparse(self.path).query).get("token",[""])[0]
            if not supplied or supplied!=os.environ.get("ROBOT_DELIVERY_CALLBACK_TOKEN",""):self.send_error(403);return
            try:
                f=self.form(4096); updated=app.store.update_delivery_status(f["MessageSid"],f["MessageStatus"]);self.send(b"ok" if updated else b"unknown",200,"text/plain");return
            except (KeyError,ValueError):self.send_error(400);return
        if p == "/api/reminiscence":
            try:
                if not 0 < length <= 128:
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                command = payload.get("command") if isinstance(payload, dict) else None
                if command not in ("start", "next", "repeat", "stop", "voice"):
                    raise ValueError
            except (ValueError, TypeError):
                self.json({"error": "Invalid photo session command."},400);return
            try:
                result = (app.photo_voice_command() if command == "voice"
                          else app.photo_session.command(command, speak=app.photo_prompt))
                self.json(result);return
            except SpeechNotConfigured as error:
                self.json({"error": str(error)},503);return
            except Exception:
                self.json({"error": "Voice is unavailable. You can still use the screen."},503);return
        if p=="/api/conversation":
            try:
                if not 0<length<=16384:raise ValueError("Message is too large or empty.")
                data=json.loads(self.rfile.read(length)); message=data.get("message") if isinstance(data,dict) else None
                if not isinstance(message,str) or not message.strip() or len(message)>2000:raise ValueError("Enter a valid message of 1–2000 characters.")
                app.set_status("thinking"); reply,risk=app.conversation.respond(message.strip()); app.set_status("alert" if risk is RiskLevel.URGENT else "speaking",reply); app.store.record_health("check_in","conversation"); self.json({"reply":reply,"risk":risk.value,"speech":app.speak_reply(reply)});return
            except (ValueError,json.JSONDecodeError) as e:app.set_status("idle");self.json({"error":str(e)},400);return
            except RemoteServiceError as e:app.set_status("idle");self.json({"error":str(e)},502);return
        if p=="/api/status":
            try:
                if not 0<length<=128:raise ValueError("Invalid hardware status")
                state=json.loads(self.rfile.read(length)).get("state")
                if state not in {"idle","listening"}:raise ValueError("Invalid hardware status")
                if not (app.humanframe and state == "idle" and app.robot_state()["state"] == "speaking"):
                    app.set_status(state)
                self.json({"status":app.robot_state()["state"]});return
            except (AttributeError,ValueError,json.JSONDecodeError) as e:self.json({"error":str(e)},400);return
        if p=="/api/neck":
            try:
                if not 0<length<=256:raise ValueError("Invalid neck command")
                data=json.loads(self.rfile.read(length));app.move_neck(data["pan"],data["tilt"],data.get("speed",90));self.json(app.robot_state());return
            except (KeyError,TypeError,ValueError,json.JSONDecodeError) as e:self.json({"error":str(e)},400);return
        if p=="/api/humanframe/tracking":
            try:
                if app.humanframe is None:raise RuntimeError("SDK camera tracking requires HumanFrame mode")
                if not 0 < length <= 256:raise ValueError("Invalid tracking request")
                payload=json.loads(self.rfile.read(length))
                if not isinstance(payload,dict) or type(payload.get("preview",False)) is not bool:
                    raise ValueError("Invalid tracking request")
                if payload.get("preview") and caregiver_auth_enabled() and not self.auth():
                    self.send_error(403);return
                tracking = app.humanframe.track(preview=payload.get("preview", False))
                self.json({**tracking, "neck_controls_gaze": app.neck_owns_gaze});return
            except ValueError as e:self.json({"error":str(e)},400);return
            except Exception as e:self.json({"error":str(e)},503);return
        if p=="/api/humanframe/speaker-test":
            if app.humanframe is None:self.json({"error":"SDK speaker requires HumanFrame mode"},503);return
            app.set_status("speaking", "Hello. I am FRED.")
            self.json({"speech":app.speak_reply("Hello. I am FRED.")});return
        if p=="/api/humanframe/voice":
            try:
                if length>256:raise ValueError("Request too large")
                payload=json.loads(self.rfile.read(length)) if length else {}
                if not isinstance(payload,dict):raise ValueError("Invalid recording request")
                duration=payload.get("duration",3)
                if type(duration) is not int or not 1<=duration<=10:raise ValueError("Duration must be 1-10 seconds")
                transcript,reply,risk=app.robot_voice_turn(duration)
                app.store.record_health("check_in","robot-microphone")
                self.json({"transcript":transcript,"reply":reply,"risk":risk,"speech":app.speak_reply(reply)});return
            except SpeechNotConfigured as e:self.json({"error":str(e)},503);return
            except ValueError as e:self.json({"error":str(e)},400);return
            except Exception as e:app.set_status("idle");self.json({"error":str(e)},503);return
        if p=="/api/voice":
            try:
                if length>12_000_000:raise ValueError("Recording is too large")
                data=json.loads(self.rfile.read(length)); audio=base64.b64decode(data["audio"],validate=True); transcript,reply,risk=app.voice_turn(audio,str(data.get("content_type","audio/webm"))); app.store.record_health("check_in","voice");self.json({"transcript":transcript,"reply":reply,"risk":risk,"speech":app.speak_reply(reply)});return
            except SpeechNotConfigured as e:self.json({"error":str(e)},503);return
            except Exception as e:self.json({"error":str(e)},400);return
        if p=="/conversation/clear":
            app.store.clear_conversation();app.set_status("idle");self.redirect("/app","Conversation cleared.");return
        if p.startswith("/reminder/"):
            parts=p.split("/"); status=ReminderStatus.ACKNOWLEDGED if parts[-1]=="ack" else ReminderStatus.NEEDS_HELP; ok=app.store.acknowledge_reminder(parts[-2],status,datetime.now(UTC))
            if status==ReminderStatus.NEEDS_HELP:app.notifier.notify(Assessment(RiskLevel.CAREGIVER,"Help requested for a reminder.","I have recorded that you need help."))
            app.store.record_health("check_in",status.value);app.set_status("idle");self.redirect("/app","Thank you. Your response was recorded." if ok else "Reminder not found.");return
        if p=="/onboarding":
            try:
                f=self.form();step=int(f["step"])
                if step==1:
                    if app.store.configured():self.send_error(403,"Caregiver password already configured");return
                    if len(f.get("password",""))<10 or f["password"]!=f.get("confirm"):raise ValueError("Passwords must match and contain at least 10 characters.")
                    app.store.set_setting("caregiver_password_hash",DeviceSecrets.hash_password(f["password"]));self.send(_onboarding(2),headers={"Set-Cookie":self.session_cookie()});return
                if not self.auth():self.send_error(403,"Sign in to finish setup");return
                if step==2:app.store.set_setting("quiet_start",f["quiet_start"]);app.store.set_setting("quiet_end",f["quiet_end"]);self.send(_onboarding(3));return
                if step==3:app.store.add_contact(CaregiverContact(uuid.uuid4().hex,f["name"],f["channel"],f["destination"]));self.redirect("/caregiver","Setup complete. Sign in.");return
            except (KeyError,ValueError) as e:self.send(_onboarding(max(1,min(3,int(locals().get('step',1)))),str(e)),400);return
        if p=="/login":
            if upload_host:
                with login_lock:
                    now = time.monotonic()
                    login_attempts[:] = [stamp for stamp in login_attempts if now - stamp < 60]
                    if len(login_attempts) >= 6:
                        self.send(_upload_portal("Too many sign-in attempts. Try again in a minute."),429);return
                    login_attempts.append(now)
            if not app.store.configured():self.redirect("/caregiver");return
            try:
                f = self.form()
            except (ValueError, UnicodeError):
                self.send_error(400);return
            stored=app.store.setting("caregiver_password_hash")
            if not DeviceSecrets.verify_password(f.get("password",""),stored):
                page = _upload_portal("Incorrect password.") if upload_host else _login("Incorrect password.")
                self.send(page,401);return
            self.send_response(303);self.send_header("Location","/caregiver");self.send_header("Set-Cookie",self.session_cookie());self.end_headers();return
        if (upload_host or caregiver_auth_enabled()) and not self.auth():
            self.send(_upload_portal("Please sign in.") if upload_host else _login("Please sign in."),401);return
        try:
            if p=="/reminders":
                f=self.form(); local=datetime.fromisoformat(f["due_at"]).astimezone(); rec=f.get("recurrence","none")
                if rec not in {"none","daily","weekly"}:raise ValueError("Invalid recurrence")
                app.scheduler.schedule(Reminder(uuid.uuid4().hex,f["message"].strip(),local,rec,voice_note_uri=f.get("voice_note_uri","")));self.redirect("/caregiver","Reminder scheduled.");return
            if p=="/contacts":
                f=self.form(); channel=f["channel"]; destination=f["destination"].strip()
                if channel=="sms" and not destination.startswith("+"):raise ValueError("Use an international phone number beginning with +.")
                if channel=="push" and urlparse(destination).scheme!="https":raise ValueError("Push webhook must use HTTPS.")
                app.store.add_contact(CaregiverContact(uuid.uuid4().hex,f["name"].strip(),channel,destination));self.redirect("/caregiver","Caregiver contact added.");return
            if p=="/feedback":
                f=self.form(); turn_id=int(f["turn_id"]); correction=f.get("correction","").strip(); memory=f.get("memory","").strip()
                if len(correction)>2000 or len(memory)>500:raise ValueError("Feedback is too long")
                app.store.save_feedback(ResponseFeedback(uuid.uuid4().hex,turn_id,"","",f["rating"],correction,datetime.now(UTC)),memory)
                self.redirect("/caregiver","Response review saved. Approved memory is now available to FRED." if memory else "Response review saved.");return
            if p.startswith("/memory/") and p.endswith("/delete"):
                memory_id=p.split("/")[2]; app.store.delete_memory(memory_id); self.redirect("/caregiver","Approved memory removed.");return
            if p=="/upload":
                if length>12_000_000:raise ValueError("File is larger than 12 MB.")
                f=_multipart(self,length); filename,kind,data=f["file"]; allowed={"image/jpeg":"jpg","image/png":"png","image/webp":"webp","audio/webm":"webm","audio/mpeg":"mp3","audio/wav":"wav"}
                if kind not in allowed or not data:raise ValueError("Choose a supported photo or audio file.")
                if upload_host and not kind.startswith("image/"):raise ValueError("Choose a supported photo.")
                purpose=f.get("purpose","media")
                if purpose not in {"media","music"} or (purpose=="music" and not kind.startswith("audio/")):raise ValueError("Favorite music must be an audio file.")
                ident=uuid.uuid4().hex; name=f"{ident}.{allowed[kind]}";(app.media_dir/(name+".enc")).write_bytes(app.secrets.encrypt_bytes(data)); media_kind="music" if purpose=="music" else "audio" if kind.startswith("audio/") else "image";app.store.add_media(FamiliarMedia(ident,str(f["title"])[:120],"/local-media/"+name,media_kind,str(f.get("description",""))[:300]));self.redirect("/caregiver","Family media encrypted and uploaded.");return
            if p=="/data/delete":
                for path in app.media_dir.glob("*.enc"):path.unlink()
                app.store.delete_personal_data();self.redirect("/caregiver","Personal data deleted.");return
        except (KeyError,ValueError) as e:
            if upload_host:
                self.send(_upload_portal("Choose a JPEG, PNG, or WebP photo under 12 MB.", True),400);return
            self.send_error(400,str(e));return
        self.send_error(404)
    def log_message(self,fmt,*args):print("WEB:",fmt%args)
 return Handler

def serve(data_dir="data",host="127.0.0.1",port=8080,open_browser=False,certfile=None,keyfile=None,pico_device=None,head_port=8081, *, upload_config=None, pico_gpio_uart=False):
    """Start FRED's HTTP server and the background reminder-delivery loop."""
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Robot display listeners require loopback. Use the HTTPS upload portal for LAN access.")
    if head_port is not None and head_port == port:raise ValueError("Head port must differ from the main port")
    app = RobotApplication(Path(data_dir), pico_device, pico_gpio_uart=pico_gpio_uart)
    listeners = []
    def listener(bind, handler, context=None):
        class Listener(ThreadingHTTPServer):
            def process_request_thread(self, request, client_address):
                if context is None:
                    super().process_request_thread(request, client_address)
                    return
                try:
                    request.settimeout(15)
                    with context.wrap_socket(request, server_side=True) as secure:
                        super().process_request_thread(secure, client_address)
                except OSError:
                    self.shutdown_request(request)
        server = Listener(bind, handler)
        listeners.append(server)
        return server
    try:
        ctx = None
        if certfile and keyfile:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(certfile,keyfile)
        server = listener((host, port), make_handler(app), ctx)
        if head_port is not None:
            listener((host, head_port), make_handler(app, head_only=True), ctx)
    except BaseException:
        for active in listeners:
            active.server_close()
        app.close()
        raise
    if upload_config:
        try:
            upload_address, upload_port, upload_cert, upload_key = upload_config
            address = ip_address(upload_address)
            if address.version != 4 or address.is_loopback or address.is_unspecified or not address.is_private:
                raise ValueError("Expected the Pi's private IPv4 address")
            if not upload_cert or not upload_key:
                raise ValueError("HTTPS certificate and key are required")
            upload_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            upload_context.minimum_version = ssl.TLSVersion.TLSv1_2
            upload_context.load_cert_chain(upload_cert, upload_key)
            listener((upload_address, int(upload_port)), make_handler(app, upload_host=upload_address), upload_context)
        except (OSError, ValueError):
            # A missing Wi-Fi address or certificate must not take down either display.
            print("FRED Wi-Fi uploads unavailable. Check the configured address, port and TLS files.")
    stop=threading.Event()
    def loop():
        while not stop.wait(1):
            try:app.scheduler.deliver_due()
            except Exception as error:
                with app._state_lock:app._state["audio_error"] = str(error)
                stop.wait(5)
    threading.Thread(target=loop,daemon=True).start()
    if app.humanframe is not None:
        def start_camera():
            try:
                app.humanframe.start_native_tracking()
            except Exception:
                with app._state_lock:
                    app._state["camera_error"] = "Native camera tracking could not start"
        threading.Thread(target=start_camera, name="fred-camera-start", daemon=True).start()
    for active in listeners[1:]:
        threading.Thread(target=active.serve_forever, kwargs={"poll_interval": .5}, daemon=True).start()
    if open_browser:threading.Timer(.5,lambda:webbrowser.open(f'{"https" if certfile else "http"}://{host}:{port}')).start()
    print(f'FRED running at {"https" if certfile else "http"}://{host}:{port}' + (f'; head at {"https" if certfile else "http"}://{host}:{head_port}' if head_port is not None else '; head at /head'))
    try:server.serve_forever(.5)
    except KeyboardInterrupt:pass
    finally:
        stop.set()
        for active in listeners[1:]:
            active.shutdown()
        for active in listeners:
            active.server_close()
        app.close()
