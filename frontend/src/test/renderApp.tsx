import { cleanup, render } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import indexHtml from "../../index.html?raw";
import App from "../App";

// The one frontend test seam: render the whole App at a path, the way a
// browser would after loading index.html, with only the network stubbed.
//
//   const { fetch } = renderApp("/board/1", {
//     "GET /api/markets/1/board": { status: 200, body: { tickets: [] } },
//   });
//
// Each route key is "<METHOD> <path>" (path without query string). A value
// can be a response or a function returning one, for responses that change
// between calls. A request with no matching route fails the test loudly.

export type StubResponse = { status?: number; body?: unknown };
export type Routes = Record<
  string,
  StubResponse | ((init: RequestInit | undefined) => StubResponse)
>;

function loadIndexHead() {
  const doc = new DOMParser().parseFromString(indexHtml, "text/html");
  document.documentElement.lang = doc.documentElement.lang;
  document.head.innerHTML = doc.head.innerHTML;
  document.title = doc.title;
}

export function renderApp(path: string, routes: Routes = {}) {
  loadIndexHead();
  window.history.replaceState(null, "", path);
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(
      typeof input === "string" || input instanceof URL ? input : input.url,
      window.location.origin,
    );
    const method = (init?.method ?? "GET").toUpperCase();
    const key = `${method} ${url.pathname}`;
    const route = routes[key];
    if (!route) throw new Error(`renderApp: no stubbed response for ${key}`);
    const { status = 200, body } =
      typeof route === "function" ? route(init) : route;
    return new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetch);
  const result = render(<App />);
  return { ...result, fetch };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
