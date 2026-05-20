import { useEffect, useState } from "react";
import Setup from "./pages/Setup";
import Building from "./pages/Building";
import Chat from "./pages/Chat";
import Dashboard from "./pages/Dashboard";

type AppState = "loading" | "dashboard" | "setup" | "building" | "chat";

export interface LoomConfig {
  topic: string;
  tutor_name: string;
  urls: string[];
  provider?: string;
  model?: string;
  difficulty?: string;
}

export default function App() {
  const [state, setState] = useState<AppState>("loading");
  const [config, setConfig] = useState<LoomConfig | null>(null);

  useEffect(() => {
    fetch("/api/status")
      .then((r) => r.json())
      .then((data) => {
        if (data.ready && data.config) {
          setConfig(data.config);
          setState("chat");
        } else {
          setState("dashboard");
        }
      })
      .catch(() => setState("dashboard"));
  }, []);

  if (state === "loading") {
    return (
      <div className="min-h-screen flex items-center justify-center text-zinc-600 text-sm">
        Loading...
      </div>
    );
  }

  if (state === "setup") {
    return (
      <Setup
        onStart={(cfg) => {
          setConfig(cfg);
          setState("building");
        }}
        onBack={() => setState("dashboard")}
      />
    );
  }

  if (state === "building" && config) {
    return (
      <Building
        config={config}
        onDone={() => setState("chat")}
        onReset={() => setState("dashboard")}
      />
    );
  }

  if (state === "chat" && config) {
    return (
      <Chat
        config={config}
        onMyTutors={() => setState("dashboard")}
      />
    );
  }

  return (
    <Dashboard
      onLoad={(cfg) => {
        setConfig(cfg);
        setState("chat");
      }}
      onNew={() => setState("setup")}
    />
  );
}
