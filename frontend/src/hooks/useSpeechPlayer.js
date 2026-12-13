import { useCallback, useEffect, useRef, useState } from "react";

export function useSpeechPlayer(paused = false) {
  const pending = useRef([]);
  const active = useRef(null);
  const pauseQueue = useRef(paused);
  const [speaking, setSpeaking] = useState(false);

  const release = useCallback((current) => {
    active.current = null;
    setSpeaking(false);
    current.controller.abort();
    if (current.audio) {
      current.audio.onended = null;
      current.audio.onerror = null;
      current.audio.pause();
      current.audio.removeAttribute("src");
      URL.revokeObjectURL(current.url);
    }
    if (current.utterance) {
      current.utterance.onend = null;
      current.utterance.onerror = null;
      window.speechSynthesis?.cancel();
    }
  }, []);

  const stop = useCallback(() => {
    pending.current = [];
    if (active.current) release(active.current);
  }, [release]);

  const playNext = useCallback(
    async function next() {
      if (pauseQueue.current || active.current || !pending.current.length) return;
      const { text, lang, loadAudio } = pending.current.shift();
      const current = { controller: new AbortController() };
      active.current = current;
      setSpeaking(true);
      function finish() {
        if (active.current !== current) return;
        release(current);
        void next();
      }

      function speakLocally() {
        if (active.current !== current || current.utterance) return;
        if (!window.speechSynthesis || !text) {
          finish();
          return;
        }
        const speech = new SpeechSynthesisUtterance(text);
        current.utterance = speech;
        speech.lang = lang === "ar" ? "ar-EG" : "en-US";
        speech.rate = 0.88;
        speech.onend = finish;
        speech.onerror = finish;
        window.speechSynthesis.speak(speech);
      }

      if (!loadAudio) {
        speakLocally();
        return;
      }
      try {
        const blob = await loadAudio(current.controller.signal);
        if (active.current !== current) return;
        current.url = URL.createObjectURL(blob);
        const audio = new Audio(current.url);
        current.audio = audio;
        audio.onended = finish;
        audio.onerror = () => {
          audio.onended = null;
          speakLocally();
        };
        await audio.play();
      } catch {
        if (!current.utterance) speakLocally();
      }
    },
    [release],
  );

  const play = useCallback(
    (clip, { enqueue = false } = {}) => {
      if (!enqueue) stop();
      pending.current.push(clip);
      void playNext();
    },
    [playNext, stop],
  );

  useEffect(() => {
    pauseQueue.current = paused;
    if (!paused) void playNext();
  }, [paused, playNext]);
  useEffect(() => stop, [stop]);

  return { play, stop, speaking };
}
