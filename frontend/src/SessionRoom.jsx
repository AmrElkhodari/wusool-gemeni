import { useEffect, useRef, useState } from "react";
import { connectSessionRoom, getSessionAudio, sendSessionVoice } from "./api/sessions";
import { useAutomaticVoiceTurns } from "./hooks/useAutomaticVoiceTurns";
import { useRoomAudio } from "./hooks/useRoomAudio";
import { useSpeechPlayer } from "./hooks/useSpeechPlayer";
import { useVoiceRecorder } from "./hooks/useVoiceRecorder";
import { errorText, Icon, Notice, PageTitle } from "./ui";

const MAX_PENDING_RECORDINGS = 4;

function replyClip(text, url) {
  return { text, lang: "en", loadAudio: url && ((signal) => getSessionAudio(url, signal)) };
}

export function SessionRoom({ t, room, child, leave, voice }) {
  const [participants, setParticipants] = useState([]);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [typing, setTyping] = useState(false);
  const [connected, setConnected] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const socket = useRef(null);
  const log = useRef(null);
  const recorder = useVoiceRecorder();
  const { cancel: cancelRecording } = recorder;
  const capturing = recorder.starting || recorder.recording;
  const { play, stop: stopSpeaking, speaking } = useSpeechPlayer(capturing);
  const live = useRoomAudio(socket, child.id);
  const { onRoomEvent, reset: resetAudio } = live;
  const upload = useRef(null);
  const pendingRecordings = useRef([]);
  const generation = useRef(null);
  const ready = connected && participants.filter((p) => !p.isAI).length === 2;
  const busy = uploading || typing || capturing;
  const canAskByVoice = voice?.sessionVoice && recorder.supported;

  async function sendRecording(audio, automatic = false) {
    if (!audio?.size) {
      if (!automatic) setError({ code: "voice_no_transcript" });
      return;
    }
    if (pendingRecordings.current.length >= MAX_PENDING_RECORDINGS) {
      setError({ code: "session_busy" });
      return;
    }
    pendingRecordings.current.push({ audio, automatic });
    if (upload.current) return;

    const controller = new AbortController();
    upload.current = controller;
    setUploading(true);
    setError(null);
    try {
      while (!controller.signal.aborted && pendingRecordings.current.length) {
        const recording = pendingRecordings.current.shift();
        try {
          await sendSessionVoice(room.id, recording.audio, controller.signal);
        } catch (err) {
          if (
            !controller.signal.aborted &&
            (!recording.automatic || err.data?.code !== "voice_no_transcript")
          ) {
            setError(err);
          }
        }
      }
    } finally {
      if (upload.current === controller) {
        upload.current = null;
        setUploading(false);
      }
    }
  }

  const automatic = useAutomaticVoiceTurns(recorder, {
    paused: speaking || !ready,
    onRecorded: (audio) => void sendRecording(audio, true),
    onError: () => setError({ code: "microphone_unavailable" }),
  });
  const { disable: stopAutomatic } = automatic;

  useEffect(() => {
    if (live.micState !== "on") stopAutomatic();
  }, [live.micState, stopAutomatic]);

  useEffect(() => {
    function cancelTurn() {
      stopAutomatic();
      cancelRecording();
      stopSpeaking();
      pendingRecordings.current = [];
      upload.current?.abort();
      upload.current = null;
    }
    const connection = connectSessionRoom(room.id, {
      onOpen: () => setConnected(true),
      onClose: () => {
        cancelTurn();
        resetAudio();
        setConnected(false);
        setUploading(false);
        setTyping(false);
        setError({ code: "connection_closed" });
      },
      onEvent(event) {
        onRoomEvent(event);
        if (event.type === "participants") {
          if (generation.current !== event.generation) {
            generation.current = event.generation;
            cancelTurn();
            setUploading(false);
            setTyping(false);
          }
          setParticipants(event.list);
        }
        if (event.type === "ai_typing") setTyping(event.value);
        if (event.type === "error") setError(event);
        if (event.type === "message") {
          setMessages((previous) => [
            ...previous,
            {
              id: event.id,
              self: event.from.id === child.id,
              isAI: event.from.isAI,
              name: event.from.name,
              text: event.text,
              audioUrl: event.audioUrl,
            },
          ]);
        }
        if (event.type === "ai_audio") {
          setMessages((previous) =>
            previous.map((message) =>
              message.id === event.id ? { ...message, audioUrl: event.audioUrl } : message,
            ),
          );
          play(replyClip(event.text, event.audioUrl), { enqueue: true });
        }
      },
    });
    socket.current = connection;
    return () => {
      connection.close();
      socket.current = null;
      generation.current = null;
      cancelTurn();
      resetAudio();
    };
  }, [
    room.id,
    child.id,
    onRoomEvent,
    resetAudio,
    cancelRecording,
    stopSpeaking,
    stopAutomatic,
    play,
  ]);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages.length, typing]);

  function send(e) {
    e.preventDefault();
    const text = input.trim();
    if (!ready || busy || !text) return;
    if (!socket.current?.send({ type: "message", text })) {
      setError({ code: "connection_closed" });
      return;
    }
    setMessages((previous) => [...previous, { self: true, name: child.name, text }]);
    setInput("");
    setError(null);
  }

  async function toggleRecording() {
    if (recorder.recording) {
      recorder.stop();
      return;
    }
    if (!live.microphone.current) return;
    stopSpeaking();
    setError(null);
    try {
      await recorder.start(sendRecording, live.microphone.current);
    } catch {
      setError({ code: "microphone_unavailable" });
    }
  }

  function muteMicrophone() {
    stopAutomatic();
    cancelRecording();
    live.mute();
  }

  return (
    <div className="page standard-page">
      <PageTitle eyebrow={t("LIVE SESSION", "جلسة مباشرة")} title={room.title}>
        <button className="secondary-btn" onClick={leave}>
          {t("Leave session", "مغادرة الجلسة")}
        </button>
      </PageTitle>
      <Notice
        error={
          error?.code === "connection_closed"
            ? t(
                "The session disconnected. Leave and rejoin to try again.",
                "انقطع الاتصال. غادر الجلسة ثم انضم مجدداً.",
              )
            : (error || live.error) && errorText(error || live.error, t)
        }
      />
      <div className="room-layout">
        <section className="chat-panel room-chat" aria-label={t("Session chat", "محادثة الجلسة")}>
          <div className="participants">
            {participants.map((p) => (
              <span key={p.id} className={`chip ${p.isAI ? "ai" : ""}`}>
                {p.isAI && <Icon name="spark" size={14} />}
                {p.name}
              </span>
            ))}
          </div>
          <div className="messages" role="log" ref={log}>
            {messages.map((message, i) => (
              <div key={message.id || i} className={`message ${message.self ? "user" : "ai"}`}>
                <small className="who">{message.name}</small>
                {message.text}
                {message.isAI && (
                  <button
                    className="listen-btn"
                    aria-label={t("Read this reply", "قراءة الرد")}
                    disabled={capturing}
                    onClick={() => play(replyClip(message.text, message.audioUrl))}
                  >
                    <Icon name="volume" size={17} />
                  </button>
                )}
              </div>
            ))}
            {typing && <div className="message ai typing">…</div>}
          </div>
          <form className="chat-input" onSubmit={send}>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              maxLength={2000}
              placeholder="Type in English…"
              dir="ltr"
              aria-label={t("Session message", "رسالة للجلسة")}
              disabled={!ready || busy}
            />
            <button
              type="submit"
              disabled={!ready || busy || !input.trim()}
              aria-label={t("Send", "إرسال")}
            >
              <Icon name="send" />
            </button>
          </form>
        </section>
        <aside className="panel invite-panel">
          <h2>{t("English practice", "تدريب الإنجليزية")}</h2>
          <p role="status">
            {!connected
              ? t("Connecting to the session…", "جارٍ الاتصال بالجلسة…")
              : !ready
                ? t("Waiting for your friend to join…", "بانتظار انضمام صديقك…")
                : t("Your friend is here.", "صديقك هنا.")}
          </p>
          <audio ref={live.remoteAudio} />
          {ready && live.supported && (
            <div className="room-voice-controls">
              <p>
                {canAskByVoice
                  ? t(
                      "Turn on your microphone to talk with your friend. Enable voice practice to send your speech to the tutor after each pause.",
                      "شغّل الميكروفون للتحدّث مع صديقك. فعّل التدريب الصوتي لإرسال كلامك إلى المساعد بعد كل توقّف.",
                    )
                  : t(
                      "Turn on your microphone to talk live with your friend. Type a message to ask the tutor.",
                      "شغّل الميكروفون للتحدّث مباشرة مع صديقك، أو اكتب رسالة إلى المساعد.",
                    )}
              </p>
              <button
                className="secondary-btn"
                aria-pressed={live.micState === "on"}
                disabled={live.micState === "starting"}
                onClick={live.micState === "on" ? muteMicrophone : live.unmute}
              >
                <Icon name="mic" size={18} />
                {live.micState === "on"
                  ? t("Mute microphone", "اكتم الميكروفون")
                  : t("Turn on microphone", "شغّل الميكروفون")}
              </button>
              {live.status === "connecting" && (
                <small role="status">
                  {t("Connecting live audio…", "جارٍ توصيل الصوت المباشر…")}
                </small>
              )}
              {["failed", "disconnected"].includes(live.status) && (
                <button className="secondary-btn" onClick={live.retry}>
                  {t("Reconnect live audio", "أعد توصيل الصوت المباشر")}
                </button>
              )}
              {live.playbackBlocked && (
                <button className="secondary-btn" onClick={live.playFriend}>
                  {t("Play friend audio", "شغّل صوت صديقك")}
                </button>
              )}
              {canAskByVoice && automatic.supported && (
                <button
                  className="primary-btn"
                  aria-pressed={automatic.enabled}
                  disabled={live.micState !== "on" || (!automatic.enabled && busy)}
                  onClick={() => {
                    if (automatic.enabled) stopAutomatic();
                    else {
                      setError(null);
                      void automatic.enable(live.microphone.current);
                    }
                  }}
                >
                  <Icon name={automatic.enabled ? "stop" : "mic"} size={18} />
                  {automatic.enabled
                    ? t("Stop voice practice", "أوقف التدريب الصوتي")
                    : t("Start voice practice", "ابدأ التدريب الصوتي")}
                </button>
              )}
              {automatic.enabled && (
                <small role="status">
                  {capturing
                    ? t("Recording your turn…", "جارٍ تسجيل كلامك…")
                    : speaking
                      ? t("The tutor is speaking…", "المساعد يتحدّث…")
                      : t("Listening for your next turn…", "المساعد يستمع إلى دورك التالي…")}
                </small>
              )}
              {canAskByVoice && !automatic.enabled && (
                <button
                  className="primary-btn record-button"
                  disabled={!recorder.recording && (busy || live.micState !== "on")}
                  aria-pressed={recorder.recording}
                  onClick={toggleRecording}
                >
                  <Icon name={recorder.recording ? "stop" : "spark"} size={18} />
                  {recorder.recording
                    ? t("Stop and send to tutor", "أوقف وأرسل للمساعد")
                    : t("Ask the tutor", "اسأل المساعد")}
                </button>
              )}
              {uploading && !capturing && (
                <small role="status">{t("Sending recording…", "جارٍ إرسال التسجيل…")}</small>
              )}
            </div>
          )}
          {ready && !live.supported && (
            <p>
              {t(
                "Live audio needs a supported browser on HTTPS or localhost.",
                "يتطلّب الصوت المباشر متصفحاً مدعوماً واتصال HTTPS أو خادماً محلياً.",
              )}
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}
