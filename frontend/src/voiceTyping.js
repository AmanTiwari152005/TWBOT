const ERROR_MESSAGES = {
  'not-allowed': 'Microphone permission was denied. Allow microphone access in your browser, or type your message.',
  'service-not-allowed': 'Voice typing is blocked in this browser or embedded chat. You can still type your message.',
  'audio-capture': 'No microphone is available. Connect a microphone, or type your message.',
  'no-speech': 'No speech was detected. Try the mic again, or type your message.',
  network: 'Voice typing could not connect. Check your connection, or type your message.',
  'language-not-supported': 'Voice typing does not support your browser language. You can still type your message.',
};

export function createVoiceTyping({ Recognition, language, onText, onState, onError }) {
  let active = null;
  const supported = typeof Recognition === 'function';

  function release(recognition, abort = false) {
    if (active !== recognition) return;
    active = null;
    recognition.onstart = recognition.onresult = recognition.onerror = recognition.onend = null;
    if (abort) {
      try { recognition.abort(); } catch { /* The browser may have already disconnected. */ }
    }
    onState('idle');
  }

  return {
    supported,
    start(draft) {
      if (!supported) {
        onError('Voice typing is not available in this browser. You can still type your message.');
        return;
      }
      if (active) return;
      onError('');
      let recognition;
      try {
        recognition = new Recognition();
        active = recognition;
        recognition.lang = language;
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.onstart = () => {
          if (active === recognition && !recognition.stopping) onState('listening');
        };
        recognition.onresult = (event) => {
          if (active !== recognition) return;
          // Results include earlier final segments; rebuild rather than append duplicates.
          const transcript = Array.from(event.results, (result) => result[0].transcript.trim())
            .filter(Boolean).join(' ');
          if (transcript) onText(draft.trimEnd() ? `${draft.trimEnd()} ${transcript}` : transcript);
        };
        recognition.onerror = (event) => {
          if (active !== recognition) return;
          release(recognition, true);
          onError(ERROR_MESSAGES[event.error] || 'Voice typing stopped unexpectedly. Try again, or type your message.');
        };
        recognition.onend = () => release(recognition);
        onState('starting');
        recognition.start();
      } catch {
        if (recognition && active === recognition) release(recognition, true);
        else onState('idle');
        onError('Voice typing could not start. Check microphone access, or type your message.');
      }
    },
    stop() {
      if (!active || active.stopping) return;
      const recognition = active;
      recognition.stopping = true;
      onState('stopping');
      try {
        recognition.stop();
      } catch {
        release(recognition, true);
        onError('Voice typing stopped unexpectedly. You can still type your message.');
      }
    },
    cancel() {
      if (active) release(active, true);
    },
  };
}
