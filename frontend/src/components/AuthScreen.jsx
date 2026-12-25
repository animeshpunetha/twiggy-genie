import { useState } from "react";

import { request } from "../api.js";
import Icon from "./Icon.jsx";
import PreviewCard from "./PreviewCard.jsx";
import ProfileFields, { EMPTY_PROFILE } from "./ProfileFields.jsx";

const DEMO_PROFILE = { diet: "veg", allergens: ["peanut"], city: "Bengaluru", budget: 500 };

// A real dish from the dataset, shown as an example of what Genie does.
const EXAMPLE = {
  delivery_address: "Bengaluru city centre",
  warnings: [],
  cart: {
    restaurant: { name: "Sweet Corner 85" },
    eta_minutes: 20,
    items: [{ dish_id: "D2114", name: "Mysore Masala Dosa (Regular)", quantity: 1, line_total: 272 }],
    total: 272,
  },
};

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
    <div className="min-h-full lg:grid lg:grid-cols-2">
      <section className="flex flex-col bg-soft px-6 py-8 lg:px-16">
        <div className="flex items-center gap-2 font-semibold tracking-tight">
          <img src="/favicon.svg" alt="" className="size-7" />
          Twiggy Genie
        </div>
        <div className="my-auto py-10 lg:py-16">
          <h1 className="max-w-lg text-4xl leading-[1.08] font-semibold tracking-tight text-balance lg:text-5xl">
            Tell Genie what you feel like eating
          </h1>
          <p className="mt-4 max-w-md text-lg text-muted">
            Genie finds a dish, checks it against your diet and allergies, and orders only after you
            say yes.
          </p>
          <button
            className="button mt-7"
            disabled={busy}
            onClick={() => getToken("/eval/token", DEMO_PROFILE)}
          >
            Try it without an account
            <Icon name="arrow" className="size-4.5" />
          </button>
          <p className="mt-3 text-sm text-muted">
            Demo profile: vegetarian, peanut allergy, Bengaluru, ₹500 budget
          </p>
          <div className="mt-12 hidden max-w-md space-y-4 lg:block" aria-hidden="true">
            <p className="ml-auto w-fit rounded-3xl bg-white px-4 py-2.5">
              Something spicy under ₹300, within 30 minutes
            </p>
            <PreviewCard preview={EXAMPLE} />
          </div>
        </div>
      </section>

      <section className="mx-auto flex w-full max-w-md flex-col justify-center px-6 py-10">
        <h2 className="text-2xl font-semibold tracking-tight">
          {isNew ? "Create your account" : "Welcome back"}
        </h2>
        <form className="mt-6 space-y-5" onSubmit={submit}>
          <label className="label">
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
          <label className="label">
            Password
            {isNew && <span className="font-normal text-muted"> (at least 8 characters)</span>}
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
            <p role="alert" className="text-sm text-chilli">
              {error}
            </p>
          )}
          <button className="button w-full" disabled={busy}>
            {isNew ? "Create account" : "Log in"}
          </button>
        </form>
        <button
          className="button-plain mt-2 text-muted hover:text-ink"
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
