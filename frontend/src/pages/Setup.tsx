import { useEffect, useState } from "react";
import type { LoomConfig } from "../App";

interface Props {
  onStart: (config: LoomConfig) => void;
  onBack: () => void;
}

const PROVIDER_DEFAULTS: Record<string, string> = {
  ollama: "qwen2.5:7b",
  openai: "gpt-4o-mini",
  anthropic: "claude-haiku-4-5-20251001",
  groq: "llama-3.3-70b-versatile",
};

export default function Setup({ onStart, onBack }: Props) {
  const [topic, setTopic] = useState("");
  const [tutorName, setTutorName] = useState("");
  const [urlsRaw, setUrlsRaw] = useState("");
  const [crawlDepth, setCrawlDepth] = useState(50);
  const [provider, setProvider] = useState("ollama");
  const [model, setModel] = useState(PROVIDER_DEFAULTS.ollama);
  const [apiKey, setApiKey] = useState("");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setModel(PROVIDER_DEFAULTS[provider] ?? "");
    setApiKey("");
  }, [provider]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");

    const urls = urlsRaw
      .split("\n")
      .map((u) => u.trim())
      .filter(Boolean);

    if (!topic.trim()) return setError("Topic is required.");
    if (!tutorName.trim()) return setError("Tutor name is required.");
    if (urls.length === 0) return setError("Add at least one URL.");
    if (provider !== "ollama" && !apiKey.trim()) return setError(`API key required for ${provider}.`);

    setLoading(true);
    try {
      const res = await fetch("/api/build", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic,
          tutor_name: tutorName,
          urls,
          crawl_depth: crawlDepth,
          provider,
          model,
          api_key: apiKey,
          difficulty,
        }),
      });
      if (!res.ok) throw new Error("Failed to start build.");
      onStart({ topic, tutor_name: tutorName, urls, provider, model, difficulty });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-xl">
        <div className="mb-10">
          <button onClick={onBack} className="text-zinc-600 hover:text-zinc-400 text-sm mb-6 flex items-center gap-1 transition">
            ← My tutors
          </button>
          <div className="text-center">
            <h1 className="text-5xl font-bold tracking-tight text-white mb-2">loom</h1>
            <p className="text-zinc-400 text-lg">Build a knowledge graph tutor from any website</p>
          </div>
        </div>

        <form
          onSubmit={handleSubmit}
          className="bg-zinc-900 border border-zinc-800 rounded-2xl p-8 flex flex-col gap-6"
        >
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-zinc-300">Topic</label>
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Machine Learning, Ancient Rome, Music Theory"
              className="bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-2.5 text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500 transition"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-zinc-300">Tutor name</label>
            <input
              type="text"
              value={tutorName}
              onChange={(e) => setTutorName(e.target.value)}
              placeholder="e.g. Sage, Atlas, Nova"
              className="bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-2.5 text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500 transition"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-zinc-300">
              Source URLs
              <span className="text-zinc-500 font-normal ml-2">one per line</span>
            </label>
            <textarea
              value={urlsRaw}
              onChange={(e) => setUrlsRaw(e.target.value)}
              placeholder={"https://example.com/docs\nhttps://example.com/guide"}
              rows={4}
              className="bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-2.5 text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500 transition resize-none font-mono text-sm"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-zinc-300">
              Max pages to crawl
              <span className="text-zinc-500 font-normal ml-2">{crawlDepth}</span>
            </label>
            <input
              type="range"
              min={10}
              max={200}
              step={10}
              value={crawlDepth}
              onChange={(e) => setCrawlDepth(Number(e.target.value))}
              className="accent-emerald-500"
            />
            <div className="flex justify-between text-xs text-zinc-600">
              <span>10 (fast)</span>
              <span>200 (thorough)</span>
            </div>
          </div>

          {/* Provider + model */}
          <div className="flex flex-col gap-3 border border-zinc-800 rounded-xl p-4 bg-zinc-950/50">
            <span className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">LLM Provider</span>
            <div className="grid grid-cols-4 gap-2">
              {["ollama", "openai", "anthropic", "groq"].map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setProvider(p)}
                  className={`py-2 rounded-lg text-xs font-medium transition border ${
                    provider === p
                      ? "bg-emerald-500 border-emerald-500 text-black"
                      : "bg-zinc-800 border-zinc-700 text-zinc-400 hover:border-zinc-500"
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
            <div className="flex flex-col gap-1.5">
              <label className="text-xs text-zinc-500">Model</label>
              <input
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-white text-sm placeholder-zinc-600 focus:outline-none focus:border-emerald-500 transition font-mono"
              />
            </div>
            {provider !== "ollama" && (
              <div className="flex flex-col gap-1.5">
                <label className="text-xs text-zinc-500">{provider.toUpperCase()} API Key</label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-..."
                  className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-white text-sm placeholder-zinc-600 focus:outline-none focus:border-emerald-500 transition font-mono"
                />
              </div>
            )}
          </div>

          {/* Difficulty */}
          <div className="flex flex-col gap-3 border border-zinc-800 rounded-xl p-4 bg-zinc-950/50">
            <span className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Student Level</span>
            <div className="grid grid-cols-3 gap-2">
              {[
                { value: "beginner", label: "Beginner" },
                { value: "intermediate", label: "Intermediate" },
                { value: "advanced", label: "Advanced" },
              ].map((d) => (
                <button
                  key={d.value}
                  type="button"
                  onClick={() => setDifficulty(d.value)}
                  className={`py-2 rounded-lg text-xs font-medium transition border ${
                    difficulty === d.value
                      ? "bg-emerald-500 border-emerald-500 text-black"
                      : "bg-zinc-800 border-zinc-700 text-zinc-400 hover:border-zinc-500"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          {error && <p className="text-red-400 text-sm">{error}</p>}

          <button
            type="submit"
            disabled={loading}
            className="mt-2 bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 disabled:cursor-not-allowed text-black font-semibold rounded-lg py-3 transition"
          >
            {loading ? "Starting..." : "Build my tutor"}
          </button>
        </form>

        <p className="text-center text-zinc-600 text-xs mt-6">
          Loom will crawl your sources, extract concepts, and weave a knowledge graph — then spin up a chat tutor.
        </p>
      </div>
    </div>
  );
}
