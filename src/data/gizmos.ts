export type Category = "Public Safety" | "Music" | "Using AI" | "City Government" | "State Government" | "Healthcare Policy" | "NYC";

export interface Gizmo {
  slug: string;
  title: string;
  categories: Category[];
  date: string;
  summary: string;
  /** Search snippet (<=155 chars, answers the query in the first clause). Falls back to summary. */
  metaDescription?: string;
  /**
   * Search-facing <title> and JSON-LD headline, in the words people type
   * ("Medicaid work requirements by state"). `title` stays the H1, the card,
   * and the social (og:) title. Falls back to `title`. See src/lib/seo.ts.
   */
  seoTitle?: string;
  /** Search <title> and snippet for the gizmo's /methodology page, when it has one. Fall back to generic copy. */
  methodologySeoTitle?: string;
  methodologyDescription?: string;
  /** One-line subhead rendered under the title on the detail page. */
  dek?: string;
  /**
   * When true, the gizmo is unlisted: omitted from the home-page grid
   * (src/pages/Home.tsx), the sitemap (tools/generate-sitemap.ts), and the
   * social-preview prerender (tools/prerender.ts). The detail page still
   * resolves at /gizmo/<slug> via the SPA fallback — the entry stays in this
   * array — so direct links keep working.
   */
  hidden?: boolean;
  links?: { label: string; url: string }[];
  /**
   * Optional URL to a JSON file whose contents are interpolated into the
   * gizmo's markdown content via {tokenName} placeholders. See
   * src/lib/interpolateTokens.ts for the syntax.
   */
  dataContextUrl?: string;
}

export const ALL_CATEGORIES: Category[] = ["Public Safety", "Music", "Using AI", "City Government", "State Government", "Healthcare Policy", "NYC"];

/** "City Government" -> "city-government" (the /category/<slug> URL). */
export function categorySlug(c: Category): string {
  return c.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");
}

export function categoryFromSlug(slug: string): Category | undefined {
  return ALL_CATEGORIES.find((c) => categorySlug(c) === slug);
}

export const gizmos: Gizmo[] = [
  {
    slug: "immigrant-hr1-coverage",
    title: "Covering refugees and asylees after H.R. 1",
    categories: ["Healthcare Policy", "State Government"],
    date: "2026-12",
    summary: "Two calculators for states weighing replacement coverage for the refugees and asylees who lost federal Medicaid under H.R. 1, with a map of who lost it and what states have done.",
    seoTitle: "H.R. 1 Refugee and Asylee Medicaid Loss: What Replacement Coverage Costs Each State",
    links: [{ label: "Read the full paper", url: "/assets/immigrant-hr1-coverage/covering-refugees-and-asylees-after-hr1.pdf" }],
    metaDescription:
      "About 520,000 to 560,000 lawfully present immigrants, mostly refugees and asylees, lost federal Medicaid in October 2026. What replacing it costs a state.",
  },
  {
    slug: "state-budget-sankey",
    title: "Budget Sankey for New Governors",
    categories: ["State Government"],
    date: "2026-12",
    summary:
      "Ohio, Texas, Wisconsin, Georgia, and Florida swear in new governors in January 2027. I put their enacted budgets, plus Virginia's, into one drill-down chart of 9,136 line items. In all six, state general fund money is under half the budget.",
    seoTitle: "Budget Sankey for New Governors: Six State Budgets by Agency",
    metaDescription:
      "Six enacted state budgets, five with new governors in 2027, traced from fund source to agency to line item. State general fund money is under half of each.",
    dataContextUrl: "/data/state-budget-sankey/context.json",
  },
  {
    slug: "citi-bike-price-cap",
    title: "The Math on the Citi Bike Cap",
    categories: ["City Government", "NYC"],
    date: "2026-12",
    summary:
      "Mayor Mamdani's Citi Bike price cap will save an estimated 20,000 to 50,000 members more than $100 a year. I rebuilt City Hall's $10.9M figure from every 2025 ride and priced what the city gave up.",
    seoTitle: "Mayor Mamdani's $3.65 Citi Bike Cap: Who Saves and What NYC Gave Up",
    metaDescription:
      "Mayor Mamdani's Lyft deal caps Citi Bike member e-bike rides at $3.65. I checked it against every 2025 ride: who saves, what NYC gave up, and a calculator.",
    methodologySeoTitle: "Citi Bike Cap Methodology: Revenue Share, Lyft Deal, Int. 656",
    methodologyDescription:
      "How I priced every 2025 Citi Bike ride under the $3.65 cap, what Lyft's revenue share to NYC was worth, and what the $3 bill (Int. 656) would add.",
    links: [
      {
        label: "Methodology and sources",
        url: "/gizmo/citi-bike-price-cap/methodology",
      },
    ],
  },
  {
    slug: "data-center-utility-bills",
    title: "Do Data Centers Raise Your Electric Bill?",
    categories: ["State Government", "City Government"],
    date: "2026-11",
    dek: "Politicians in both parties say they do. I went through more than 2,200 data centers and 25 years of public utility data to check.",
    summary:
      "Politicians in both parties say data centers raise household electric bills. I went through 2,244 data centers and 25 years of federal utility data to check. From what I found, they probably do not raise household electricity prices by more than 5%, and very unlikely by more than 10%. The piece maps the data centers, prices what it would cost to pay households back, and lists what the test cannot see.",
    seoTitle: "Do Data Centers Raise Electricity Bills? What 25 Years of Utility Data Show",
    metaDescription:
      "Probably not by more than 5%, and very unlikely by more than 10%. A test of household electricity prices at utilities that took on data centers.",
    links: [
      { label: "Technical version", url: "/gizmo/data-center-utility-bills/methodology" },
      { label: "Code, plan and results (GitHub)", url: "https://github.com/eichenbaumj/gizmowarehouse.org/tree/main/gizmos/data-center-utility-bills" },
    ],
  },
  {
    slug: "hoyt-schermerhorn-crime-analysis",
    title: "The Trouble With Hoyt-Schermerhorn",
    dek: "More violent complaints are recorded here than anywhere else in Brooklyn. The count has more than tripled since 2006, while the city's barely moved. A third of them are logged at one courthouse. I wanted to know what the rest are.",
    categories: ["Public Safety", "NYC"],
    date: "2026-11",
    summary: "Downtown Brooklyn's Hoyt-Schermerhorn block has more violent complaints on record than anywhere else in Brooklyn. I went through twenty years of NYPD data to find out why. A third are logged at the courthouse on Schermerhorn Street, and the fastest-growing kind is robbery in the stores on Fulton Street.",
    seoTitle: "Hoyt-Schermerhorn Crime: What 20 Years of NYPD Complaints Say About Downtown Brooklyn",
    metaDescription: "Downtown Brooklyn's Hoyt-Schermerhorn ranks second in NYC for violent complaints. A courthouse and a mall explain most of it. Street robbery never rose.",
    dataContextUrl: "/data/hoyt-schermerhorn-crime-analysis/context.json",
    links: [
      { label: "Download the data (.zip: four CSVs and a README)", url: "/assets/hoyt-schermerhorn-crime-analysis-data.zip" },
    ],
  },
  {
    slug: "self-insurance-cost",
    title: "The Price of Insuring Yourself",
    dek: "Governments that carry their own liability have bills that swing nearly twice as much from year to year. They may also spend about a fifth more, though the data can't pin that gap down.",
    categories: ["State Government", "City Government"],
    date: "2026-10",
    summary: "I read the audited statements of 135 New York governments, and the ones that insure themselves have bills that swing nearly twice as much from year to year and may cost about a fifth more.",
    seoTitle: "Self-Insurance vs Risk Pools: What Local Governments Pay for Liability",
    metaDescription: "Self-insured New York governments may spend a fifth more on liability, and their bills swing nearly twice as much. 135 governments read, 2015 to 2024.",
    links: [
      { label: "Download the New York panel (.csv)", url: "/assets/self-insurance-cost-ny-panel.csv" },
      { label: "Methodology & sources (.md)", url: "/assets/self-insurance-cost-methodology.md" },
      { label: "Code and data pipeline (GitHub)", url: "https://github.com/eichenbaumj/gizmowarehouse.org/tree/main/gizmos/self-insurance-cost" },
    ],
  },
  {
    slug: "daf-yomi",
    title: "Introducing Daf Yomi Dot Dev",
    categories: ["Using AI"],
    date: "2026-09",
    summary: "I built a Daf Yomi Machine with Claude. I hope it causes me to read a little more Talmud. I explain how I made it. I hope you use it if you're interested!",
    seoTitle: "Daf Yomi Dot Dev: A Daily Page of Talmud with an AI Study Note",
    metaDescription:
      "daf-yomi.dev shows today's page of Talmud with a short AI-written note and one question, plus a daily email. How I built it with Claude, and why.",
    links: [
      {
        label: "Open daf-yomi.dev",
        url: "https://daf-yomi.dev",
      },
      {
        label: "Source on GitHub",
        url: "https://github.com/eichenbaumj/daf-yomi",
      },
    ],
  },
  {
    slug: "only-way-to-start-is-by-starting",
    title: "The Only Way to Start Is by Starting",
    categories: ["Using AI", "State Government", "City Government"],
    date: "2026-09",
    summary: "A short paper on how a state or local agency can get real value from AI in ninety days with one accountable owner, a handful of paid licenses, and one well-chosen piece of real work.",
    seoTitle: "How a State or Local Agency Gets Real Value from AI in 90 Days",
    metaDescription:
      "A short whitepaper for agency leaders: one accountable owner, a handful of paid licenses, one real piece of work. The 90-day recipe for AI in government.",
    links: [
      {
        label: "Read the whitepaper (PDF)",
        url: "/assets/only-way-to-start-is-by-starting.pdf",
      },
    ],
  },
  {
    slug: "gospel-of-claude-code",
    title: "Music Theory with LLMs",
    categories: ["Music", "Using AI"],
    date: "2026-08",
    summary: "Using Claude Code to write gospel reharmonizations for the fake book, and why next-chord prediction is a natural LLM task.",
    seoTitle: "Gospel Reharmonization with an LLM: Music Theory in Claude Code",
    metaDescription:
      "I had Claude Code write gospel reharmonizations for my fake book. Why predicting the next chord is a natural job for a language model, with examples.",
    links: [
      {
        label: "Download the fakebook (public-domain edition)",
        url: "/assets/fakebook.pdf",
      },
      {
        label: "Get the code on GitHub",
        url: "https://github.com/eichenbaumj/fakebook-maker",
      },
    ],
  },
  {
    slug: "data-center-restriction-cost",
    title: "Pricing the Fear of Data Centers",
    categories: ["State Government", "City Government"],
    date: "2026-08",
    dek: "What saying no actually costs, and what to demand instead",
    summary:
      "A town that says no to a data center gives up tax revenue, not jobs, and how much depends on the local tax regime. Opposition is not partisan, legislatures are choosing conditions over bans, and blocked projects go quiet more than they resurface. A national map of restrictions and conditions, a calculator for what one campus pays a town, and the terms to demand if the answer is yes.",
    seoTitle: "Data Center Moratoriums and Restrictions by State and County (2026 Tracker)",
    metaDescription:
      "Every documented US data-center restriction on one map, what a town gives up when it says no, and the conditions that beat a ban.",
    links: [
      {
        label: "Download the actions dataset (.csv)",
        url: "/assets/data-center-restriction-cost-actions.csv",
      },
      {
        label: "Download the outcome trace (.csv)",
        url: "/assets/data-center-restriction-cost-outcomes.csv",
      },
      {
        label: "Methodology & sources (.md)",
        url: "/assets/data-center-restriction-cost-methodology.md",
      },
    ],
  },
  {
    slug: "nyc-public-grocery-new-math",
    title: "The New Math on NYC's Public Grocery Stores",
    categories: ["City Government", "NYC"],
    date: "2026-08",
    summary:
      "Mayor Mamdani's stores will sell a core basket 30% below market, and nobody has priced that promise. This update does: about $167M over ten years, reaching roughly 12,000 households when the same money could reach six to fifteen times as many.",
    seoTitle: "NYC Public Grocery Stores: What the 30% Discount Costs Over Ten Years",
    metaDescription:
      "NYC's city-owned grocery stores will cut a core basket 30%. A new model prices the hidden subsidy: ~$167M over ten years, reaching ~29,000 New Yorkers a year.",
    links: [
      {
        label: "Download the financial model (.xlsx)",
        url: "/assets/nyc-public-grocery-model.xlsx",
      },
      {
        label: "The April piece this updates",
        url: "/gizmo/nyc-public-grocery-math",
      },
    ],
  },
  {
    slug: "public-private-compensation-comparison",
    title: "High Floor, Low Ceiling: How Public-Sector Wage Compression Erodes Public Service",
    categories: ["City Government", "State Government", "Using AI"],
    date: "2026-06",
    summary:
      "Public pay is compressed: a high floor and a low ceiling. Government holds its own at the bottom of the labor market but falls far behind at the top, exactly where elite private pay has soared — software, law, finance, engineering. A data piece tracing the public-sector pay gap by skill, by domain, by level of government, and over time, built from ACS PUMS microdata, BLS/BEA/Census series, and city and state payroll files.",
    seoTitle: "Public vs Private Sector Pay: The Government Wage Gap by Job, State, and Over Time",
    metaDescription:
      "The public-sector pay gap by skill, state, and over time. Government pay holds up at the bottom of the labor market and falls far behind at the top.",
    dataContextUrl: "/data/compgap/headline.json",
  },
  {
    slug: "medicaid-work-requirements",
    title: "These 5 Million People Are About to Lose Their Medicaid — But They Don't Have To",
    categories: ["Healthcare Policy", "State Government"],
    date: "2026-05",
    summary:
      "Starting in 2027, the new federal Medicaid work requirement will end coverage for 5–10 million people. Most of that loss is a state operations problem, not a policy outcome. A nationwide bottom-up model of who's at risk, where they live, and what each state's verification capability looks like. Built for state Medicaid directors finishing the operational pre-work as the January 2027 start arrives. Updated December 2026.",
    seoTitle: "Medicaid Work Requirements by State: Who Loses Coverage in 2027",
    metaDescription:
      "Starting Jan 2027, a federal Medicaid work requirement puts 5–10M people at risk. State-by-state model of who's affected and what each state can verify.",
    dataContextUrl: "/data/medicaid-state-summary.json",
  },
  {
    slug: "microsoft-copilot",
    title: "How to Save the Government from Microsoft Copilot",
    categories: ["Using AI", "City Government"],
    date: "2026-05",
    summary:
      "Why state and local government keeps defaulting to Microsoft 365 Copilot when the private sector won't, what the head-to-head numbers actually say, and a one-page procurement checklist for getting your agency onto AI tools that work.",
    seoTitle: "Microsoft 365 Copilot for Government: What the Numbers Say, and What to Buy Instead",
    metaDescription:
      "Why state and local government defaults to Microsoft 365 Copilot, the head-to-head benchmarks against the alternatives, and a one-page AI procurement checklist.",
    links: [
      {
        label: "Procurement checklist (PDF)",
        url: "/assets/government-ai-procurement-guide.pdf",
      },
      {
        label: "Procurement checklist (markdown)",
        url: "/assets/government-ai-procurement-guide.md",
      },
    ],
  },
  {
    slug: "nyc-property-tax-map",
    title: "NYC Property Tax: Who Pays, Who Doesn't",
    categories: ["City Government", "State Government", "Using AI", "NYC"],
    date: "2026-04",
    summary:
      "An interactive parcel-level map of New York City's effective property-tax rates — plus the long answer to why two identical brownstones across the street from each other can pay wildly different bills.",
    seoTitle: "NYC Property Tax Rates by Neighborhood and Building Class: Who Pays, Who Doesn't",
    metaDescription:
      "Interactive parcel-level map of NYC effective property-tax rates, with the long answer to why neighbors pay wildly different bills.",
  },
  {
    slug: "nyc-public-grocery-math",
    title: "The Math on NYC's Public Grocery Plan",
    categories: ["City Government", "NYC"],
    date: "2026-04",
    summary:
      "A per-store 10-year P&L for Mayor Mamdani's five city-owned grocery stores, a check on what nutrition a $40k income buys you in the Bronx, and a ranked comparison to what the same $70M would buy if the goal were to feed more people.",
    seoTitle: "The Cost of NYC's City-Owned Grocery Stores: A 10-Year P&L per Store",
    metaDescription:
      "A 10-year P&L for Mayor Mamdani's five city-owned grocery stores, plus a ranked comparison of what $70M would buy if the goal were feeding more people.",
    links: [
      {
        label: "Download the financial model (.xlsx)",
        url: "/assets/nyc-public-grocery-model.xlsx",
      },
      {
        label: "The update: the announced 30% discount",
        url: "/gizmo/nyc-public-grocery-new-math",
      },
    ],
  },
  {
    slug: "reducing-violence-whitepaper",
    title: "Reducing Violent Crime Without New Budget, New Staff, or More Arrests",
    categories: ["Public Safety", "City Government"],
    date: "2026-03",
    summary:
      "A pragmatic guide for city leaders on using environmental interventions and cross-department coordination to reduce violence, with Dallas's 2024\u20132025 implementation as a case study.",
    seoTitle: "Reducing Violent Crime Without New Budget, New Staff, or More Arrests: A City Playbook",
    metaDescription:
      "Violent crime concentrates on 3 to 5% of a city's blocks. A whitepaper on place-based fixes and cross-department coordination, with Dallas's 2024 to 2025 results.",
    links: [
      {
        label: "Read the whitepaper",
        url: "/assets/reducing-violence-whitepaper/",
      },
      {
        label: "Download the PDF",
        url: "/assets/reducing-violence-whitepaper/Reducing_Violent_Crime_17A.pdf",
      },
    ],
  },
  {
    slug: "fakebook-maker",
    title: "Jazz Fakebook Maker",
    categories: ["Music", "Using AI"],
    date: "2026-02",
    summary:
      "A Python tool that converts plain-text chord charts into a searchable, bookmarked PDF fake book \u2014 built for reading on a laptop on a piano stand.",
    seoTitle: "Jazz Fakebook Maker: Turn Chord Charts into a Bookmarked PDF Fake Book",
    metaDescription:
      "A Python tool that converts plain-text chord charts into a searchable, bookmarked PDF fake book for a laptop on a piano stand. Free code and a public-domain edition.",
    links: [
      { label: "Get the code on GitHub", url: "https://github.com/eichenbaumj/fakebook-maker" },
      { label: "Download the fakebook (public-domain edition)", url: "/assets/fakebook.pdf" },
    ],
  },
  {
    slug: "claude-code-usage",
    title: "Using Claude Code to Understand How I Use Claude Code \u2014 and My Time",
    categories: ["Using AI"],
    hidden: true,
    date: "2026-04",
    summary:
      "A usage analysis of ~95 hours of Claude Code across 81 sessions \u2014 tracking where my time actually goes, day-to-day, as a consultant using AI tools.",
  },
];
