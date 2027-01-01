import { readReply } from "./lib/request";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function sendMessage(message, history) {
  const request = fetch(`${API_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, history }),
  });
  return readReply(request);
}
