export const microphoneSupported = () => Boolean(navigator.mediaDevices?.getUserMedia);

export const openMicrophone = () =>
  navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  });

export const stopMicrophone = (stream) => stream?.getTracks().forEach((track) => track.stop());
