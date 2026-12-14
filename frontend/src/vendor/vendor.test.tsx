import { fireEvent, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { findLatinLetters } from "../test/latinLetters";
import { renderApp } from "../test/renderApp";

const notSignedIn = {
  status: 401,
  body: { code: "not_signed_in", message: "Sign in as a Vendor first.", field: null },
};

test("the signed-out Vendor screen is headed 攤商登入 and has no English", async () => {
  renderApp("/vendor", { "GET /api/vendor/me": notSignedIn });
  expect(
    await screen.findByRole("heading", { level: 1, name: "攤商登入" }),
  ).toBeTruthy();
  expect(findLatinLetters()).toEqual([]);
});

const vendor = { status: 200, body: { id: 1, display_name: "阿明蚵仔煎" } };

const waitingTicket = {
  id: 7,
  number: 12,
  state: "waiting",
  claimed: false,
  created_at: "2026-12-14T10:00:00Z",
};

test("a signed-in Vendor sees a Waiting Ticket as 製作中, with no English", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": vendor,
    "GET /api/vendor/tickets": { status: 200, body: [waitingTicket] },
  });
  expect(await screen.findByText("製作中")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "今天的號碼牌" })).toBeTruthy();
  expect(screen.getByText("未認領（需喊號）")).toBeTruthy();
  expect(findLatinLetters()).toEqual([]);
});

test("a Vendor action failing with an unknown code shows a Chinese message, not the server's English", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": vendor,
    "GET /api/vendor/tickets": { status: 200, body: [waitingTicket] },
    "POST /api/vendor/tickets/7/ready": {
      status: 418,
      body: { code: "brand_new_code", message: "Something odd happened.", field: null },
    },
  });
  (await screen.findByRole("button", { name: "12 號可取餐" })).click();
  expect(await screen.findByText(/發生錯誤，請再試一次。/)).toBeTruthy();
  expect(screen.queryByText(/Something odd happened/)).toBeNull();
  expect(findLatinLetters()).toEqual([]);
});

test("issuing a Ticket shows its number and QR code hint in Chinese", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": vendor,
    "GET /api/vendor/tickets": { status: 200, body: [] },
    "POST /api/vendor/tickets": {
      status: 201,
      body: { ...waitingTicket, claim_url: "/claim/abc123" },
    },
  });
  (await screen.findByRole("button", { name: "發一張新號碼牌" })).click();
  expect(await screen.findByText("請顧客掃描 QR code")).toBeTruthy();
  expect(screen.getByRole("img", { name: "12 號的 QR code" })).toBeTruthy();
  expect(findLatinLetters()).toEqual([]);
});

test("when all 999 numbers are in use the Vendor is told in Chinese", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": vendor,
    "GET /api/vendor/tickets": { status: 200, body: [] },
    "POST /api/vendor/tickets": {
      status: 409,
      body: {
        code: "numbers_exhausted",
        message: "All 999 numbers are in use. Finish or cancel some Tickets first.",
        field: null,
      },
    },
  });
  (await screen.findByRole("button", { name: "發一張新號碼牌" })).click();
  expect(
    await screen.findByText("發號失敗：999 個號碼都還在使用中，請先完成或取消一些號碼牌。"),
  ).toBeTruthy();
  expect(findLatinLetters()).toEqual([]);
});

test("a refused move is explained in Chinese with 號碼牌, 顧客 and 製作中", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": vendor,
    "GET /api/vendor/tickets": { status: 200, body: [waitingTicket] },
    "POST /api/vendor/tickets/7/ready": {
      status: 409,
      body: {
        code: "move_not_allowed",
        message: "Only a Waiting Ticket that a Customer has Claimed can be marked Ready.",
        field: null,
      },
    },
  });
  (await screen.findByRole("button", { name: "12 號可取餐" })).click();
  expect(
    await screen.findByText(
      "12 號無法變更：只有已被顧客認領、還在製作中的號碼牌才能標為可取餐。未認領的請喊號。",
    ),
  ).toBeTruthy();
  expect(findLatinLetters()).toEqual([]);
});

test.each([
  ["signed out", { "GET /api/vendor/me": notSignedIn }],
  [
    "signed in",
    {
      "GET /api/vendor/me": vendor,
      "GET /api/vendor/tickets": { status: 200, body: [waitingTicket] },
    },
  ],
])("the Vendor screen (%s) shows the small logo with the 好了沒 wordmark at the top", async (_, routes) => {
  renderApp("/vendor", routes);
  const wordmark = await screen.findByText("好了沒");
  const logo = wordmark.querySelector("img");
  expect(logo?.getAttribute("src")).toBe("/logo.svg");
  expect(logo?.getAttribute("alt")).toBe("");
  expect(document.querySelector("main")?.firstElementChild).toBe(wordmark);
  expect(findLatinLetters()).toEqual([]);
});

const noConnection = () => {
  throw new TypeError("Failed to fetch");
};

test("signing in without a connection says so in the shared network wording", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": notSignedIn,
    "POST /api/vendor/sign-in": noConnection,
  });
  fireEvent.change(await screen.findByLabelText("帳號"), { target: { value: "oyster" } });
  fireEvent.change(screen.getByLabelText("密碼"), { target: { value: "secret" } });
  fireEvent.click(screen.getByRole("button", { name: "登入" }));
  expect((await screen.findByRole("alert")).textContent).toBe("無法連線到伺服器，請檢查網路後再試一次。");
  expect(findLatinLetters()).toEqual([]);
});

test("a wrong login or password shows the Chinese message, with no English", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": notSignedIn,
    "POST /api/vendor/sign-in": {
      status: 401,
      body: { code: "invalid_credentials", message: "Login or password is wrong.", field: null },
    },
  });
  fireEvent.change(await screen.findByLabelText("帳號"), { target: { value: "oyster" } });
  fireEvent.change(screen.getByLabelText("密碼"), { target: { value: "wrong" } });
  fireEvent.click(screen.getByRole("button", { name: "登入" }));
  expect((await screen.findByRole("alert")).textContent).toBe("帳號或密碼錯誤");
  expect(findLatinLetters()).toEqual([]);
});

test("signing in too many times shows the Chinese wait message, with no English", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": notSignedIn,
    "POST /api/vendor/sign-in": {
      status: 429,
      body: {
        code: "too_many_sign_ins",
        message: "Too many sign-in attempts. Please wait a few minutes and try again.",
        field: null,
      },
    },
  });
  fireEvent.change(await screen.findByLabelText("帳號"), { target: { value: "oyster" } });
  fireEvent.change(screen.getByLabelText("密碼"), { target: { value: "secret" } });
  fireEvent.click(screen.getByRole("button", { name: "登入" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "嘗試太多次了，請 10 分鐘後再試，或聯絡主辦單位。",
  );
  expect(findLatinLetters()).toEqual([]);
});

test("issuing a Ticket without a connection says so in the shared network wording", async () => {
  renderApp("/vendor", {
    "GET /api/vendor/me": vendor,
    "GET /api/vendor/tickets": { status: 200, body: [] },
    "POST /api/vendor/tickets": noConnection,
  });
  (await screen.findByRole("button", { name: "發一張新號碼牌" })).click();
  expect(await screen.findByText("發號失敗：無法連線到伺服器，請檢查網路後再試一次。")).toBeTruthy();
  expect(findLatinLetters()).toEqual([]);
});
