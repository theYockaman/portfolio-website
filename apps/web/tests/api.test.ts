import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, errorMessage, onSignedOut, request } from "../src/api";

describe("errorMessage", () => {
  it("reads FastAPI's detail", () => {
    expect(errorMessage({ detail: "Not allowed" }, 403)).toBe("Not allowed");
    expect(
      errorMessage({ detail: [{ loc: ["body", "slug"], msg: "Value error, use lowercase letters" }] }, 422),
    ).toBe("slug: use lowercase letters");
    expect(errorMessage("<html>", 502)).toBe("Request failed (502)");
  });
});

describe("request", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("sends the CSRF header and JSON", async () => {
    const fetch = vi.fn(async () => new Response(JSON.stringify({ ok: true }), {
      status: 200, headers: { "content-type": "application/json" },
    }));
    vi.stubGlobal("fetch", fetch);
    await expect(request("/api/site/profile", { method: "PUT", body: { name: "N" } })).resolves.toEqual({ ok: true });
    const [, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect((init.headers as Record<string, string>)["X-Requested-With"]).toBe("portfolio");
    expect(init.body).toBe('{"name":"N"}');
  });

  it("tells listeners when the session is gone", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Sign in" }), {
      status: 401, headers: { "content-type": "application/json" },
    })));
    const listener = vi.fn();
    const stop = onSignedOut(listener);
    await expect(request("/api/site/profile")).rejects.toBeInstanceOf(ApiError);
    expect(listener).toHaveBeenCalledOnce();
    stop();
  });
});
