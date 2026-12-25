import { useEffect, useRef, useState } from "react";

import { request } from "../api.js";
import { canListen, listen, speak } from "../voice.js";
import OrderCard from "./OrderCard.jsx";
import PreviewCard from "./PreviewCard.jsx";
import ToolTrace from "./ToolTrace.jsx";

const IDEAS = ["Something spicy under ₹300, within 30 minutes", "Kuch halka sa khana hai", "Something nice"];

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
      <div className="flex-1 overflow-y-auto px-4 py-6" role="log" aria-label="Chat with Genie">
        <div className="mx-auto max-w-2xl space-y-5">
          {messages.length === 0 && <Welcome token={token} profile={profile} onPick={send} />}
          {messages.map((message, index) =>
            message.role === "user" ? (
              <p
                key={index}
                className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-leaf px-4 py-2.5 whitespace-pre-wrap text-white"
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
    <div className="pt-6">
      <h2 className="text-3xl font-bold">What are you hungry for?</h2>
      {profile && (
        <p className="mt-2 text-muted">
          Delivering in {profile.city}. Diet: {profile.diet}. Avoiding:{" "}
          {profile.allergens.join(", ").replaceAll("_", " ") || "nothing"}.
        </p>
      )}
      <div className="mt-5 flex flex-wrap gap-2">
        {ideas.map((idea) => (
          <button key={idea} className="button-quiet text-left font-medium" onClick={() => onPick(idea)}>
            {idea}
          </button>
        ))}
      </div>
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
      {message.text && <p className="leading-relaxed whitespace-pre-wrap">{message.text}</p>}
      {message.error && (
        <p role="alert" className="font-semibold text-chilli">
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

  // A spoken message gets a spoken reply.
  async function talk() {
    setVoiceError(null);
    setListening(true);
    try {
      const heard = await listen();
      setListening(false);
      if (heard) speak(await onSend(heard));
    } catch (error) {
      setListening(false);
      setVoiceError(error.message);
    }
  }

  return (
    <form className="border-t border-line bg-white px-4 py-3" onSubmit={submit}>
      {voiceError && (
        <p role="alert" className="mx-auto mb-2 max-w-2xl text-sm font-semibold text-chilli">
          {voiceError}
        </p>
      )}
      <div className="mx-auto flex max-w-2xl gap-2">
        <input
          className="field mt-0"
          aria-label="Message to Genie"
          placeholder="Try: paneer under ₹300, not too spicy"
          maxLength={1000}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        {canListen && (
          <button type="button" className="button-quiet" onClick={talk} disabled={busy || listening}>
            {listening ? "Listening…" : "Speak"}
          </button>
        )}
        <button className="button" disabled={busy || !text.trim()}>
          Send
        </button>
      </div>
    </form>
  );
}
