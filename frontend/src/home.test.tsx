import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { findLatinLetters } from "./test/latinLetters";
import { renderApp } from "./test/renderApp";

test("the home page has no English except the API docs link", () => {
  renderApp("/");
  expect(findLatinLetters()).toEqual([]);
});

test("the home page is branded 好了沒 in its heading and tab title", () => {
  renderApp("/");
  expect(screen.getByRole("heading", { level: 1 })).toHaveProperty(
    "textContent",
    "好了沒",
  );
  expect(document.title).toBe("好了沒");
});

test("the home page links to the Vendor screen as 攤商畫面", () => {
  renderApp("/");
  expect(screen.getByRole("link", { name: "攤商畫面" })).toHaveProperty(
    "pathname",
    "/vendor",
  );
});

test("the home page keeps the developer link API 文件：/docs", () => {
  renderApp("/");
  expect(screen.getByText(/API 文件：/)).toHaveProperty(
    "textContent",
    "API 文件：/docs",
  );
  expect(screen.getByRole("link", { name: "/docs" })).toHaveProperty(
    "pathname",
    "/docs",
  );
});
