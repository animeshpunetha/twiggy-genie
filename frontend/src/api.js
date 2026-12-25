// Every call to our backend goes through this file.

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function send(path, { token, method = "GET", body, signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";

  let response;
  try {
    body = body && JSON.stringify(body);
    response = await fetch(`/api${path}`, { method, headers, body, signal });
  } catch {
    throw new ApiError(0, "Can't reach Twiggy. Check your connection and try again.");
  }
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(await response.json().catch(() => null)));
  }
  return response;
}

function errorMessage(body) {
  if (body?.error) return body.error.message; // our own business errors
  const problem = body?.detail?.[0]; // FastAPI found a field that isn't valid
  if (problem?.msg) return `${problem.loc.at(-1)}: ${problem.msg}`;
  return "Something went wrong. Please try again.";
}

export async function request(path, options) {
  return (await send(path, options)).json();
}

/** Calls onEvent for each Server-Sent Event, as soon as it arrives. */
export async function stream(path, options, onEvent) {
  const response = await send(path, options);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    buffer += value;
    // Events end with an empty line. The last piece may be incomplete, so it waits.
    const events = buffer.split("\n\n");
    buffer = events.pop();
    for (const event of events) onEvent(JSON.parse(event.replace("data: ", "")));
  }
}
