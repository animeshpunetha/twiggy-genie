import { useEffect, useState } from "react";

import { request, stream } from "../api.js";
import ItemList from "./ItemList.jsx";

const STAGES = {
  PLACED: "Placed",
  ACCEPTED: "Accepted",
  PREPARING: "Preparing",
  OUT_FOR_DELIVERY: "On the way",
  DELIVERED: "Delivered",
};

/** A placed order. The server pushes each new status, so the card updates by itself. */
export default function OrderCard({ order: placedOrder, token }) {
  const [order, setOrder] = useState(placedOrder);
  const [error, setError] = useState(null);

  useEffect(() => {
    const stop = new AbortController();
    stream(`/orders/${placedOrder.id}/events`, { token, signal: stop.signal }, setOrder).catch(() => {
      if (!stop.signal.aborted) setError("Live updates stopped. Reload the page to continue.");
    });
    return () => stop.abort();
  }, [placedOrder.id, token]);

  async function cancel() {
    try {
      setOrder(await request(`/orders/${order.id}/cancel`, { token, method: "POST" }));
    } catch (problem) {
      setError(problem.message);
    }
  }

  const cancelled = order.status === "CANCELLED";
  const stages = Object.keys(STAGES);
  const current = stages.indexOf(order.status);

  return (
    <section className="card max-w-md space-y-4" aria-label="Your order">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="font-semibold">{order.restaurant_name}</h3>
        <p role="status" className={`text-sm font-medium ${cancelled ? "text-chilli" : "text-leaf"}`}>
          {cancelled ? "Cancelled" : STAGES[order.status]}
        </p>
      </div>
      {!cancelled && (
        <div className="grid grid-cols-5 gap-1" aria-hidden="true">
          {stages.map((stage, index) => (
            <div
              key={stage}
              className={`h-1 rounded-full transition-colors ${index <= current ? "bg-leaf" : "bg-line"}`}
            />
          ))}
        </div>
      )}
      <ItemList items={order.items} total={order.total} />
      <p className="text-sm text-muted">
        {order.eta_minutes} min to {order.delivery_address}.
        {order.can_cancel && " In this demo, each stage takes 30 seconds."}
      </p>
      {order.can_cancel && (
        <button className="button-quiet w-full" onClick={cancel}>
          Cancel order
        </button>
      )}
      {error && (
        <p role="alert" className="text-sm text-chilli">
          {error}
        </p>
      )}
    </section>
  );
}
