import ItemList from "./ItemList.jsx";

export default function PreviewCard({ preview, canConfirm, onConfirm }) {
  const { cart } = preview;
  return (
    <section className="card max-w-md space-y-3" aria-label="Order preview">
      <div>
        <h3 className="font-bold">{cart.restaurant.name}</h3>
        <p className="text-sm text-muted">
          {cart.eta_minutes} min to {preview.delivery_address}
        </p>
      </div>
      <ItemList items={cart.items} total={cart.total} />
      {preview.warnings.map((warning) => (
        <p key={warning} className="rounded-lg bg-turmeric/25 px-3 py-2 text-sm">
          {warning}
        </p>
      ))}
      {canConfirm && (
        <button className="button w-full" onClick={onConfirm}>
          Yes, place the order
        </button>
      )}
    </section>
  );
}
