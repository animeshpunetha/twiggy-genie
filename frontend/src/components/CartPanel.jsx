import { useState } from "react";

import { request } from "../api.js";
import { rupees } from "../toolLabels.js";
import Icon from "./Icon.jsx";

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
    <section aria-label="Cart" className="mx-auto max-w-md">
      <h2 className="text-lg font-semibold tracking-tight">Your cart</h2>
      {!cart?.items.length ? (
        <div className="mt-4 rounded-2xl bg-soft px-6 py-10 text-center text-sm text-muted">
          <Icon name="bag" className="mx-auto mb-3 size-7" />
          Nothing here yet. Ask Genie for a dish.
        </div>
      ) : (
        <>
          <p className="mt-1 text-sm text-muted">
            {cart.restaurant.name}, about {cart.eta_minutes} min
          </p>
          <ul className="mt-4 divide-y divide-line border-t border-line">
            {cart.items.map((item) => (
              <li key={item.dish_id} className="py-4">
                <div className="flex justify-between gap-3">
                  <span className="font-medium">{item.name}</span>
                  <span className="tabular-nums">{rupees(item.line_total)}</span>
                </div>
                <div className="mt-3 flex w-fit items-center rounded-full border border-line">
                  <QuantityButton
                    label={`One less ${item.name}`}
                    disabled={busy}
                    onClick={() => setQuantity(item, item.quantity - 1)}
                  >
                    <Icon name="minus" className="size-4" />
                  </QuantityButton>
                  <span className="min-w-6 text-center text-sm font-medium tabular-nums">{item.quantity}</span>
                  <QuantityButton
                    label={`One more ${item.name}`}
                    disabled={busy}
                    onClick={() => setQuantity(item, item.quantity + 1)}
                  >
                    <Icon name="plus" className="size-4" />
                  </QuantityButton>
                </div>
              </li>
            ))}
          </ul>
          <p className="flex justify-between border-t border-line pt-4 text-lg font-semibold">
            <span>Total</span>
            <span className="tabular-nums">{rupees(cart.total)}</span>
          </p>
          <p className="mt-2 text-sm text-muted">Tell Genie "order it" when you're ready.</p>
        </>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-chilli">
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
      className="flex size-10 items-center justify-center rounded-full transition-colors hover:bg-soft disabled:opacity-40"
      {...props}
    >
      {children}
    </button>
  );
}
