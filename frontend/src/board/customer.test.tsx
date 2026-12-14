import { screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { findLatinLetters } from "../test/latinLetters";
import { renderApp, type StubResponse } from "../test/renderApp";

// The Customer's screens, from scanning a Ticket's QR code to collecting.

describe("claim page", () => {
  test("while the Claim is in progress it says 正在認領號碼牌…", () => {
    renderApp("/claim/abc123", {
      "POST /api/claims": { status: 200, body: { market_id: 1, ticket_id: 1 } },
    });
    expect(screen.getByText("正在認領號碼牌…")).toBeTruthy();
    expect(findLatinLetters()).toEqual([]);
  });

  test("the heading shows the logo in front of 好了沒, marked decorative", () => {
    renderApp("/claim/abc123", {
      "POST /api/claims": { status: 200, body: { market_id: 1, ticket_id: 1 } },
    });
    const heading = screen.getByRole("heading", { level: 1, name: "好了沒" });
    const logo = heading.querySelector("img");
    expect(logo?.getAttribute("src")).toBe("/logo.svg");
    expect(logo?.getAttribute("alt")).toBe("");
    expect(heading.firstElementChild).toBe(logo);
    expect(findLatinLetters()).toEqual([]);
  });

  const error = (status: number, code: string, message: string): StubResponse => ({
    status,
    body: { code, message, field: null },
  });

  const failures: [string, StubResponse | (() => StubResponse), string][] = [
    ["already claimed", error(409, "already_claimed", "Someone already Claimed this Ticket. Please ask the Vendor."), "這張號碼牌已經被別人認領了。請向攤商確認。"],
    ["cancelled", error(409, "ticket_closed", "This Ticket was cancelled. Please ask the Vendor."), "這張號碼牌已經取消了。請向攤商確認。"],
    ["unknown QR code", error(404, "unknown_code", "This QR code is not a ReadyYet Ticket."), "無法辨識這個 QR code。請向攤商確認。"],
    ["too many tries", error(429, "too_many_claims", "Too many Claim attempts. Please wait a few minutes and try again."), "嘗試太多次了，請稍等一下再掃描。"],
    [
      "no connection",
      () => {
        throw new TypeError("Failed to fetch");
      },
      "無法連線到伺服器，請檢查網路後再試一次。",
    ],
    ["anything else", error(500, "internal_error", "Something went wrong. Please try again."), "發生錯誤，請再試一次。"],
  ];

  test.each(failures)("when the Claim fails (%s) the message is Chinese", async (_, response, message) => {
    renderApp("/claim/abc123", { "POST /api/claims": response });
    expect((await screen.findByRole("alert")).textContent).toBe(message);
    expect(findLatinLetters()).toEqual([]);
  });
});

const waitingTicket = { id: 7, number: 42, state: "waiting", vendor_id: 3, vendor_name: "阿明蚵仔煎" };

const board = (tickets: unknown[]) => ({
  status: 200,
  body: {
    market_id: 1,
    tickets,
    map: { picture: "/map-demo.svg", pins: [{ vendor_id: 3, vendor_name: "阿明蚵仔煎", x: 0.2, y: 0.3 }] },
  },
});

describe("Board", () => {
  test("a Board with a Waiting Ticket and a Map is all Chinese", async () => {
    renderApp("/board/1", { "GET /api/markets/1/board": board([waitingTicket]) });
    expect(await screen.findByText("製作中")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("我的號碼牌");
    expect(screen.getByRole("heading", { level: 2 }).textContent).toBe("攤位地圖");
    expect(screen.getByText("點選號碼牌可在地圖上標出攤位。")).toBeTruthy();
    expect(findLatinLetters()).toEqual([]);
  });

  test("the Board heading 我的號碼牌 stays text only, with no logo", async () => {
    renderApp("/board/1", { "GET /api/markets/1/board": board([waitingTicket]) });
    const heading = await screen.findByRole("heading", { level: 1, name: "我的號碼牌" });
    expect(heading.querySelector("img")).toBeNull();
    expect(document.body.querySelector('img[src="/logo.svg"]')).toBeNull();
  });

  test("the Map's alt and aria-label say 市集地圖", async () => {
    renderApp("/board/1", { "GET /api/markets/1/board": board([waitingTicket]) });
    expect(await screen.findByRole("region", { name: "市集地圖" })).toBeTruthy();
    expect(screen.getByRole("img", { name: "市集地圖" })).toBeTruthy();
  });

  test("Collected and Cancelled Tickets show 已取餐 and 已取消, with no live Tickets left", async () => {
    renderApp("/board/1", {
      "GET /api/markets/1/board": board([
        { ...waitingTicket, id: 8, state: "collected" },
        { ...waitingTicket, id: 9, state: "cancelled" },
      ]),
    });
    expect(await screen.findByText("沒有進行中的號碼牌。")).toBeTruthy();
    expect(screen.getAllByText("已取餐")).toHaveLength(1);
    expect(screen.getAllByText("已取消")).toHaveLength(1);
    expect(findLatinLetters()).toEqual([]);
  });

  test("a Ready Ticket shows 可取餐", async () => {
    renderApp("/board/1", { "GET /api/markets/1/board": board([{ ...waitingTicket, state: "ready" }]) });
    expect(await screen.findByText("可取餐")).toBeTruthy();
    expect(findLatinLetters()).toEqual([]);
  });

  test("an empty Board tells the Customer to scan the Vendor's QR code", async () => {
    renderApp("/board/1", {
      "GET /api/markets/1/board": { status: 401, body: { code: "no_board", message: "No Board", field: null } },
    });
    expect(await screen.findByText("這裡還沒有你的號碼牌。請掃描攤商的 QR code。")).toBeTruthy();
    expect(findLatinLetters()).toEqual([]);
  });
});
