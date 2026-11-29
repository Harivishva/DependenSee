"""Python: requirements*.txt, pyproject.toml (PEP 621 + Poetry) and poetry.lock."""
from __future__ import annotations

import re
import tomllib
from typing import Any, Dict, List, Optional, Tuple

from .model import ParsedPackage, ParsedProject, ParseError, make_key, normalize_pypi_name

ECO = "pypi"
_REQ = re.compile(r"^\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\s*(\[[^\]]*\])?\s*([^;#]*)")
_PIN = re.compile(r"^==\s*([A-Za-z0-9][A-Za-z0-9._+!-]*)$")
_DEV_GROUPS = {"dev", "test", "tests", "lint", "docs", "doc", "typing", "ci", "format"}


def _split_requirement(spec: str) -> Optional[Tuple[str, Optional[str], Optional[str]]]:
    """'requests[security]>=2.0,<3 ; python_version<"3.12"' -> ('requests', '>=2.0,<3', exact_version|None)."""
    m = _REQ.match(spec)
    if not m:
        return None
    name = normalize_pypi_name(m.group(1))
    constraint = re.sub(r"\s+", "", m.group(3) or "") or None
    exact = None
    if constraint:
        pin = _PIN.match(constraint)
        if pin and "*" not in pin.group(1):
            exact = pin.group(1)
    return name, constraint, exact


def _add_dep(proj: ParsedProject, root: str, name: str, constraint: Optional[str], exact: Optional[str],
             dep_type: str) -> None:
    key = make_key(ECO, name, exact)
    proj.add_package(ParsedPackage(key, name, exact, constraint, ECO, "resolved" if exact else "declared"))
    proj.add_edge(root, key, dep_type, constraint, "declared")


def _new_root(proj_name: str, filename: str, version: str = "0.0.0") -> ParsedProject:
    root = make_key("app", proj_name, None)
    proj = ParsedProject(name=proj_name, root_key=root, sources=[filename])
    proj.add_package(ParsedPackage(root, proj_name, version, None, ECO, "resolved", "application"))
    return proj


def parse_requirements(text: str, filename: str = "requirements.txt", project_name: str = "python-project"
                       ) -> ParsedProject:
    lower = filename.lower()
    dep_type = "dev" if any(t in lower for t in ("dev", "test", "lint", "docs")) else "runtime"
    proj = _new_root(project_name, filename)
    count = 0
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split(" #")[0].strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(("-r ", "-c ", "--requirement", "--constraint")):
            proj.warn(f"{filename}:{lineno}: include '{line.split()[0]}' is not followed; upload the referenced file too")
            continue
        if line.startswith("-e ") or line.startswith("--editable"):
            proj.warn(f"{filename}:{lineno}: editable install skipped (local path, not a registry package)")
            continue
        if line.startswith("-"):
            continue                                  # pip options (--index-url, --hash ...)
        if "://" in line or line.startswith(("git+", "./", "../", "/")):
            proj.warn(f"{filename}:{lineno}: direct URL / path requirement skipped: not a registry package")
            continue
        parsed = _split_requirement(line.rstrip("\\"))
        if parsed is None:
            raise ParseError(f"line {lineno}: cannot parse requirement '{raw.strip()[:80]}'", filename)
        _add_dep(proj, proj.root_key, *parsed, dep_type)
        count += 1
    if count == 0:
        proj.warn(f"{filename} contains no installable requirements")
    proj.warn("requirements files list direct requirements only; transitive dependencies are unknown without "
              "poetry.lock.")
    return proj


def _poetry_dep(name: str, spec: Any) -> Tuple[Optional[str], bool, bool]:
    """-> (constraint, optional, skip). Handles str, table and multiple-constraint list forms."""
    if isinstance(spec, list):
        spec = spec[0] if spec else ""
    if isinstance(spec, str):
        return (spec or None), False, False
    if isinstance(spec, dict):
        if any(k in spec for k in ("git", "path", "url")):
            return None, False, True
        return spec.get("version"), bool(spec.get("optional")), False
    return None, False, True


def _exact_from_constraint(constraint: Optional[str]) -> Optional[str]:
    if constraint and re.fullmatch(r"=?=?\s*\d+(\.\d+)*([ab]|rc)?\d*", constraint.strip()):
        return constraint.strip().lstrip("=").strip()
    return None


def parse_pyproject(text: str, filename: str = "pyproject.toml") -> ParsedProject:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ParseError(f"invalid TOML: {exc}", filename) from None
    project = data.get("project") or {}
    poetry = (data.get("tool") or {}).get("poetry") or {}
    name = str(project.get("name") or poetry.get("name") or "python-project")
    proj = _new_root(normalize_pypi_name(name), filename, str(project.get("version") or poetry.get("version") or "0.0.0"))
    root = proj.root_key
    found = False

    for req in project.get("dependencies") or []:
        parsed = _split_requirement(str(req))
        if parsed:
            _add_dep(proj, root, *parsed, "runtime")
            found = True
    for group, reqs in (project.get("optional-dependencies") or {}).items():
        for req in reqs:
            parsed = _split_requirement(str(req))
            if parsed:
                _add_dep(proj, root, *parsed, "dev" if group.lower() in _DEV_GROUPS else "optional")
                found = True
    for group, reqs in (data.get("dependency-groups") or {}).items():       # PEP 735
        for req in reqs:
            if isinstance(req, str) and (parsed := _split_requirement(req)):
                _add_dep(proj, root, *parsed, "dev")
                found = True
    for req in (data.get("build-system") or {}).get("requires") or []:
        parsed = _split_requirement(str(req))
        if parsed:
            _add_dep(proj, root, *parsed, "build")
            found = True

    def poetry_table(table: Dict[str, Any], default_type: str) -> None:
        nonlocal found
        for dep, spec in table.items():
            if dep.lower() == "python":
                continue
            constraint, optional, skip = _poetry_dep(dep, spec)
            if skip:
                proj.warn(f"{filename}: '{dep}' uses a git/path/url source and was skipped")
                continue
            dtype = "optional" if optional and default_type == "runtime" else default_type
            _add_dep(proj, root, normalize_pypi_name(dep), constraint, _exact_from_constraint(constraint), dtype)
            found = True

    poetry_table(poetry.get("dependencies") or {}, "runtime")
    poetry_table(poetry.get("dev-dependencies") or {}, "dev")
    for group, body in (poetry.get("group") or {}).items():
        gtype = "runtime" if group == "main" else "dev"
        poetry_table((body or {}).get("dependencies") or {}, gtype)
    if not found:
        proj.warn(f"{filename} declares no dependencies")
    proj.warn("pyproject.toml lists declared dependencies only; upload poetry.lock for a resolved tree.")
    return proj


def parse_poetry_lock(text: str, filename: str = "poetry.lock", pyproject: Optional[str] = None) -> ParsedProject:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ParseError(f"invalid TOML: {exc}", filename) from None
    entries = data.get("package")
    if not isinstance(entries, list) or not entries:
        raise ParseError("no [[package]] entries found - is this a poetry.lock?", filename)
    declared = parse_pyproject(pyproject, "pyproject.toml") if pyproject else None
    proj = _new_root(declared.name if declared else "python-project", filename)
    if declared:
        proj.sources.append("pyproject.toml")
    key_by_name: Dict[str, str] = {}
    for e in entries:
        name = normalize_pypi_name(str(e.get("name", "")))
        if not name:
            continue
        version = str(e.get("version") or "") or None
        key = make_key(ECO, name, version)
        key_by_name[name] = key
        proj.add_package(ParsedPackage(key, name, version, None, ECO, "resolved" if version else "unresolved"))
    depended_on = set()
    for e in entries:
        name = normalize_pypi_name(str(e.get("name", "")))
        src = key_by_name.get(name)
        if not src:
            continue
        for dep, spec in (e.get("dependencies") or {}).items():
            dep_n = normalize_pypi_name(dep)
            if dep_n == "python":
                continue
            constraint, optional, _ = _poetry_dep(dep, spec)
            target = key_by_name.get(dep_n)
            if target is None:
                if optional:
                    continue
                target = make_key(ECO, dep_n, None)
                proj.add_package(ParsedPackage(target, dep_n, None, constraint, ECO, "unresolved"))
                proj.warn(f"{dep_n} (required by {name}) is not present in poetry.lock")
            depended_on.add(target)
            proj.add_edge(src, target, "optional" if optional else "runtime", constraint, "resolved")
    if declared:
        for edge in declared.edges:
            tname = declared.packages[edge.target].name
            target = key_by_name.get(tname)
            if target:
                proj.add_edge(proj.root_key, target, edge.dep_type, edge.constraint, "resolved")
                depended_on.add(target)
            else:
                proj.warn(f"declared dependency '{tname}' is not present in poetry.lock")
        top_level_missing = [k for k in key_by_name.values() if k not in depended_on]
        for k in top_level_missing:            # lock entries nothing depends on: attach so they stay reachable
            proj.add_edge(proj.root_key, k, "runtime", None, "inferred")
        if top_level_missing:
            proj.warn(f"{len(top_level_missing)} locked package(s) are not referenced by pyproject.toml or any "
                      "other package; attached to the root as inferred runtime dependencies")
    else:
        for k in key_by_name.values():
            if k not in depended_on:
                proj.add_edge(proj.root_key, k, "runtime", None, "inferred")
        proj.warn("No pyproject.toml supplied: root-to-package edges are INFERRED from locked packages that no "
                  "other package depends on, and dev/runtime classification is unavailable.")
    return proj
