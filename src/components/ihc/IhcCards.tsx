// Smaller embeds for the immigrant-hr1-coverage page: the four choices with "Try it" buttons that set the
// calculators (<ihc-choices>) and the paper link (<ihc-paper-link>). The five
// delivery options were cut to a sentence in the page text on 2026-12-01; they repeated the paper's Figure 3.
import { IHC, IHC_PAPER_URL, fmtPct } from "@/config/immigrantCoverage";
import { ihcTry, useIhcAnchor, type IhcScenario } from "@/lib/ihcState";

const CHOICES: { title: string; body: string; cta: string; anchor: string; patch: Partial<IhcScenario> }[] = [
  {
    title: "Move people over automatically",
    body: "California, Oregon and New York moved people without asking them to reapply. In New Jersey, 44% of people sent a records-review letter did not respond and lost coverage. Automatic enrollment also reaches people kept away by immigration fears. Recent federal rules on benefit use mostly do not apply to refugees and asylees, yet in 2018, 13.7% of adults in immigrant families said they or a family member avoided a benefit over such concerns. Pair it with advance notice, an easy way to opt out and a helpline that refers people to immigration legal help.",
    cta: "See reapplying in the calculator",
    anchor: "coverage-needs",
    patch: { enrollment: "reapply" },
  },
  {
    title: "Keep premiums at or near zero",
    body: "These enrollees earn under about $1,835 a month. Even small premiums lead people to drop coverage, and most of what a premium saves the state comes from those people going uninsured.",
    cta: "Try a $30 premium",
    anchor: "affordability",
    patch: { premium: IHC.premiumExample },
  },
  {
    title: "Pay providers enough to stay in the network",
    body: "Rates below Medicaid's make it hard to find a doctor, especially a specialist. Higher rates can help where networks are already thin.",
    cta: "Try rates at 115% of Medicaid",
    anchor: "coverage-needs",
    patch: { ratePct: 115 },
  },
  {
    title: "Fund it for more than one budget year",
    body: "Most temporary funding runs out by mid-2027, and a federal reversal before 2029 is unlikely. A strong offering covers at least two years.",
    cta: "See three years of funding",
    anchor: "coverage-needs",
    patch: { years: 3 },
  },
];

export function IhcChoices() {
  useIhcAnchor("choices", true);
  return (
    <div id="choices" className="not-prose my-8 grid scroll-mt-24 gap-3 sm:grid-cols-2">
      {CHOICES.map((c, i) => (
        <div key={c.title} className="flex flex-col rounded-xl border border-slate-200 bg-white p-4">
          <div className="font-sans text-[11px] font-semibold uppercase tracking-[0.09em] text-steel">Choice {i + 1}</div>
          <div className="mt-1 font-serif text-[18px] font-bold leading-snug text-cobalt">{c.title}</div>
          <p className="mt-1.5 flex-1 font-sans text-[13.5px] leading-snug text-charcoal/90">{c.body}</p>
          <button
            type="button"
            onClick={() => ihcTry(c.anchor, c.patch)}
            className="mt-3 self-start rounded-full border border-cobalt/30 bg-white px-3 py-1 font-sans text-[12.5px] font-semibold text-cobalt hover:bg-cobalt hover:text-white"
          >
            {c.cta} ↓
          </button>
        </div>
      ))}
    </div>
  );
}

export function IhcPaperLink() {
  if (!IHC_PAPER_URL)
    return (
      <div className="not-prose my-4">
        <span className="inline-flex items-center rounded-md border border-slate-300 px-4 py-2 font-sans text-[13px] font-semibold text-steel">
          Full paper: link coming with the final version
        </span>
      </div>
    );
  return (
    <div className="not-prose my-4">
      <a
        href={IHC_PAPER_URL}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center rounded-md bg-cobalt px-4 py-2 font-sans text-[13px] font-semibold text-white hover:bg-cobalt/90"
      >
        Read the full paper
      </a>
    </div>
  );
}
