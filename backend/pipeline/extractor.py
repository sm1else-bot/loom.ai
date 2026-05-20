import difflib
import json
import time
from llm import call_llm


def _parse_json(response: str) -> list:
    if not response:
        return []
    response = response.strip()
    if response.startswith("```"):
        lines = [l for l in response.split("\n") if not l.startswith("```")]
        response = "\n".join(lines)
    try:
        result = json.loads(response)
        return result if isinstance(result, list) else []
    except Exception:
        return []


def chunk_text(text: str, chunk_size: int = 3000, overlap: int = 200) -> list[str]:
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def extract_concepts(chunk: str, doc_title: str, topic: str) -> list[dict]:
    prompt = f"""You are analyzing content about {topic}. Extract the main concepts mentioned in this text.

For each concept provide:
1. Name (concise, 2-5 words)
2. Brief definition (one sentence)
3. Difficulty level (beginner/intermediate/advanced)

Text from "{doc_title}":
{chunk}

Respond ONLY with a JSON array:
[
  {{"name": "Concept Name", "definition": "One sentence definition.", "difficulty": "beginner"}}
]

If no clear concepts found, return: []
JSON only:"""

    return _parse_json(call_llm(prompt, max_tokens=1500))


def extract_prereqs(concepts: list[dict], topic: str) -> list[dict]:
    names = [c["name"] for c in concepts]
    prompt = f"""You are a curriculum expert in {topic}. For these concepts, identify which are prerequisites for others — concept A is a prerequisite for B if students MUST understand A before learning B.

Concepts:
{chr(10).join(f"{i+1}. {n}" for i, n in enumerate(names))}

Respond ONLY with a JSON array:
[
  {{"from": "Concept A", "to": "Concept B"}}
]

Only include relationships you are confident about. JSON only:"""

    rels = _parse_json(call_llm(prompt, max_tokens=2500))
    return [{"from": r["from"], "to": r["to"], "type": "prereq_of"} for r in rels if isinstance(r, dict) and "from" in r and "to" in r]


def extract_relations(concepts: list[dict], topic: str) -> list[dict]:
    names = [c["name"] for c in concepts]
    prompt = f"""You are a curriculum expert in {topic}. Identify structural relationships between these concepts:
- siblings: concepts at the same level (e.g. two types of the same thing)
- contrasts_with: opposing approaches
- part_of: specific concept is a component of a broader one

Concepts:
{chr(10).join(f"{i+1}. {n}" for i, n in enumerate(names))}

Respond ONLY with a JSON array:
[
  {{"from": "Concept A", "to": "Concept B", "type": "siblings"}},
  {{"from": "Concept A", "to": "Concept C", "type": "part_of"}}
]

JSON only:"""

    rels = _parse_json(call_llm(prompt, max_tokens=2500))
    valid_types = {"siblings", "contrasts_with", "part_of"}
    return [
        {"from": r["from"], "to": r["to"], "type": r.get("type", "siblings")}
        for r in rels
        if isinstance(r, dict) and "from" in r and "to" in r and r.get("type") in valid_types
    ]


def extract_examples(doc: dict, topic: str) -> list[dict]:
    prompt = f"""Analyze this {topic} content and identify concrete worked examples or demonstrations.

Source: {doc['title']}
Content:
{doc['content'][:3000]}

Find sections that are step-by-step demonstrations, code examples, or case studies.

Respond ONLY with a JSON array:
[
  {{"example_text": "Brief description of the example", "demonstrates_concept": "Concept Name"}}
]

Return [] if no clear examples. JSON only:"""

    examples = _parse_json(call_llm(prompt, max_tokens=1500))
    return [
        {"text": e["example_text"], "concept": e["demonstrates_concept"], "source_url": doc["url"], "source_title": doc["title"]}
        for e in examples
        if isinstance(e, dict) and "example_text" in e and "demonstrates_concept" in e
    ]


def deduplicate_concepts(concepts: dict) -> dict:
    """Merge near-duplicate concept names using string similarity."""
    keys = list(concepts.keys())
    merged: dict = {}
    skip: set[str] = set()

    for i, k in enumerate(keys):
        if k in skip:
            continue
        entry = concepts[k].copy()
        entry["sources"] = list(entry["sources"])
        for j in range(i + 1, len(keys)):
            other = keys[j]
            if other in skip:
                continue
            ratio = difflib.SequenceMatcher(None, k, other).ratio()
            if ratio >= 0.85:
                entry["sources"].extend(concepts[other]["sources"])
                skip.add(other)
        merged[k] = entry

    return merged


def process_documents(docs: list[dict], topic: str, emit) -> tuple[dict, list[dict], list[dict], list[dict]]:
    all_concepts: dict = {}
    all_examples: list = []

    emit(f"[extract] Processing {len(docs)} documents for concepts...")

    for i, doc in enumerate(docs, 1):
        emit(f"[extract] ({i}/{len(docs)}) {doc['title'][:60]}")
        chunks = chunk_text(doc["content"])

        for chunk in chunks[:3]:
            concepts = extract_concepts(chunk, doc["title"], topic)
            for c in concepts:
                name = c.get("name", "").strip()
                if not name or len(name) < 3:
                    continue
                key = name.lower()
                if key not in all_concepts:
                    all_concepts[key] = {
                        "name": name,
                        "definition": c.get("definition", ""),
                        "difficulty": c.get("difficulty", "intermediate"),
                        "sources": [],
                    }
                all_concepts[key]["sources"].append({"url": doc["url"], "title": doc["title"]})
            time.sleep(0.3)

        examples = extract_examples(doc, topic)
        all_examples.extend(examples)

    emit(f"[extract] Deduplicating concepts...")
    all_concepts = deduplicate_concepts(all_concepts)

    concept_list = list(all_concepts.values())
    emit(f"[extract] {len(concept_list)} concepts after deduplication. Building relationships...")

    all_prereqs: list = []
    all_relations: list = []
    batch_size = 40

    for i in range(0, len(concept_list), batch_size):
        batch = concept_list[i : i + batch_size]
        emit(f"[relations] Prereqs batch {i // batch_size + 1}...")
        all_prereqs.extend(extract_prereqs(batch, topic))
        emit(f"[relations] Structural batch {i // batch_size + 1}...")
        all_relations.extend(extract_relations(batch, topic))
        time.sleep(0.5)

    emit(f"[extract] Done — {len(all_prereqs)} prereqs, {len(all_relations)} relations, {len(all_examples)} examples")
    return all_concepts, all_prereqs, all_relations, all_examples
