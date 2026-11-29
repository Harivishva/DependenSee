import { describe, expect, it } from "vitest";
import { apiError, mockApi } from "../test/utils";
import { api, ApiError } from "./api";

describe("api client", () => {
  it("returns parsed JSON", async () => {
    mockApi({ "GET /api/health": { status: "ok", version: "1", offline_mode_default: false } });
    expect((await api.health()).status).toBe("ok");
  });

  it("maps structured error envelopes to ApiError", async () => {
    mockApi({ "GET /api/projects/9": () => apiError(404, "not_found", "project 9 not found") });
    await expect(api.project(9)).rejects.toMatchObject({ status: 404, code: "not_found", message: "project 9 not found" });
  });

  it("reports an unreachable backend clearly", async () => {
    const { vi } = await import("vitest");
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("failed"); }));
    const err = await api.health().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(0);
    expect(err.message).toMatch(/Cannot reach/);
  });

  it("sends repeated query parameters and encodes them", async () => {
    const { calls, fn } = mockApi({ "GET /api/projects/1/recovery": { results: [], coverage_note: null, dataset: { source: "", disclaimer: "" } } });
    await api.recovery(1, ["a b", "c&d"]);
    expect(String(fn.mock.calls[0][0])).toBe("/api/projects/1/recovery?failed=a+b&failed=c%26d");
    expect(calls[0].key).toBe("GET /api/projects/1/recovery");
  });

  it("uploads files as multipart form data", async () => {
    const { fn } = mockApi({ "POST /api/projects/upload": { id: 3 } });
    await api.upload([new File(["{}"], "package.json")], " My project ");
    const init = fn.mock.calls[0][1] as RequestInit;
    expect(init.body).toBeInstanceOf(FormData);
    expect((init.body as FormData).get("name")).toBe("My project");
    expect((init.body as FormData).getAll("files")).toHaveLength(1);
  });

  it("handles 204 responses", async () => {
    mockApi({ "DELETE /api/projects/1": undefined });
    await expect(api.deleteProject(1)).resolves.toBeUndefined();
  });
});
