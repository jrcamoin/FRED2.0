const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/dementia_care_robot/static/site/wake-voice.js', 'utf8');
const {fredWakeCommand} = require('../src/dementia_care_robot/static/site/wake-voice.js');

test('wake name is a word, and only following text becomes the request', () => {
  assert.equal(fredWakeCommand('unrelated private speech'), null);
  assert.equal(fredWakeCommand('Alfred is here'), null);
  assert.equal(fredWakeCommand('Hey FRED, how are you?'), 'how are you?');
  assert.equal(fredWakeCommand('Fred'), '');
});

function harness() {
  const toggle = {}, status = {}, manual = {textContent:'Start speaking', disabled:false, before() {}};
  const button = {}, input = {}, chat = {querySelector() {}, append() {}};
  const form = {querySelector: () => button, querySelectorAll: () => [button,input]};
  const panel = {querySelector: s => s === 'button' ? toggle : status};
  const elements = {talkButton:manual, messageForm:form, chat};
  const listeners = {};
  const timers = new Map(), recognizers = [], requests = []; let id = 0;
  class Recognition {
    constructor() { recognizers.push(this); }
    start() {} abort() { this.aborted = true; }
    result(text) { this.onresult({resultIndex:0, results:[Object.assign([{transcript:text}], {isFinal:true})]}); }
  }
  const context = {
    document:{getElementById: id => elements[id], createElement: tag => tag === 'section' ? panel : {}, addEventListener(name, fn) { listeners[name] = fn; }},
    window:{SpeechRecognition:Recognition, speechSynthesis:{cancel() {}, speak(u) { context.utterance=u; }}},
    navigator:{language:'en-US'}, addEventListener() {}, SpeechSynthesisUtterance:class {constructor(text){this.text=text;}},
    setTimeout:(fn,ms) => {timers.set(++id,{fn,ms});return id;}, clearTimeout:id => timers.delete(id),
    AbortController, fetch:async (url, options) => {requests.push({url,options});return {ok:true,json:async()=>({reply:'Hello'})};},
  };
  vm.runInNewContext(source,context);
  return {context,toggle,status,recognizers,requests,listeners, async timer(ms) {
    const entry=[...timers].find(([,t])=>t.ms===ms); assert.ok(entry,`timer ${ms}`);
    timers.delete(entry[0]); await entry[1].fn();
  }};
}
test('ignores ambient speech, accepts wake then question, pauses until TTS ends', async () => {
  const h=harness(); const r=h.recognizers[0];
  r.result('ordinary conversation');
  assert.equal(h.requests.length,0);
  r.result('Hey Fred'); r.result('How are you?'); await h.timer(1400);
  const turns=h.requests.filter(r=>r.url==='/api/conversation');
  assert.equal(turns.length,1); assert.equal(JSON.parse(turns[0].options.body).message,'How are you?');
  assert.ok(r.aborted); assert.equal(h.recognizers.length,1);
  h.context.utterance.onend(); await h.timer(700); assert.equal(h.recognizers.length,2);
  h.toggle.onclick(); assert.ok(h.recognizers[1].aborted);
});
test('wake with no question expires without sending a conversation', async () => {
  const h=harness(); h.recognizers[0].result('Fred');
  await h.timer(15000);
  assert.equal(h.requests.filter(r=>r.url==='/api/conversation').length,0);
});

test('head display handles wake, request, and spoken reply', async () => {
  const toggle = {}, status = {}, reply = {};
  const timers = new Map(), recognizers = [], requests = []; let id = 0, utterance;
  class Recognition {
    constructor() { recognizers.push(this); }
    start() {}
    abort() { this.aborted = true; }
    result(text) { this.onresult({resultIndex:0, results:[Object.assign([{transcript:text}], {isFinal:true})]}); }
  }
  const context = {
    document:{addEventListener() {}, getElementById: name => ({wakeToggle:toggle, wakeStatus:status, wakeReply:reply})[name]},
    window:{SpeechRecognition:Recognition, speechSynthesis:{cancel() {}, speak(u) {utterance=u;}}},
    navigator:{language:'en-US'}, addEventListener() {}, SpeechSynthesisUtterance:class {constructor(text){this.text=text;}},
    setTimeout:(fn,ms) => {timers.set(++id,{fn,ms});return id;}, clearTimeout:id => timers.delete(id),
    fetch:async (url,options) => {requests.push({url,options});return {ok:true,json:async()=>({reply:'Hello from FRED'})};},
  };
  vm.runInNewContext(source,context);
  recognizers[0].result('Hey Fred'); recognizers[0].result('How are you?');
  const entry=[...timers].find(([,t])=>t.ms===1400); assert.ok(entry); timers.delete(entry[0]);
  const pending=entry[1].fn();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(JSON.parse(requests.find(r=>r.url==='/api/conversation').options.body).message,'How are you?');
  assert.equal(utterance.text,'Hello from FRED');
  utterance.onend(); await pending;
  assert.equal(reply.textContent,'Hello from FRED');
  assert.equal(status.textContent,'Listening for “Hey FRED”…');
});

test('head tap-to-speak sends recorded audio through the head voice endpoint', async () => {
  const toggle = {textContent:'Enable Hey FRED'}, record = {}, status = {}, reply = {};
  const requests = []; let activeRecorder, stopped = false, spoken;
  class Recorder {
    constructor() { activeRecorder = this; this.state = 'inactive'; this.mimeType = 'audio/webm'; }
    start() { this.state = 'recording'; }
    stop() {
      this.state = 'inactive';
      this.ondataavailable({data:new Blob(['hello'], {type:this.mimeType})});
      this.done = this.onstop();
    }
  }
  const context = {
    document:{addEventListener() {}, getElementById: name => ({wakeToggle:toggle, wakeStatus:status, wakeReply:reply, headRecord:record})[name]},
    window:{MediaRecorder:Recorder, speechSynthesis:{cancel() {}, speak(u) {spoken = u.text; queueMicrotask(() => u.onend());}}},
    MediaRecorder:Recorder, Blob, Uint8Array, btoa,
    navigator:{mediaDevices:{getUserMedia:async () => ({getTracks:() => [{stop() {stopped = true;}}]})}},
    addEventListener() {}, clearTimeout() {}, setTimeout() {},
    SpeechSynthesisUtterance:class {constructor(text) {this.text = text;}},
    fetch:async (url, options) => {
      requests.push({url, options});
      return {ok:true, json:async () => ({transcript:'hello', reply:'Hi there'})};
    },
  };
  vm.runInNewContext(source, context);
  await record.onclick();
  assert.equal(record.textContent, 'Stop speaking');
  await record.onclick();
  await activeRecorder.done;
  const voice = requests.find(request => request.url === '/api/voice');
  assert.ok(voice);
  assert.equal(Buffer.from(JSON.parse(voice.options.body).audio, 'base64').toString(), 'hello');
  assert.equal(reply.textContent, 'Hi there');
  assert.equal(spoken, 'Hi there');
  assert.equal(record.textContent, 'Tap to speak');
  assert.equal(record.disabled, false);
  assert.equal(stopped, true);

  context.window.speechSynthesis.speak = utterance => utterance.onerror({error:'synthesis-unavailable'});
  await record.onclick();
  await record.onclick();
  await activeRecorder.done;
  assert.equal(reply.textContent, 'Hi there');
  assert.match(status.textContent, /audio unavailable: Speech playback failed \(synthesis-unavailable\)/);
  assert.equal(record.disabled, false);
});

test('starts automatically, resumes after hiding, and respects an explicit pause', () => {
  const h = harness();
  assert.equal(h.recognizers.length, 1);
  h.context.document.hidden = true;
  h.listeners.visibilitychange();
  assert.ok(h.recognizers[0].aborted);
  h.context.document.hidden = false;
  h.listeners.visibilitychange();
  assert.equal(h.recognizers.length, 2);
  h.toggle.onclick();
  h.context.document.hidden = true;
  h.listeners.visibilitychange();
  h.context.document.hidden = false;
  h.listeners.visibilitychange();
  assert.equal(h.recognizers.length, 2);
});

test('voice selection matches language and gender and honors an explicit voice', () => {
  const {fredChooseVoice} = require('../src/dementia_care_robot/static/site/wake-voice.js');
  const voices = [
    {name:'Samantha', lang:'en-US', voiceURI:'sam'},
    {name:'Daniel', lang:'en-GB', voiceURI:'dan'},
    {name:'Alex', lang:'en-US', voiceURI:'alex'},
  ];
  assert.equal(fredChooseVoice(voices, 'male', 'en-US').voiceURI, 'alex');
  assert.equal(fredChooseVoice(voices, 'female', 'en-US').voiceURI, 'sam');
  assert.equal(fredChooseVoice(voices, 'male', 'en-GB').voiceURI, 'dan');
  assert.equal(fredChooseVoice(voices, 'male', 'en-US', 'dan').voiceURI, 'dan');
  assert.equal(fredChooseVoice([], 'male', 'en-US'), null);
  assert.equal(fredChooseVoice([voices[0]], 'male', 'en-US'), null);
});

test('speech applies saved preference and tolerates unavailable storage', () => {
  const voices = [{name:'Alex',lang:'en-US',voiceURI:'alex'}, {name:'Samantha',lang:'en-US',voiceURI:'sam'}];
  const context = {window:{speechSynthesis:{getVoices:() => voices}}, navigator:{language:'en-US'},
    localStorage:{getItem: key => key === 'fredVoiceGender' ? 'female' : ''}};
  vm.runInNewContext(source, context);
  assert.equal(context.window.fredApplyVoice({}).voice.voiceURI, 'sam');
  context.localStorage.getItem = () => { throw Error('Storage blocked'); };
  assert.equal(context.window.fredApplyVoice({}).voice.voiceURI, 'alex');
});

test('speech applies a saved speaking pace and limits unsupported values', () => {
  let savedRate = '0.85';
  const context = {window:{speechSynthesis:{getVoices:() => []}}, navigator:{language:'en-US'},
    localStorage:{getItem: key => key === 'fredVoiceRate' ? savedRate : ''}};
  vm.runInNewContext(source, context);
  assert.equal(context.window.fredApplyVoice({}).rate, 0.85);
  savedRate = '3';
  assert.equal(context.window.fredApplyVoice({}).rate, 1.1);
});
