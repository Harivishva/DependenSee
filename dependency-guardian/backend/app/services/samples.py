"""Bundled sample projects (see scripts/generate_samples.py) and one-click demo loading."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.errors import NotFound
from ..database import models as m
from ..parsers.ingest import ingest_files
from .project_graph import get_project_graph, save_parsed_project
from .simulation import create_scenario


def list_samples() -> List[Dict[str, Any]]:
    out = []
    root = get_settings().samples_dir
    if not root.exists():
        return out
    for d in sorted(root.iterdir()):
        meta_file = d / "meta.json"
        if meta_file.is_file():
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            out.append({k: meta[k] for k in ("key", "title", "description", "synthetic", "scannable", "files")}
                       | {"scenario_count": len(meta.get("scenarios", []))})
    return out


def load_sample(db: Session, key: str) -> m.Project:
    d = get_settings().samples_dir / key
    # key comes from the URL: refuse anything that is not a plain child directory name
    if not key or "/" in key or "\\" in key or key.startswith(".") or not (d / "meta.json").is_file():
        raise NotFound(f"sample '{key}' not found")
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    files = [(f, (d / f).read_bytes()) for f in meta["files"]]
    parsed = ingest_files(files, meta["title"])
    existing = db.scalars(select(m.Project).where(m.Project.sample_key == key)).first()
    suffix = ""
    if existing is not None:
        n = db.query(m.Project).filter(m.Project.sample_key == key).count()
        suffix = f" ({n + 1})"
    project = save_parsed_project(db, parsed, name=meta["title"] + suffix, source_type="sample", sample_key=key,
                                  description=meta["description"], scannable=bool(meta.get("scannable", True)),
                                  extra_warnings=["Bundled sample project."] + (
                                      ["Synthetic data - fabricated package names, no real vulnerability findings."]
                                      if meta.get("synthetic") else
                                      ["Real package names and versions with a simplified illustrative dependency tree."]))
    pg = get_project_graph(db, project.id)
    for sc in meta.get("scenarios", []):
        try:
            create_scenario(db, pg, sc["name"], sc["failed"], preset=True)
        except Exception:      # a preset that no longer resolves must not block loading the sample
            continue
    return project
