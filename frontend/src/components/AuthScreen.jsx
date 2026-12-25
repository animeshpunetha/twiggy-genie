import { useState } from "react";

import { request } from "../api.js";
import ProfileFields, { EMPTY_PROFILE } from "./ProfileFields.jsx";

const DEMO_PROFILE = { diet: "veg", allergens: ["peanut"], city: "Bengaluru", budget: 500 };

export default function AuthScreen({ onLogIn }) {
  const [isNew, setIsNew] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [profile, setProfile] = useState(EMPTY_PROFILE);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function getToken(path, body) {
    setBusy(true);
    setError(null);
    try {
      const { token } = await request(path, { method: "POST", body });
      onLogIn(token);
    } catch (problem) {
      setError(problem.message);
      setBusy(false);
    }
  }

  function submit(event) {
    event.preventDefault();
    if (isNew) getToken("/auth/signup", { email, password, profile });
    else getToken("/auth/login", { email, password });
  }

  return (
    <div className="min-h-full lg:grid lg:grid-cols-[1fr_minmax(26rem,34rem)]">
      <section className="bg-leaf px-6 py-10 text-white lg:flex lg:flex-col lg:justify-center lg:px-16">
        <img src="/favicon.svg" alt="" className="mb-6 size-12 rounded-xl ring-1 ring-white/30" />
        <h1 className="max-w-lg text-4xl leading-tight font-bold text-balance lg:text-6xl">
          Tell Genie what you feel like eating
        </h1>
        <p className="mt-4 max-w-md text-lg text-white/85">
          Genie finds a dish, checks it against your diet and allergies, and orders only after you
          say yes.
        </p>
        <button
          className="mt-8 self-start rounded-lg bg-turmeric px-5 py-3 font-bold text-ink hover:brightness-105 disabled:opacity-60"
          disabled={busy}
          onClick={() => getToken("/eval/token", DEMO_PROFILE)}
        >
          Try it without an account
        </button>
        <p className="mt-2 text-sm text-white/75">
          Demo profile: vegetarian, peanut allergy, Bengaluru, ₹500 budget
        </p>
      </section>

      <section className="px-6 py-10 lg:flex lg:flex-col lg:justify-center lg:px-12">
        <h2 className="text-2xl font-bold">{isNew ? "Create your account" : "Welcome back"}</h2>
        <form className="mt-5 space-y-4" onSubmit={submit}>
          <label className="block font-semibold">
            Email
            <input
              className="field"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className="block font-semibold">
            Password{isNew && ", at least 8 characters"}
            <input
              className="field"
              type="password"
              autoComplete={isNew ? "new-password" : "current-password"}
              required
              minLength={isNew ? 8 : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {isNew && <ProfileFields profile={profile} onChange={setProfile} />}
          {error && (
            <p role="alert" className="font-semibold text-chilli">
              {error}
            </p>
          )}
          <button className="button w-full" disabled={busy}>
            {isNew ? "Create account" : "Log in"}
          </button>
        </form>
        <button
          className="mt-4 self-start py-2 font-semibold text-leaf underline underline-offset-4"
          onClick={() => {
            setIsNew(!isNew);
            setError(null);
          }}
        >
          {isNew ? "I already have an account" : "Create a new account"}
        </button>
      </section>
    </div>
  );
}
