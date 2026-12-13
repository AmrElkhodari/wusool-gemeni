// A single send/receive audio stream. A fixed offerer avoids simultaneous offers.
export function createRoomPeer({ initiates, iceServers, send, onTrack, onState }) {
  const connection = new RTCPeerConnection({ iceServers });
  let transceiver = initiates ? connection.addTransceiver("audio") : null;
  let localTrack = null;
  let candidateQueue = [];
  let operations = Promise.resolve();
  let started = false;
  let closed = false;

  function serialize(operation) {
    operations = operations
      .then(() => {
        if (!closed) return operation();
      })
      .catch(() => {
        if (!closed) onState("failed");
      });
  }

  connection.onconnectionstatechange = () => {
    if (!closed) onState(connection.connectionState);
  };
  connection.ontrack = ({ streams, track }) => {
    if (!closed) onTrack(streams[0] || new MediaStream([track]));
  };
  connection.onicecandidate = ({ candidate }) => {
    if (!closed && candidate?.candidate) send({ type: "candidate", ...candidate.toJSON() });
  };

  async function publishDescription(description) {
    await connection.setLocalDescription(description);
    const { type, sdp } = connection.localDescription;
    if (!closed) send({ type, sdp });
  }

  async function offer(restart = false) {
    if ((started && !restart) || connection.signalingState !== "stable") return;
    onState("connecting");
    await publishDescription(await connection.createOffer({ iceRestart: restart }));
    started = true;
  }

  function candidateMatchesDescription(candidate) {
    const description = connection.remoteDescription;
    return (
      description &&
      (!candidate.usernameFragment ||
        description.sdp.includes(`a=ice-ufrag:${candidate.usernameFragment}`))
    );
  }

  function receive(signal) {
    serialize(async () => {
      if (signal.type === "start") {
        if (initiates) await offer(signal.restart);
        return;
      }
      if (signal.type === "candidate") {
        if (candidateMatchesDescription(signal)) {
          await connection.addIceCandidate(signal);
        } else if (candidateQueue.length < 64) {
          candidateQueue.push(signal);
        }
        return;
      }
      await connection.setRemoteDescription(signal);
      const queued = candidateQueue;
      candidateQueue = [];
      for (const candidate of queued) {
        if (candidateMatchesDescription(candidate)) await connection.addIceCandidate(candidate);
      }
      if (signal.type === "offer") {
        onState("connecting");
        transceiver = connection.getTransceivers()[0];
        transceiver.direction = "sendrecv";
        await transceiver.sender.replaceTrack(localTrack);
        await publishDescription(await connection.createAnswer());
      }
    });
  }

  function setTrack(track) {
    localTrack = track;
    serialize(async () => {
      if (transceiver) await transceiver.sender.replaceTrack(localTrack);
    });
  }

  function start(restart = false) {
    if (closed) return;
    if (initiates) serialize(() => offer(restart));
    else send({ type: "start", restart });
  }

  function close() {
    closed = true;
    connection.close();
  }

  return { receive, setTrack, start, close };
}
