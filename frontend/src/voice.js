/** Voice uses the browser's own speech features, so it needs no extra API or key. */

const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition;

export const canListen = Boolean(Recognition); // Chrome, Edge and Safari, but not Firefox

/** Listens for one sentence. Resolves with the text, or "" if nothing was heard. */
export function listen() {
  window.speechSynthesis.cancel(); // so Genie doesn't hear itself
  return new Promise((resolve, reject) => {
    const recognition = new Recognition();
    recognition.lang = "en-IN"; // Indian English, which also copes with common Hindi words
    recognition.onresult = (event) => resolve(event.results[0][0].transcript);
    recognition.onerror = (event) => {
      if (event.error === "not-allowed") reject(new Error("Allow the microphone to talk to Genie."));
      else if (event.error !== "no-speech") reject(new Error("Voice isn't working. Please type instead."));
    };
    recognition.onend = () => resolve("");
    recognition.start();
  });
}

export function speak(text) {
  const speech = new SpeechSynthesisUtterance(text.replaceAll("₹", "rupees "));
  speech.lang = "en-IN";
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(speech);
}
