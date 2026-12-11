// Shared chrome for the immigrant-hr1-coverage embeds: card, eyebrow, state picker, segmented toggle, slider with
// named ticks, copy buttons. Components only (no exported consts) so hot reload keeps working.
import { useState, type ReactNode } from "react";
import type { IhcStatesFile } from "@/config/immigrantCoverage";
import { ihcToolUrl, setIhc, useIhc, useIhcAnchor } from "@/lib/ihcState";

export function Card({ children, className = "", id, loading = false }: { children: ReactNode; className?: string; id?: string; loading?: boolean }) {
  useIhcAnchor(id, !loading);
  return (
    <section id={id} className={"not-prose my-10 scroll-mt-20 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_0_rgba(15,23,42,0.03)] sm:p-7 " + className}>
      {children}
    </section>
  );
}

export function Eyebrow({ children, anchor }: { children: ReactNode; anchor?: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <div className="font-sans text-[11px] font-semibold uppercase tracking-[0.1em] text-steel">{children}</div>
      {anchor && <ToolLink anchor={anchor} />}
    </div>
  );
}

/** "Link to this tool": copies the tool's clean public address (no scenario), for a PDF, an email or a slide. */
export function ToolLink({ anchor }: { anchor: string }) {
  const [ok, setOk] = useState(false);
  const url = ihcToolUrl(anchor);
  return (
    <a
      href={url}
      aria-label="Copy a link to this tool"
      title={url}
      onClick={async (e) => {
        e.preventDefault();
        try {
          await navigator.clipboard.writeText(ihcToolUrl(anchor));
          setOk(true);
          setTimeout(() => setOk(false), 1600);
        } catch {
          window.prompt("Copy this link:", ihcToolUrl(anchor));
        }
      }}
      className="inline-flex items-center gap-1 font-sans text-[11.5px] font-semibold text-cobalt/80 no-underline hover:text-cobalt hover:underline"
    >
      <svg aria-hidden="true" viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
        <path d="M6.8 9.2a3 3 0 0 0 4.2 0l2.2-2.2a3 3 0 0 0-4.2-4.2L8 3.8" />
        <path d="M9.2 6.8a3 3 0 0 0-4.2 0L2.8 9a3 3 0 0 0 4.2 4.2l1-1" />
      </svg>
      {ok ? "Link copied" : "Link to this tool"}
    </a>
  );
}

export function StatePicker({ file, label = "State" }: { file: IhcStatesFile | null; label?: string }) {
  const s = useIhc();
  return (
    <label className="inline-flex items-center gap-2 font-sans text-[13px] text-charcoal">
      <span className="sr-only sm:not-sr-only sm:text-steel">{label}</span>
      <select
        value={s.state}
        onChange={(e) => setIhc({ state: e.target.value, people: null, pmpm: null })}
        className="rounded-lg border border-slate-300 bg-white py-1.5 pl-2.5 pr-8 font-sans text-[14px] font-semibold text-cobalt shadow-sm focus:border-cobalt focus:outline-none focus:ring-2 focus:ring-cobalt/20"
      >
        <option value="">Choose a state</option>
        {file?.states.map((st) => (
          <option key={st.abbr} value={st.abbr}>
            {st.name}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Segmented<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: string; sub?: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label}>
      <div className="mb-1.5 font-sans text-[12px] font-semibold text-charcoal">{label}</div>
      <div className="inline-flex w-full rounded-xl bg-slate-100 p-1">
        {options.map((o) => {
          const on = o.value === value;
          return (
            <button
              key={String(o.value)}
              type="button"
              role="radio"
              aria-checked={on}
              onClick={() => onChange(o.value)}
              className={
                "flex-1 rounded-lg px-3 py-1.5 text-left font-sans transition-colors " +
                (on ? "bg-white text-cobalt shadow-sm ring-1 ring-slate-200" : "text-charcoal/70 hover:text-charcoal")
              }
            >
              <div className="text-[13px] font-semibold leading-tight">{o.label}</div>
              {o.sub && <div className={"text-[11px] leading-tight " + (on ? "text-steel" : "text-steel/80")}>{o.sub}</div>}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  onChange,
  fmt,
  ticks = [],
  note,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  fmt: (v: number) => string;
  ticks?: { at: number; label: string }[];
  note?: ReactNode;
}) {
  const pct = (v: number) => ((v - min) / (max - min)) * 100;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <label className="font-sans text-[12px] font-semibold text-charcoal">{label}</label>
        <span className="font-sans text-[14px] font-bold tabular-nums text-cobalt">{fmt(value)}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-1 w-full accent-cobalt"
        aria-label={label}
      />
      {ticks.length > 0 && (
        <div className="relative h-5">
          {ticks.map((t) => {
            const p = Math.min(100, Math.max(0, pct(t.at)));
            const anchor = p < 12 ? "translate-x-0" : p > 88 ? "-translate-x-full" : "-translate-x-1/2";
            return (
              <button
                key={t.label}
                type="button"
                onClick={() => onChange(t.at)}
                className={"absolute top-0 whitespace-nowrap font-sans text-[10.5px] text-steel hover:text-cobalt " + anchor}
                style={{ left: `${p}%` }}
                title={`Set to ${fmt(t.at)}`}
              >
                <span className="mr-0.5 inline-block h-1.5 w-px bg-steel/60 align-top" />
                {t.label}
              </button>
            );
          })}
        </div>
      )}
      {note && <div className="mt-0.5 font-sans text-[11px] leading-snug text-steel">{note}</div>}
    </div>
  );
}

export function Toggle({ label, checked, onChange, note }: { label: string; checked: boolean; onChange: (v: boolean) => void; note?: ReactNode }) {
  return (
    <label className="flex cursor-pointer items-start gap-2.5">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 h-4 w-4 accent-cobalt" />
      <span>
        <span className="font-sans text-[12.5px] font-semibold text-charcoal">{label}</span>
        {note && <span className="block font-sans text-[11px] leading-snug text-steel">{note}</span>}
      </span>
    </label>
  );
}

export function CopyButton({ text, label, done = "Copied" }: { text: () => string; label: string; done?: string }) {
  const [ok, setOk] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text());
          setOk(true);
          setTimeout(() => setOk(false), 1600);
        } catch {
          window.prompt("Copy this:", text());
        }
      }}
      className="rounded-full border border-slate-300 bg-white px-3 py-1 font-sans text-[12px] font-semibold text-cobalt hover:border-cobalt/50 hover:bg-vellum"
    >
      {ok ? done : label}
    </button>
  );
}

export function Disclosure({ title, children, defaultOpen = false }: { title: string; children: ReactNode; defaultOpen?: boolean }) {
  return (
    <details className="group mt-5 border-t border-slate-100 pt-3" open={defaultOpen}>
      <summary className="flex cursor-pointer list-none items-center gap-1.5 font-sans text-[11px] font-semibold uppercase tracking-[0.09em] text-steel hover:text-cobalt">
        <span className="inline-block transition-transform group-open:rotate-90">›</span>
        {title}
      </summary>
      <div className="mt-3">{children}</div>
    </details>
  );
}

// ---------------------------------------------------------------------------
// Calculator layout, after the authors' own calculators: every input in a gray panel on the left, every result on
// the right, nothing hidden behind a click.
// ---------------------------------------------------------------------------

/** Two columns on wide screens (inputs, results); stacked on phones, inputs first. */
export function CalcGrid({ inputs, results }: { inputs: ReactNode; results: ReactNode }) {
  return (
    <div className="mt-5 grid items-start gap-6 md:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] md:gap-8">
      <div className="space-y-5 rounded-xl bg-vellum p-4 sm:p-5">{inputs}</div>
      <div className="min-w-0">{results}</div>
    </div>
  );
}

/** One input: a bold label, the control, and a short source or help line under it. */
export function Field({ label, children, note }: { label: string; children: ReactNode; note?: ReactNode }) {
  return (
    <div>
      <div className="mb-1.5 font-sans text-[13px] font-semibold text-charcoal">{label}</div>
      {children}
      {note && <div className="mt-1.5 font-sans text-[11.5px] leading-snug text-steel">{note}</div>}
    </div>
  );
}

/** A large number box with its unit inside, like "5000 people" or "$ 800 /mo". */
export function NumberBox({
  value,
  onChange,
  unit,
  prefix,
  step = 1,
  min = 0,
  max,
  label,
}: {
  value: number;
  onChange: (v: number) => void;
  unit?: string;
  prefix?: string;
  step?: number;
  min?: number;
  max?: number;
  label: string;
}) {
  return (
    <div className="flex items-center rounded-lg border border-slate-300 bg-white px-3 focus-within:border-cobalt focus-within:ring-2 focus-within:ring-cobalt/20">
      {prefix && <span className="mr-1 font-sans text-[14px] text-steel">{prefix}</span>}
      <input
        type="number"
        inputMode="decimal"
        aria-label={label}
        value={Number.isFinite(value) ? value : 0}
        step={step}
        min={min}
        max={max}
        onChange={(e) => {
          const v = Number(e.target.value);
          if (!Number.isFinite(v)) return;
          onChange(Math.max(min, max != null ? Math.min(max, v) : v));
        }}
        className="w-full min-w-0 bg-transparent py-2 font-sans text-[20px] font-bold tabular-nums text-cobalt focus:outline-none"
      />
      {unit && <span className="ml-2 shrink-0 font-sans text-[13px] text-steel">{unit}</span>}
    </div>
  );
}

/** Buttons for a few fixed choices, the selected one filled cobalt; an optional second line under each. */
export function Choices<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T | null;
  options: { value: T; label: string; sub?: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap gap-1.5">
      {options.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={String(o.value)}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(o.value)}
            className={
              "min-w-[2.25rem] flex-1 rounded-lg px-1.5 py-1.5 text-center font-sans ring-1 transition-colors " +
              (on ? "bg-cobalt text-white ring-cobalt" : "bg-white text-cobalt ring-slate-300 hover:ring-cobalt/60")
            }
          >
            <div className="text-[13px] font-semibold tabular-nums leading-tight">{o.label}</div>
            {o.sub && <div className={"text-[10.5px] leading-tight " + (on ? "text-white/80" : "text-steel")}>{o.sub}</div>}
          </button>
        );
      })}
    </div>
  );
}

/** A result: a colored rule, a small label, a big number, and a line of explanation. */
export function Result({
  label,
  value,
  note,
  big = false,
  accent = "#1F1FD6",
  valueColor = "#1F1FD6",
}: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  big?: boolean;
  accent?: string;
  valueColor?: string;
}) {
  return (
    <div className="border-t-[3px] pt-3" style={{ borderColor: accent }}>
      <div className="font-sans text-[13px] text-charcoal">{label}</div>
      <div
        className={(big ? "font-serif text-[44px] sm:text-[52px]" : "font-sans text-[30px]") + " font-bold leading-none tracking-tight tabular-nums"}
        style={{ color: valueColor, marginTop: big ? 8 : 6 }}
      >
        {value}
      </div>
      {note && <div className="mt-2 font-sans text-[12.5px] leading-snug text-steel">{note}</div>}
    </div>
  );
}

export function Skeleton({ h = 320 }: { h?: number }) {
  return <div className="animate-pulse rounded-xl bg-vellum" style={{ height: h }} />;
}
