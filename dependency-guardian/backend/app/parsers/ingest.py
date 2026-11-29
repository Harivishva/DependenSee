"""Project ingestion: manifest detection, safe ZIP reading and combination of parsed manifests.

Nothing here writes uploaded bytes to disk, executes them or shells out: archives are read member
by member into memory with strict size limits, and only recognised manifest files are decoded.
"""
from __future__ import annotations

import io
import posixpath
import re
import stat
import zipfile
from typing import Dict, List, Optional, Tuple

from . import java, native, npm, python_pkgs
from .model import ParsedPackage, ParsedProject, ParseError

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_TOTAL_BYTES = 25 * 1024 * 1024
MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_ZIP_ENTRIES = 5000
MAX_ZIP_UNCOMPRESSED = 150 * 1024 * 1024
MAX_RATIO = 200
MAX_GROUPS = 25

IGNORED_DIRS = {"node_modules", ".git", ".hg", ".svn", "venv", ".venv", "env", "__pycache__", "dist", "build",
                "target", ".gradle", ".idea", ".tox", "site-packages"}
FORBIDDEN_EXT = {".exe", ".dll", ".msi", ".scr", ".bat", ".cmd", ".com", ".vbs", ".jar", ".class", ".so",
                 ".dylib"}
_REQ_NAME = re.compile(r"^(requirements.*|.*-requirements|dev-requirements.*)\.txt$", re.I)


def classify(filename: str) -> Optional[str]:
    base = posixpath.basename(filename).lower()
    if base in ("package.json",):
        return "package.json"
    if base in ("package-lock.json", "npm-shrinkwrap.json"):
        return "npm-lock"
    if base == "pyproject.toml":
        return "pyproject"
    if base == "poetry.lock":
        return "poetry-lock"
    if _REQ_NAME.match(base):
        return "requirements"
    if base == "pom.xml":
        return "pom"
    if base in ("build.gradle", "build.gradle.kts"):
        return "gradle"
    if base.endswith(".dg-graph.json") or base == "dg-graph.json":
        return "native"
    return None


def read_zip_safely(data: bytes) -> List[Tuple[str, bytes]]:
    """Return recognised manifest files from a ZIP, raising ParseError for any suspicious archive."""
    if len(data) > MAX_ZIP_BYTES:
        raise ParseError(f"archive is larger than the {MAX_ZIP_BYTES // (1024 * 1024)} MB limit")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ParseError("file is not a valid ZIP archive") from None
    infos = zf.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise ParseError(f"archive has more than {MAX_ZIP_ENTRIES} entries")
    total = 0
    out: List[Tuple[str, bytes]] = []
    for info in infos:
        name = info.filename
        norm = name.replace("\\", "/")
        parts = [p for p in norm.split("/") if p not in ("", ".")]
        if "\x00" in name or norm.startswith("/") or re.match(r"^[A-Za-z]:", norm) or ".." in parts:
            raise ParseError("archive rejected: contains an unsafe path (absolute path or '..' traversal)")
        if info.flag_bits & 0x1:
            raise ParseError("archive rejected: encrypted entries are not supported")
        mode = info.external_attr >> 16
        if mode and stat.S_ISLNK(mode):
            raise ParseError("archive rejected: contains a symbolic link")
        if info.is_dir():
            continue
        total += info.file_size
        if total > MAX_ZIP_UNCOMPRESSED:
            raise ParseError("archive rejected: uncompressed size exceeds the limit (possible zip bomb)")
        if info.file_size > 1024 * 1024 and info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
            raise ParseError("archive rejected: suspicious compression ratio (possible zip bomb)")
        if any(p in IGNORED_DIRS for p in parts[:-1]):
            continue
        ext = posixpath.splitext(parts[-1].lower())[1] if parts else ""
        if ext in FORBIDDEN_EXT:
            raise ParseError(f"archive rejected: contains executable/binary content ('{ext}' files are not "
                             "accepted in project archives)")
        if classify(norm) is None:
            continue
        if info.file_size > MAX_FILE_BYTES:
            raise ParseError(f"'{parts[-1]}' exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB per-file limit")
        out.append(("/".join(parts), zf.read(info)))     # reads at most the declared size (checked above)
    return out


def _decode(name: str, raw: bytes) -> str:
    if len(raw) > MAX_FILE_BYTES:
        raise ParseError(f"exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB per-file limit", posixpath.basename(name))
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ParseError("file is not valid UTF-8 text", posixpath.basename(name)) from None


def _absorb(into: ParsedProject, other: ParsedProject) -> None:
    for p in other.packages.values():
        into.add_package(p)
    for e in other.edges:
        into.add_edge(e.source, e.target, e.dep_type, e.constraint, e.relation)
    for w in other.warnings:
        into.warn(w)
    for s in other.sources:
        if s not in into.sources:
            into.sources.append(s)
    into.synthetic = into.synthetic or other.synthetic


def _parse_group(directory: str, files: Dict[str, Tuple[str, str]], default_name: str) -> List[ParsedProject]:
    """files: kind -> (path, text). Parses one directory's manifests; returns 0..n roots."""
    prefix = f"{directory}/" if directory else ""
    results: List[ParsedProject] = []
    if "native" in files:
        path, text = files["native"]
        results.append(native.parse_native(text, path))
    # --- npm
    if "npm-lock" in files:
        path, text = files["npm-lock"]
        pj = files.get("package.json")
        results.append(npm.parse_package_lock(text, path, pj[1] if pj else None))
    elif "package.json" in files:
        path, text = files["package.json"]
        results.append(npm.parse_package_json(text, path))
    # --- python
    py_main: Optional[ParsedProject] = None
    if "poetry-lock" in files:
        path, text = files["poetry-lock"]
        pp = files.get("pyproject")
        py_main = python_pkgs.parse_poetry_lock(text, path, pp[1] if pp else None)
    elif "pyproject" in files:
        py_main = python_pkgs.parse_pyproject(files["pyproject"][1], files["pyproject"][0])
    for path, text in files.get("requirements_all", []):  # type: ignore[assignment]
        base = posixpath.basename(path)
        rp = python_pkgs.parse_requirements(text, path, py_main.name if py_main else (directory or default_name))
        if py_main is not None:
            _absorb(py_main, rp)
        elif results and results[-1].root_key == rp.root_key and results[-1].packages[rp.root_key].ecosystem == "pypi":
            _absorb(results[-1], rp)
        else:
            py_main = rp
    if py_main is not None:
        results.append(py_main)
    # --- java
    if "pom" in files:
        results.append(java.parse_pom(files["pom"][1], files["pom"][0]))
    if "gradle" in files:
        path, text = files["gradle"]
        results.append(java.parse_gradle(text, path, directory.split("/")[-1] if directory else default_name))
    return results


def ingest_files(files: List[Tuple[str, bytes]], project_name: str) -> ParsedProject:
    """Parse the given (relative path, bytes) pairs into one normalised project."""
    if not files:
        raise ParseError("no files were provided")
    if sum(len(b) for _, b in files) > MAX_TOTAL_BYTES:
        raise ParseError(f"total upload size exceeds {MAX_TOTAL_BYTES // (1024 * 1024)} MB")
    groups: Dict[str, Dict[str, object]] = {}
    unrecognised: List[str] = []
    for path, raw in files:
        kind = classify(path)
        if kind is None:
            unrecognised.append(posixpath.basename(path))
            continue
        directory = posixpath.dirname(path)
        text = _decode(path, raw)
        slot = groups.setdefault(directory, {})
        if kind == "requirements":
            slot.setdefault("requirements_all", []).append((path, text))     # type: ignore[union-attr]
        else:
            slot[kind] = (path, text)
    if not groups:
        names = ", ".join(sorted(set(unrecognised))[:5]) or "(none)"
        raise ParseError("no supported manifest found. Supported: package.json, package-lock.json, requirements*.txt, "
                         f"pyproject.toml, poetry.lock, pom.xml, build.gradle(.kts), *.dg-graph.json. Received: {names}")
    notes: List[str] = []
    if len(groups) > MAX_GROUPS:
        notes.append(f"{len(groups)} manifest folders found; only the {MAX_GROUPS} shallowest were analysed")
    ordered = sorted(groups.items(), key=lambda kv: (kv[0].count("/") if kv[0] else -1, kv[0]))[:MAX_GROUPS]
    parts: List[Tuple[str, ParsedProject]] = []
    for directory, slot in ordered:
        for pp in _parse_group(directory, slot, project_name):  # type: ignore[arg-type]
            parts.append((directory, pp))
    if not parts:
        raise ParseError("manifests were found but none produced a dependency graph")
    proj = _combine(project_name, parts)
    for n in notes:
        proj.warn(n)
    if unrecognised:
        proj.warn(f"{len(set(unrecognised))} unsupported file(s) ignored")
    return proj


def _combine(project_name: str, parts: List[Tuple[str, ParsedProject]]) -> ParsedProject:
    if len(parts) == 1:
        return parts[0][1]            # the root keeps the name declared in the manifest
    root_key = f"app:{project_name}"
    combined = ParsedProject(name=project_name, root_key=root_key)
    eco = parts[0][1].packages[parts[0][1].root_key].ecosystem
    combined.add_package(ParsedPackage(root_key, project_name, None, None, eco, "resolved", "application"))
    used = {root_key}
    for directory, part in parts:
        remap: Dict[str, str] = {}
        label = directory.split("/")[-1] if directory else part.name
        for key, pkg in part.packages.items():
            if key == part.root_key:
                new_key = f"module:{directory or '.'}:{pkg.ecosystem}:{label}"
                n = 2
                while new_key in used:
                    new_key = f"{new_key}#{n}"
                    n += 1
                used.add(new_key)
                remap[key] = new_key
                combined.add_package(ParsedPackage(new_key, f"{label}", pkg.version, None, pkg.ecosystem,
                                                   "resolved", "module"))
                combined.add_edge(root_key, new_key, "runtime", None, "inferred")
            else:
                combined.add_package(pkg)
        for e in part.edges:
            combined.add_edge(remap.get(e.source, e.source), remap.get(e.target, e.target), e.dep_type,
                              e.constraint, e.relation)
        for w in part.warnings:
            combined.warn(w)
        combined.sources.extend(s for s in part.sources if s not in combined.sources)
        combined.synthetic = combined.synthetic or part.synthetic
    combined.warn("Multiple manifests were found: each becomes a module under the project root "
                  "(root -> module edges are inferred).")
    return combined


def ingest_upload(files: List[Tuple[str, bytes]], project_name: str) -> ParsedProject:
    """Entry point for uploads: expands ZIP archives (safely) and parses everything found."""
    expanded: List[Tuple[str, bytes]] = []
    for name, raw in files:
        base = posixpath.basename(name.replace("\\", "/"))
        if base.lower().endswith(".zip"):
            expanded.extend(read_zip_safely(raw))
        else:
            if posixpath.splitext(base.lower())[1] in FORBIDDEN_EXT:
                raise ParseError(f"'{base}' is not a supported manifest")
            expanded.append((base, raw))              # strip any client-side directory components
    return ingest_files(expanded, project_name)
