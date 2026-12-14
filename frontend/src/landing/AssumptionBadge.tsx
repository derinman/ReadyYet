export const ASSUMPTION_BADGE_CLASS =
  "mr-1.5 inline-block rounded bg-amber-400/15 px-1.5 py-0.5 align-middle text-xs font-semibold text-amber-300 ring-1 ring-amber-400/40";

/** The small amber 「假設」 tag in front of any number or claim not yet checked. */
export default function AssumptionBadge() {
  return <span className={ASSUMPTION_BADGE_CLASS}>假設</span>;
}
