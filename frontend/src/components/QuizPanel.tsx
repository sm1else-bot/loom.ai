import { useEffect, useState } from "react";

interface Question {
  question: string;
  choices: Record<string, string>;
  answer: string;
  explanation: string;
}

interface Props {
  onClose: () => void;
}

export default function QuizPanel({ onClose }: Props) {
  const [questions, setQuestions] = useState<Question[]>([]);
  const [current, setCurrent] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [score, setScore] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [finished, setFinished] = useState(false);

  useEffect(() => {
    fetch("/api/quiz?n=5")
      .then((r) => r.json())
      .then((data) => {
        if (!data.questions?.length) {
          setError("Couldn't generate questions. Try again.");
        } else {
          setQuestions(data.questions);
        }
        setLoading(false);
      })
      .catch(() => {
        setError("Failed to load quiz.");
        setLoading(false);
      });
  }, []);

  const q = questions[current];
  const choiceKeys = q ? Object.keys(q.choices).sort() : [];

  function handleAnswer(choice: string) {
    if (selected) return;
    setSelected(choice);
    if (choice === q.answer) setScore((s) => s + 1);
  }

  function handleNext() {
    if (current + 1 >= questions.length) {
      setFinished(true);
    } else {
      setCurrent((c) => c + 1);
      setSelected(null);
    }
  }

  function restart() {
    setLoading(true);
    setError("");
    setCurrent(0);
    setSelected(null);
    setScore(0);
    setFinished(false);
    setQuestions([]);
    fetch("/api/quiz?n=5")
      .then((r) => r.json())
      .then((data) => {
        setQuestions(data.questions || []);
        setLoading(false);
      })
      .catch(() => {
        setError("Failed to load quiz.");
        setLoading(false);
      });
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
        <span className="text-xs text-zinc-500 font-medium uppercase tracking-wider">Quiz</span>
        {!loading && !error && !finished && (
          <span className="text-xs text-zinc-600">{current + 1} / {questions.length}</span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-5 py-6 flex flex-col">
        {loading && (
          <div className="flex-1 flex items-center justify-center">
            <div className="flex items-center gap-2 text-zinc-500 text-sm">
              <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-pulse" />
              Generating questions...
            </div>
          </div>
        )}

        {error && (
          <div className="flex-1 flex flex-col items-center justify-center gap-3">
            <p className="text-zinc-500 text-sm">{error}</p>
            <button onClick={restart} className="text-emerald-400 text-sm hover:underline">Try again</button>
          </div>
        )}

        {finished && (
          <div className="flex-1 flex flex-col items-center justify-center gap-5 text-center">
            <div className="flex flex-col gap-1">
              <span className="text-4xl font-bold text-white">{score}/{questions.length}</span>
              <span className="text-zinc-400 text-sm">
                {score === questions.length
                  ? "Perfect score!"
                  : score >= questions.length * 0.7
                  ? "Nice work!"
                  : "Keep studying!"}
              </span>
            </div>
            <button
              onClick={restart}
              className="bg-emerald-500 hover:bg-emerald-400 text-black font-semibold px-5 py-2.5 rounded-xl text-sm transition"
            >
              Try again
            </button>
          </div>
        )}

        {!loading && !error && !finished && q && (
          <div className="flex flex-col gap-5">
            <p className="text-white text-sm leading-relaxed font-medium">{q.question}</p>

            <div className="flex flex-col gap-2">
              {choiceKeys.map((key) => {
                const isSelected = selected === key;
                const isCorrect = key === q.answer;
                const revealed = selected !== null;

                let style = "bg-zinc-800 border-zinc-700 text-zinc-300 hover:border-zinc-500";
                if (revealed) {
                  if (isCorrect) style = "bg-emerald-500/20 border-emerald-500 text-emerald-300";
                  else if (isSelected) style = "bg-red-500/20 border-red-500 text-red-300";
                  else style = "bg-zinc-800 border-zinc-800 text-zinc-600";
                }

                return (
                  <button
                    key={key}
                    onClick={() => handleAnswer(key)}
                    disabled={!!selected}
                    className={`text-left px-4 py-3 rounded-xl border text-sm transition ${style}`}
                  >
                    <span className="font-semibold mr-2">{key}.</span>
                    {q.choices[key]}
                  </button>
                );
              })}
            </div>

            {selected && (
              <div className="bg-zinc-800/60 border border-zinc-700 rounded-xl px-4 py-3">
                <p className="text-zinc-400 text-xs leading-relaxed">{q.explanation}</p>
              </div>
            )}

            {selected && (
              <button
                onClick={handleNext}
                className="self-end bg-emerald-500 hover:bg-emerald-400 text-black font-semibold px-5 py-2 rounded-xl text-sm transition"
              >
                {current + 1 >= questions.length ? "See results" : "Next →"}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
