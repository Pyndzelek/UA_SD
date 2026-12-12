import type { NextRequest } from "next/server";

// the browser only talks to the Front: /api/central/<path> is forwarded to the api/<path>
const API_CENTRAL_URL = process.env.API_CENTRAL_URL ?? "http://localhost:8080";
const TIMEOUT_MS = 2000;

type Context = { params: Promise<{ path: string[] }> };

export async function GET(request: NextRequest, { params }: Context) {
  const { path } = await params;
  const url = `${API_CENTRAL_URL}/${path.join("/")}${request.nextUrl.search}`;

  try {
    const res = await fetch(url, {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    // api's answer: status + json body
    return new Response(res.body, {
      status: res.status,
      headers: {
        "content-type": res.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    // connection refused, or api is down
    return Response.json(
      { error: "API_Central not reachable" },
      { status: 502 },
    );
  }
}
