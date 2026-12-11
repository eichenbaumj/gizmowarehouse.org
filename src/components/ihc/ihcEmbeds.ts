// Live registry for the ihc-* tags (immigrant-hr1-coverage). Spread into src/content/embeds.tsx.
// Tags are lowercase with explicit closing
// tags in the markdown (a self-closing tag swallows what follows).
import type { ComponentType } from "react";
import IhcCoverageCalc from "./IhcCoverageCalc";
import IhcPremiumCalc from "./IhcPremiumCalc";
import IhcStateResponses from "./IhcStateResponses";
import IhcMapSvg from "./IhcMapSvg";
import { IhcChoices, IhcPaperLink } from "./IhcCards";

export const ihcEmbeds: Record<string, ComponentType<any>> = {
  "ihc-coverage-calc": IhcCoverageCalc,
  "ihc-premium-calc": IhcPremiumCalc,
  "ihc-state-responses": IhcStateResponses,
  "ihc-map": IhcMapSvg,
  "ihc-choices": IhcChoices,
  "ihc-paper-link": IhcPaperLink,
};
