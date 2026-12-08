import { useState } from "react";
import { ChevronDown, ExternalLink } from "lucide-react";
import {
  type ExplainRef,
  type StateBudgetDetail,
  resolveExplain,
} from "@/config/stateBudgetSankey";
import { useExplain } from "@/components/sbs/useExplain";

interface Props {
  stateData: StateBudgetDetail;
  explainRef: ExplainRef | null;
  name: string;
  /** Smaller type for ledger rows. */
  compact?: boolean;
}

/**
 * "What this is": a plain sentence summarized from official text, the official text itself
 * behind a disclosure, the source, and any abbreviations in the name spelled out. Falls back
 * to the item's program, then its agency, and says so.
 */
export default function ExplainBlock({ stateData, explainRef, name, compact = false }: Props) {
  const abbr = stateData.meta.abbr;
  const ex = useExplain(abbr, explainRef !== null);
  const [showQuote, setShowQuote] = useState(false);
  const text = compact ? "text-[11.5px]" : "text-[12.5px]";

  if (!explainRef) return null;
  if (ex.status === "idle" || ex.status === "loading") {
    return <div className={`${text} text-slate-500`}>Loading description...</div>;
  }
  if (ex.status === "error") {
    return (
      <div className={`${text} text-slate-600`}>
        Could not load the description.{" "}
        <button type="button" onClick={ex.retry} className="font-semibold text-cobalt hover:underline">
          Try again
        </button>
      </div>
    );
  }

  const r = resolveExplain(ex.data, explainRef, stateData, name);
  const label =
    r.level === "own" || r.level === null
      ? "What this is"
      : `Part of ${r.parentName ?? (r.level === "program" ? "its program" : "its agency")}`;

  return (
    <div className={`${text} leading-relaxed text-charcoal`}>
      <div className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">{label}</div>
      {r.entry ? (
        <>
          <p className="mt-0.5 max-w-[68ch]">{r.entry.plain}</p>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-500">
            <span>
              Summarized from{" "}
              {r.source?.url ? (
                <a
                  href={r.source.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-cobalt hover:underline"
                  onClick={(e) => e.stopPropagation()}
                >
                  {r.source.doc}
                  <ExternalLink className="ml-0.5 inline h-3 w-3 align-[-1px]" />
                </a>
              ) : (
                (r.source?.doc ?? "the official source")
              )}
              {r.entry.loc ? `, ${r.entry.loc}` : ""}
            </span>
            <button
              type="button"
              aria-expanded={showQuote}
              onClick={(e) => {
                e.stopPropagation();
                setShowQuote((v) => !v);
              }}
              className="inline-flex items-center gap-0.5 font-semibold text-cobalt hover:underline"
            >
              {showQuote ? "Hide official text" : "Official text"}
              <ChevronDown className={`h-3 w-3 transition-transform ${showQuote ? "rotate-180" : ""}`} />
            </button>
          </div>
          {showQuote && (
            <blockquote className="mt-1.5 max-w-[72ch] border-l-2 border-carolina/60 pl-3 text-[11.5px] text-slate-700">
              {r.entry.quote}
            </blockquote>
          )}
        </>
      ) : (
        <p className="mt-0.5 text-slate-500">No official description found for this item.</p>
      )}
      {r.abbrevs.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-600">
          {r.abbrevs.map((a) => (
            <span key={a.term}>
              <strong className="font-semibold text-charcoal">{a.term}</strong> {a.x}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
