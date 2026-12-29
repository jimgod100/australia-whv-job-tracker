import { NextRequest } from "next/server";

const allowedRoots = new Set([
  "jobs",
  "imports",
  "applications",
  "companies",
  "sources",
  "documents",
  "duplicates",
  "analytics",
  "meta",
  "activity",
  "gmail",
  "sync",
]);

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  if (
    !allowedRoots.has(path[0]) ||
    path.some((p) => !/^[a-zA-Z0-9_-]+$/.test(p))
  ) {
    return Response.json({ detail: "Not found" }, { status: 404 });
  }
  if (!["GET", "HEAD"].includes(request.method)) {
    const origin = request.headers.get("origin");
    const configured = process.env.PUBLIC_ORIGIN;
    const allowedOrigins = configured
      ? [configured]
      : ["http://localhost:3000", "http://127.0.0.1:3000"];
    if (origin && !allowedOrigins.includes(origin)) {
      return Response.json({ detail: "Invalid origin" }, { status: 403 });
    }
  }
  const token = process.env.API_TOKEN;
  try {
    const body = ["GET", "HEAD"].includes(request.method)
      ? undefined
      : await request.text();
    if (body && Buffer.byteLength(body) > 1_000_000)
      return Response.json({ detail: "Request too large" }, { status: 413 });
    const response = await fetch(
      `${process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000"}/${path.join("/")}${request.nextUrl.search}`,
      {
        method: request.method,
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...(path[0] === "gmail"
            ? { Cookie: request.headers.get("cookie") ?? "" }
            : {}),
        },
        body,
        cache: "no-store",
        signal: AbortSignal.timeout(
          path[0] === "gmail" && path[1] === "sync" ? 180000 : 15000,
        ),
      },
    );
    return new Response(response.body, {
      status: response.status,
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        ...(path[0] === "gmail" && response.headers.get("set-cookie")
          ? { "Set-Cookie": response.headers.get("set-cookie")! }
          : {}),
      },
    });
  } catch {
    return Response.json(
      {
        detail:
          "Backend unavailable. Check that the API and database are running.",
      },
      { status: 503 },
    );
  }
}
export { proxy as GET, proxy as POST, proxy as PATCH, proxy as DELETE };
