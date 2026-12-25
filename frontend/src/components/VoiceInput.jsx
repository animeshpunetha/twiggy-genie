import { useEffect, useRef, useState } from "react";

import { startListening } from "../voice.js";
import Icon from "./Icon.jsx";
import SoundBars from "./SoundBars.jsx";

/** Replaces the text box while the microphone is on. */
export default function VoiceInput({ onDone, onCancel }) {
  const [text, setText] = useState("");
  const session = useRef(null);

  useEffect(() => {
    session.current = startListening({ onText: setText, onEnd: onDone });
    return () => session.current.cancel();
  }, []);

  useEffect(() => {
    const onKey = (event) => event.key === "Escape" && onCancel();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);

  return (
    <>
      <button type="button" className="button-plain rounded-full" aria-label="Cancel" onClick={onCancel}>
        <Icon name="close" />
      </button>
      <SoundBars />
      <p className="line-clamp-2 min-w-0 flex-1 px-2 leading-snug" role="status">
        {text || <span className="text-muted">Listening, speak now</span>}
      </p>
      <button
        type="button"
        className="button size-11 rounded-full p-0"
        aria-label="Send now"
        disabled={!text}
        onClick={() => session.current.finish()}
      >
        <Icon name="send" />
      </button>
    </>
  );
}
