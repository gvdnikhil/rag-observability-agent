import { useRef, useState } from "react";

/** Chat state shared by both agents. Each answer keeps its own trace, so any past
 * answer's evidence can be reopened. `send(text, history)` calls the agent's API.
 * `onExpired` runs when the server no longer has this session's data. */
export function useAgentChat({ send, searchingLabel, onExpired }) {
  const [messages, setMessages] = useState([]);
  const [selected, setSelected] = useState(null); // null = follow the newest answer
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("thinking");
  const [status, setStatus] = useState("idle");
  const timers = useRef([]);

  const newest = messages.findLastIndex((m) => m.trace);
  const shown = selected ?? newest;

  function startBusyStages() {
    const stages = [
      { at: 0, label: "thinking", status: "thinking" },
      { at: 500, label: searchingLabel, status: "searching" },
      { at: 1800, label: "checking guardrails…", status: "guardrail" },
    ];
    timers.current = stages.map((stage) =>
      setTimeout(() => {
        setBusyLabel(stage.label);
        setStatus(stage.status);
      }, stage.at)
    );
  }

  async function handleSend(text, previous = messages) {
    const history = previous.filter((m) => !m.failed).map(({ role, content }) => ({ role, content }));
    setMessages([...previous, { role: "user", content: text }]);
    setSelected(null);
    setBusy(true);
    startBusyStages();

    try {
      const { reply, trace, summary } = await send(text, history);
      if (!trace && onExpired) {
        onExpired();
        return;
      }
      setMessages((m) => [...m, { role: "assistant", content: reply, question: text, trace, summary }]);
      setStatus("done");
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: err.message, question: text, failed: true },
      ]);
      setStatus("error");
    } finally {
      timers.current.forEach(clearTimeout);
      setBusy(false);
      setTimeout(() => setStatus("idle"), 1500);
    }
  }

  /** Ask the last question again, replacing the failed attempt. */
  function handleRetry() {
    handleSend(messages.at(-1).question, messages.slice(0, -2));
  }

  function reset() {
    setMessages([]);
    setSelected(null);
  }

  return {
    status,
    reset,
    chatProps: { messages, busy, busyLabel, onSend: (text) => handleSend(text), onRetry: handleRetry, shownTrace: shown, onShowTrace: setSelected },
    traceProps: {
      trace: messages[shown]?.trace,
      summary: messages[shown]?.summary,
      question: messages[shown]?.question,
      busy,
    },
  };
}
