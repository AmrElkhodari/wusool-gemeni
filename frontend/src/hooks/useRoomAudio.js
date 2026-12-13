import { useCallback, useEffect, useRef, useState } from "react";
import { createRoomPeer } from "../voice/roomPeer";
import { microphoneSupported, openMicrophone, stopMicrophone } from "../voice/microphone";

export function useRoomAudio(socket, childId) {
  const [status, setStatus] = useState("idle");
  const [micState, setMicState] = useState("off");
  const [playbackBlocked, setPlaybackBlocked] = useState(false);
  const [error, setError] = useState(null);
  const remoteAudio = useRef(null);
  const peer = useRef(null);
  const generation = useRef(null);
  const config = useRef([]);
  const earlySignals = useRef([]);
  const microphone = useRef(null);
  const opening = useRef(null);
  const supported = microphoneSupported() && typeof RTCPeerConnection !== "undefined";

  const playFriend = useCallback(async () => {
    const audio = remoteAudio.current;
    const stream = audio?.srcObject;
    if (!stream) return;
    try {
      await audio.play();
      if (audio.srcObject === stream) setPlaybackBlocked(false);
    } catch {
      if (audio.srcObject === stream) setPlaybackBlocked(true);
    }
  }, []);

  const mute = useCallback(() => {
    opening.current = null;
    peer.current?.setTrack(null);
    stopMicrophone(microphone.current);
    microphone.current = null;
    setMicState("off");
  }, []);

  const closePeer = useCallback(() => {
    peer.current?.close();
    peer.current = null;
    generation.current = null;
    mute();
    if (remoteAudio.current) remoteAudio.current.srcObject = null;
    setPlaybackBlocked(false);
    setStatus("idle");
  }, [mute]);

  const reset = useCallback(() => {
    closePeer();
    earlySignals.current = [];
    config.current = [];
    setError(null);
  }, [closePeer]);
  useEffect(() => reset, [reset]);

  const onRoomEvent = useCallback(
    (event) => {
      if (!supported) return;
      if (event.type === "rtc_config") config.current = event.iceServers;
      if (event.type === "rtc_signal") {
        if (event.generation === generation.current && peer.current) {
          peer.current.receive(event.signal);
        } else if (earlySignals.current.length < 64) {
          earlySignals.current.push(event);
        }
      }
      if (event.type !== "participants" || event.generation === generation.current) return;
      closePeer();
      const nextGeneration = event.generation;
      const queued = earlySignals.current;
      earlySignals.current = [];
      if (!nextGeneration) return;
      const initiates = childId === Math.min(...event.list.filter((p) => !p.isAI).map((p) => p.id));
      try {
        peer.current = createRoomPeer({
          initiates,
          iceServers: config.current,
          send: (signal) =>
            socket.current?.send({ type: "rtc_signal", generation: nextGeneration, signal }),
          onState: setStatus,
          onTrack(stream) {
            if (remoteAudio.current) {
              remoteAudio.current.srcObject = stream;
              void playFriend();
            }
          },
        });
        generation.current = nextGeneration;
        for (const event of queued) {
          if (event.generation === nextGeneration) peer.current.receive(event.signal);
        }
      } catch {
        setStatus("failed");
      }
    },
    [childId, closePeer, playFriend, socket, supported],
  );

  async function unmute() {
    const current = peer.current;
    if (!current || opening.current || microphone.current) return;
    opening.current = current;
    setMicState("starting");
    setError(null);
    void playFriend();
    try {
      const stream = await openMicrophone();
      if (opening.current !== current || peer.current !== current) {
        stopMicrophone(stream);
        return;
      }
      const [track] = stream.getAudioTracks();
      microphone.current = stream;
      track.addEventListener(
        "ended",
        () => {
          if (microphone.current === stream) mute();
        },
        { once: true },
      );
      current.setTrack(track);
      current.start(status === "failed");
      setMicState("on");
    } catch {
      if (opening.current !== current) return;
      mute();
      setError({ code: "microphone_unavailable" });
    } finally {
      if (opening.current === current) opening.current = null;
    }
  }

  const retry = () => peer.current?.start(true);

  return {
    supported,
    status,
    micState,
    microphone,
    remoteAudio,
    playbackBlocked,
    error,
    onRoomEvent,
    reset,
    playFriend,
    unmute,
    mute,
    retry,
  };
}
