import { rupees } from "../toolLabels.js";

/** Dishes, quantities and the total. Used by the preview and the order. */
export default function ItemList({ items, total }) {
  return (
    <ul className="space-y-2">
      {items.map((item) => (
        <li key={item.dish_id} className="flex gap-3">
          <span className="w-6 shrink-0 text-muted tabular-nums">{item.quantity}×</span>
          <span className="mr-auto min-w-0">{item.name}</span>
          <span className="tabular-nums">{rupees(item.line_total)}</span>
        </li>
      ))}
      <li className="flex justify-between border-t border-line pt-3 font-semibold">
        <span>Total</span>
        <span className="tabular-nums">{rupees(total)}</span>
      </li>
    </ul>
  );
}
