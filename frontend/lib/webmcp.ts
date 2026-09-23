import { api } from "./api";
import type { JobPage } from "./types";

export type ReadTool = {
  name: string;
  title: string;
  description: string;
  inputSchema: object;
  annotations: { readOnlyHint: boolean; untrustedContentHint: boolean };
  execute(input: unknown): Promise<unknown>;
};
export type ModelContext = {
  registerTool(
    tool: ReadTool,
    options: { signal: AbortSignal },
  ): void | Promise<void>;
};

export function registerJobTools(
  context: ModelContext | undefined,
): () => void {
  if (!context?.registerTool) return () => {};
  const lifecycle = new AbortController();
  try {
    void Promise.resolve(
      context.registerTool(
        {
          name: "list_saved_jobs",
          title: "Read saved job opportunities",
          description:
            "Read up to 20 active saved jobs, optionally searching title, company and location. Does not modify records or navigate.",
          inputSchema: {
            type: "object",
            properties: { query: { type: "string", maxLength: 200 } },
            additionalProperties: false,
          },
          annotations: { readOnlyHint: true, untrustedContentHint: true },
          async execute(input: unknown) {
            if (!input || typeof input !== "object" || Array.isArray(input))
              throw new Error("Expected an object");
            const record = input as Record<string, unknown>;
            if (
              Object.keys(record).some((k) => k !== "query") ||
              (record.query !== undefined &&
                (typeof record.query !== "string" || record.query.length > 200))
            )
              throw new Error(
                "Expected only an optional query string of at most 200 characters",
              );
            const result = await api<JobPage>(
              `/jobs?q=${encodeURIComponent((record.query as string | undefined) ?? "")}`,
            );
            return {
              total: result.total,
              jobs: result.items.map((j) => ({
                id: j.id,
                title: j.title,
                company: j.company,
                location: j.location,
                status: j.application.status,
                specified_work_status: j.specified_work_status,
              })),
            };
          },
        },
        { signal: lifecycle.signal },
      ),
    ).catch(() => {
      lifecycle.abort();
    });
  } catch {
    lifecycle.abort();
  }
  return () => lifecycle.abort();
}
