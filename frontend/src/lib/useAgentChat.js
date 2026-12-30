import { useRef, useState } from "react";

/** Chat state shared by both agents. Each answer keeps its own trace, so any past
 * answer's evidence can be reopened. `send(text, history)` calls the agent's API. */
export function useAgentChat({ send, searchingLabel }) {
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

  async function handleSend(text) {
    const history = messages.filter((m) => !m.failed).map(({ role, content }) => ({ role, content }));
    setMessages((m) => [...m, { role: "user", content: text }]);
    setSelected(null);
    setBusy(true);
    startBusyStages();

    try {
      const { reply, trace, summary } = await send(text, history);
      setMessages((m) => [...m, { role: "assistant", content: reply, question: text, trace, summary }]);
      setStatus("done");
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `Something went wrong: ${err.message}`, failed: true },
      ]);
      setStatus("error");
    } finally {
      timers.current.forEach(clearTimeout);
      setBusy(false);
      setTimeout(() => setStatus("idle"), 1500);
    }
  }

  function reset() {
    setMessages([]);
    setSelected(null);
  }

  return {
    status,
    reset,
    chatProps: { messages, busy, busyLabel, onSend: handleSend, shownTrace: shown, onShowTrace: setSelected },
    traceProps: {
      trace: messages[shown]?.trace,
      summary: messages[shown]?.summary,
      question: messages[shown]?.question,
      busy,
    },
  };
}
