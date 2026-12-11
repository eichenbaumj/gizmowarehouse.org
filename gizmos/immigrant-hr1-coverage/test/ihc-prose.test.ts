// Prose gates for the immigrant-hr1-coverage page: the 1,000-word cap outside embeds and methodology, no em dashes,
// a sweep for AI-tell words Joe has flagged, every ihc-* tag registered, and no unresolved {tokens}.
import { describe, expect, it } from "vitest";
import content from "@/content/immigrant-hr1-coverage";
import { ihcEmbeds } from "@/components/ihc/ihcEmbeds";

const body = content.replace(/<details id="methodology">[\s\S]*?<\/details>/, "");
const prose = body.replace(/<[^>]+>/g, " ").replace(/[#*_\[\]()]/g, " ");
const words = prose.split(/\s+/).filter((w) => /[A-Za-z0-9]/.test(w));

describe("immigrant-hr1-coverage prose", () => {
  it("stays at or under 1,000 words outside the embeds and methodology", () => {
    expect(words.length).toBeLessThanOrEqual(1000);
  });
  it("has no em dashes anywhere, methodology included", () => {
    expect(content.includes("—")).toBe(false);
  });
  it("avoids flagged AI-tell words", () => {
    for (const w of ["leverage", "robust", "seamless", "holistic", "delve", "load-bearing", "quieter", "worth staring at", "Here is what"]) {
      expect(content.toLowerCase().includes(w.toLowerCase()), w).toBe(false);
    }
  });
  it("registers every ihc-* tag it uses, with explicit closing tags", () => {
    const tags = [...content.matchAll(/<(ihc-[a-z-]+)>/g)].map((m) => m[1]);
    expect(tags.length).toBeGreaterThan(5);
    for (const t of tags) {
      expect(ihcEmbeds[t], t).toBeTruthy();
      expect(content.includes(`</${t}>`), `${t} closing tag`).toBe(true);
    }
  });
  it("leaves no {token} for the page interpolator", () => {
    expect(/\{[a-zA-Z_.]+(:[a-zA-Z0-9]+)?\}/.test(content)).toBe(false);
  });
});

describe("static stand-ins", () => {
  it("cover every live tag and render without a browser", async () => {
    const { ihcEmbedsStatic } = await import("@/components/ihc/ihc.static");
    const { renderToStaticMarkup } = await import("react-dom/server");
    const { createElement } = await import("react");
    for (const t of Object.keys(ihcEmbeds)) {
      expect(ihcEmbedsStatic[t], t).toBeTruthy();
      expect(() => renderToStaticMarkup(createElement(ihcEmbedsStatic[t]))).not.toThrow();
    }
  });
});

// Per-tool links go into the authors' PDF (Sarah Esty, 2026-12-09), so the anchors are a contract: every tool carries
// its id live and in the prerendered page, and the copied link is the public address.
describe("per-tool links", () => {
  it("every anchor is on the prerendered page", async () => {
    const { IHC_ANCHORS } = await import("@/config/immigrantCoverage");
    const { ihcEmbedsStatic } = await import("@/components/ihc/ihc.static");
    const { renderToStaticMarkup } = await import("react-dom/server");
    const { createElement } = await import("react");
    const html = Object.values(ihcEmbedsStatic).map((c) => renderToStaticMarkup(createElement(c))).join("");
    for (const a of IHC_ANCHORS) expect(html.includes(`id="${a}"`), a).toBe(true);
  });
  it("every anchor is a live tool's id, and every live tool links to itself", async () => {
    const { readFileSync } = await import("node:fs");
    const { IHC_ANCHORS } = await import("@/config/immigrantCoverage");
    const src = ["IhcMapSvg", "IhcStateResponses", "IhcCoverageCalc", "IhcPremiumCalc", "IhcCards"]
      .map((f) => readFileSync(`src/components/ihc/${f}.tsx`, "utf8"))
      .join("\n");
    for (const a of IHC_ANCHORS) expect(src.includes(`id="${a}"`), a).toBe(true);
    for (const a of IHC_ANCHORS.filter((x) => x !== "choices")) expect(src.includes(`<Eyebrow anchor="${a}">`), a).toBe(true);
  });
  it("copies the public address, with no settings in it", async () => {
    const { ihcToolUrl } = await import("@/lib/ihcState");
    expect(ihcToolUrl("coverage-needs")).toBe("https://gizmowarehouse.org/gizmo/immigrant-hr1-coverage#coverage-needs");
  });
});
