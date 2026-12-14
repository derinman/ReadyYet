import { fireEvent, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { findLatinLettersInLabels } from "./test/latinLetters";
import { renderApp } from "./test/renderApp";

// The landing page's language rule (RY_23): body text may use Latin letters,
// but every heading, button and link label is Chinese.
test("the landing page's headings, buttons and link labels have no English", () => {
  renderApp("/");
  expect(findLatinLettersInLabels()).toEqual([]);
});

test("the home page is branded 好了沒 in its heading and tab title", () => {
  renderApp("/");
  expect(screen.getByRole("heading", { level: 1 })).toHaveProperty(
    "textContent",
    "好了沒",
  );
  expect(document.title).toBe("好了沒");
});

test("the browser tab shows the 好了沒 logo as its favicon", () => {
  renderApp("/");
  const icon = document.head.querySelector<HTMLLinkElement>('link[rel="icon"]');
  expect(icon?.getAttribute("href")).toBe("/logo.svg");
  expect(icon?.getAttribute("type")).toBe("image/svg+xml");
});

test("the home heading shows the logo in front of 好了沒, marked decorative", () => {
  renderApp("/");
  const heading = screen.getByRole("heading", { level: 1, name: "好了沒" });
  const logo = heading.querySelector("img");
  expect(logo?.getAttribute("src")).toBe("/logo.svg");
  expect(logo?.getAttribute("alt")).toBe("");
  expect(heading.firstElementChild).toBe(logo);
});

// Each element comes after the one before it in the page.
function expectInOrder(elements: HTMLElement[]) {
  for (let i = 1; i < elements.length; i++) {
    const before = elements[i - 1];
    const after = elements[i];
    expect(
      before.compareDocumentPosition(after) & Node.DOCUMENT_POSITION_FOLLOWING,
      `${before.textContent} should come before ${after.textContent}`,
    ).toBeTruthy();
  }
}

test("the landing page runs hero, video, 親自試用, 試用攤商畫面, 怎麼運作, 給誰用, then 評審導覽", () => {
  renderApp("/");
  const heading = (name: string) => screen.getByRole("heading", { name });
  expectInOrder([
    screen.getByRole("heading", { level: 1, name: "好了沒" }),
    screen.getByText(/不必再守在攤位前/),
    screen.getByRole("region", { name: "成果展示影片" }),
    heading("親自試用"),
    screen.getByRole("link", { name: "試用攤商畫面" }),
    heading("怎麼運作"),
    heading("給誰用"),
    heading("評審導覽"),
    heading("A 產品提案"),
    heading("B 程式碼與文件"),
    heading("C AI 使用與資安紀錄"),
    heading("D 成果展示"),
  ]);
});

test("親自試用 is its own top-level section, not part of 評審導覽", () => {
  renderApp("/");
  expect(screen.getByRole("heading", { level: 2, name: "親自試用" })).toBeTruthy();
  const guide = screen.getByRole("heading", { level: 2, name: "評審導覽" }).closest("section")!;
  expect(within(guide).queryByRole("heading", { name: "親自試用" })).toBeNull();
});

test("there is no 評審請由此 jump bar, but #reviewer-guide still lands on 評審導覽", () => {
  renderApp("/");
  expect(screen.queryByRole("link", { name: /評審請由此/ })).toBeNull();
  const guide = document.getElementById("reviewer-guide");
  expect(guide).toBeTruthy();
  expect(within(guide!).getByRole("heading", { level: 2, name: "評審導覽" })).toBeTruthy();
});

// The section an in-page link like "#reviewer-guide" scrolls to.
function linkTarget(link: HTMLElement): HTMLElement {
  const hash = link.getAttribute("href") ?? "";
  expect(hash).toMatch(/^#./);
  const target = document.getElementById(hash.slice(1));
  expect(target, `nothing on the page has the id in ${hash}`).toBeTruthy();
  return target!;
}

test("評審導覽 points back up to 親自試用", () => {
  renderApp("/");
  expect(linkTarget(screen.getByRole("link", { name: "親自試用在頁面上方 ↑" }))).toBe(
    screen.getByRole("region", { name: "親自試用" }),
  );
});

test("the hero's only button is 試用攤商畫面, which opens the Vendor screen", () => {
  renderApp("/");
  expect(screen.getByRole("link", { name: "試用攤商畫面" })).toHaveProperty(
    "pathname",
    "/vendor",
  );
  expect(screen.queryByRole("link", { name: "怎麼運作" })).toBeNull();
});

test("D 成果展示 points back up to the video slot", () => {
  renderApp("/");
  expect(linkTarget(screen.getByRole("link", { name: "回到影片 ↑" }))).toBe(
    screen.getByRole("region", { name: "成果展示影片" }),
  );
});

test("B 程式碼與文件 lists only 原始碼 (GitHub) and API 文件 (/docs), each with a note", () => {
  renderApp("/");
  const links = within(screen.getByRole("region", { name: "B 程式碼與文件" }));
  const items = links.getAllByRole("listitem");
  expect(items.map((li) => within(li).getByRole("link").textContent)).toEqual([
    "原始碼",
    "API 文件",
  ]);
  const href = (name: string) => links.getByRole("link", { name }).getAttribute("href");
  expect(href("原始碼")).toBe("https://github.com/derinman/ReadyYet");
  expect(href("API 文件")).toBe("/docs");
  for (const li of items) {
    const link = within(li).getByRole("link").textContent ?? "";
    expect((li.textContent ?? "").replace(link, "").trim()).toMatch(/[\u4e00-\u9fff]/);
  }
});

// The Trello board is private, so nothing on "/" may send a reviewer there.
test("no link on the landing page goes to trello.com", () => {
  renderApp("/");
  const hrefs = [...document.querySelectorAll("a[href]")].map((a) => a.getAttribute("href")!);
  expect(hrefs.filter((href) => /trello\.com/i.test(href))).toEqual([]);
});

test("the AI record names the git history and the tests as its evidence, not Trello cards", () => {
  renderApp("/");
  const record = within(screen.getByRole("region", { name: "C AI 使用與資安紀錄" }));
  const evidence = record.getByText(/查得到出處/);
  expect(evidence.textContent).toMatch(/git 歷史/);
  expect(evidence.textContent).toMatch(/測試/);
  expect(evidence.textContent).toMatch(/RY_<n>/);
  expect(evidence.textContent).not.toMatch(/Trello/);
  // How the work was done on Trello cards, and the tool list, still say so.
  expect(record.getByText(/細節都寫在 Trello 卡片的規格裡/)).toBeTruthy();
  expect(record.getByText(/透過 Trello 卡片、用 TDD/)).toBeTruthy();
  expect(record.getByText(/Trello（規格與卡片）/)).toBeTruthy();
});

test("the video slot plays the site's own demo video in a plain <video> with controls", () => {
  const { fetch } = renderApp("/");
  const slot = screen.getByRole("region", { name: "成果展示影片" });
  const videos = slot.querySelectorAll("video");
  expect(videos).toHaveLength(1);
  const video = videos[0];
  expect(video.hasAttribute("controls")).toBe(true);
  expect(video.getAttribute("src")).toBe("/video/readyyet-demo.mp4");
  // Served by the site itself: no third-party player is embedded.
  expect(slot.querySelector("iframe")).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
});

test("when the demo video can't load, the slot shows a Chinese placeholder instead of a dead player", () => {
  renderApp("/");
  const slot = screen.getByRole("region", { name: "成果展示影片" });
  fireEvent.error(slot.querySelector("video")!);
  expect(slot.querySelector("video")).toBeNull();
  expect(within(slot).getByText(/影片.*準備中/)).toBeTruthy();
  expect(slot.id).toBe("video");
  expect(findLatinLettersInLabels()).toEqual([]);
});

test("怎麼運作 shows a screenshot of the real app for each of its three steps", () => {
  renderApp("/");
  const steps = within(screen.getByRole("region", { name: "怎麼運作" }));
  const shots = steps
    .getAllByRole("listitem")
    .map((step) => within(step).getByRole("img"));
  expect(shots.map((img) => img.getAttribute("src"))).toEqual([
    "/screens/02-vendor-qr-code.webp",
    "/screens/03-board-waiting.webp",
    "/screens/06-board-ready.webp",
  ]);
  for (const img of shots) expect(img.getAttribute("alt")).toMatch(/[\u4e00-\u9fff]/);
  expect(steps.queryByText("截圖準備中")).toBeNull();
});

test("親自試用 lists four try-it steps and warns about the 5-wrong-passwords lockout", () => {
  renderApp("/");
  const tryIt = within(screen.getByRole("region", { name: "親自試用" }));
  expect(tryIt.getAllByRole("listitem")).toHaveLength(4);
  expect(tryIt.getByText(/評審試用攤/)).toBeTruthy();
  expect(tryIt.getByText(/連續輸錯 5 次密碼/)).toBeTruthy();
});

test("給誰用 covers 主辦單位, 攤商 and 顧客, with pricing marked 假設", () => {
  renderApp("/");
  const section = within(screen.getByRole("region", { name: "給誰用" }));
  for (const who of ["主辦單位", "攤商", "顧客"]) {
    expect(section.getByRole("heading", { name: who })).toBeTruthy();
  }
  const pricing = section.getByText(/由主辦單位按場次付費/);
  expect(within(pricing).getByText("假設")).toBeTruthy();
});

test("怎麼運作 shows the core flow diagram, described in Chinese", () => {
  renderApp("/");
  const how = screen.getByRole("region", { name: "怎麼運作" });
  const diagram = within(how).getByRole("img", { name: /攤商.*認領.*我的號碼牌.*可取餐/ });
  expect(diagram.getAttribute("src")).toBe("/diagrams/core-flow.svg");
});

test("C AI 使用與資安紀錄 opens with the security diagram, described in Chinese", () => {
  renderApp("/");
  const record = within(screen.getByRole("region", { name: "C AI 使用與資安紀錄" }));
  const [first] = record.getAllByRole("img");
  expect(first).toHaveProperty("alt", expect.stringMatching(/資安.*我的號碼牌.*認領.*攤商.*密碼/));
  expect(first.getAttribute("src")).toBe("/diagrams/security.svg");
});

test("C AI 使用與資安紀錄 sends the rate-limit trade-off to the rate-limits page on GitHub", () => {
  renderApp("/");
  const record = within(screen.getByRole("region", { name: "C AI 使用與資安紀錄" }));
  expect(record.getByRole("link", { name: "次數限制" }).getAttribute("href")).toBe(
    "https://github.com/derinman/ReadyYet/blob/main/docs/rate-limits.md",
  );
  expect(record.queryByText(/README 寫明這個限制的取捨/)).toBeNull();
});

// Everything a reviewer can perceive on "/": the visible text, the tab title,
// and the alt, aria-label and title attributes (image descriptions, accessible
// names, tooltips). Other attributes (class, href, data-*) are not read.
function everythingOnThePage(): string {
  const body = document.body.cloneNode(true) as HTMLElement;
  body.querySelectorAll("script, style, template, [hidden]").forEach((el) => el.remove());
  const described = [...body.querySelectorAll("[alt], [aria-label], [title]")].flatMap((el) =>
    ["alt", "aria-label", "title"].map((name) => el.getAttribute(name) ?? ""),
  );
  return [document.title, body.textContent ?? "", ...described].join("\n");
}

test("the landing page has no 〔…〕 placeholder left anywhere", () => {
  renderApp("/");
  expect(everythingOnThePage()).not.toMatch(/[〔〕]/);
});

// 應徵 (the job track) never appears on the site.
test("the landing page never says 應徵", () => {
  renderApp("/");
  expect(everythingOnThePage()).not.toMatch(/應徵/);
});
