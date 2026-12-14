import { Marked } from "marked";
import { ASSUMPTION_BADGE_CLASS } from "./AssumptionBadge";

// Renders one of the repo's Markdown documents (docs/*.md, imported with
// ?raw at build time) inside a 評審導覽 section. The document's own "# title"
// is dropped, because the section heading already names it; "##" becomes h4,
// "###" h5, so the document sits under the section's h3. The literal text
// 【假設】 becomes the amber 「假設」 badge; on GitHub it stays plain text.
// The documents are the author's own files in the repo, so their HTML is
// trusted as written.

const marked = new Marked({
  gfm: true,
  async: false,
  renderer: {
    heading({ tokens, depth }) {
      if (depth === 1) return "";
      const level = Math.min(depth + 2, 6);
      return `<h${level}>${this.parser.parseInline(tokens)}</h${level}>\n`;
    },
  },
});

const BADGE = `<span class="${ASSUMPTION_BADGE_CLASS}">假設</span>`;

function toHtml(markdown: string): string {
  const html = marked.parse(markdown) as string;
  return html.split("【假設】").join(BADGE);
}

const PROSE = [
  "leading-relaxed text-neutral-300",
  "[&_h4]:mt-8 [&_h4]:mb-2 [&_h4]:font-semibold [&_h4]:text-neutral-100",
  "[&_h5]:mt-6 [&_h5]:mb-2 [&_h5]:font-semibold [&_h5]:text-neutral-100",
  "[&_p]:mt-2 [&_ul]:mt-2 [&_ul]:list-disc [&_ul]:pl-6 [&_ol]:mt-2 [&_ol]:list-decimal [&_ol]:pl-6",
  "[&_a]:underline [&_blockquote]:mt-2 [&_blockquote]:border-l-2 [&_blockquote]:border-neutral-700 [&_blockquote]:pl-4",
  "[&_table]:mt-4 [&_table]:block [&_table]:overflow-x-auto [&_table]:text-sm",
  "[&_th]:border [&_th]:border-neutral-700 [&_th]:px-3 [&_th]:py-2 [&_th]:text-left",
  "[&_td]:border [&_td]:border-neutral-800 [&_td]:px-3 [&_td]:py-2 [&_td]:align-top",
].join(" ");

export default function MarkdownDocument({ source }: { source: string }) {
  return <div className={PROSE} dangerouslySetInnerHTML={{ __html: toHtml(source) }} />;
}
