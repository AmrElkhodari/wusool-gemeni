import { useCallback, useEffect, useRef, useState } from "react";

const SAMPLE_MS = 32;
const SILENCE_MS = 850;
const MIN_SPEECH_MS = 160;
const PLAYBACK_TAIL_MS = 250;

export function useAutomaticVoiceTurns({ start, stop, cancel }, { paused, onRecorded, onError }) {
  const [enabled, setEnabled] = useState(false);
  const monitor = useRef(null);
  const pause = useRef(paused);
  useEffect(() => {
    pause.current = paused;
  }, [paused]);

  const disable = useCallback(() => {
    const current = monitor.current;
    if (!current) return;
    monitor.current = null;
    clearInterval(current.timer);
    if (current.capturing) cancel();
    current.output?.stream.getTracks().forEach((track) => track.stop());
    void current.context.close().catch(() => {});
    setEnabled(false);
  }, [cancel]);

  useEffect(() => disable, [disable]);

  async function enable(stream) {
    if (!stream || monitor.current) return;
    let current;
    try {
      const context = new AudioContext();
      current = { context, capturing: false };
      monitor.current = current;
      setEnabled(true);
      const input = context.createMediaStreamSource(stream);
      const meter = context.createAnalyser();
      meter.fftSize = 1024;
      input.connect(meter);

      // Keep a short lead-in so speech detection does not cut off the first syllable.
      const delay = context.createDelay();
      delay.delayTime.value = 0.2;
      current.output = context.createMediaStreamDestination();
      input.connect(delay).connect(current.output);
      await context.resume();
      if (monitor.current !== current) return;

      const samples = new Float32Array(meter.fftSize);
      let ambient = 0.003;
      let lastVoice = 0;
      let voicedMs = 0;
      let listenAfter = 0;

      function resetUtterance() {
        current.capturing = false;
        lastVoice = 0;
        voicedMs = 0;
      }

      function fail() {
        if (monitor.current !== current) return;
        disable();
        onError();
      }

      current.timer = setInterval(() => {
        const now = performance.now();
        if (!current.capturing && pause.current) {
          listenAfter = now + PLAYBACK_TAIL_MS;
          resetUtterance();
          return;
        }
        if (now < listenAfter) return;
        meter.getFloatTimeDomainData(samples);
        let energy = 0;
        for (const sample of samples) energy += sample * sample;
        const level = Math.sqrt(energy / samples.length);

        if (level >= Math.max(0.01, ambient * 2.5)) {
          voicedMs += SAMPLE_MS;
          lastVoice = now;
          if (!current.capturing && voicedMs >= SAMPLE_MS * 2) {
            current.capturing = true;
            void start((audio) => {
              if (monitor.current !== current) return;
              const hasSpeech = voicedMs >= MIN_SPEECH_MS;
              resetUtterance();
              if (!audio) fail();
              else if (hasSpeech) onRecorded(audio);
            }, current.output.stream).catch(fail);
          }
          return;
        }

        ambient = ambient * 0.95 + level * 0.05;
        if (!lastVoice || now - lastVoice < SILENCE_MS) return;
        if (current.capturing && voicedMs >= MIN_SPEECH_MS) {
          stop();
        } else {
          if (current.capturing) cancel();
          resetUtterance();
        }
      }, SAMPLE_MS);
    } catch {
      if (!current || monitor.current === current) {
        disable();
        onError();
      }
    }
  }

  return { enabled, enable, disable, supported: typeof AudioContext !== "undefined" };
}
