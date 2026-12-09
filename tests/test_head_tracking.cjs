const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

const source = fs.readFileSync(path.join(__dirname, '../src/dementia_care_robot/static/site/head-tracking.js'), 'utf8');

test('physical tracking centers both eyes and eye-only tracking still follows', async () => {
  const properties = new Map();
  const callbacks = [];
  const canvas = {getContext: () => ({clearRect() {}})};
  const face = {dataset: {humanframe: '1'}, style: {setProperty: (key, value) => properties.set(key, value)}};
  const elements = {face, camera: canvas, trackingOverlay: canvas, trackingPreview: {hidden: true},
    trackingToggle: {}, trackingStatus: {}};
  const samples = [true, false].map(neck_controls_gaze => ({
    u: 0.8, v: 0.6, boxes: [], width: 640, height: 480, neck_controls_gaze,
  }));
  vm.runInNewContext(source, {
    document: {getElementById: id => elements[id]}, performance, TextEncoder, AbortController,
    fetch: async () => ({ok: true, json: async () => samples.shift()}),
    setTimeout: callback => callbacks.push(callback), requestAnimationFrame() {}, addEventListener() {},
  });
  await new Promise(setImmediate);
  assert.equal(properties.get('--gx'), '0px');
  assert.equal(properties.get('--gy'), '0px');
  assert.equal(properties.get('--px'), '0%');
  assert.equal(properties.get('--py'), '0%');
  await callbacks.shift()();
  assert.equal(properties.get('--gx'), '22px');
  assert.equal(properties.get('--px'), '80%');
});
