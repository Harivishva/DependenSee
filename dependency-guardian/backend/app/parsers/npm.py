"""npm: package.json (declared) and package-lock.json / npm-shrinkwrap.json (resolved).

Lockfile v2/v3 use the flat ``packages`` map keyed by install path; dependencies are resolved with
Node's lookup rule (nearest enclosing ``node_modules``). Lockfile v1 uses the nested
``dependencies`` tree and is handled with the same scoping rule.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from .model import ParsedPackage, ParsedProject, ParseError, make_key

ECO = "npm"
_EXACT = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_DECLARED = (("dependencies", "runtime"), ("optionalDependencies", "optional"),
             ("peerDependencies", "peer"), ("devDependencies", "dev"))


def _load(text: str, filename: str) -> Dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}", filename) from None
    if not isinstance(data, dict):
        raise ParseError("top-level JSON value must be an object", filename)
    return data


def _dep_map(value: Any, filename: str, field: str) -> Dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ParseError(f"'{field}' must be an object mapping package names to version ranges", filename)
    return {str(k): str(v) for k, v in value.items()}


def parse_package_json(text: str, filename: str = "package.json") -> ParsedProject:
    data = _load(text, filename)
    name = str(data.get("name") or "npm-project")
    version = str(data.get("version") or "0.0.0")
    root = make_key("app", name, None)
    proj = ParsedProject(name=name, root_key=root, sources=[filename])
    proj.add_package(ParsedPackage(root, name, version, None, ECO, "resolved", "application"))
    declared_any = False
    for field_name, dep_type in _DECLARED:
        for dep, rng in _dep_map(data.get(field_name), filename, field_name).items():
            declared_any = True
            exact = rng if _EXACT.match(rng) else None      # "1.2.3" installs exactly 1.2.3; "^1.2.3" does not
            key = make_key(ECO, dep, exact)
            proj.add_package(ParsedPackage(key, dep, exact, rng, ECO, "resolved" if exact else "declared"))
            proj.add_edge(root, key, dep_type, rng, "declared")
    if not declared_any:
        proj.warn(f"{filename} declares no dependencies")
    proj.warn("Only declared (direct) dependencies are known: package.json without a lockfile does not "
              "contain transitive dependencies, so the graph is shallow. Upload package-lock.json for a "
              "resolved tree.")
    return proj


def _name_from_path(path: str) -> str:
    marker = "node_modules/"
    return path[path.rfind(marker) + len(marker):]


def _resolve_in_tree(packages: Dict[str, Any], from_path: str, dep: str) -> Optional[str]:
    """Node resolution: look in <from_path>/node_modules/<dep>, then each ancestor's node_modules."""
    base = from_path
    while True:
        candidate = f"{base}/node_modules/{dep}" if base else f"node_modules/{dep}"
        if candidate in packages:
            return candidate
        if not base:
            return None
        idx = base.rfind("/node_modules/")
        base = base[:idx] if idx >= 0 else ("" if base.startswith("node_modules/") else "")


def parse_package_lock(text: str, filename: str = "package-lock.json",
                       package_json: Optional[str] = None) -> ParsedProject:
    data = _load(text, filename)
    pj = _load(package_json, "package.json") if package_json else {}
    name = str(data.get("name") or pj.get("name") or "npm-project")
    root = make_key("app", name, None)
    proj = ParsedProject(name=name, root_key=root, sources=[filename] + (["package.json"] if package_json else []))
    version = str(data.get("version") or pj.get("version") or "0.0.0")
    proj.add_package(ParsedPackage(root, name, version, None, ECO, "resolved", "application"))
    lock_version = data.get("lockfileVersion")
    if isinstance(data.get("packages"), dict):
        _parse_flat(proj, data["packages"], root, filename, pj)
    elif isinstance(data.get("dependencies"), dict):
        _parse_v1(proj, data, root, filename)
        proj.warn("lockfileVersion 1 detected: dependency types of the root are taken from package.json only "
                  "when it is provided.")
        if pj:
            _apply_root_types_from_package_json(proj, root, pj, filename)
    else:
        raise ParseError("no 'packages' (lockfile v2/v3) or 'dependencies' (v1) section found - is this a "
                         "package-lock.json?", filename)
    if lock_version is None:
        proj.warn("lockfileVersion missing; assuming a standard npm lockfile")
    return proj


def _apply_root_types_from_package_json(proj: ParsedProject, root: str, pj: Dict[str, Any], filename: str) -> None:
    by_name = {p.name: p.key for p in proj.packages.values() if p.kind == "package"}
    for field_name, dep_type in _DECLARED:
        for dep, rng in _dep_map(pj.get(field_name), "package.json", field_name).items():
            if dep in by_name:
                proj.add_edge(root, by_name[dep], dep_type, rng, "resolved")


def _parse_flat(proj: ParsedProject, packages: Dict[str, Any], root: str, filename: str,
                pj: Dict[str, Any]) -> None:
    key_of: Dict[str, str] = {}
    for path, entry in packages.items():
        if path == "" or not isinstance(entry, dict):
            continue
        if entry.get("link"):
            continue                                # workspace symlink; its target has its own entry
        name = entry.get("name") or _name_from_path(path)
        version = entry.get("version")
        key = make_key(ECO, name, version)
        key_of[path] = key
        proj.add_package(ParsedPackage(key, name, version, None, ECO, "resolved" if version else "unresolved"))

    def connect(src_key: str, src_path: str, entry: Dict[str, Any], is_root: bool) -> None:
        missing_optional = 0
        for field_name, dep_type in _DECLARED:
            if field_name == "devDependencies" and not is_root:
                continue                            # dev deps of installed packages are not installed
            deps = _dep_map(entry.get(field_name), filename, field_name)
            meta = entry.get("peerDependenciesMeta") or {}
            for dep, rng in deps.items():
                target_path = _resolve_in_tree(packages, src_path, dep)
                target_key = key_of.get(target_path) if target_path is not None else None
                eff_type = dep_type
                if dep_type == "peer" and isinstance(meta.get(dep), dict) and meta[dep].get("optional"):
                    eff_type = "optional"
                if target_key is None:
                    if dep_type in ("optional", "peer") or eff_type == "optional":
                        missing_optional += 1       # platform-specific / not installed: not an error
                        continue
                    key = make_key(ECO, dep, None)
                    proj.add_package(ParsedPackage(key, dep, None, rng, ECO, "unresolved"))
                    proj.add_edge(src_key, key, eff_type, rng, "resolved")
                    proj.warn(f"{dep} (required by {src_key.split(':', 1)[1]}) is not present in the lockfile")
                else:
                    proj.add_edge(src_key, target_key, eff_type, rng, "resolved")
        if missing_optional and is_root:
            proj.warn(f"{missing_optional} optional/peer dependency declaration(s) of the root are not installed "
                      "in the lockfile and were skipped")

    root_entry = packages.get("") if isinstance(packages.get(""), dict) else None
    if root_entry is None:
        root_entry = pj or {}
        proj.warn("lockfile has no root ('') entry; root dependencies taken from package.json")
    connect(root, "", root_entry, True)
    for path, entry in packages.items():
        if path in key_of:
            connect(key_of[path], path, entry, False)


def _parse_v1(proj: ParsedProject, data: Dict[str, Any], root: str, filename: str) -> None:
    # scopes: list of dependency dicts from outermost to innermost
    def register(tree: Dict[str, Any], scopes: List[Dict[str, Any]]) -> None:
        here = scopes + [tree]
        for name, entry in tree.items():
            if not isinstance(entry, dict):
                continue
            version = entry.get("version")
            key = make_key(ECO, name, version)
            proj.add_package(ParsedPackage(key, name, version, None, ECO, "resolved" if version else "unresolved"))
            sub = entry.get("dependencies")
            if isinstance(sub, dict):
                register(sub, here)

    def link(tree: Dict[str, Any], scopes: List[Dict[str, Any]], src_key: Optional[str]) -> None:
        here = scopes + [tree]
        for name, entry in tree.items():
            if not isinstance(entry, dict):
                continue
            key = make_key(ECO, name, entry.get("version"))
            dep_type = "dev" if entry.get("dev") else ("optional" if entry.get("optional") else "runtime")
            if src_key is None:
                proj.add_edge(root, key, dep_type, None, "inferred")
            requires = entry.get("requires") or {}
            sub = entry.get("dependencies") if isinstance(entry.get("dependencies"), dict) else {}
            inner = here + [sub]
            for req, rng in requires.items():
                target = None
                for scope in reversed(inner):
                    if req in scope and isinstance(scope[req], dict):
                        target = make_key(ECO, req, scope[req].get("version"))
                        break
                if target is not None:
                    proj.add_edge(key, target, "runtime", str(rng), "resolved")
                else:
                    ukey = make_key(ECO, req, None)
                    proj.add_package(ParsedPackage(ukey, req, None, str(rng), ECO, "unresolved"))
                    proj.add_edge(key, ukey, "runtime", str(rng), "resolved")
            if sub:
                link(sub, here, key)

    tree = data["dependencies"]
    register(tree, [])
    link(tree, [], None)
    proj.warn("Root-to-package edges are inferred from top-level lockfile v1 entries (lockfile v1 does not "
              "record which of them the root declared).")
