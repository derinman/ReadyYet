// The small amber 「假設」 tag in front of any number or claim not yet checked.
// The one definition of its look and label: the component below and the HTML
// that MarkdownDocument puts in place of 【假設】 both come from here.

const CLASS =
  "mr-1.5 inline-block rounded bg-amber-400/15 px-1.5 py-0.5 align-middle text-xs font-semibold text-amber-300 ring-1 ring-amber-400/40";
const LABEL = "假設";

/** The badge as HTML, for Markdown rendered with dangerouslySetInnerHTML. */
export const ASSUMPTION_BADGE_HTML = `<span class="${CLASS}">${LABEL}</span>`;

export default function AssumptionBadge() {
  return <span className={CLASS}>{LABEL}</span>;
}
