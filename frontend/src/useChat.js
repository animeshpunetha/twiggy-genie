import { useEffect, useState } from "react";

import { stream } from "./api.js";

const STORAGE_KEY = "twiggy-chat";

function newChat() {
  return { id: crypto.randomUUID(), messages: [] };
}

function savedChat() {
  return JSON.parse(sessionStorage.getItem(STORAGE_KEY)) ?? newChat();
}

/** Applies one server event to Genie's message. Returns a new object, as React expects. */
function applyEvent(message, event) {
  switch (event.type) {
    case "text":
      return { ...message, text: message.text + event.text };
    case "tool_call":
      return { ...message, tools: [...message.tools, event] };
    case "tool_result":
      // Tools run one at a time, so a result always belongs to the last call.
      return { ...message, tools: [...message.tools.slice(0, -1), { ...message.tools.at(-1), ...event }] };
    case "error":
      return { ...message, error: event.message };
    default:
      return message;
  }
}

/** The conversation with Genie. onToolResult runs after each tool, so the cart can refresh. */
export function useChat(token, onToolResult) {
  const [chat, setChat] = useState(savedChat);
  const [busy, setBusy] = useState(false);

  // Keeps the conversation when the page is reloaded.
  useEffect(() => {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(chat));
  }, [chat]);

  function updateLast(change) {
    setChat((chat) => ({
      ...chat,
      messages: [...chat.messages.slice(0, -1), change(chat.messages.at(-1))],
    }));
  }

  /** Sends one message and returns Genie's full reply. */
  async function send(text) {
    let reply = "";
    setBusy(true);
    setChat((chat) => ({
      ...chat,
      messages: [
        ...chat.messages,
        { role: "user", text },
        { role: "genie", text: "", tools: [], error: null },
      ],
    }));
    try {
      const body = { message: text, conversation_id: chat.id };
      await stream("/chat", { token, method: "POST", body }, (event) => {
        updateLast((message) => applyEvent(message, event));
        if (event.type === "text") reply += event.text;
        if (event.type === "tool_result") onToolResult();
      });
    } catch (error) {
      updateLast((message) => ({ ...message, error: error.message }));
    }
    setBusy(false);
    return reply;
  }

  return { messages: chat.messages, busy, send, startNew: () => setChat(newChat()) };
}
