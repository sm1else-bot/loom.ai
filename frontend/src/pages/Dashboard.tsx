import { useEffect, useState } from "react";
import type { LoomConfig } from "../App";

interface Tutor {
  slug: string;
  topic: string;
  tutor_name: string;
  urls: string[];
}

interface Props {
  onLoad: (config: LoomConfig) => void;
  onNew: () => void;
}

export default function Dashboard({ onLoad, onNew }: Props) {
  const [tutors, setTutors] = useState<Tutor[]>([]);
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/tutors")
      .then((r) => r.json())
      .then(setTutors)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  async function handleLoad(tutor: Tutor) {
    const res = await fetch(`/api/tutors/${tutor.slug}/load`, { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      onLoad(data.config);
    }
  }

  async function handleDelete(slug: string) {
    setDeleting(slug);
    await fetch(`/api/tutors/${slug}`, { method: "DELETE" });
    setTutors((prev) => prev.filter((t) => t.slug !== slug));
    setDeleting(null);
  }

  return (
    <div className="min-h-screen flex flex-col items-center px-4 py-16">
      <div className="w-full max-w-2xl">
        <div className="flex items-end justify-between mb-10">
          <div>
            <h1 className="text-5xl font-bold text-white tracking-tight">loom</h1>
            <p className="text-zinc-500 mt-1">your tutors</p>
          </div>
          <button
            onClick={onNew}
            className="bg-emerald-500 hover:bg-emerald-400 text-black font-semibold px-5 py-2.5 rounded-xl transition text-sm"
          >
            + New tutor
          </button>
        </div>

        {loading ? (
          <div className="text-zinc-600 text-sm">Loading...</div>
        ) : tutors.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-24 gap-4 text-center">
            <p className="text-zinc-500">No tutors built yet.</p>
            <button
              onClick={onNew}
              className="bg-zinc-800 hover:bg-zinc-700 text-zinc-200 px-5 py-2.5 rounded-xl transition text-sm border border-zinc-700"
            >
              Build your first tutor
            </button>
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            {tutors.map((tutor) => (
              <div
                key={tutor.slug}
                className="bg-zinc-900 border border-zinc-800 rounded-2xl px-6 py-5 flex items-center justify-between gap-4"
              >
                <div className="flex flex-col gap-0.5 min-w-0">
                  <span className="text-white font-semibold truncate">{tutor.topic}</span>
                  <span className="text-zinc-500 text-sm truncate">
                    {tutor.tutor_name} · {tutor.urls.length} source{tutor.urls.length !== 1 ? "s" : ""}
                  </span>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <button
                    onClick={() => handleLoad(tutor)}
                    className="bg-emerald-500 hover:bg-emerald-400 text-black font-semibold px-4 py-2 rounded-lg text-sm transition"
                  >
                    Load
                  </button>
                  <button
                    onClick={() => handleDelete(tutor.slug)}
                    disabled={deleting === tutor.slug}
                    className="text-zinc-600 hover:text-red-400 transition text-sm px-2 py-2 disabled:opacity-40"
                  >
                    {deleting === tutor.slug ? "..." : "Delete"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
