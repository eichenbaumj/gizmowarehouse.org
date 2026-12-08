// Gizmo-local verification tests for state-budget-sankey (run automatically in `npm test`).
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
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
