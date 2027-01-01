import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import Home from "./Home";
import ResumeChat from "./ResumeChat";

function answer(reply, source, blocked = false) {
  const guardrail = { blocked, threshold: 0.3, best_score: 0.8 };
  return {
    reply,
    trace: { steps: [], tool_calls: [], retrieved: [{ source, text: `text of ${source}`, score: 0.8 }], guardrail },
    summary: { llm_calls: 2, total_latency_ms: 5, total_tokens: 9, chunks_retrieved: 1, guardrail_verdict: guardrail },
  };
}

const json = (body, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  Element.prototype.scrollTo = vi.fn();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderPage(page) {
  const { container } = render(<MemoryRouter>{page}</MemoryRouter>);
  return () => within(container.querySelector(".trace-panel"));
}

async function ask(question, reply) {
  fireEvent.change(screen.getByRole("textbox"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText(reply);
  await waitFor(() => expect(screen.getByRole("textbox").disabled).toBe(false));
}

test("each answer keeps its own trace, and a new answer takes over the panel", async () => {
  fetch
    .mockReturnValueOnce(json(answer("Three modes.", "deployment.md")))
    .mockReturnValueOnce(json(answer("I won't guess.", "pricing.md", true)))
    .mockReturnValueOnce(json(answer("AES-256.", "security.md")));
  const panel = renderPage(<Home />);

  await ask("Which modes?", "Three modes.");
  expect(panel().getByText("deployment.md")).toBeTruthy();
  await ask("Weather?", "I won't guess.");
  expect(panel().getByText("pricing.md")).toBeTruthy();

  const [first, second] = screen.getAllByRole("button", { name: /trace/ });
  expect(second.textContent).toBe("✕ blocked · showing trace");
  fireEvent.click(first);
  expect(first.textContent).toBe("✓ grounded · showing trace");
  expect(second.getAttribute("aria-pressed")).toBe("false");
  expect(panel().getByText("deployment.md")).toBeTruthy();
  expect(panel().queryByText("pricing.md")).toBeNull();
  expect(panel().getByText(/Which modes\?/)).toBeTruthy();

  await ask("Encryption?", "AES-256.");
  expect(panel().getByText("security.md")).toBeTruthy();
});

test("a failed request is shown, but not sent to the model as something it said", async () => {
  fetch.mockReturnValueOnce(json({}, 500)).mockReturnValueOnce(json(answer("Three modes.", "deployment.md")));
  renderPage(<Home />);

  await ask("Which modes?", /Something went wrong/);
  expect(screen.queryByRole("button", { name: /trace/ })).toBeNull();
  await ask("Which modes, please?", "Three modes.");

  expect(JSON.parse(fetch.mock.calls[1][1].body).history).toEqual([{ role: "user", content: "Which modes?" }]);
});

test("the resume page keeps traces too, and Clear my data removes them", async () => {
  fetch
    .mockReturnValueOnce(json({ has_resume: true, chunks: 3 }))
    .mockReturnValueOnce(json(answer("Acme.", "resume")))
    .mockReturnValueOnce(json({ status: "cleared" }))
    .mockReturnValueOnce(json({ status: "ok", chunks: 3 }));
  const panel = renderPage(<ResumeChat />);
  await screen.findByRole("textbox");

  await ask("Where do they work?", "Acme.");
  expect(panel().getByText("text of resume")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Clear my data" }));
  fireEvent.click(await screen.findByRole("button", { name: "Paste text" }));
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "New resume" } });
  fireEvent.click(screen.getByRole("button", { name: "Use this text" }));

  await screen.findByRole("button", { name: "Send" });
  expect(screen.queryByText("Acme.")).toBeNull();
  expect(panel().queryByText("text of resume")).toBeNull();
});

test("a failure shows the server's reason, and Try again replaces it with the answer", async () => {
  fetch
    .mockReturnValueOnce(json({ detail: "The AI model has reached its usage limit." }, 429))
    .mockImplementationOnce(() => Promise.reject(new TypeError("Failed to fetch")))
    .mockReturnValueOnce(json(answer("Three modes.", "deployment.md")));
  renderPage(<Home />);

  await ask("Which modes?", "The AI model has reached its usage limit.");
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByText(/Couldn't reach the server/);
  expect(screen.queryByText(/usage limit/)).toBeNull();

  fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
  await screen.findByText("Three modes.");
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  expect(screen.getAllByText("Which modes?")).toHaveLength(1);
  expect(JSON.parse(fetch.mock.calls[2][1].body)).toEqual({ message: "Which modes?", history: [] });
});

test("when the resume session has expired, the page asks for the resume again", async () => {
  fetch
    .mockReturnValueOnce(json({ has_resume: true, chunks: 3 }))
    .mockReturnValueOnce(json({ reply: "Upload your resume first", trace: null, summary: null }));
  renderPage(<ResumeChat />);
  await screen.findByRole("textbox");

  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Where do they work?" } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  await screen.findByText(/Your session expired/);
  expect(screen.getByText("Click or drop a PDF here")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Clear my data" })).toBeNull();
});
