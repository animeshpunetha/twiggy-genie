import { describeTool } from "../toolLabels.js";
import Icon from "./Icon.jsx";

/** The readable list of what Genie did. Open while it works, folded afterwards. */
export default function ToolTrace({ tools, open }) {
  return (
    <details open={open} className="group text-sm text-muted">
      <summary className="-ml-1 inline-flex cursor-pointer list-none items-center gap-1 rounded-lg px-1 py-1.5 font-medium hover:text-ink [&::-webkit-details-marker]:hidden">
        <Icon name="chevron" className="size-4 transition-transform group-open:rotate-90" />
        {tools.length} {tools.length === 1 ? "step" : "steps"}
      </summary>
      <ol className="mt-1 space-y-2 rounded-2xl bg-soft px-4 py-3">
        {tools.map((tool, index) => {
          const { label, outcome, state } = describeTool(tool);
          return (
            <li key={index} className="flex gap-2.5">
              <StepMark state={state} />
              <span>
                <span className="text-ink">{label}</span>
                {outcome && <span className="block">{outcome}</span>}
              </span>
            </li>
          );
        })}
      </ol>
    </details>
  );
}

function StepMark({ state }) {
  return (
    <span role="img" aria-label={state} className="flex h-5 items-center">
      {state === "running" && <span className="mx-1 size-2 animate-pulse rounded-full bg-muted" />}
      {state === "done" && <Icon name="check" className="size-4 text-leaf" />}
      {state === "refused" && <Icon name="close" className="size-4 text-chilli" />}
    </span>
  );
}
