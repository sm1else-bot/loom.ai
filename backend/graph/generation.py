import json
import random

import networkx as nx

from llm import call_llm, call_llm_stream

DIFFICULTY_INSTRUCTIONS = {
    "beginner": "Use simple language. Avoid jargon. Explain every term. Assume no prior knowledge.",
    "intermediate": "Assume basic familiarity. Use standard terminology without over-explaining basics.",
    "advanced": "Use precise technical language. Skip fundamentals. Focus on depth, nuance, and edge cases.",
}


def _extract_context(G: nx.DiGraph, concept_nodes: list[str]) -> str:
    parts = []
    for node in concept_nodes:
        data = G.nodes[node]
        label = data.get("label", node)
        definition = data.get("definition", "")
        difficulty = data.get("difficulty", "")
        parts.append(f"**{label}** ({difficulty}): {definition}")
    return "\n".join(parts)


def _extract_resources(G: nx.DiGraph, concept_nodes: list[str]) -> str:
    resources = []
    for node in concept_nodes:
        for src, dst, data in G.in_edges(node, data=True):
            if data.get("type") == "explains":
                rdata = G.nodes.get(src, {})
                if rdata.get("node_type") == "resource":
                    title = rdata.get("label", src)
                    url = rdata.get("url", "")
                    if title not in [r["title"] for r in resources]:
                        resources.append({"title": title, "url": url})
    if resources:
        return "\n".join(f'- "{r["title"]}" ({r["url"]})' for r in resources[:8])
    return "No specific resources available."


def _build_prompt(
    query: str,
    context: str,
    resources_text: str,
    topic: str,
    tutor_name: str,
    difficulty: str,
    history: list[dict],
) -> str:
    diff_note = DIFFICULTY_INSTRUCTIONS.get(difficulty, DIFFICULTY_INSTRUCTIONS["intermediate"])

    history_section = ""
    if history:
        lines = []
        for msg in history[-8:]:
            role_label = "Student" if msg["role"] == "user" else tutor_name
            lines.append(f"{role_label}: {msg['content'][:600]}")
        history_section = "\nCONVERSATION HISTORY:\n" + "\n\n".join(lines) + "\n"

    return f"""You are {tutor_name}, a {topic} tutor. Answer the student's question clearly and educationally.

STUDENT LEVEL: {difficulty} — {diff_note}

RELEVANT CONCEPTS (in learning order, simple to complex):
{context}

AVAILABLE SOURCES (cite ONLY these, using exact format [Source: "Title"]):
{resources_text}
{history_section}
STUDENT QUESTION: "{query}"

INSTRUCTIONS:
- Explain concepts in order from foundational to advanced
- Match your language complexity to the student's level
- Cite sources using [Source: "Title"] when referencing material
- Only cite from the list above
- Keep answer under 800 words
- End on your last substantive point. Do NOT write "In summary", "In conclusion", or any closing paragraph that restates what you just said.

Answer:"""


def _prepare(
    query: str,
    G: nx.DiGraph,
    learning_path: list[str],
    topic: str,
    tutor_name: str,
    history: list[dict] | None,
    difficulty: str,
) -> str:
    concept_nodes = [n for n in learning_path if G.nodes.get(n, {}).get("node_type") == "concept"][:10]
    context = _extract_context(G, concept_nodes)
    resources_text = _extract_resources(G, concept_nodes)
    return _build_prompt(query, context, resources_text, topic, tutor_name, difficulty, history or [])


def generate_answer(
    query: str,
    G: nx.DiGraph,
    learning_path: list[str],
    topic: str,
    tutor_name: str,
    history: list[dict] | None = None,
    difficulty: str = "intermediate",
) -> str:
    prompt = _prepare(query, G, learning_path, topic, tutor_name, history, difficulty)
    response = call_llm(prompt, max_tokens=1500)
    return response or "I wasn't able to generate an answer. Please try again."


def generate_answer_stream(
    query: str,
    G: nx.DiGraph,
    learning_path: list[str],
    topic: str,
    tutor_name: str,
    history: list[dict] | None = None,
    difficulty: str = "intermediate",
):
    """Synchronous generator yielding string tokens."""
    prompt = _prepare(query, G, learning_path, topic, tutor_name, history, difficulty)
    yield from call_llm_stream(prompt, max_tokens=1500)


def generate_quiz(G: nx.DiGraph, topic: str, n: int = 5, difficulty: str = "intermediate") -> list[dict]:
    concept_nodes = [(nid, d) for nid, d in G.nodes(data=True) if d.get("node_type") == "concept"]
    if not concept_nodes:
        return []

    if difficulty != "intermediate":
        filtered = [(nid, d) for nid, d in concept_nodes if d.get("difficulty", "intermediate") == difficulty]
        if len(filtered) >= n:
            concept_nodes = filtered

    sample = random.sample(concept_nodes, min(n * 3, len(concept_nodes)))
    concepts_text = "\n".join(
        f"- {d.get('label', nid)} ({d.get('difficulty', '')}): {d.get('definition', '')}"
        for nid, d in sample[:15]
    )

    prompt = f"""Create {n} multiple-choice quiz questions about {topic} based on these concepts:

{concepts_text}

Requirements:
- Questions should test genuine understanding, not just recall
- All 4 choices must be plausible
- Calibrate difficulty to: {difficulty}

Respond ONLY with a JSON array:
[
  {{
    "question": "...",
    "choices": {{"A": "...", "B": "...", "C": "...", "D": "..."}},
    "answer": "A",
    "explanation": "One sentence explaining why this is correct."
  }}
]
JSON only:"""

    response = call_llm(prompt, max_tokens=2500)
    if not response:
        return []

    response = response.strip().lstrip("```json").lstrip("```").rstrip("```")
    try:
        questions = json.loads(response)
        return [
            q for q in questions
            if isinstance(q, dict) and all(k in q for k in ("question", "choices", "answer", "explanation"))
        ]
    except Exception:
        return []
