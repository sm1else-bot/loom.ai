import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import type { LoomConfig } from "../App";
import GraphView from "../components/GraphView";
import QuizPanel from "../components/QuizPanel";

interface Props {
  config: LoomConfig;
  onMyTutors: () => void;
}

interface Message {
  role: "user" | "tutor";
  content: string;
}

export interface GraphData {
  nodes: {
    id: string;
    label: string;
    definition: string;
    type: string;
    difficulty: string;
    url: string;
    color: string;
  }[];
  edges: {
    from: string;
    to: string;
    type: string;
  }[];
}

const LOADING_PHRASES = [
  "Searching the graph...",
  "Mapping concepts...",
  "Tracing connections...",
  "Deliberating...",
  "Composing response...",
  "Almost there...",
];

const DIFFICULTY_COLORS: Record<string, string> = {
  beginner: "text-sky-400 bg-sky-400/10 border-sky-400/20",
  intermediate: "text-amber-400 bg-amber-400/10 border-amber-400/20",
  advanced: "text-rose-400 bg-rose-400/10 border-rose-400/20",
};

export default function Chat({ config, onMyTutors }: Props) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "tutor",
      content: `Hi! I'm ${config.tutor_name}, your ${config.topic} tutor. Ask me anything!`,
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadingPhrase, setLoadingPhrase] = useState(LOADING_PHRASES[0]);
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], edges: [] });
  const [selectedNode, setSelectedNode] = useState<GraphData["nodes"][0] | null>(null);
  const [rightPanel, setRightPanel] = useState<"graph" | "quiz">("graph");

  // Node editing
  const [editingNode, setEditingNode] = useState(false);
  const [editLabel, setEditLabel] = useState("");
  const [editDefinition, setEditDefinition] = useState("");
  const [editDifficulty, setEditDifficulty] = useState("");
  const [editSaving, setEditSaving] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function openEdit(node: GraphData["nodes"][0]) {
    setEditLabel(node.label);
    setEditDefinition(node.definition);
    setEditDifficulty(node.difficulty);
    setEditingNode(true);
  }

  async function saveEdit() {
    if (!selectedNode) return;
    setEditSaving(true);
    try {
      await fetch(`/api/graph/node/${selectedNode.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ label: editLabel, definition: editDefinition, difficulty: editDifficulty }),
      });
      // Update local graphData
      setGraphData((prev) => ({
        ...prev,
        nodes: prev.nodes.map((n) =>
          n.id === selectedNode.id
            ? { ...n, label: editLabel, definition: editDefinition, difficulty: editDifficulty }
            : n
        ),
      }));
      setSelectedNode((prev) =>
        prev ? { ...prev, label: editLabel, definition: editDefinition, difficulty: editDifficulty } : null
      );
      setEditingNode(false);
    } catch {
      // ignore
    } finally {
      setEditSaving(false);
    }
  }

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault();
    const query = input.trim();
    if (!query || loading) return;

    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: query }]);
    setLoading(true);
    setLoadingPhrase(LOADING_PHRASES[0]);
    let phraseIdx = 0;
    const phraseTimer = setInterval(() => {
      phraseIdx = (phraseIdx + 1) % LOADING_PHRASES.length;
      setLoadingPhrase(LOADING_PHRASES[phraseIdx]);
    }, 2000);

    const history = messages
      .slice(1)
      .slice(-8)
      .map((m) => ({ role: m.role === "tutor" ? "assistant" : "user", content: m.content }));

    try {
      const res = await fetch("/api/query/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, history }),
      });

      if (!res.ok || !res.body) throw new Error("Stream failed");

      clearInterval(phraseTimer);
      setLoading(false);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = "";
      let buffer = "";
      let placeholderAdded = false;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const event = JSON.parse(line.slice(6));
            if (event.type === "meta") {
              if (event.graph?.nodes?.length > 0) setGraphData(event.graph);
            } else if (event.type === "token") {
              if (!placeholderAdded) {
                setMessages((prev) => [...prev, { role: "tutor", content: "" }]);
                placeholderAdded = true;
              }
              accumulated += event.text;
              setMessages((prev) => {
                const updated = [...prev];
                updated[updated.length - 1] = { role: "tutor", content: accumulated };
                return updated;
              });
            }
          } catch {
            // malformed event
          }
        }
      }

      if (!placeholderAdded) {
        setMessages((prev) => [
          ...prev,
          { role: "tutor", content: "I wasn't able to generate an answer. Please try again." },
        ]);
      }
    } catch {
      clearInterval(phraseTimer);
      setLoading(false);
      setMessages((prev) => [
        ...prev,
        { role: "tutor", content: "Something went wrong. Please try again." },
      ]);
    }
  }

  const difficultyClass = DIFFICULTY_COLORS[config.difficulty ?? "intermediate"] ?? DIFFICULTY_COLORS.intermediate;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-zinc-800 bg-zinc-950">
        <div className="flex items-center gap-3">
          <span className="text-white font-bold text-xl">loom</span>
          <span className="text-zinc-500 text-sm">·</span>
          <span className="text-emerald-400 text-sm font-medium">{config.topic}</span>
          {config.difficulty && (
            <span className={`text-xs px-2 py-0.5 rounded-full border font-medium ${difficultyClass}`}>
              {config.difficulty}
            </span>
          )}
        </div>
        <div className="flex items-center gap-4">
          <span className="text-zinc-500 text-sm">{config.tutor_name}</span>
          <button
            onClick={onMyTutors}
            className="text-xs border border-zinc-700 hover:border-zinc-500 text-zinc-400 hover:text-zinc-200 px-3 py-1.5 rounded-lg transition"
          >
            My tutors
          </button>
        </div>
      </header>

      {/* Main layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Chat panel */}
        <div className="flex flex-col flex-1 max-w-2xl border-r border-zinc-800">
          {/* Messages */}
          <div className="flex-1 overflow-y-auto px-6 py-6 flex flex-col gap-5">
            {messages.map((msg, i) => (
              <div
                key={i}
                className={`flex flex-col gap-1 ${msg.role === "user" ? "items-end" : "items-start"}`}
              >
                <span className="text-xs text-zinc-600 px-1">
                  {msg.role === "user" ? "You" : config.tutor_name}
                </span>
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    msg.role === "user"
                      ? "bg-emerald-600 text-white rounded-br-sm"
                      : "bg-zinc-800 text-zinc-100 rounded-bl-sm"
                  }`}
                >
                  {msg.role === "user" ? (
                    msg.content
                  ) : (
                    <ReactMarkdown
                      components={{
                        h1: ({ children }) => <h1 className="text-base font-bold mt-3 mb-1 text-emerald-400">{children}</h1>,
                        h2: ({ children }) => <h2 className="text-sm font-bold mt-3 mb-1 text-emerald-400">{children}</h2>,
                        h3: ({ children }) => <h3 className="text-sm font-semibold mt-2 mb-1 text-zinc-200">{children}</h3>,
                        p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
                        strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
                        em: ({ children }) => <em className="italic text-zinc-300">{children}</em>,
                        ul: ({ children }) => <ul className="list-disc list-inside mb-2 space-y-0.5">{children}</ul>,
                        ol: ({ children }) => <ol className="list-decimal list-inside mb-2 space-y-0.5">{children}</ol>,
                        li: ({ children }) => <li className="ml-2">{children}</li>,
                        code: ({ children }) => <code className="bg-zinc-700 px-1 rounded text-xs font-mono text-emerald-300">{children}</code>,
                        blockquote: ({ children }) => <blockquote className="border-l-2 border-zinc-600 pl-3 italic text-zinc-400 my-2">{children}</blockquote>,
                      }}
                    >
                      {msg.content}
                    </ReactMarkdown>
                  )}
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex items-start">
                <div className="bg-zinc-800 rounded-2xl rounded-bl-sm px-4 py-3 flex items-center gap-2">
                  <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-pulse" />
                  <span className="text-zinc-400 text-sm">{loadingPhrase}</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={sendMessage}
            className="flex gap-3 px-6 py-4 border-t border-zinc-800"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Ask ${config.tutor_name} about ${config.topic}...`}
              className="flex-1 bg-zinc-800 border border-zinc-700 rounded-xl px-4 py-2.5 text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500 transition text-sm"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-black font-semibold px-5 py-2.5 rounded-xl transition text-sm"
            >
              Ask
            </button>
          </form>
        </div>

        {/* Right panel */}
        <div className="flex-1 flex flex-col relative">
          {/* Tab bar */}
          <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
            <div className="flex gap-1">
              <button
                onClick={() => setRightPanel("graph")}
                className={`text-xs px-3 py-1.5 rounded-lg transition font-medium ${
                  rightPanel === "graph"
                    ? "bg-zinc-800 text-white"
                    : "text-zinc-500 hover:text-zinc-300"
                }`}
              >
                Knowledge Graph
              </button>
              <button
                onClick={() => { setRightPanel("quiz"); setSelectedNode(null); }}
                className={`text-xs px-3 py-1.5 rounded-lg transition font-medium ${
                  rightPanel === "quiz"
                    ? "bg-zinc-800 text-white"
                    : "text-zinc-500 hover:text-zinc-300"
                }`}
              >
                Quiz
              </button>
            </div>
            {rightPanel === "graph" && (
              <span className="text-xs text-zinc-600">{graphData.nodes.length} nodes</span>
            )}
          </div>

          <div className="flex-1 relative overflow-hidden">
            {rightPanel === "quiz" ? (
              <QuizPanel onClose={() => setRightPanel("graph")} />
            ) : (
              <GraphView
                data={graphData}
                onSelectNode={(node) => { setSelectedNode(node); setEditingNode(false); }}
              />
            )}
          </div>

          {/* Node detail / edit panel */}
          {selectedNode && rightPanel === "graph" && (
            <div className="absolute bottom-4 left-4 right-4 bg-zinc-900 border border-zinc-700 rounded-xl p-4 shadow-xl">
              {editingNode ? (
                <div className="flex flex-col gap-3">
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-zinc-500">Label</label>
                    <input
                      value={editLabel}
                      onChange={(e) => setEditLabel(e.target.value)}
                      className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-white text-sm focus:outline-none focus:border-emerald-500 transition"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-zinc-500">Definition</label>
                    <textarea
                      value={editDefinition}
                      onChange={(e) => setEditDefinition(e.target.value)}
                      rows={3}
                      className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-white text-xs leading-relaxed focus:outline-none focus:border-emerald-500 transition resize-none"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-zinc-500">Difficulty</label>
                    <select
                      value={editDifficulty}
                      onChange={(e) => setEditDifficulty(e.target.value)}
                      className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-white text-sm focus:outline-none focus:border-emerald-500 transition"
                    >
                      <option value="beginner">Beginner</option>
                      <option value="intermediate">Intermediate</option>
                      <option value="advanced">Advanced</option>
                    </select>
                  </div>
                  <div className="flex gap-2 justify-end">
                    <button
                      onClick={() => setEditingNode(false)}
                      className="text-xs text-zinc-500 hover:text-zinc-300 px-3 py-1.5 transition"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={saveEdit}
                      disabled={editSaving}
                      className="text-xs bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-black font-semibold px-4 py-1.5 rounded-lg transition"
                    >
                      {editSaving ? "Saving..." : "Save"}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-col gap-1 flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-white font-semibold text-sm">{selectedNode.label}</span>
                      {selectedNode.difficulty && (
                        <span className="text-xs bg-zinc-800 text-zinc-400 px-2 py-0.5 rounded-full">
                          {selectedNode.difficulty}
                        </span>
                      )}
                    </div>
                    <p className="text-zinc-400 text-xs leading-relaxed">{selectedNode.definition}</p>
                    {selectedNode.url && (
                      <a
                        href={selectedNode.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-emerald-400 text-xs hover:underline mt-1"
                      >
                        {selectedNode.url}
                      </a>
                    )}
                  </div>
                  <div className="flex items-center gap-1 flex-shrink-0">
                    {selectedNode.type === "concept" && (
                      <button
                        onClick={() => openEdit(selectedNode)}
                        className="text-zinc-500 hover:text-zinc-300 text-xs px-2 py-1 rounded-lg hover:bg-zinc-800 transition"
                      >
                        Edit
                      </button>
                    )}
                    <button
                      onClick={() => setSelectedNode(null)}
                      className="text-zinc-600 hover:text-zinc-400 text-lg leading-none px-1"
                    >
                      ×
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
