import json
import os
import re
from pydantic import BaseModel
from typing import Optional

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
TUTORS_DIR = os.path.join(DATA_DIR, "tutors")
CONFIG_PATH = os.path.join(DATA_DIR, "loom.config.json")


class LoomConfig(BaseModel):
    topic: str
    tutor_name: str
    urls: list[str]
    crawl_depth: int = 50
    provider: str = "ollama"
    model: str = "qwen2.5:7b"
    api_key: str = ""
    difficulty: str = "intermediate"


def topic_to_slug(topic: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:32]


# --- active tutor (single loaded at a time) ---

def save_config(config: LoomConfig) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(config.model_dump(), f, indent=2)


def load_config() -> Optional[LoomConfig]:
    if not os.path.exists(CONFIG_PATH):
        return None
    with open(CONFIG_PATH) as f:
        return LoomConfig(**json.load(f))


def graph_path() -> str:
    return os.path.join(DATA_DIR, "knowledge_graph.json")


def graph_exists() -> bool:
    return os.path.exists(graph_path())


# --- tutor archive (all saved tutors) ---

def tutor_dir(slug: str) -> str:
    return os.path.join(TUTORS_DIR, slug)


def archive_tutor(config: LoomConfig) -> None:
    slug = topic_to_slug(config.topic)
    td = tutor_dir(slug)
    os.makedirs(td, exist_ok=True)
    with open(os.path.join(td, "config.json"), "w") as f:
        json.dump(config.model_dump(), f, indent=2)
    # copy active graph into archive
    if os.path.exists(graph_path()):
        import shutil
        shutil.copy2(graph_path(), os.path.join(td, "graph.json"))


def list_tutors() -> list[dict]:
    if not os.path.exists(TUTORS_DIR):
        return []
    tutors = []
    for slug in sorted(os.listdir(TUTORS_DIR)):
        cfg_file = os.path.join(TUTORS_DIR, slug, "config.json")
        if os.path.exists(cfg_file):
            try:
                with open(cfg_file) as f:
                    data = json.load(f)
                tutors.append({"slug": slug, **data})
            except Exception:
                pass
    return tutors


def load_tutor_from_archive(slug: str) -> Optional[LoomConfig]:
    td = tutor_dir(slug)
    cfg_file = os.path.join(td, "config.json")
    graph_file = os.path.join(td, "graph.json")
    if not os.path.exists(cfg_file) or not os.path.exists(graph_file):
        return None
    import shutil
    with open(cfg_file) as f:
        config = LoomConfig(**json.load(f))
    os.makedirs(DATA_DIR, exist_ok=True)
    shutil.copy2(graph_file, graph_path())
    save_config(config)
    return config


def delete_tutor_from_archive(slug: str) -> bool:
    import shutil
    td = tutor_dir(slug)
    if not os.path.exists(td):
        return False
    shutil.rmtree(td)
    return True
