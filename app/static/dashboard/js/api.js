// The only place the dashboard calls fetch(). Sends the CSRF header and turns
// the API's error envelope into an ApiError that views can handle.
export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message);
    Object.assign(this, { status, code, details });
  }
}

export async function api(path, { method = "GET", body, redirectOn401 = true } = {}) {
  let res;
  try {
    res = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: {
        "X-Requested-With": "dashboard",
        ...(body !== undefined && { "Content-Type": "application/json" }),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "network_error", "Couldn't reach the server. Check your connection.");
  }

  if (res.status === 401 && redirectOn401) {
    location.hash = "#/login";
  }
  if (res.status === 204) return null;

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const e = data?.error ?? {};
    throw new ApiError(res.status, e.code ?? "unknown_error", e.message ?? "Something went wrong.", e.details);
  }
  return data;
}
