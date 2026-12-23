import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const ALLOWED_FIRST_SEGMENTS = new Set([
  "health",
  "servers",
  "incidents",
  "approvals",
  "simulator",
  "stats",
  "notifications",
]);

const OPS_API_URL_FALLBACK = "http://localhost:8000";

async function forward(request: NextRequest, method: "GET" | "POST"): Promise<NextResponse> {
  // Read env per request so runtime configuration (Cloud Run / compose) is honoured.
  const opsApiUrl = (process.env.OPS_API_URL ?? OPS_API_URL_FALLBACK).replace(/\/$/, "");
  const opsApiKey = process.env.OPS_API_KEY ?? "";

  const segments = request.nextUrl.pathname
    .replace(/^\/api\/?/, "")
    .split("/")
    .filter((segment) => segment.length > 0);

  if (segments.length === 0 || !ALLOWED_FIRST_SEGMENTS.has(segments[0])) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }

  const url = `${opsApiUrl}/api/${segments.join("/")}${request.nextUrl.search}`;
  const headers: Record<string, string> = {};
  if (opsApiKey) {
    headers["X-API-Key"] = opsApiKey;
  }

  let body: string | undefined;
  if (method === "POST") {
    headers["Content-Type"] = "application/json";
    body = await request.text();
  }

  try {
    const upstream = await fetch(url, { method, headers, body, cache: "no-store" });
    const text = await upstream.text();
    let data: unknown = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = { detail: text };
      }
    }
    return NextResponse.json(data, { status: upstream.status });
  } catch {
    return NextResponse.json({ detail: "API unreachable" }, { status: 502 });
  }
}

export async function GET(request: NextRequest): Promise<NextResponse> {
  return forward(request, "GET");
}

export async function POST(request: NextRequest): Promise<NextResponse> {
  return forward(request, "POST");
}
