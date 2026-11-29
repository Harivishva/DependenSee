"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProjectOut(BaseModel):
    id: int
    name: str
    source_type: str
    sample_key: Optional[str] = None
    description: str = ""
    ecosystems: List[str]
    root_key: str
    synthetic: bool
    scannable: bool
    warnings: List[str]
    sources: List[str]
    package_count: int
    edge_count: int
    created_at: Optional[str] = None


class GraphNode(BaseModel):
    id: str
    name: str
    version: Optional[str]
    ecosystem: str
    kind: str
    resolution: str
    constraint: Optional[str] = None
    depth: Optional[int] = None
    direct: bool = False
    criticality: float = 0.0
    critical: bool = False
    in_cycle: bool = False
    isolated: bool = False
    vulnerability_count: int = 0


class GraphEdge(BaseModel):
    source: str
    target: str
    dep_type: str
    relation: str
    constraint: Optional[str] = None


class GraphOut(BaseModel):
    project_id: int
    root: str
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    convention: str = "source -> target means: source depends on target"


class Modifications(BaseModel):
    remove_edges: List[List[str]] = Field(default_factory=list, description="[[dependent, dependency], ...] hypothetically removed")
    mitigated: List[str] = Field(default_factory=list, description="failed packages assumed replaced/restored")


class SimulateRequest(BaseModel):
    failed: List[str] = Field(min_length=1, max_length=500)
    name: Optional[str] = Field(default=None, max_length=200)
    save: bool = False
    scenario_id: Optional[int] = None
    modifications: Optional[Modifications] = None


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    failed: List[str] = Field(min_length=1, max_length=500)
    modifications: Optional[Modifications] = None


class ScenarioUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)
    failed: Optional[List[str]] = Field(default=None, min_length=1, max_length=500)
    modifications: Optional[Modifications] = None


class CompareSpec(BaseModel):
    scenario_id: Optional[int] = None
    name: Optional[str] = Field(default=None, max_length=200)
    failed: Optional[List[str]] = None
    modifications: Optional[Modifications] = None


class CompareRequest(BaseModel):
    scenarios: List[CompareSpec] = Field(min_length=2, max_length=6)


class VulnScanRequest(BaseModel):
    offline: bool = False
    force: bool = False


class ReportRequest(BaseModel):
    format: str = Field(pattern="^(json|pdf)$")


class BenchmarkRequest(BaseModel):
    suite: str
    algorithms: Optional[List[str]] = None
    sizes: List[int] = Field(min_length=1, max_length=8)
    density: float = 3.0
    repeats: int = 5
    seed: int = 42
    pattern: str = Field(default="random", pattern="^(random|sorted|reversed|few_unique)$")
    back_edge_fraction: float = Field(default=0.05, ge=0, le=0.5)
    measure_memory: bool = True


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Optional[Any] = None


class ErrorOut(BaseModel):
    error: ErrorBody
