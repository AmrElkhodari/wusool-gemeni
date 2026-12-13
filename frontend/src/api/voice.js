import { audioForm } from "./audio";
import { request } from "./client";
export const getVoiceCapabilities = () => request("/voice/capabilities");

export const transcribeAudio = (audio, lang) =>
  request("/voice/stt", { method: "POST", form: audioForm(audio, { lang }) });
export const voiceChat = (audio, context, signal) =>
  request("/voice/chat", { method: "POST", form: audioForm(audio, context), signal });
export const synthesizeSpeech = async (text, lang, signal) =>
  (await request("/voice/tts", { method: "POST", body: { text, lang }, raw: true, signal })).blob();
