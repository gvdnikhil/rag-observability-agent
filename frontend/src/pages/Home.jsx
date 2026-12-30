import { Link } from "react-router-dom";
import { sendMessage } from "../api";
import ChatPanel from "../components/ChatPanel";
import StatusDot from "../components/StatusDot";
import ThemeToggle from "../components/ThemeToggle";
import TracePanel from "../components/TracePanel";
import { useAgentChat } from "../lib/useAgentChat";

export default function Home() {
  const { status, chatProps, traceProps } = useAgentChat({
    send: sendMessage,
    searchingLabel: "searching knowledge base…",
  });

  return (
    <div className="app-shell">
      <div className="bg-glow" />
      <header className="app-header enter">
        <div>
          <h1>Nimbus RAG Assistant</h1>
          <p className="subtitle">An agent that shows its work — retrieval, tool calls, cost, and guardrails, live.</p>
          <Link className="nav-link" to="/resume">Try it on your own resume →</Link>
          <Link className="nav-link" to="/about">About / how it works →</Link>
        </div>
        <div className="header-actions">
          <StatusDot status={status} />
          <ThemeToggle />
        </div>
      </header>

      <main className="app-main">
        <ChatPanel {...chatProps} />
        <TracePanel key={chatProps.shownTrace} {...traceProps} />
      </main>
    </div>
  );
}
