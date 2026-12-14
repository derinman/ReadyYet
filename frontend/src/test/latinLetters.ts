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
