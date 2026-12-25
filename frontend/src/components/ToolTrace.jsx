import { describeTool } from "../toolLabels.js";

const MARKS = { done: "✓", refused: "✕", running: "…" };

/** The readable list of what Genie did. Open while it works, folded afterwards. */
export default function ToolTrace({ tools, open }) {
  return (
    <details open={open} className="text-sm text-muted">
      <summary className="cursor-pointer py-1 font-semibold">
        {tools.length} {tools.length === 1 ? "step" : "steps"}
      </summary>
      <ol className="mt-1 space-y-1.5 border-l-2 border-line pl-3">
        {tools.map((tool, index) => {
          const { label, outcome, state } = describeTool(tool);
          return (
            <li key={index} className="flex gap-2">
              <span className={state === "refused" ? "text-chilli" : "text-leaf"} aria-label={state}>
                {MARKS[state]}
              </span>
              <span>
                {label}
                {outcome && <span className="text-ink"> → {outcome}</span>}
              </span>
            </li>
          );
        })}
      </ol>
    </details>
  );
}
