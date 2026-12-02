// MedicaidStatusBanner: dated "where things stand" boxes at the top of the
// Medicaid work-requirements gizmo (added 2026-12-02).
//
// Two boxes, rendered identically in the browser and in the prerendered
// static HTML (no browser APIs here, so embeds.static.tsx reuses it):
//   1. Legal status of the medical-frailty definition after Massachusetts v. Oz.
//      The model's frailty projections are deliberately NOT re-estimated while
//      an appeal is likely; a claims-capture remodel is parked on the branch
//      `claude/medicaid-frailty-remodel-parked` and becomes the update if no
//      appeal is filed by the deadline (~2026-12-28).
//   2. CMS's optional hold-harmless period (SMD #26-006) and good-faith delay
//      requests. We point at KFF's tracker (Table 1) instead of keeping our own
//      per-state list, so the state roster stays current without us.
// Copy must stay free of reviewer names (public mirror).

const KFF_TRACKER_URL =
  "https://www.kff.org/medicaid/medicaid-work-requirements-tracker-state-national-data-and-policies/";
const ORDER_URL =
  "https://beckers-cs-assets.s3.us-east-1.amazonaws.com/cs/lawsuits/massachusetts-v-oz-medicaid-work-requirements-order-of-vacatur-and-enjoinment-2026-10-29.pdf";
const SMD_URL = "https://www.medicaid.gov/federal-policy-guidance/downloads/smd26006.pdf";

const linkCls = "text-carolina underline-offset-2 hover:underline";

function Box({ eyebrow, title, children }: { eyebrow: string; title: string; children: React.ReactNode }) {
  return (
    <aside
      className="not-prose my-5 rounded-md border border-amber-300 bg-amber-50 px-5 py-4 text-charcoal"
      role="note"
    >
      <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-amber-800">{eyebrow}</div>
      <div className="mb-2 font-serif text-lg font-semibold leading-snug text-cobalt">{title}</div>
      <div className="space-y-2 text-[0.95rem] leading-relaxed">{children}</div>
    </aside>
  );
}

export default function MedicaidStatusBanner() {
  return (
    <div>
      <Box eyebrow="Updated December 2, 2026" title="The legal ground under the medical-frailty exemption is still moving.">
        <p>
          On October 29, a federal judge in Boston struck the part of CMS&rsquo;s June rule that limited the
          medical-frailty exemption to conditions that &ldquo;significantly impair&rdquo; someone&rsquo;s ability to
          meet the requirement (
          <a className={linkCls} href={ORDER_URL} target="_blank" rel="noopener noreferrer">
            <em>Massachusetts v. Oz</em>
          </a>
          ). CMS has told states they don&rsquo;t have to apply that clause, but it is widely expected to appeal, an
          appeals court could put the narrower test back, and some states have reportedly decided to keep it for now
          because it is too late to change their systems.
        </p>
        <p>
          So I have not re-estimated the frailty numbers on this page. If CMS hasn&rsquo;t appealed by the end of
          December, I will. Everything else reflects where things stood on December 1, including each state&rsquo;s
          automatic-renewal record through June 2026.
        </p>
      </Box>
      <Box eyebrow="Timing" title="In many states, coverage won't be cut for noncompliance until July 2027.">
        <p>
          CMS has offered every state an optional &ldquo;hold harmless&rdquo; period (
          <a className={linkCls} href={SMD_URL} target="_blank" rel="noopener noreferrer">
            SMD #26-006
          </a>
          ). The requirement still starts January 1, 2027, and states still have to check everyone, but they can hold
          off on denying or ending coverage for not meeting it until July 1, 2027. As of December 1, 20 states and DC
          planned to take it, per{" "}
          <a className={linkCls} href={KFF_TRACKER_URL} target="_blank" rel="noopener noreferrer">
            KFF&rsquo;s tracker (Table 1)
          </a>
          , which also lists the states that have asked CMS for a longer good-faith delay. As far as I can find, none
          of those requests had been approved.
        </p>
        <p>
          In those states the first drop-offs come later. The chilling effect doesn&rsquo;t wait. People who think the
          rules already apply to them may not renew or apply, and I don&rsquo;t have a way to put a number on that.
        </p>
      </Box>
    </div>
  );
}
