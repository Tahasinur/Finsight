import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";

export interface Call {
  method: string;
  path: string;
  body: unknown;
}

type Handler = (call: Call) => unknown;

/** Replaces fetch with a table of "METHOD /path" → JSON. Returns every request made, in order. */
export function mockApi(routes: Record<string, Handler | unknown>): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      const path = url.replace(/^\/api/, "");
      const call: Call = { method, path, body: typeof init?.body === "string" ? JSON.parse(init.body) : init?.body };
      calls.push(call);
      const key = `${method} ${path}`;
      if (!(key in routes)) return new Response(JSON.stringify({ detail: `No mock for ${key}` }), { status: 404 });
      const route = routes[key];
      const result = typeof route === "function" ? (route as Handler)(call) : route;
      if (result instanceof Response) return result;
      return new Response(JSON.stringify(result), { status: method === "POST" ? 201 : 200 });
    }),
  );
  return calls;
}

export function renderPage(path: string, element: ReactElement, at: string = path) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[at]}>
        <Routes>
          <Route path={path.split("?")[0]} element={element} />
          <Route path="*" element={<div>elsewhere</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
