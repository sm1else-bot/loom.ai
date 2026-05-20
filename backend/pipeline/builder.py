import json
import os
import networkx as nx

from config import LoomConfig, graph_path
from pipeline.crawler import crawl
from pipeline.extractor import process_documents


def run_pipeline(config: LoomConfig, emit) -> None:
    emit(f"[loom] Building tutor for: {config.topic}")

    # Step 1: crawl
    docs = crawl(config.urls, config.topic, config.crawl_depth, emit)
    if not docs:
        raise ValueError("No pages could be crawled from the provided URLs.")

    # Step 2: extract concepts + relationships
    all_concepts, prereqs, relations, examples = process_documents(docs, config.topic, emit)

    # Step 3: assemble graph
    emit("[graph] Assembling knowledge graph...")
    G = nx.DiGraph()

    # Index concept nodes by normalized name
    concept_index: dict[str, str] = {}  # lower_name -> node_id

    for key, data in all_concepts.items():
        node_id = f"concept_{key}"
        concept_index[key] = node_id
        concept_index[data["name"].lower()] = node_id
        G.add_node(
            node_id,
            label=data["name"],
            definition=data["definition"],
            difficulty=data["difficulty"],
            aliases=[data["name"], key],
            node_type="concept",
        )

    # Resource nodes: one per unique source URL
    resource_index: dict[str, str] = {}
    for key, data in all_concepts.items():
        for src in data["sources"]:
            url = src["url"]
            if url not in resource_index:
                rid = f"resource_{len(resource_index)}"
                resource_index[url] = rid
                G.add_node(rid, label=src["title"], url=url, node_type="resource", definition="")

            concept_node = concept_index.get(key)
            resource_node = resource_index[url]
            if concept_node and not G.has_edge(resource_node, concept_node):
                G.add_edge(resource_node, concept_node, type="explains")

    # Example nodes
    for i, ex in enumerate(examples):
        eid = f"example_{i}"
        G.add_node(eid, label=ex["text"][:60], definition=ex["text"], node_type="example")
        concept_key = ex["concept"].lower()
        target = concept_index.get(concept_key)
        if target:
            G.add_edge(eid, target, type="exemplifies")

    def resolve(name: str) -> str | None:
        return concept_index.get(name.lower())

    # Prerequisite edges
    for rel in prereqs:
        src = resolve(rel["from"])
        dst = resolve(rel["to"])
        if src and dst and src != dst:
            G.add_edge(src, dst, type="prereq_of")

    # Structural edges
    for rel in relations:
        src = resolve(rel["from"])
        dst = resolve(rel["to"])
        if src and dst and src != dst:
            G.add_edge(src, dst, type=rel["type"])

    emit(f"[graph] {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    # Save
    os.makedirs(os.path.dirname(graph_path()), exist_ok=True)
    with open(graph_path(), "w") as f:
        json.dump(nx.node_link_data(G), f)

    emit(f"[loom] Graph saved to {graph_path()}")
