// Live registry for the cb-* tags (citi-bike-price-cap, DRAFT). Spread into src/content/embeds.tsx in the publish
// commit; until then consumed only by src/dev/drafts.tsx (localhost). Tags are lowercase with explicit closing tags
// in the markdown (a self-closing tag swallows what follows).
import type { ComponentType } from "react";
import CbPriceCurve from "./CbPriceCurve";
import CbDurations from "./CbDurations";
import CbSavingsMap from "./CbSavingsMap";
import CbLedger from "./CbLedger";
import CbCalc from "./CbCalc";

export const cbEmbeds: Record<string, ComponentType<any>> = {
  "cb-price-curve": CbPriceCurve,
  "cb-durations": CbDurations,
  "cb-savings-map": CbSavingsMap,
  "cb-ledger": CbLedger,
  "cb-calc": CbCalc,
};
