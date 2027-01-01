/** Resolves to the JSON body of a fetch, or throws an Error whose message can be shown as is. */
export async function readReply(request) {
  let res;
  try {
    res = await request;
  } catch {
    throw new Error("Couldn't reach the server. Check your connection, or try again in a minute.");
  }
  if (res.ok) return res.json();

  const { detail } = await res.json().catch(() => ({}));
  throw new Error(typeof detail === "string" ? detail : "Something went wrong on the server. Please try again.");
}
