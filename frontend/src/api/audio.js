export function audioForm(audio, fields = {}) {
  const extensions = {
    "audio/webm": "webm",
    "audio/mp4": "m4a",
    "audio/ogg": "ogg",
  };
  const extension = extensions[audio.type.split(";")[0]] || "webm";
  const form = new FormData();
  form.append("audio", audio, `speech.${extension}`);
  for (const [key, value] of Object.entries(fields)) if (value) form.append(key, value);
  return form;
}
