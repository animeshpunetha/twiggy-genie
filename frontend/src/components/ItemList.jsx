import { rupees } from "../toolLabels.js";

/** Dishes, quantities and the total. Used by the preview and the order. */
export default function ItemList({ items, total }) {
  return (
    <ul className="space-y-1">
      {items.map((item) => (
        <li key={item.dish_id} className="flex justify-between gap-4">
          <span>
            {item.quantity} × {item.name}
          </span>
          <span className="tabular-nums">{rupees(item.line_total)}</span>
        </li>
      ))}
      <li className="flex justify-between border-t border-line pt-2 font-bold">
        <span>Total</span>
        <span className="tabular-nums">{rupees(total)}</span>
      </li>
    </ul>
  );
}
