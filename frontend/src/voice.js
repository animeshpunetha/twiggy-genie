/** Voice uses the browser's own speech features, so it needs no extra API or key. */

const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition;

export const canListen = Boolean(Recognition); // Chrome, Edge and Safari, but not Firefox

const ERRORS = {
  "not-allowed": "Allow the microphone in your browser to talk to Genie.",
  "no-speech": "I didn't hear anything. Press the microphone and try again.",
  "audio-capture": "No microphone was found.",
};

/**
 * Turns one spoken sentence into text. onText gets the words so far, again and again. onEnd gets
 * the final text once the speaker pauses, or "" and an error message.
 */
export function startListening({ onText, onEnd }) {
  const recognition = new Recognition();
  let text = "";
  let error = null;

  recognition.lang = "en-IN"; // Indian English, which also copes with common Hindi words
  recognition.interimResults = true;
  recognition.onresult = (event) => {
    text = Array.from(event.results, (result) => result[0].transcript).join("");
    onText(text);
  };
  recognition.onerror = (event) => {
    error = ERRORS[event.error] ?? "Voice isn't working. Please type instead.";
  };
  recognition.onend = () => onEnd(text.trim(), error ?? ERRORS["no-speech"]);
  recognition.start();

  return {
    finish: () => recognition.stop(), // onEnd follows, with the words heard so far
    cancel: () => {
      recognition.onend = null;
      recognition.abort();
    },
  };
}

/**
 * Measures how loud each pitch is, for the sound bars. Phones and Safari can't share the
 * microphone with speech recognition, so there it returns null.
 */
export async function openSoundMeter() {
  if (!navigator.userAgentData || navigator.userAgentData.mobile) return null;
  const microphone = await navigator.mediaDevices.getUserMedia({ audio: true }).catch(() => null);
  if (!microphone) return null;

  const audio = new AudioContext();
  const analyser = audio.createAnalyser();
  analyser.fftSize = 512;
  audio.createMediaStreamSource(microphone).connect(analyser);
  const levels = new Uint8Array(analyser.frequencyBinCount);

  return {
    /** Levels from 0 (silent) to 255, lowest pitch first. */
    read() {
      analyser.getByteFrequencyData(levels);
      return levels;
    },
    close() {
      microphone.getTracks().forEach((track) => track.stop());
      audio.close();
    },
  };
}

export function speak(text) {
  const speech = new SpeechSynthesisUtterance(text.replaceAll("₹", "rupees "));
  speech.lang = "en-IN";
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(speech);
}

export function stopSpeaking() {
  window.speechSynthesis.cancel();
}
