"""Normalised relational schema (SQLite locally, PostgreSQL-compatible: only portable types are used)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(20), default="upload")          # upload | sample
    sample_key: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    ecosystems: Mapped[List[str]] = mapped_column(JSON, default=list)
    root_key: Mapped[str] = mapped_column(String(500))
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    scannable: Mapped[bool] = mapped_column(Boolean, default=True)                  # may be sent to OSV
    warnings: Mapped[List[str]] = mapped_column(JSON, default=list)
    sources: Mapped[List[str]] = mapped_column(JSON, default=list)
    package_count: Mapped[int] = mapped_column(Integer, default=0)
    edge_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    packages: Mapped[List["Package"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    edges: Mapped[List["DependencyEdge"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class Package(Base):
    __tablename__ = "packages"
    __table_args__ = (UniqueConstraint("project_id", "key", name="uq_package_project_key"),
                      Index("ix_packages_project_name", "project_id", "name"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(500))
    name: Mapped[str] = mapped_column(String(300))
    version: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    constraint: Mapped[Optional[str]] = mapped_column("version_constraint", String(300), nullable=True)
    ecosystem: Mapped[str] = mapped_column(String(20))
    resolution: Mapped[str] = mapped_column(String(20), default="declared")
    kind: Mapped[str] = mapped_column(String(20), default="package")


class DependencyEdge(Base):
    __tablename__ = "dependency_edges"
    __table_args__ = (UniqueConstraint("source_id", "target_id", name="uq_edge_pair"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"), index=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"), index=True)
    dep_type: Mapped[str] = mapped_column(String(20), default="runtime")
    constraint: Mapped[Optional[str]] = mapped_column("version_constraint", String(300), nullable=True)
    relation: Mapped[str] = mapped_column(String(20), default="declared")


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    failed_keys: Mapped[List[str]] = mapped_column(JSON, default=list)
    modifications: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)      # hypothetical edits (never applied)
    is_preset: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    results: Mapped[List["SimulationResult"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class SimulationResult(Base):
    __tablename__ = "simulation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    scenario_id: Mapped[Optional[int]] = mapped_column(ForeignKey("simulation_scenarios.id", ondelete="CASCADE"),
                                                       nullable=True, index=True)
    result: Mapped[Dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VulnerabilityFinding(Base):
    __tablename__ = "vulnerability_findings"
    __table_args__ = (Index("ix_vuln_project_package", "project_id", "package_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"))
    vuln_id: Mapped[str] = mapped_column(String(100))
    aliases: Mapped[List[str]] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(20), default="UNKNOWN")
    cvss_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fixed_versions: Mapped[List[str]] = mapped_column(JSON, default=list)
    references: Mapped[List[str]] = mapped_column(JSON, default=list)
    published: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source: Mapped[str] = mapped_column(String(100), default="OSV.dev")


class RecoveryRecommendation(Base):
    __tablename__ = "recovery_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    failed_key: Mapped[str] = mapped_column(String(500))
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AnalysisHistory(Base):
    __tablename__ = "analysis_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[Optional[int]] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True,
                                                      index=True)
    kind: Mapped[str] = mapped_column(String(40))       # import | simulation | vulnerability_scan | report | ...
    summary: Mapped[str] = mapped_column(String(500), default="")
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    format: Mapped[str] = mapped_column(String(10))
    filename: Mapped[str] = mapped_column(String(200))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
