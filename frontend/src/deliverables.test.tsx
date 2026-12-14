import { screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import aiAndSecurity from "../../docs/ai-and-security.md?raw";
import proposal from "../../docs/proposal.md?raw";
import { renderApp } from "./test/renderApp";

// Deliverables A and C on "/" (RY_25): the proposal and the AI and security
// record are rendered from two Markdown documents in the repo's docs/.

// The part of 評審導覽 that belongs to one deliverable, named by its heading.
function deliverable(name: string): HTMLElement {
  return screen.getByRole("region", { name });
}

// The headings inside a deliverable, below its own.
function headingsIn(part: HTMLElement): string[] {
  return within(part)
    .getAllByRole("heading")
    .slice(1)
    .map((h) => h.textContent?.trim() ?? "");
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
  // The badge is its own element, with only 假設 in it, inside a sentence.
  const [badge] = within(proposal).getAllByText("假設");
  const sentence = within(proposal)
    .getAllByText(/\S/)
    .find((text) => text !== badge && text.contains(badge));
  expect(sentence?.textContent).toMatch(/^假設\S/);
});

test("links in the proposal's Markdown render as links", () => {
  renderApp("/");
  const references = deliverable("A 產品提案");
  const links = within(references).getAllByRole("link");
  expect(links.length).toBeGreaterThan(0);
  for (const link of links) expect(link.getAttribute("href")).toMatch(/^https?:\/\//);
});

test("C AI 使用與資安紀錄 shows the security table: 風險, 防護措施, 驗證方式, 實際結果, the four risks", () => {
  renderApp("/");
  const record = deliverable("C AI 使用與資安紀錄");
  const table = within(record).getByRole("table");
  const columns = within(table)
    .getAllByRole("columnheader")
    .map((th) => th.textContent?.trim());
  expect(columns).toEqual(["風險", "防護措施", "驗證方式", "實際結果"]);
  const risks = within(table)
    .getAllByRole("row")
    .slice(1)
    .map((row) => within(row).getAllByRole("cell")[0].textContent ?? "");
  expect(risks).toHaveLength(4);
  // Each risk may use the glossary's English term or its Chinese word.
  for (const [risk, words] of [
    [risks[0], /Board|我的號碼牌/],
    [risks[1], /Claim|認領/],
    [risks[2], /(Vendor|攤商).*(Ticket|號碼牌)/],
    [risks[3], /密碼/],
  ] as const) {
    expect(risk).toMatch(words);
  }
});

test("C AI 使用與資安紀錄 says how XSS is handled and that the server enforces every rule", () => {
  renderApp("/");
  const record = deliverable("C AI 使用與資安紀錄");
  expect(record.textContent).toMatch(/XSS/);
  expect(record.textContent).toMatch(/403/);
  expect(record.textContent).toMatch(/409/);
});

test("C AI 使用與資安紀錄 lists the other protections and why there is no CSP header", () => {
  renderApp("/");
  const text = deliverable("C AI 使用與資安紀錄").textContent ?? "";
  expect(text).toMatch(/500.*stack trace/);
  expect(text).toContain("tests/test_logging.py");
  expect(text).toMatch(/Claim code/);
  expect(text).toMatch(/CSP/);
});

test("C AI 使用與資安紀錄 has 我的貢獻與 AI 的角色, which states no hours", () => {
  renderApp("/");
  const record = deliverable("C AI 使用與資安紀錄");
  expect(headingsIn(record)).toContain("我的貢獻與 AI 的角色");
  expect(record.textContent).not.toMatch(/\d+\s*(小時|個鐘頭|hours?)/);
});

test("C AI 使用與資安紀錄 has two prompts and no 〔…〕 placeholder left", () => {
  renderApp("/");
  const record = deliverable("C AI 使用與資安紀錄");
  expect(headingsIn(record).filter((h) => /^提示詞[一二三]/.test(h))).toHaveLength(2);
  expect(record.textContent).not.toMatch(/〔/);
});

test("C AI 使用與資安紀錄 has the prompts, the three AI questions and says agents did much of the work", () => {
  renderApp("/");
  const record = deliverable("C AI 使用與資安紀錄");
  const headings = headingsIn(record);
  for (const question of [
    "代表性提示詞",
    "AI 哪一次幫我省下最多時間？",
    "哪一次出錯、不安全或不適合？",
    "我怎麼發現、怎麼修正？",
  ]) {
    expect(headings).toContain(question);
  }
  expect(record.textContent).toMatch(/AI agent/);
});

// The words come from the documents, not from components: every "##" and
// "###" heading in each file is on the page, in the same order, so editing a
// document and rebuilding is all it takes to change the page.
function documentHeadings(markdown: string): string[] {
  return [...markdown.matchAll(/^#{2,3} (.+)$/gm)].map((m) => m[1].trim());
}

test.each([
  ["A 產品提案", "docs/proposal.md", proposal],
  ["C AI 使用與資安紀錄", "docs/ai-and-security.md", aiAndSecurity],
])("%s shows every heading of %s, in order", (section, _file, markdown) => {
  renderApp("/");
  expect(headingsIn(deliverable(section))).toEqual(documentHeadings(markdown));
});

test("A 產品提案 has no 〔…〕 placeholder and no example.com link left", () => {
  renderApp("/");
  const proposal = deliverable("A 產品提案");
  expect(proposal.textContent).not.toMatch(/[〔〕]/);
  for (const link of within(proposal).getAllByRole("link")) {
    expect(link.getAttribute("href")).not.toMatch(/example\.com/);
  }
});
