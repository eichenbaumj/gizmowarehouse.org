// Gizmo-local verification tests for state-budget-sankey (run automatically in `npm test`).
import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import remarkGfm from "remark-gfm";
import { describe, expect, it } from "vitest";
import { sbsEmbeds } from "@/components/sbs/sbsEmbeds";
import { sbsEmbedsStatic } from "@/components/sbs/sbs.static";
import {
  type StateBudgetDetail,
  scaleBasis,
  type ExplainData,
  resolveExplain,
} from "@/config/stateBudgetSankey";
import content from "@/content/state-budget-sankey";
import { interpolateTokens } from "@/lib/interpolateTokens";

const DATA_DIR = join(process.cwd(), "public", "data", "state-budget-sankey");
const HAS_DATA =
  existsSync(join(DATA_DIR, "index.json")) &&
  existsSync(join(DATA_DIR, "context.json"));

const readJson = <T,>(relPath: string): T =>
  JSON.parse(readFileSync(join(DATA_DIR, relPath), "utf8")) as T;

const GIZMO_DIR = join(process.cwd(), "gizmos", "state-budget-sankey");
const HAS_RAW = existsSync(join(GIZMO_DIR, "pipeline", "raw", "tx_gaa_2026_27.txt"));

describe("state-budget-sankey scaleBasis math", () => {
  it("annualizes both annualized and per_capita views for biennial states", () => {
    const biennial = { years_in_cycle: 2 as const, population: 10_000_000 };
    const annual = { years_in_cycle: 1 as const, population: 10_000_000 };
    expect(scaleBasis(20_000_000_000, biennial, "enacted")).toBe(20_000_000_000);
    expect(scaleBasis(20_000_000_000, biennial, "annualized")).toBe(10_000_000_000);
    expect(scaleBasis(20_000_000_000, biennial, "per_capita")).toBe(1000);
    expect(scaleBasis(10_000_000_000, annual, "per_capita")).toBe(1000);
  });
});

describe("state-budget-sankey prose & registries", () => {
  it("resolves live and static embeds cleanly with no em dashes or unresolved tokens", () => {
    expect(sbsEmbeds["state-budget-sankey"]).toBeTruthy();
    expect(sbsEmbedsStatic["state-budget-sankey"]).toBeTruthy();
    expect(content.includes("—")).toBe(false);

    if (!HAS_DATA) return;
    const ctx = readJson<Record<string, unknown>>("context.json");
    const md = interpolateTokens(content, ctx);
    expect(/\{[a-zA-Z0-9_]+\}/.test(md)).toBe(false);

    const proseOnly = md.replace(/<[^>]+>/g, " ");
    const words = proseOnly.match(/\b[\w$.%-]+\b/g) ?? [];
    expect(words.length).toBeGreaterThan(150);
    expect(words.length).toBeLessThan(500);

    const html = renderToStaticMarkup(
      createElement(
        ReactMarkdown as any,
        { remarkPlugins: [remarkGfm], rehypePlugins: [rehypeRaw], components: sbsEmbedsStatic },
        md,
      ),
    );
    expect(html.length).toBeGreaterThan(500);
  });
});

describe("state-budget-sankey exported JSON integrity", () => {
  it.skipIf(!HAS_DATA)("reconciles hierarchy sums for all 6 states", () => {
    const idx = readJson<{ states: Array<{ abbr: string }> }>("index.json");
    expect(idx.states.length).toBe(6);

    for (const entry of idx.states) {
      const abbr = entry.abbr;
      const st = readJson<StateBudgetDetail>(`states/${abbr.toLowerCase()}.json`);
      const m = st.meta;

      expect(m.line_item_count, `${abbr} line count`).toBeGreaterThanOrEqual(100);
      expect(m.gf_definition, `${abbr} gf_definition`).toBeTruthy();
      expect(JSON.stringify(m).includes("—"), `${abbr} meta em dash`).toBe(false);

      let deptAll = 0;
      let deptGf = 0;
      let lineCount = 0;
      for (const d of st.departments) {
        expect(d.short_name.includes("…"), `${abbr} pre-truncated ${d.short_name}`).toBe(false);
        expect(d.all_funds, `${abbr} dept ${d.name}`).toBeGreaterThan(0);
        for (const p of d.programs) {
          for (const ln of p.lines) {
            lineCount++;
            if (abbr === "TX") {
              expect(ln.name, `TX footnote in ${ln.name}`).not.toMatch(/[A-Za-z]\d+(?:,\s*\d+)*$/);
            }
            if (abbr === "FL") {
              expect(ln.name, `FL POSITIONS in ${ln.name}`).not.toMatch(/\bPOSITIONS\s+\d/i);
            }
            const fsum = ln.general_fund + ln.federal_funds + ln.other_funds;
            expect(Math.abs(ln.all_funds - fsum)).toBeLessThanOrEqual(1.0);
          }
        }
        deptAll += d.all_funds;
        deptGf += d.general_fund;
      }
      expect(lineCount).toBe(m.line_item_count);
      expect(Math.abs(m.total_all_funds - deptAll)).toBeLessThanOrEqual(100.0);
      expect(Math.abs(m.total_general_fund - deptGf)).toBeLessThanOrEqual(100.0);

      expect(m.enactment_status, `${abbr} shown after vetoes`).toBe("enacted_post_veto");
    }
  });
});

describe("state-budget-sankey official benchmarks", () => {
  // verify_budgets.py owns the benchmark logic (benchmarks.json: every figure with its document
  // and locator, tolerances in dollars), the per-article Texas recap checks, and the gate that
  // every dollar figure in a state note is a data value or a cited figure. Run it here so a
  // drift fails `npm test`.
  it.skipIf(!HAS_DATA)("verify_budgets.py passes", () => {
    const out = execFileSync("python3", [join(GIZMO_DIR, "verify_budgets.py")], { encoding: "utf8" });
    expect(out).toContain("ALL BUDGET CHECKS PASSED.");
  });

  it.skipIf(!HAS_DATA)("Texas lines keep the amount printed in the bill beside the netted figure", () => {
    const tx = readJson<StateBudgetDetail>("states/tx.json");
    const lines = tx.departments.flatMap((d) => d.programs.flatMap((p) => p.lines.map((ln) => ({ d, ln }))));
    const find = (dept: string, cite: string) =>
      lines.find(({ d, ln }) => d.name.includes(dept) && (ln.citation ?? "").endsWith(cite))!.ln;
    // SB 1 strategy amounts, FY 2026 + FY 2027, as printed in the GAA.
    const hhsc = find("Health and Human Services Commission", "· A.1.1");
    expect(hhsc.name).toBe("Medicaid Client Services");
    expect(hhsc.bill_total).toBe(36_391_084_988 + 37_196_284_104);
    expect(hhsc.all_funds).toBeLessThan(hhsc.bill_total!);
    const prop1 = find("Department of Transportation", "· A.1.6");
    expect(prop1.name).toBe("Proposition 1, 2014");
    expect(prop1.bill_total).toBe(7_997_058_000);
    expect(find("Department of Transportation", "· A.1.7").name).toBe("Proposition 7, 2015");
  });

  it.skipIf(!HAS_RAW)("benchmarks.json Texas figures are the ones printed in the GAA recap", () => {
    const bm = JSON.parse(readFileSync(join(GIZMO_DIR, "benchmarks.json"), "utf8"));
    const txt = readFileSync(join(GIZMO_DIR, "pipeline", "raw", "tx_gaa_2026_27.txt"), "utf8");
    expect(txt).toContain("176,160,950,061");
    expect(txt).toContain("162,007,485,334");
    const net = bm.states.TX.checks.find((c: { metric: string }) => c.metric === "net_all");
    expect(net.value).toBe(176_160_950_061 + 162_007_485_334);
  });
});

// ---------------------------------------------------------------------------
// Agency-level checks must bite. Each case copies the published data to a temp dir, makes a
// change that leaves every state total untouched (so the state-level benchmarks still pass),
// and requires verify_budgets.py to fail on the agency check, naming an agency it moved money
// into or out of. The unperturbed copy must pass first, or the failure would prove nothing.
// ---------------------------------------------------------------------------
type Line = StateBudgetDetail["departments"][number]["programs"][number]["lines"][number];
type Dept = StateBudgetDetail["departments"][number];

const FUNDS = ["all_funds", "general_fund", "federal_funds", "other_funds"] as const;

function bump(target: { [k in (typeof FUNDS)[number]]: number }, d: Partial<Record<(typeof FUNDS)[number], number>>) {
  for (const f of FUNDS) target[f] += d[f] ?? 0;
}

/** Apply a fund delta to a line and every total above it, so the hierarchy still adds up. */
function shift(st: StateBudgetDetail, dept: Dept, progIdx: number, line: Line, delta: Partial<Record<(typeof FUNDS)[number], number>>) {
  bump(line, delta);
  bump(dept.programs[progIdx], delta);
  bump(dept, delta);
  bump(st.policy_areas.find((pa) => pa.id === dept.policy_area)!, delta);
}

function runVerify(dir: string, abbr: string): { ok: boolean; out: string } {
  try {
    const out = execFileSync(
      "python3",
      [join(GIZMO_DIR, "verify_budgets.py"), "--state", abbr, "--data-dir", dir],
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
    );
    return { ok: true, out };
  } catch (e) {
    const err = e as { stdout?: string; stderr?: string };
    return { ok: false, out: `${err.stdout ?? ""}${err.stderr ?? ""}` };
  }
}

function withCopy(abbr: string, mutate: (st: StateBudgetDetail) => string[]): { ok: boolean; out: string; names: string[] } {
  const dir = mkdtempSync(join(tmpdir(), `sbs-${abbr.toLowerCase()}-`));
  try {
    cpSync(DATA_DIR, dir, { recursive: true });
    const f = join(dir, "states", `${abbr.toLowerCase()}.json`);
    const st = JSON.parse(readFileSync(f, "utf8")) as StateBudgetDetail;
    const names = mutate(st);
    writeFileSync(f, JSON.stringify(st));
    return { ...runVerify(dir, abbr), names };
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

/** Largest general-fund line in a department (so the move shows in both All Funds and GF). */
function gfLine(d: Dept): { pi: number; ln: Line } {
  let best: { pi: number; ln: Line } | null = null;
  d.programs.forEach((p, pi) =>
    p.lines.forEach((ln) => {
      if (!best || ln.general_fund > best.ln.general_fund) best = { pi, ln };
    }),
  );
  return best!;
}

const AGENCY_STATES = ["OH", "TX", "WI", "GA", "FL", "VA"];
const HAS_AGENCY = HAS_DATA && AGENCY_STATES.every((a) => existsSync(join(GIZMO_DIR, "benchmarks_agency", `${a.toLowerCase()}.json`)));

describe.skipIf(!HAS_AGENCY)("state-budget-sankey agency checks bite", () => {
  for (const abbr of AGENCY_STATES) {
    it(`${abbr}: unperturbed copy passes`, () => {
      const r = withCopy(abbr, () => []);
      expect(r.out).toContain("ALL BUDGET CHECKS PASSED.");
    }, 60_000);

    it(`${abbr}: moving general-fund money between two agencies fails`, () => {
      const r = withCopy(abbr, (st) => {
        const [a, b] = [...st.departments].sort((x, y) => y.general_fund - x.general_fund);
        const src = gfLine(a);
        const dst = gfLine(b);
        const m = Math.round(Math.min(500e6, src.ln.general_fund * 0.5, b.general_fund * 0.05));
        shift(st, a, src.pi, src.ln, { all_funds: -m, general_fund: -m });
        shift(st, b, dst.pi, dst.ln, { all_funds: m, general_fund: m });
        return [a.name, b.name];
      });
      expect(r.ok).toBe(false);
      expect(r.out).toMatch(new RegExp(`${abbr} agency (all|gf)`));
    }, 60_000);

    it(`${abbr}: filing a line under the wrong agency fails`, () => {
      const r = withCopy(abbr, (st) => {
        const ranked = [...st.departments].sort((x, y) => y.all_funds - x.all_funds);
        const a = ranked[2];
        const b = ranked[3];
        // A mid-size line: the median line of agency a by dollars.
        const lines = a.programs.flatMap((p, pi) => p.lines.map((ln, li) => ({ pi, li, ln })));
        lines.sort((x, y) => x.ln.all_funds - y.ln.all_funds);
        const pick = lines[Math.floor(lines.length / 2)];
        const ln = pick.ln;
        const delta = { all_funds: ln.all_funds, general_fund: ln.general_fund, federal_funds: ln.federal_funds, other_funds: ln.other_funds };
        shift(st, a, pick.pi, ln, Object.fromEntries(FUNDS.map((f) => [f, -delta[f]])));
        a.programs[pick.pi].lines.splice(pick.li, 1);
        if (a.programs[pick.pi].lines.length === 0) a.programs.splice(pick.pi, 1);
        const moved = { ...ln, ...Object.fromEntries(FUNDS.map((f) => [f, 0])) } as Line;
        b.programs[0].lines.push(moved);
        shift(st, b, 0, moved, delta);
        return [a.name, b.name];
      });
      expect(r.ok).toBe(false);
      expect(r.out).toMatch(new RegExp(`${abbr} agency`));
    }, 60_000);

    it(`${abbr}: inventing a line in one agency and trimming another by the same amount fails`, () => {
      const r = withCopy(abbr, (st) => {
        const ranked = [...st.departments].sort((x, y) => y.all_funds - x.all_funds);
        const a = ranked[0];
        const b = ranked[Math.min(5, ranked.length - 1)];
        const m = Math.round(Math.min(50e6, b.all_funds * 0.02));
        const src = a.programs[0].lines[0];
        const share = src.other_funds >= m ? "other_funds" : src.federal_funds >= m ? "federal_funds" : "general_fund";
        shift(st, a, 0, src, { all_funds: -m, [share]: -m });
        const invented = { id: `${abbr.toLowerCase()}-invented`, name: "Invented line", all_funds: 0, general_fund: 0, federal_funds: 0, other_funds: 0 } as Line;
        b.programs[0].lines.push(invented);
        shift(st, b, 0, invented, { all_funds: m, [share]: m });
        return [a.name, b.name];
      });
      expect(r.ok).toBe(false);
      expect(r.out).toMatch(new RegExp(`${abbr} agency`));
    }, 60_000);
  }
});

describe("state-budget-sankey click-to-explain", () => {
  const stateData = {
    meta: { abbr: "ZZ" },
    policy_areas: [],
    departments: [
      {
        id: "zz-d",
        name: "Texas Education Agency",
        short_name: "TEA",
        policy_area: "k12",
        all_funds: 3,
        general_fund: 3,
        federal_funds: 0,
        other_funds: 0,
        programs: [
          {
            id: "zz-p",
            name: "Foundation School Program",
            all_funds: 3,
            general_fund: 3,
            federal_funds: 0,
            other_funds: 0,
            lines: [
              { id: "zz-l1", name: "FSP - Equalized Operations", all_funds: 2, general_fund: 2, federal_funds: 0, other_funds: 0 },
              { id: "zz-l2", name: "Something Else", all_funds: 1, general_fund: 1, federal_funds: 0, other_funds: 0 },
            ],
          },
        ],
      },
    ],
  } as unknown as StateBudgetDetail;
  const data: ExplainData = {
    state: "ZZ",
    sources: { s: { doc: "Doc", url: "https://example.gov" } },
    abbrev: { FSP: { x: "Foundation School Program", src: "s" } },
    nodes: {
      "l:zz-l1": { plain: "Own.", quote: "own", src: "s", loc: "p. 1" },
      "p:zz-p": { plain: "Program.", quote: "program", src: "s", loc: "p. 2" },
      "d:zz-d": { plain: "Agency.", quote: "agency", src: "s", loc: "p. 3" },
    },
  };

  it("uses a line's own text and spells out abbreviations in its name", () => {
    const r = resolveExplain(data, { kind: "line", id: "zz-l1", deptId: "zz-d", programId: "zz-p" }, stateData, "FSP - Equalized Operations");
    expect(r.level).toBe("own");
    expect(r.entry?.plain).toBe("Own.");
    expect(r.abbrevs.map((a) => a.term)).toEqual(["FSP"]);
  });

  it("falls back to the program, then the agency, and says which", () => {
    const r = resolveExplain(data, { kind: "line", id: "zz-l2", deptId: "zz-d", programId: "zz-p" }, stateData, "Something Else");
    expect(r.level).toBe("program");
    expect(r.parentName).toBe("Foundation School Program");
    const noProg = { ...data, nodes: { "d:zz-d": data.nodes["d:zz-d"] } };
    const r2 = resolveExplain(noProg, { kind: "line", id: "zz-l2", deptId: "zz-d", programId: "zz-p" }, stateData, "Something Else");
    expect(r2.level).toBe("department");
    expect(r2.parentName).toBe("Texas Education Agency");
  });

  it("an agency never borrows text from elsewhere", () => {
    const r = resolveExplain({ ...data, nodes: {} }, { kind: "department", id: "zz-d", deptId: "zz-d" }, stateData, "Texas Education Agency");
    expect(r.entry).toBeNull();
    expect(r.level).toBeNull();
  });

  it.skipIf(!HAS_DATA || !existsSync(join(DATA_DIR, "explain", "tx.json")))(
    "every published explain file points at real nodes with grounded sentences",
    () => {
      for (const abbr of ["oh", "tx", "wi", "ga", "fl", "va"]) {
        const ex = readJson<ExplainData>(`explain/${abbr}.json`);
        const st = readJson<StateBudgetDetail>(`states/${abbr}.json`);
        const keys = new Set<string>();
        for (const d of st.departments) {
          keys.add(`d:${d.id}`);
          for (const p of d.programs) {
            keys.add(`p:${p.id}`);
            for (const ln of p.lines) keys.add(`l:${ln.id}`);
          }
        }
        for (const [k, n] of Object.entries(ex.nodes)) {
          expect(keys.has(k), `${abbr} ${k}`).toBe(true);
          expect(n.plain).not.toMatch(/—/);
          expect(ex.sources[n.src]?.url, `${abbr} ${k} source`).toMatch(/^https?:\/\//);
        }
      }
    },
  );
});

describe("state-budget-sankey card text", () => {
  it.skipIf(!HAS_DATA)("the card summary's line-item count matches the data", async () => {
    const { gizmos } = await import("@/data/gizmos");
    const card = gizmos.find((g: { slug: string }) => g.slug === "state-budget-sankey") as { summary: string };
    const ctx = readJson<{ total_line_items: string }>("context.json");
    const m = card.summary.match(/([\d,]+) line items/);
    expect(m?.[1]).toBe(ctx.total_line_items);
  });
});
