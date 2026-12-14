// Shared check for RY_11: every word a Customer or Vendor sees is Chinese.
//
//   expect(findLatinLetters()).toEqual([]);
//
// Looks at visible text, the aria-label, alt and title attributes, and
// document.title, and returns each piece that still has a Latin letter
// once the allowed strings ("QR code", "API", "/docs") are taken out.
// Pass a container to check only part of the page.

export const ALLOWED_LATIN = ["QR code", "API", "/docs"];

const CHECKED_ATTRIBUTES = ["aria-label", "alt", "title"];

function hasLatinLetter(text: string): boolean {
  let rest = text;
  for (const allowed of ALLOWED_LATIN) rest = rest.split(allowed).join("");
  return /[A-Za-z]/.test(rest);
}

function visibleTextPieces(root: Node): string[] {
  const pieces: string[] = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const parent = node.parentElement;
    if (parent && ["SCRIPT", "STYLE", "NOSCRIPT"].includes(parent.tagName)) {
      continue;
    }
    const text = node.textContent?.trim();
    if (text) pieces.push(text);
  }
  return pieces;
}

export function findLatinLetters(root: Element = document.body): string[] {
  const found: string[] = [];
  if (hasLatinLetter(document.title)) found.push(`<title>: ${document.title}`);
  for (const text of visibleTextPieces(root)) {
    if (hasLatinLetter(text)) found.push(`text: ${text}`);
  }
  const elements = [root, ...root.querySelectorAll("*")];
  for (const element of elements) {
    for (const name of CHECKED_ATTRIBUTES) {
      const value = element.getAttribute(name);
      if (value && hasLatinLetter(value)) found.push(`${name}: ${value}`);
    }
  }
  return found;
}

// The softer rule for the landing page at "/" (RY_23): body text may use
// Latin letters, but headings, buttons and link labels must be Chinese.
//
//   expect(findLatinLettersInLabels()).toEqual([]);
//
// On top of ALLOWED_LATIN, a label may say "AI", and a heading may start with
// its deliverable letter A–D ("A 產品提案") or with the proposal question it
// answers, Q1–Q5 ("Q1 誰需要它？", from docs/proposal.md). Nothing else is
// let through. Returns each offending label.

const LABEL_ALLOWED_LATIN = [...ALLOWED_LATIN, "AI"];
const LABEL_SELECTOR = "h1, h2, h3, h4, h5, h6, button, a, [role='button']";

function labelHasLatinLetter(element: Element): boolean {
  let rest = element.getAttribute("aria-label") ?? element.textContent ?? "";
  rest = rest.trim();
  if (/^H[1-6]$/.test(element.tagName)) rest = rest.replace(/^(?:[A-D]|Q[1-5])\s/, "");
  for (const allowed of LABEL_ALLOWED_LATIN) rest = rest.split(allowed).join("");
  return /[A-Za-z]/.test(rest);
}

export function findLatinLettersInLabels(root: Element = document.body): string[] {
  const found: string[] = [];
  if (hasLatinLetter(document.title)) found.push(`<title>: ${document.title}`);
  for (const element of root.querySelectorAll(LABEL_SELECTOR)) {
    if (labelHasLatinLetter(element)) {
      found.push(`${element.tagName.toLowerCase()}: ${element.textContent?.trim()}`);
    }
  }
  return found;
}
