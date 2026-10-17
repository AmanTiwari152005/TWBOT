import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createVoiceTyping } from './voiceTyping.js';

function setup(RecognitionOverride) {
  const instances = [];
  class Recognition {
    constructor() { instances.push(this); }
    start() { this.onstart?.(); }
    stop() { this.stopped = true; }
    abort() { this.aborted = true; }
    result(...texts) {
      this.onresult?.({ results: texts.map((transcript) => [{ transcript }]) });
    }
  }
  const texts = [];
  const states = [];
  const errors = [];
  const controller = createVoiceTyping({
    Recognition: RecognitionOverride === undefined ? Recognition : RecognitionOverride,
    language: 'en-IN',
    onText: (text) => texts.push(text),
    onState: (state) => states.push(state),
    onError: (error) => { if (error) errors.push(error); },
  });
  return { controller, instances, texts, states, errors };
}

test('dictation appends to the draft and replaces interim results without duplicating them', () => {
  const { controller, instances, texts } = setup();
  controller.start('Hello');
  const recognition = instances[0];
  recognition.result('I need');
  recognition.result('I need a website');
  recognition.result('I need a website', 'for my bakery');
  assert.deepEqual(texts, [
    'Hello I need', 'Hello I need a website', 'Hello I need a website for my bakery',
  ]);
  assert.equal(recognition.lang, 'en-IN');
  assert.equal(recognition.interimResults, true);
});

test('stopping accepts the final result and returns to idle when recognition ends', () => {
  const { controller, instances, states, texts } = setup();
  controller.start('');
  instances[0].result('I need');
  controller.stop();
  assert.equal(instances[0].stopped, true);
  instances[0].result('I need a website');
  instances[0].onend();
  assert.equal(texts.at(-1), 'I need a website');
  assert.deepEqual(states, ['starting', 'listening', 'stopping', 'idle']);
});

test('cancel prevents late results from overwriting a sent or manually edited message', () => {
  const { controller, instances, texts, states } = setup();
  controller.start('');
  const lateResult = instances[0].onresult;
  instances[0].result('First draft');
  controller.cancel();
  lateResult({ results: [[{ transcript: 'Late result' }]] });
  assert.equal(instances[0].aborted, true);
  assert.deepEqual(texts, ['First draft']);
  assert.equal(states.at(-1), 'idle');
});

test('duplicate starts are ignored and previous recognition cannot affect a new session', () => {
  const { controller, instances, texts } = setup();
  controller.start('');
  controller.start('Duplicate');
  assert.equal(instances.length, 1);
  const lateEnd = instances[0].onend;
  controller.cancel();
  controller.start('New draft');
  lateEnd();
  instances[1].result('more words');
  assert.equal(texts.at(-1), 'New draft more words');
});

test('unsupported browsers report a typing fallback without throwing', () => {
  const { controller, errors } = setup(null);
  assert.equal(controller.supported, false);
  assert.doesNotThrow(() => controller.start('Keep this text'));
  assert.match(errors[0], /not available.*type/i);
});

test('microphone denial releases recognition and allows retry', () => {
  const { controller, instances, errors, states, texts } = setup();
  controller.start('Original draft');
  const lateResult = instances[0].onresult;
  instances[0].onerror({ error: 'not-allowed' });
  lateResult({ results: [[{ transcript: 'Must be ignored' }]] });
  assert.match(errors[0], /microphone.*permission/i);
  assert.equal(states.at(-1), 'idle');
  assert.deepEqual(texts, []);
  controller.start('Original draft');
  assert.equal(instances.length, 2);
});

test('start failures preserve the draft and reset the microphone state', () => {
  class BrokenRecognition {
    start() { throw new Error('Audio unavailable'); }
    abort() {}
  }
  const { controller, errors, states, texts } = setup(BrokenRecognition);
  assert.doesNotThrow(() => controller.start('Keep my draft'));
  assert.equal(states.at(-1), 'idle');
  assert.match(errors[0], /could not start/i);
  assert.deepEqual(texts, []);
});

test('stop failures release recognition and keep normal typing available', () => {
  const { controller, instances, states, errors } = setup();
  controller.start('');
  instances[0].stop = () => { throw new Error('Disconnected'); };
  assert.doesNotThrow(() => controller.stop());
  assert.equal(states.at(-1), 'idle');
  assert.match(errors[0], /voice typing/i);
});
