export async function apiGet<T>(path: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api/central${path}`, { cache: "no-store" });
  } catch {
    throw new Error("Front not reachable");
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    // api's answer: error, detail, or HTTP status ; detail comes from FastAPI
    throw new Error(body.error ?? body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}
