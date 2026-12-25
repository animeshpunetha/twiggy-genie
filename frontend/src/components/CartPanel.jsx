import { useState } from "react";

import { request } from "../api.js";
import { rupees } from "../toolLabels.js";

export default function CartPanel({ cart, token, busy, onChange }) {
  const [error, setError] = useState(null);

  async function setQuantity(item, quantity) {
    setError(null);
    try {
      const body = { dish_id: item.dish_id, quantity, mode: "set" };
      onChange(await request("/cart/items", { token, method: "POST", body }));
    } catch (problem) {
      setError(problem.message);
    }
  }

  return (
    <section aria-label="Cart">
      <h2 className="text-xl font-bold">Your cart</h2>
      {!cart?.items.length ? (
        <p className="mt-2 text-muted">Nothing here yet. Ask Genie for a dish.</p>
      ) : (
        <>
          <p className="mt-1 text-sm text-muted">
            {cart.restaurant.name}, about {cart.eta_minutes} min
          </p>
          <ul className="mt-3 divide-y divide-line">
            {cart.items.map((item) => (
              <li key={item.dish_id} className="py-3">
                <div className="flex justify-between gap-3">
                  <span className="font-semibold">{item.name}</span>
                  <span className="tabular-nums">{rupees(item.line_total)}</span>
                </div>
                <div className="mt-2 flex items-center gap-3">
                  <QuantityButton
                    label={`One less ${item.name}`}
                    disabled={busy}
                    onClick={() => setQuantity(item, item.quantity - 1)}
                  >
                    −
                  </QuantityButton>
                  <span className="min-w-5 text-center tabular-nums">{item.quantity}</span>
                  <QuantityButton
                    label={`One more ${item.name}`}
                    disabled={busy}
                    onClick={() => setQuantity(item, item.quantity + 1)}
                  >
                    +
                  </QuantityButton>
                </div>
              </li>
            ))}
          </ul>
          <p className="flex justify-between border-t-2 border-ink pt-3 text-lg font-bold">
            <span>Total</span>
            <span className="tabular-nums">{rupees(cart.total)}</span>
          </p>
          <p className="mt-2 text-sm text-muted">Tell Genie "order it" when you're ready.</p>
        </>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm font-semibold text-chilli">
          {error}
        </p>
      )}
    </section>
  );
}

function QuantityButton({ label, children, ...props }) {
  return (
    <button
      aria-label={label}
      className="size-9 rounded-lg border border-line bg-white text-lg font-bold hover:border-leaf disabled:opacity-50"
      {...props}
    >
      {children}
    </button>
  );
}
