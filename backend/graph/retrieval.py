import networkx as nx


def _query_tokens(query: str) -> set[str]:
    return {w.lower() for w in query.replace("-", " ").split() if len(w) > 3}


def _prereq_is_relevant(label: str, query: str, target_nodes: list[str], prereq_id: str, G: nx.DiGraph) -> bool:
    """Keep a prereq only if it shares tokens with the query OR feeds 2+ target nodes."""
    if _query_tokens(query) & _query_tokens(label):
        return True
    feeds = sum(1 for t in target_nodes if G.has_edge(prereq_id, t))
    return feeds >= 2


def select_subgraph(G: nx.DiGraph, target_nodes: list[str], query: str = "") -> list[str]:
    included = set(target_nodes)

    for node in target_nodes:
        if node not in G:
            continue
        # prerequisites — filtered for relevance
        for src, dst, data in G.in_edges(node, data=True):
            if data.get("type") == "prereq_of" and G.nodes[src].get("node_type") == "concept":
                label = G.nodes[src].get("label", "")
                if _prereq_is_relevant(label, query, target_nodes, src, G):
                    included.add(src)
        # siblings / structural relations
        for neighbor in G.predecessors(node):
            edge_data = G.edges[neighbor, node]
            if edge_data.get("type") in {"siblings", "contrasts_with", "part_of"}:
                included.add(neighbor)
        for neighbor in G.successors(node):
            edge_data = G.edges[node, neighbor]
            if edge_data.get("type") in {"siblings", "contrasts_with", "part_of"}:
                included.add(neighbor)
        # resources that explain this concept
        for src, dst, data in G.in_edges(node, data=True):
            if data.get("type") == "explains":
                included.add(src)
        # examples
        for src, dst, data in G.in_edges(node, data=True):
            if data.get("type") == "exemplifies":
                included.add(src)

    return list(included)


def build_learning_path(G: nx.DiGraph, subgraph_nodes: list[str], target_nodes: list[str]) -> list[str]:
    concept_nodes = [n for n in subgraph_nodes if G.nodes.get(n, {}).get("node_type") == "concept"]

    prereq_subgraph = G.subgraph(concept_nodes)
    prereq_only = nx.DiGraph()
    prereq_only.add_nodes_from(concept_nodes)
    for u, v, d in prereq_subgraph.edges(data=True):
        if d.get("type") == "prereq_of":
            prereq_only.add_edge(u, v)

    try:
        ordered = list(nx.topological_sort(prereq_only))
    except nx.NetworkXUnfeasible:
        ordered = concept_nodes

    # put targets last
    target_set = set(target_nodes)
    non_targets = [n for n in ordered if n not in target_set]
    targets = [n for n in ordered if n in target_set]
    return non_targets + targets


def extract_subgraph_data(G: nx.DiGraph, node_ids: list[str]) -> dict:
    node_set = set(node_ids)
    nodes = []
    edges = []

    COLOR_MAP = {
        "concept": "#00ff88",
        "resource": "#4A90E2",
        "example": "#F5A623",
    }

    for n in node_ids:
        if n not in G:
            continue
        data = G.nodes[n]
        ntype = data.get("node_type", "concept")
        nodes.append({
            "id": n,
            "label": data.get("label", n),
            "definition": data.get("definition", ""),
            "type": ntype,
            "difficulty": data.get("difficulty", ""),
            "url": data.get("url", ""),
            "color": COLOR_MAP.get(ntype, "#aaaaaa"),
        })

    for u, v, data in G.edges(data=True):
        if u in node_set and v in node_set:
            edges.append({"from": u, "to": v, "type": data.get("type", "")})

    return {"nodes": nodes, "edges": edges}
