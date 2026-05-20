import json
import networkx as nx
from llm import call_llm


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in text.replace("-", " ").split() if len(w) > 3}


def map_query_to_concepts(query: str, G: nx.DiGraph, top_k: int = 4) -> list[str]:
    concept_nodes = [(n, d) for n, d in G.nodes(data=True) if d.get("node_type") == "concept"]

    query_tokens = _tokenize(query)
    scores: dict[str, float] = {}

    for node_id, data in concept_nodes:
        label = data.get("label", "")
        aliases = data.get("aliases", [])

        if label.lower() == query.lower() or any(a.lower() == query.lower() for a in aliases):
            scores[node_id] = 100
            continue

        # Token match on label only — aliases are multi-word phrases that cause false positives
        label_tokens = _tokenize(label)
        common = query_tokens & label_tokens
        if not common:
            continue

        overlap = len(common) / max(len(query_tokens), 1)
        if overlap >= 0.5 and len(common) >= 2:
            scores[node_id] = overlap * 10 + len(common)

    matched = sorted(scores, key=scores.get, reverse=True)[:top_k]

    if len(matched) >= 2:
        return matched

    # LLM fallback — pick from highest-degree concepts
    degree_sorted = sorted(
        [n for n, d in concept_nodes],
        key=lambda n: G.degree(n),
        reverse=True,
    )
    top_concepts = [G.nodes[n].get("label", n) for n in degree_sorted[:120]]
    concept_list = "\n".join(f"- {c}" for c in top_concepts)

    prompt = f"""You are mapping a student's question to specific concepts in a knowledge base.

QUESTION: "{query}"

CONCEPTS:
{concept_list}

Rules:
- Only select concepts that DIRECTLY answer the question
- Do not include background figures or historical context unless they are the explicit subject
- Do not include broad overview concepts (e.g. "Ancient Egypt") unless nothing more specific matches
- Return 2-4 concepts maximum

Return a JSON array of exact concept names:
["Concept A", "Concept B"]

JSON only:"""

    response = call_llm(prompt, max_tokens=300)
    if not response:
        return matched

    try:
        response = response.strip().lstrip("```json").lstrip("```").rstrip("```")
        names = json.loads(response)
        label_to_id = {d.get("label", "").lower(): n for n, d in concept_nodes}
        llm_matches = [label_to_id[name.lower()] for name in names if name.lower() in label_to_id]
        return (matched + llm_matches)[:top_k]
    except Exception:
        return matched
