import { screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { renderApp } from "./test/renderApp";

// Deliverables A and C on "/" (RY_25): the proposal and the AI and security
// record are rendered from two Markdown documents in the repo's docs/.

// Everything between a 評審導覽 heading and the next one: the part of the
// page that belongs to that deliverable.
function deliverable(name: string): HTMLElement {
  const heading = screen.getByRole("heading", { level: 3, name });
  const part = document.createElement("div");
  for (
    let node = heading.nextElementSibling;
    node && node.tagName !== "H3";
    node = node.nextElementSibling
  ) {
    part.appendChild(node.cloneNode(true));
  }
  return part;
}

function headingsIn(part: HTMLElement): string[] {
  return [...part.querySelectorAll("h1, h2, h3, h4, h5, h6")].map(
    (h) => h.textContent?.trim() ?? "",
  );
}

test("A 產品提案 shows the proposal's Q1–Q5 and 參考資料 headings", () => {
  renderApp("/");
  const headings = headingsIn(deliverable("A 產品提案"));
  expect(headings.slice(0, 1)).toEqual(["Q1 誰需要它？"]);
  expect(headings.filter((h) => /^Q[1-5] /.test(h))).toHaveLength(5);
  expect(headings).toContain("Q5 如何驗證有人需要？");
  expect(headings.at(-1)).toBe("參考資料");
});

test("a 【假設】 marker in the proposal shows as a 假設 badge, not as the raw marker", () => {
  renderApp("/");
  const proposal = deliverable("A 產品提案");
  expect(proposal.textContent).not.toContain("【假設】");
  const badges = within(proposal).getAllByText("假設", { selector: "span" });
  expect(badges.length).toBeGreaterThan(0);
  expect(badges[0].parentElement?.textContent).not.toBe("假設");
});

test("links in the proposal's Markdown render as links", () => {
  renderApp("/");
  const references = deliverable("A 產品提案");
  const links = within(references).getAllByRole("link");
  expect(links.length).toBeGreaterThan(0);
  for (const link of links) expect(link.getAttribute("href")).toMatch(/^https?:\/\//);
});
