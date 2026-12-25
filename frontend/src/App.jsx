import { useCallback, useEffect, useState } from "react";

import { request } from "./api.js";
import AuthScreen from "./components/AuthScreen.jsx";
import CartPanel from "./components/CartPanel.jsx";
import Chat from "./components/Chat.jsx";
import Icon from "./components/Icon.jsx";
import Settings from "./components/Settings.jsx";
import { useChat } from "./useChat.js";

const TOKEN_KEY = "twiggy-token";

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));

  function logIn(newToken) {
    localStorage.setItem(TOKEN_KEY, newToken);
    setToken(newToken);
  }

  function logOut() {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.clear();
    setToken(null);
  }

  return token ? <Home token={token} onLogOut={logOut} /> : <AuthScreen onLogIn={logIn} />;
}

function Home({ token, onLogOut }) {
  const [profile, setProfile] = useState(null);
  const [cart, setCart] = useState(null);
  const [showSettings, setShowSettings] = useState(false);
  const [showCart, setShowCart] = useState(false); // only matters on small screens

  const refreshCart = useCallback(
    () => request("/cart", { token }).then(setCart, () => {}),
    [token],
  );
  const chat = useChat(token, refreshCart);

  useEffect(() => {
    refreshCart();
    request("/profile", { token }).then(setProfile, (error) => {
      if (error.status === 401) onLogOut(); // the token has expired
    });
  }, [token]);

  const itemCount = cart?.items.reduce((sum, item) => sum + item.quantity, 0) ?? 0;

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex items-center gap-1 border-b border-line bg-white px-4 py-2">
        <img src="/favicon.svg" alt="" className="mr-2 size-7 max-sm:mr-auto" />
        <h1 className="mr-auto font-semibold tracking-tight max-sm:sr-only">Twiggy Genie</h1>
        <button
          className="button-plain"
          onClick={chat.startNew}
          disabled={chat.busy || chat.messages.length === 0}
        >
          <Icon name="plus" className="size-4.5" />
          New chat
        </button>
        <button className="button-plain" onClick={() => setShowSettings(true)}>
          <Icon name="user" className="size-4.5" />
          Profile
        </button>
        <button
          className="button-plain bg-soft lg:hidden"
          onClick={() => setShowCart(!showCart)}
          aria-expanded={showCart}
        >
          {showCart ? "Chat" : `Cart (${itemCount})`}
        </button>
      </header>

      <main className="flex min-h-0 flex-1">
        <div className={`min-w-0 flex-1 flex-col lg:flex ${showCart ? "hidden" : "flex"}`}>
          <Chat chat={chat} token={token} profile={profile} />
        </div>
        <aside
          className={`w-full overflow-y-auto p-6 lg:block lg:w-88 lg:border-l lg:border-line ${showCart ? "" : "hidden"}`}
        >
          <CartPanel cart={cart} token={token} busy={chat.busy} onChange={setCart} />
        </aside>
      </main>

      {showSettings && profile && (
        <Settings
          token={token}
          profile={profile}
          onSave={(saved) => {
            setProfile(saved);
            refreshCart();
          }}
          onClose={() => setShowSettings(false)}
          onLogOut={onLogOut}
        />
      )}
    </div>
  );
}
