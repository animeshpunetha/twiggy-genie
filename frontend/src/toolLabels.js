// Turns tool calls into plain words for the "what Genie did" list.

const rupees = (amount) => `₹${amount.toLocaleString("en-IN")}`;

function searchLabel(args) {
  const parts = [
    args.query && `"${args.query}"`,
    args.cuisine,
    args.veg_only && "vegetarian",
    args.min_spice && `spice ${args.min_spice} or more`,
    args.max_spice != null && `spice ${args.max_spice} or less`,
    args.max_price && `up to ${rupees(args.max_price)}`,
    args.max_eta_minutes && `within ${args.max_eta_minutes} min`,
    args.min_rating && `rated ${args.min_rating}+`,
  ].filter(Boolean);
  return `Search for ${parts.join(", ") || "restaurants"}`;
}

function cartLabel(args) {
  if (args.quantity === 0) return "Remove a dish from the cart";
  if (args.mode === "set") return `Set the quantity to ${args.quantity ?? 1}`;
  return "Add a dish to the cart";
}

const LABELS = {
  search_restaurants: searchLabel,
  get_menu: () => "Open a menu",
  add_to_cart: cartLabel,
  view_cart: () => "Look at the cart",
  preview_order: () => "Preview the order",
  place_order: () => "Place the order",
  track_order: () => "Check the order status",
  cancel_order: () => "Cancel the order",
};

const OUTCOMES = {
  search_restaurants: (result) => {
    const blocked = result.blocked_dishes ? `, ${result.blocked_dishes} unsafe dishes left out` : "";
    return `${result.total_restaurants} restaurants${blocked}`;
  },
  get_menu: (result) => `${result.restaurant.name}, ${result.dishes.length} dishes`,
  add_to_cart: (result) => `cart total ${rupees(result.total)}`,
  view_cart: (result) => (result.items.length ? `total ${rupees(result.total)}` : "empty"),
  preview_order: (result) => `total ${rupees(result.cart.total)}, not ordered yet`,
  place_order: (result) => (result.result === "PLACED" ? "placed" : "needs a second yes"),
  track_order: (result) => result.status.toLowerCase().replaceAll("_", " "),
  cancel_order: () => "done",
};

/** "Error executing tool add_to_cart: ALLERGEN_BLOCKED: Vada Pav..." -> "Vada Pav..." */
function cleanError(error) {
  return error.replace(/^(Error executing tool \w+: )?([A-Z_]+: )?/, "");
}

export function describeTool({ name, arguments: args, result, error }) {
  return {
    label: LABELS[name]?.(args) ?? name,
    outcome: error ? cleanError(error) : result && OUTCOMES[name]?.(result),
    state: error ? "refused" : result ? "done" : "running",
  };
}

export { rupees };
