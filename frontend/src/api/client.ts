import type { ScanReport, ScanRequest } from "./contract.gen";

const BASE_URL = import.meta.env.VITE_API_URL ?? "";

export class ApiRequestError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiRequestError";
  }
}

/** FastAPI sends `detail` as a string (our 400s) or a list of field errors (422). */
function readDetail(body: unknown): string {
  if (typeof body !== "object" || body === null || !("detail" in body)) {
    return "Unexpected error from the server.";
  }
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((err: { loc?: unknown[]; msg?: string }) => {
        const field = err.loc?.slice(1).join(".") ?? "input";
        return `${field}: ${err.msg ?? "invalid value"}`;
      })
      .join("; ");
  }
  return "Unexpected error from the server.";
}

export async function scanToken(input: ScanRequest): Promise<ScanReport> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}/api/scan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
  } catch {
    throw new ApiRequestError("Cannot reach the API. Is the back end running on port 8000?", 0);
  }

  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiRequestError(readDetail(body), res.status);
  }
  return body as ScanReport;
}
