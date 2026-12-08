import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const ALLOWED_FIRST_SEGMENTS = new Set([
  "health",
  "servers",
  "incidents",
  "approvals",
  "simulator",
  "stats",
]);

const OPS_API_URL = (process.env.OPS_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
const OPS_API_KEY = process.env.OPS_API_KEY ?? "";

async function forward(request: NextRequest, method: "GET" | "POST"): Promise<NextResponse> {
  const segments = request.nextUrl.pathname
    .replace(/^\/api\/?/, "")
    .split("/")
    .filter((segment) => segment.length > 0);

  if (segments.length === 0 || !ALLOWED_FIRST_SEGMENTS.has(segments[0])) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }

  const url = `${OPS_API_URL}/api/${segments.join("/")}${request.nextUrl.search}`;
  const headers: Record<string, string> = {};
  if (OPS_API_KEY) {
    headers["X-API-Key"] = OPS_API_KEY;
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
