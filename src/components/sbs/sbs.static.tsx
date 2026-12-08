import type { ComponentType } from "react";
import budgetIndex from "../../../public/data/state-budget-sankey/index.json";
import { fmtDollars, fmtPct } from "@/config/stateBudgetSankey";

const StateBudgetSankeyStatic: ComponentType = () => {
  return (
    <figure data-static-embed="state-budget-sankey" className="my-6">
      <table>
        <thead>
          <tr>
            <th>State</th>
            <th>Cycle</th>
            <th>Fiscal Period</th>
            <th>Bill</th>
            <th>Enacted All Funds</th>
            <th>General Fund</th>
            <th>GF Share</th>
            <th>Line Items</th>
          </tr>
        </thead>
        <tbody>
          {budgetIndex.states.map((s) => (
            <tr key={s.abbr}>
              <td>{s.name}</td>
              <td>{s.cycle}</td>
              <td>{s.fiscal_period}</td>
              <td>{s.bill}</td>
              <td>{fmtDollars(s.total_all_funds, "enacted")}</td>
              <td>{fmtDollars(s.total_general_fund, "enacted")}</td>
              <td>{fmtPct(s.total_general_fund, s.total_all_funds)}</td>
              <td>{s.line_item_count.toLocaleString("en-US")}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <figcaption className="mt-2 text-sm text-steel">
        Interactive multi-level Sankey diagram of enacted state budgets in the browser, covering{" "}
        {budgetIndex.states.length} states and{" "}
        {budgetIndex.states
          .reduce((sum, s) => sum + s.line_item_count, 0)
          .toLocaleString("en-US")}{" "}
        appropriations line items.
      </figcaption>
    </figure>
  );
};

export const sbsEmbedsStatic: Record<string, ComponentType> = {
  "state-budget-sankey": StateBudgetSankeyStatic,
};
