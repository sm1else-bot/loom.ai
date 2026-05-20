import asyncio
import json
import os
import threading

import networkx as nx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from config import (
    LoomConfig, graph_exists, graph_path, load_config, save_config,
    archive_tutor, list_tutors, load_tutor_from_archive, delete_tutor_from_archive,
    tutor_dir, topic_to_slug,
)
from graph.generation import generate_answer, generate_answer_stream, generate_quiz
from graph.query import map_query_to_concepts
from graph.retrieval import select_subgraph, build_learning_path, extract_subgraph_data
from llm import configure as _configure_llm
from pipeline.builder import run_pipeline

# --- shared state ---
_build_queue: asyncio.Queue = asyncio.Queue()
_graph: nx.DiGraph | None = None


def _apply_llm_config(config: LoomConfig) -> None:
    _configure_llm(
        provider=getattr(config, "provider", "ollama"),
        model=config.model,
        api_key=getattr(config, "api_key", ""),
    )


def get_graph() -> nx.DiGraph | None:
    global _graph
    if _graph is None and graph_exists():
        with open(graph_path()) as f:
            data = json.load(f)
        _graph = nx.node_link_graph(data)
    return _graph


def reload_graph():
    global _graph
    _graph = None
    get_graph()


# --- app ---
app = FastAPI(title="Loom")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    config = load_config()
    if config:
        _apply_llm_config(config)


# --- models ---
class BuildRequest(BaseModel):
    topic: str
    tutor_name: str
    urls: list[str]
    crawl_depth: int = 50
    provider: str = "ollama"
    model: str = "qwen2.5:7b"
    api_key: str = ""
    difficulty: str = "intermediate"


class HistoryMessage(BaseModel):
    role: str
    content: str


class QueryRequest(BaseModel):
    query: str
    history: list[HistoryMessage] = []


class NodeEditRequest(BaseModel):
    label: str | None = None
    definition: str | None = None
    difficulty: str | None = None


# --- routes ---

@app.get("/api/status")
def status():
    config = load_config()
    return {
        "ready": graph_exists(),
        "config": config.model_dump() if config else None,
    }


@app.get("/api/tutors")
def get_tutors():
    return list_tutors()


@app.post("/api/tutors/{slug}/load")
def load_tutor(slug: str):
    config = load_tutor_from_archive(slug)
    if not config:
        raise HTTPException(status_code=404, detail="Tutor not found")
    reload_graph()
    _apply_llm_config(config)
    return {"status": "loaded", "config": config.model_dump()}


@app.delete("/api/tutors/{slug}")
def delete_tutor(slug: str):
    if not delete_tutor_from_archive(slug):
        raise HTTPException(status_code=404, detail="Tutor not found")
    return {"status": "deleted"}


@app.post("/api/build")
async def build(req: BuildRequest):
    config = LoomConfig(**req.model_dump())
    save_config(config)

    if os.path.exists(graph_path()):
        os.remove(graph_path())
    reload_graph()

    asyncio.create_task(_run_build(config))
    return {"status": "started"}


async def _run_build(config: LoomConfig):
    def emit(msg: str):
        _build_queue.put_nowait(msg)

    _apply_llm_config(config)
    try:
        await asyncio.to_thread(run_pipeline, config, emit)
        archive_tutor(config)
        reload_graph()
        emit("__done__")
    except Exception as e:
        emit(f"__error__{str(e)}")


@app.get("/api/build/progress")
async def build_progress():
    async def event_stream():
        while True:
            msg = await _build_queue.get()
            yield {"data": msg}
            if msg.startswith("__done__") or msg.startswith("__error__"):
                break

    return EventSourceResponse(event_stream())


def _query_setup(req: QueryRequest):
    G = get_graph()
    if G is None:
        raise HTTPException(status_code=400, detail="No graph built yet")
    config = load_config()
    topic = config.topic if config else "this subject"
    tutor_name = config.tutor_name if config else "Loom"
    difficulty = getattr(config, "difficulty", "intermediate") if config else "intermediate"
    history = [h.model_dump() for h in req.history]
    return G, topic, tutor_name, difficulty, history


@app.post("/api/query")
def query(req: QueryRequest):
    G, topic, tutor_name, difficulty, history = _query_setup(req)

    concepts = map_query_to_concepts(req.query, G)
    if not concepts:
        return {
            "answer": "I couldn't find relevant concepts for that question. Try rephrasing.",
            "concepts": [],
            "graph": {"nodes": [], "edges": []},
        }

    subgraph_nodes = select_subgraph(G, concepts, req.query)
    learning_path = build_learning_path(G, subgraph_nodes, concepts)
    answer = generate_answer(req.query, G, learning_path, topic, tutor_name, history, difficulty)
    graph_data = extract_subgraph_data(G, subgraph_nodes)

    return {
        "answer": answer,
        "concepts": [G.nodes[n].get("label", n) for n in concepts if n in G.nodes],
        "graph": graph_data,
    }


@app.post("/api/query/stream")
async def query_stream(req: QueryRequest):
    G, topic, tutor_name, difficulty, history = _query_setup(req)

    concepts = map_query_to_concepts(req.query, G)

    if not concepts:
        async def no_match():
            yield {"data": json.dumps({"type": "meta", "concepts": [], "graph": {"nodes": [], "edges": []}})}
            yield {"data": json.dumps({"type": "token", "text": "I couldn't find relevant concepts for that question. Try rephrasing."})}
            yield {"data": json.dumps({"type": "done"})}
        return EventSourceResponse(no_match())

    subgraph_nodes = select_subgraph(G, concepts, req.query)
    learning_path = build_learning_path(G, subgraph_nodes, concepts)
    graph_data = extract_subgraph_data(G, subgraph_nodes)
    concept_labels = [G.nodes[n].get("label", n) for n in concepts if n in G.nodes]

    token_gen = generate_answer_stream(req.query, G, learning_path, topic, tutor_name, history, difficulty)

    async def event_stream():
        yield {"data": json.dumps({"type": "meta", "concepts": concept_labels, "graph": graph_data})}

        queue: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_event_loop()

        def run_gen():
            try:
                for token in token_gen:
                    loop.call_soon_threadsafe(queue.put_nowait, token)
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        threading.Thread(target=run_gen, daemon=True).start()

        while True:
            token = await queue.get()
            if token is None:
                break
            yield {"data": json.dumps({"type": "token", "text": token})}

        yield {"data": json.dumps({"type": "done"})}

    return EventSourceResponse(event_stream())


@app.get("/api/quiz")
def get_quiz(n: int = 5):
    G = get_graph()
    if G is None:
        raise HTTPException(status_code=400, detail="No graph built yet")
    config = load_config()
    topic = config.topic if config else "general knowledge"
    difficulty = getattr(config, "difficulty", "intermediate") if config else "intermediate"
    questions = generate_quiz(G, topic, n=n, difficulty=difficulty)
    return {"questions": questions}


@app.patch("/api/graph/node/{node_id}")
def edit_node(node_id: str, req: NodeEditRequest):
    G = get_graph()
    if G is None:
        raise HTTPException(status_code=400, detail="No graph built yet")
    if node_id not in G:
        raise HTTPException(status_code=404, detail="Node not found")

    data = G.nodes[node_id]
    if req.label is not None:
        data["label"] = req.label
    if req.definition is not None:
        data["definition"] = req.definition
    if req.difficulty is not None:
        data["difficulty"] = req.difficulty

    with open(graph_path(), "w") as f:
        json.dump(nx.node_link_data(G), f)

    # Sync to archive
    config = load_config()
    if config:
        import shutil
        td = tutor_dir(topic_to_slug(config.topic))
        archive_graph = os.path.join(td, "graph.json")
        if os.path.exists(archive_graph):
            shutil.copy2(graph_path(), archive_graph)

    return {"status": "updated", "node_id": node_id}


@app.get("/api/graph")
def full_graph():
    G = get_graph()
    if G is None:
        raise HTTPException(status_code=400, detail="No graph built yet")
    graph_data = extract_subgraph_data(G, list(G.nodes))
    return graph_data
