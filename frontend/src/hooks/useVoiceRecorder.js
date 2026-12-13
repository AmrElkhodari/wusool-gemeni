import { useCallback, useEffect, useRef, useState } from "react";
import { microphoneSupported, openMicrophone, stopMicrophone } from "../voice/microphone";

const MAX_RECORDING_MS = 30_000;
const formats = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"];

export function useVoiceRecorder() {
  const [state, setState] = useState("idle");
  const capture = useRef(null);

  const cancel = useCallback(() => {
    const current = capture.current;
    if (!current) return;
    capture.current = null;
    clearTimeout(current.timer);
    if (current.recorder?.state === "recording") current.recorder.stop();
    if (current.ownsStream) stopMicrophone(current.stream);
    setState("idle");
  }, []);

  useEffect(() => cancel, [cancel]);

  const start = useCallback(
    async (onRecorded, stream) => {
      if (capture.current) return;
      const current = { ownsStream: !stream };
      capture.current = current;
      setState("starting");
      try {
        current.stream = stream || (await openMicrophone());
        if (capture.current !== current) {
          if (current.ownsStream) stopMicrophone(current.stream);
          return;
        }
        const mimeType = formats.find((type) => MediaRecorder.isTypeSupported(type));
        const recorder = new MediaRecorder(current.stream, {
          ...(mimeType && { mimeType }),
          audioBitsPerSecond: 32_000,
        });
        current.recorder = recorder;
        const chunks = [];
        recorder.ondataavailable = (event) => {
          if (event.data.size) chunks.push(event.data);
        };
        recorder.onstop = () => {
          if (capture.current !== current) return;
          const audio = new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type });
          cancel();
          onRecorded(audio);
        };
        recorder.onerror = () => {
          if (capture.current !== current) return;
          cancel();
          onRecorded(null);
        };
        recorder.start();
        current.timer = setTimeout(() => {
          if (recorder.state === "recording") recorder.stop();
        }, MAX_RECORDING_MS);
        setState("recording");
      } catch (error) {
        if (capture.current !== current) return;
        cancel();
        throw error;
      }
    },
    [cancel],
  );

  const stop = useCallback(() => {
    if (capture.current?.recorder?.state === "recording") capture.current.recorder.stop();
  }, []);

  return {
    supported: typeof MediaRecorder !== "undefined" && microphoneSupported(),
    recording: state === "recording",
    starting: state === "starting",
    start,
    stop,
    cancel,
  };
}
