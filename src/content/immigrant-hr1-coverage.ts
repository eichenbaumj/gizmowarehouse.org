// Prose outside the embeds and the methodology stays at or under 1,000 words (gizmo test enforces it).
// Analysis: Sarah Esty, Zack Wortman and Harrison Phelps (17A). Page built by Joe Eichenbaum.
export default `
*A gizmo version of the white paper by Sarah Esty, Zack Wortman and Harrison Phelps, 17A.*

<ihc-paper-link></ihc-paper-link>

On October 1, 2026, an estimated 520,000 to 560,000 lawfully present immigrants lost federally funded Medicaid. Most came to the United States as refugees, asylees, or survivors of trafficking and domestic violence, and many are on their way to citizenship. They are very low income, and few have another affordable way to get coverage. Whatever coverage they have now depends on whether their state replaces what Washington stopped paying for.

## Who lost coverage

No one keeps a national count. Some states published how many people they identified or notified before October 1, and most have published nothing since. For the rest, 17A combined two models built from Census and federal refugee data. Treat each state's figure as an order of magnitude, and replace it with your own count wherever you have one.

<ihc-map></ihc-map>

## What states have done so far

By the paper's count, about a dozen states had taken some action by mid-November, mostly through programs they already ran. California, New York, Oregon, Minnesota and Pennsylvania used existing programs. New Mexico built new coverage through its marketplace. Others offered help short of coverage, such as Maryland's $25 million in grants to clinics. Children and pregnant people are mostly still covered through a federal option most states use, so the real decisions concern adults.

<ihc-state-responses></ihc-state-responses>

## What coverage would cost

A state can estimate the cost with two numbers: how many people it expects to enroll, and what it spends today on a comparable Medicaid adult. At the national benchmark of about $800 a month, covering 1,000 people for a year costs about $10 million. These costs are relatively fixed, so the threshold question is whether a state is willing to pay for some or all of this group. Pick a state to load its figures, or type your own.

<ihc-coverage-calc></ihc-coverage-calc>

This group may well cost less than the benchmark. California's own estimate works out to about $544 a month, roughly 23% below its expansion-adult figure, and a younger, healthier population is one plausible reason. The delivery system matters less than the state. A randomized study in Louisiana found managed care about 5.6% cheaper than fee-for-service, while spending per enrollee varies by a factor of about 2.7 across states.

## What a premium buys

A premium lowers what the state spends in two ways. Enrollees pay part of the cost, and some of them drop coverage, so the state stops paying for them. A $30 monthly premium covers only about 4% of an $800 monthly cost, but the research suggests it could lead 15% to 45% of enrollees to drop out. So most of what a premium saves the state comes from people going uninsured, which defeats the purpose of a backstop program. How many leave depends on income. In the Massachusetts study the authors rely on, the charge as a share of income predicted who dropped out, so the calculator asks for one. Federal Medicaid rules would not allow any premium for people at or below 150% of poverty.

<ihc-premium-calc></ihc-premium-calc>

## Four choices that decide whether coverage works

Many decisions are set when the legislation passes: who is covered, how generous the benefits are, and how long the money lasts. But the choices that most affect whether people enroll and can get care are often made later, during implementation.

<ihc-choices></ihc-choices>

Retroactive coverage helps too. Covering people back to October 1, 2026, or at least 90 days for programs that start later in 2027, keeps them out of medical debt from the months they spent uninsured.

## Managed care is off the table

Starting with rating periods that begin in 2027, federal guidance bars states from paying for this coverage through their Medicaid managed care contracts. A state that wants a health plan involved needs a separate contract and payment. The two states furthest along both chose fee-for-service. The paper advises against a standalone program for so small a group, given the administrative cost and the instability of a small risk pool. It compares five ways to deliver this coverage: Medicaid fee-for-service with state-only funding (the simplest under federal rules), an existing state-funded program, a separate state-only plan contract, the marketplace with a state subsidy, and a Basic Health Program.

## Read the paper

The full paper covers the federal rules, each state's response and the research behind every number on this page.

<ihc-paper-link></ihc-paper-link>

<details id="methodology">
<summary class="font-serif text-2xl font-bold text-cobalt cursor-pointer select-none mt-8 mb-4">Methodology</summary>

### People who lost federal Medicaid

H.R. 1 (Public Law 119-21, section 71109) limits federal Medicaid funding for noncitizens to lawful permanent residents, Cuban and Haitian entrants, and citizens of the Compact of Free Association nations, starting October 1, 2026. Refugees, asylees, humanitarian parolees and survivors of trafficking and domestic violence who do not yet hold a green card lost federal eligibility. In states that use the federal option to cover lawfully residing children and pregnant women, those groups keep federally funded coverage.

The state figures come from the authors' companion workbook (November 13, 2026). Twenty-four states published a count, and those counts add up to about 484,000. They mix people identified, sent notices, disenrolled and projected to lose coverage, so they are not strictly comparable. For the other states, the figure is the midpoint of two 17A models. Model A gives each state its share of noncitizens with public health coverage in the Census Bureau's 2024 American Community Survey. Model B gives each state its share of people served by federal refugee programs in fiscal years 2022 and 2023, plus Ukrainian humanitarian parolees. Each model's national total is set so that it reproduces the counts of 22 reporting states; California and Florida are left out of that step, because California's survey share includes undocumented adults the state covers and Florida's refugee-program share includes Cuban and Haitian entrants, who kept federal eligibility. That gives a national estimate of about 520,000 to 560,000. Neither model removes children, pregnant women or green card holders directly, but setting them against mostly-adult state counts handles that roughly, so read the figures as mostly adults. The state figures add up to more than the national estimate (about 629,000), because California, Florida, North Carolina and Arizona report well above what the models predict. The page shows each reported count as the state published it, and both models' figures for every state.

### Cost per person

Each state's monthly cost starts from MACPAC's Medicaid benefit spending per full-year-equivalent expansion adult in fiscal year 2023 (MACStats Exhibit 22), trended forward four years at 5% a year, with 4.4% and 6.7% as the low and high cases (the paper draws these rates from the Congressional Budget Office's February 2026 Medicaid baseline and the CMS Office of the Actuary's June 2026 health spending projections). Later years grow the monthly cost by the same rate. That reproduces the paper's national figure ($8,099 a year in 2023, about $800 a month in 2027) and its range across states (about $490 to $1,340 a month). States that had not expanded Medicaid have no expansion-adult group; for now they use MACPAC's figure for other non-disabled adults (mostly parents and caretakers), which runs lower. Vermont's figure is suppressed in the exhibit and uses the national value. California's $544 comes from the Legislative Analyst's Office review of the 2026-27 California spending plan, and the Louisiana comparison of managed care and fee-for-service from Agafiev Macambira and coauthors (American Economic Review, 2026). The "share of state Medicaid spending" comparison uses each state's own funds from MACPAC Exhibit 16 (fiscal year 2024).

### Enrollment

The share of people who enroll depends mostly on whether they are moved over automatically. Automatic enrollment keeps it close to 100%, as in the authors' own cost calculator. New Jersey's experience (44% of people sent a records-review letter did not respond) anchors the reapply case. The paper does not estimate administrative cost. The calculator starts it at 3% of coverage cost, the low end of the 3% to 4% the authors suggest, for each state to replace with its own figure for systems, notices, a helpline and navigation help. Enrollment is held flat across years unless the reader sets a share regaining federal coverage. The cost range on the calculator carries cost growth and, where 17A published one, each state's population range. It does not include uncertainty about enrollment, which the reader sets.

### Premiums

The line follows the authors' own charge calculator. It uses Finkelstein, Hendren and Shepard (American Economic Review, 2019; NBER Working Paper 23668, Figure 10): among Massachusetts adults at 150% of poverty in fiscal year 2011, 94% enrolled when the cheapest plan was free, 70% at $39 a month, 50% at $77 and 36% at $116. With the 2011 poverty guideline for one person ($10,890), those prices are 2.9%, 5.7% and 8.5% of income. The calculator turns the reader's charge into a share of the income they pick (2026 federal poverty guidelines, by household size, with Alaska and Hawaii's own), reads enrollment off straight lines between the four points, and reports the share who stay compared with a free plan. Past 8.5% of income the last line is extended, as in the authors' calculator, and drawn dashed. The calculator assumes adults in any state respond to a share of income the way these Massachusetts adults did, and that larger households respond to the same share of family income. People with less income may respond more, and Massachusetts had a coverage mandate.

The shaded band is the paper's synthesis of three studies, in dollars: Dague (Journal of Health Economics, 2014) on Wisconsin's Medicaid premiums; McIntyre, Shepard and Layton (Health Affairs, 2024) on small marketplace premiums in Massachusetts; and the Massachusetts study above. It shows the range across studies at $10, $25, $50 and $100 a month, with straight lines between those points, and confidence is low above $50. At some incomes the line runs outside the band, so the "fewest" and "most" settings take the outer edge of both. The 5% marker is Medicaid's cap on premiums and cost sharing together (42 CFR 447.56(f)); Medicaid also bars premiums at or below 150% of poverty (42 CFR 447.55). A state-funded program is not bound by either rule, so the page treats them as a benchmark. Savings are premiums collected from people who stay, plus the cost of covering the people who leave, minus any cost of collecting premiums. Two optional settings show how savings shrink if the people who leave are healthier than average, and if collecting small premiums costs money.

### State responses

The chart and table code the paper's table of state responses as of November 13, 2026, into what each state did and how long its funding lasts. "Paying for replacement coverage" counts state-funded coverage, the Basic Health Program route and New Mexico's funded marketplace coverage; Illinois's marketplace route carries no state coverage funding and counts as help short of coverage. Shares use each state's figure from the map. This will date quickly. KFF's state actions tracker and the monthly roundups from State Health Value Strategies are good places to follow new developments.

### What the calculators leave out

They do not model churn from income changes or moves, new entrants such as people newly granted asylum, differences in benefits between delivery systems, or the cost of medical debt and uncompensated care when people go without coverage. Each estimate is a starting point for a state's own analysis, built to be replaced with the state's own numbers.

</details>
`;
