import { useEffect, useRef, useState } from "react";
import type { LoomConfig } from "../App";

interface Props {
  config: LoomConfig;
  onDone: () => void;
  onReset: () => void;
}

export default function Building({ config, onDone, onReset }: Props) {
  const [logs, setLogs] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const logEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const es = new EventSource("/api/build/progress");

    es.onmessage = (e) => {
      const msg: string = e.data;
      if (msg === "__done__") {
        setDone(true);
        es.close();
        setTimeout(() => onDone(), 1200);
      } else if (msg.startsWith("__error__")) {
        setError(msg.replace("__error__", ""));
        es.close();
      } else {
        setLogs((prev) => [...prev, msg]);
      }
    };

    es.onerror = () => {
      es.close();
    };

    return () => es.close();
  }, [onDone]);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const phase = (() => {
    const last = logs[logs.length - 1] ?? "";
    if (last.includes("[crawl]")) return "Crawling";
    if (last.includes("[extract]")) return "Extracting concepts";
    if (last.includes("[relations]")) return "Building relationships";
    if (last.includes("[graph]")) return "Assembling graph";
    if (last.includes("[loom]")) return "Finalizing";
    return "Starting";
  })();

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-2xl">
        <div className="mb-8 text-center">
          <h1 className="text-4xl font-bold text-white mb-1">loom</h1>
          <p className="text-zinc-400">
            Weaving your <span className="text-emerald-400">{config.topic}</span> tutor...
          </p>
        </div>

        <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 flex flex-col gap-4">
          {/* Status bar */}
          <div className="flex items-center gap-3">
            {done ? (
              <span className="text-emerald-400 text-lg font-semibold">Done!</span>
            ) : error ? (
              <span className="text-red-400 text-lg font-semibold">Error</span>
            ) : (
              <>
                <span className="inline-block w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                <span className="text-zinc-300 font-medium">{phase}</span>
              </>
            )}
          </div>

          {/* Log window */}
          <div className="bg-black rounded-lg p-4 h-96 overflow-y-auto font-mono text-xs text-zinc-400 flex flex-col gap-0.5">
            {logs.map((line, i) => (
              <div key={i} className={
                line.includes("[graph]") || line.includes("[loom]")
                  ? "text-emerald-400"
                  : line.includes("[crawl]")
                  ? "text-blue-400"
                  : line.includes("error") || line.includes("Error")
                  ? "text-red-400"
                  : "text-zinc-400"
              }>
                {line}
              </div>
            ))}
            {done && (
              <div className="text-emerald-400 font-semibold mt-2">
                Graph built successfully. Launching chat...
              </div>
            )}
            {error && (
              <div className="text-red-400 mt-2">{error}</div>
            )}
            <div ref={logEndRef} />
          </div>

          {error && (
            <button
              onClick={onReset}
              className="mt-2 border border-zinc-700 hover:border-zinc-500 text-zinc-300 rounded-lg py-2 transition text-sm"
            >
              Back to setup
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
