export default `
A governor elected in November gets nine to eleven weeks before taking office, and the first executive budget comes due soon after. The appropriations act waiting for the transition team runs past a thousand line items in five of these six states, spread across dedicated trust funds and federal grants. I put six recent enacted budgets into one color-coded Sankey. Five of them (Ohio, Texas, Wisconsin, Georgia, and Florida) belong to states swearing in a new governor in January 2027, and the sixth is Virginia, whose new governor took office in January 2026.

<state-budget-sankey></state-budget-sankey>

## Start by toggling to General Fund

On the default All Funds view, budgets look more flexible than they are. Ohio's HB 96 appropriates {oh_all} over two years once pass-throughs and double counts come out ({oh_gross} as printed), and Texas's SB 1 appropriates {tx_all}. The general fund supplies {oh_gf_pct} of Ohio's ({oh_gf}, counting only the state money in its General Revenue Fund) and {tx_gf_pct} of Texas's ({tx_gf}). Federal grants, fees, lottery proceeds, and motor fuel taxes come with legal limits on what they can pay for. General fund money is freer, though much of it already goes to school aid formulas and the state share of Medicaid. **General Fund Only** shows what is left without the restricted money. Each state defines its general fund differently, and the line just above the chart says how.

Transportation shows the difference best. Texas pays for highways from the State Highway Fund, federal reimbursements, and voter-approved transfers of oil and gas severance taxes and sales taxes, so the Texas Department of Transportation drops from {tx_dot_all} in All Funds to {tx_dot_gf} in General Revenue. Ohio's highway budget is a separate bill (HB 54), so its Department of Transportation shows only {oh_odot} of transit, airport, and rail money.

## Zoom into an agency

Click an agency to zoom in. The Ohio Department of Medicaid ({oh_medicaid_all}) splits into {oh_medicaid_gf} from the general fund, {oh_medicaid_fed} federal, and {oh_medicaid_other} from dedicated funds, the largest being the hospital franchise fee ({oh_hff}). Ohio runs {oh_grf_fed} of the federal share through its General Revenue Fund, so the GRF bar in that view reads {oh_mcd_grf} even though only {oh_medicaid_gf} of it is state money.

Most clicks also say what that item pays for, summarized from official text. **GF Tradeoffs** shows how deep the cuts elsewhere would go to pay for a new general fund initiative.

## Sources and definitions

All six budgets are shown as enacted, after the governors' vetoes. Each state's totals start from figures its legislature or budget office published, and the notes under the chart say what I left out, what each general fund includes, and where a number is an estimate. These are amounts appropriated, not what the states end up spending. **Annualized / yr** and **Per Resident / yr** divide two-year budgets by two, so biennial and annual states sit on the same yearly scale. Population is the 2024 Census estimate.

Want another state added? Email me at [joe@group17a.com](mailto:joe@group17a.com).
`;
