import { useEffect, useRef, useState } from "react";

import { request } from "../api.js";
import { canListen, speak, stopSpeaking } from "../voice.js";
import Icon from "./Icon.jsx";
import OrderCard from "./OrderCard.jsx";
import PreviewCard from "./PreviewCard.jsx";
import ToolTrace from "./ToolTrace.jsx";
import VoiceInput from "./VoiceInput.jsx";

const IDEAS = ["Something spicy under ₹300, within 30 minutes", "Kuch halka sa khana hai", "Something nice"];

// Gemini sometimes adds Markdown bold, which would show up as stars.
const plain = (text) => text.replaceAll("**", "");

function ideaForNow() {
  const hour = new Date().getHours();
  if (hour >= 5 && hour < 11) return "A light South Indian breakfast";
  if (hour >= 11 && hour < 16) return "A quick lunch under ₹300";
  if (hour >= 16 && hour < 19) return "Street food for an evening snack";
  if (hour >= 19 && hour < 23) return "A mild dinner for two";
  return "A late-night dessert";
}

export default function Chat({ chat, token, profile }) {
  const { messages, busy, send } = chat;
  const end = useRef(null);

  useEffect(() => {
    end.current.scrollIntoView({ block: "end" });
  }, [messages, busy]);

  return (
    <>
      <div className="flex-1 overflow-y-auto px-4 py-8" role="log" aria-label="Chat with Genie">
        <div className="mx-auto max-w-2xl space-y-7">
          {messages.length === 0 && <Welcome token={token} profile={profile} onPick={send} />}
          {messages.map((message, index) =>
            message.role === "user" ? (
              <p
                key={index}
                className="ml-auto w-fit max-w-[85%] rounded-3xl bg-soft px-4 py-2.5 whitespace-pre-wrap"
              >
                {message.text}
              </p>
            ) : (
              <GenieMessage
                key={index}
                message={message}
                token={token}
                isLast={index === messages.length - 1}
                busy={busy}
                onConfirm={() => send("Yes, place the order")}
              />
            ),
          )}
          <div ref={end} />
        </div>
      </div>
      <Composer busy={busy} onSend={send} />
    </>
  );
}

function Welcome({ token, profile, onPick }) {
  const [hasOrders, setHasOrders] = useState(false);

  useEffect(() => {
    request("/orders", { token }).then(
      (orders) => setHasOrders(orders.length > 0),
      () => {},
    );
  }, [token]);

  const ideas = [...(hasOrders ? ["My usual, please"] : []), ideaForNow(), ...IDEAS];

  return (
    <div className="pt-[8vh]">
      <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">What are you hungry for?</h2>
      {profile && (
        <p className="mt-2 text-muted">
          Delivering in {profile.city}. Diet: {profile.diet}. Avoiding:{" "}
          {profile.allergens.join(", ").replaceAll("_", " ") || "nothing"}.
        </p>
      )}
      <ul className="mt-8 divide-y divide-line border-y border-line">
        {ideas.map((idea) => (
          <li key={idea}>
            <button
              className="group flex min-h-14 w-full items-center justify-between gap-4 text-left transition-colors hover:text-leaf"
              onClick={() => onPick(idea)}
            >
              {idea}
              <Icon name="arrow" className="size-4.5 text-muted transition-transform group-hover:translate-x-1" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function GenieMessage({ message, token, isLast, busy, onConfirm }) {
  const working = isLast && busy;
  const preview = message.tools.findLast((tool) => tool.name === "preview_order" && tool.result);
  const placing = message.tools.findLast((tool) => tool.name === "place_order" && tool.result);
  const order = placing?.result.order;
  const askAgain = placing?.result.result === "RECONFIRMATION_REQUIRED";

  return (
    <div className="max-w-[95%] space-y-3">
      {message.tools.length > 0 && <ToolTrace tools={message.tools} open={working} />}
      {message.text && <p className="leading-relaxed whitespace-pre-wrap">{plain(message.text)}</p>}
      {message.error && (
        <p role="alert" className="text-chilli">
          {message.error}
        </p>
      )}
      {working && !message.text && <p className="animate-pulse text-muted">Genie is working on it…</p>}
      {order && <OrderCard order={order} token={token} />}
      {preview && !order && (
        <PreviewCard preview={preview.result} canConfirm={isLast && !busy} onConfirm={onConfirm} />
      )}
      {askAgain && isLast && !busy && (
        <button className="button" onClick={onConfirm}>
          Yes, I'm sure. Place the order
        </button>
      )}
    </div>
  );
}

function Composer({ busy, onSend }) {
  const [text, setText] = useState("");
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState(null);

  function submit(event) {
    event.preventDefault();
    if (busy || !text.trim()) return;
    onSend(text.trim());
    setText("");
  }

  function startVoice() {
    stopSpeaking(); // so Genie doesn't hear itself
    setVoiceError(null);
    setListening(true);
  }

  // A spoken message is sent as soon as the speaker pauses, and gets a spoken reply.
  async function finishVoice(heard, error) {
    setListening(false);
    if (heard) speak(plain(await onSend(heard)));
    else setVoiceError(error);
  }

  return (
    <form className="px-4 pt-2 pb-4" onSubmit={submit}>
      <div className="mx-auto flex max-w-2xl items-center gap-1 rounded-3xl border border-line bg-white p-1.5 shadow-[0_2px_12px_rgb(18_21_18/0.07)] focus-within:border-muted">
        {listening ? (
          <VoiceInput onDone={finishVoice} onCancel={() => setListening(false)} />
        ) : (
          <>
            <input
              className="min-h-11 min-w-0 flex-1 bg-transparent px-3 text-base outline-none placeholder:text-muted"
              aria-label="Message to Genie"
              placeholder="Try: paneer under ₹300, not too spicy"
              maxLength={1000}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            {canListen && (
              <button
                type="button"
                className="button-plain rounded-full"
                aria-label="Speak"
                title="Speak to Genie"
                onClick={startVoice}
                disabled={busy}
              >
                <Icon name="mic" />
              </button>
            )}
            <button
              className="button size-11 rounded-full p-0"
              aria-label="Send"
              disabled={busy || !text.trim()}
            >
              <Icon name="send" />
            </button>
          </>
        )}
      </div>
      {listening && (
        <p className="mt-2 text-center text-sm text-muted">
          Your message is sent when you stop talking.
        </p>
      )}
      {voiceError && (
        <p role="alert" className="mt-2 text-center text-sm text-chilli">
          {voiceError}
        </p>
      )}
    </form>
  );
}
