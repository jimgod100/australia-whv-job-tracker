import { describe, expect, it, vi } from "vitest";
import { registerJobTools, type ReadTool } from "@/lib/webmcp";
import { api } from "@/lib/api";
vi.mock("@/lib/api", () => ({ api: vi.fn() }));
describe("optional agent read tool", () => {
  it("registers read-only, validates inputs and cleans up", async () => {
    let tool: ReadTool | undefined;
    let signal: AbortSignal | undefined;
    const stop = registerJobTools({
      registerTool(t, options) {
        tool = t;
        signal = options.signal;
      },
    });
    expect(tool?.name).toBe("list_saved_jobs");
    expect(tool?.annotations.readOnlyHint).toBe(true);
    vi.mocked(api).mockResolvedValue({ total: 0, items: [] });
    expect(await tool!.execute({ query: "Barossa" })).toEqual({
      total: 0,
      jobs: [],
    });
    expect(api).toHaveBeenCalledWith("/jobs?q=Barossa");
    await expect(tool!.execute({ query: 3 })).rejects.toThrow(
      "optional query string",
    );
    await expect(tool!.execute({ delete: true })).rejects.toThrow();
    stop();
    expect(signal?.aborted).toBe(true);
  });
  it("tolerates browsers without WebMCP", () => {
    expect(() => registerJobTools(undefined)()).not.toThrow();
  });
});
