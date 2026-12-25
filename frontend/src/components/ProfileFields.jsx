import { useState } from "react";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS = { veg: "Vegetarian", eggetarian: "Eggetarian", jain: "Jain", nonveg: "Non-vegetarian" };
const ALLERGENS = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"];

export const EMPTY_PROFILE = {
  city: "Bengaluru",
  diet: "veg",
  address: "",
  allergens: [],
  default_budget: null,
};

/** The profile part of a form, used for both sign-up and settings. */
export default function ProfileFields({ profile, onChange }) {
  const set = (field, value) => onChange({ ...profile, [field]: value });
  // Kept as typed text. Turning it into a list on every key press would eat the commas.
  const [other, setOther] = useState(() =>
    profile.allergens.filter((allergen) => !ALLERGENS.includes(allergen)).join(", "),
  );
  const known = profile.allergens.filter((allergen) => ALLERGENS.includes(allergen));

  function setAllergens(knownAllergens, otherText) {
    const others = otherText.split(",").map((word) => word.trim()).filter(Boolean);
    set("allergens", [...knownAllergens, ...others]);
  }

  function toggle(allergen) {
    const next = known.includes(allergen)
      ? known.filter((name) => name !== allergen)
      : [...known, allergen];
    setAllergens(next, other);
  }

  return (
    <>
      <div className="grid grid-cols-2 gap-3">
        <label className="label">
          City
          <select className="field" value={profile.city} onChange={(e) => set("city", e.target.value)}>
            {CITIES.map((city) => (
              <option key={city}>{city}</option>
            ))}
          </select>
        </label>
        <label className="label">
          Diet
          <select className="field" value={profile.diet} onChange={(e) => set("diet", e.target.value)}>
            {Object.entries(DIETS).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>

      <label className="label">
        Delivery address
        <input
          className="field"
          value={profile.address}
          maxLength={300}
          placeholder="Flat, street, area"
          onChange={(e) => set("address", e.target.value)}
        />
      </label>

      <fieldset>
        <legend className="label">Allergies</legend>
        <div className="mt-1.5 flex flex-wrap gap-2">
          {ALLERGENS.map((allergen) => (
            <label
              key={allergen}
              className="flex min-h-10 cursor-pointer items-center rounded-full border border-line bg-white px-3.5 text-sm transition-colors hover:bg-soft has-checked:border-ink has-checked:bg-ink has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-leaf"
            >
              <input
                type="checkbox"
                className="sr-only"
                checked={known.includes(allergen)}
                onChange={() => toggle(allergen)}
              />
              {allergen.replace("_", " ")}
            </label>
          ))}
        </div>
        <input
          className="field mt-3"
          aria-label="Other allergies, separated by commas"
          placeholder="Others, separated by commas"
          value={other}
          onChange={(e) => {
            setOther(e.target.value);
            setAllergens(known, e.target.value);
          }}
        />
      </fieldset>

      <label className="label">
        Usual budget per order, in ₹ <span className="font-normal text-muted">(optional)</span>
        <input
          className="field"
          type="number"
          min="1"
          value={profile.default_budget ?? ""}
          onChange={(e) => set("default_budget", e.target.value ? Number(e.target.value) : null)}
        />
      </label>
    </>
  );
}
