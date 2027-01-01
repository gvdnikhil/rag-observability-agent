import { readReply } from "./request";
import { fetchWithSession } from "./session";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function getSessionStatus() {
  return readReply(fetchWithSession(`${API_URL}/api/session`));
}

export function clearSession() {
  return readReply(fetchWithSession(`${API_URL}/api/session`, { method: "DELETE" }));
}

export function uploadResumePdf(file) {
  const form = new FormData();
  form.append("file", file);
  return readReply(fetchWithSession(`${API_URL}/api/resume/pdf`, { method: "POST", body: form }));
}

export function uploadResumeText(text) {
  return readReply(fetchWithSession(`${API_URL}/api/resume/text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  }));
}

export function sendResumeChat(message) {
  return readReply(fetchWithSession(`${API_URL}/api/resume/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  }));
}
