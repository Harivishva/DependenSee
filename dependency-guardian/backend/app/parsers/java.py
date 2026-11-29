"""Java: Maven pom.xml and Gradle build files (declared dependencies only).

Maven/Gradle transitive resolution requires running the build tool against remote repositories,
which DependenSee deliberately never does. Results are therefore shallow and say so.
"""
from __future__ import annotations

import re
from typing import Dict, Optional

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

from .model import ParsedPackage, ParsedProject, ParseError, make_key

ECO = "maven"
_PROP = re.compile(r"\$\{([^}]+)\}")


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(el, name: str):
    for c in el:
        if _strip_ns(c.tag) == name:
            return c
    return None


def _text(el, name: str) -> Optional[str]:
    c = _child(el, name)
    return c.text.strip() if c is not None and c.text and c.text.strip() else None


def _subst(value: Optional[str], props: Dict[str, str]) -> Optional[str]:
    if value is None:
        return None
    for _ in range(5):
        new = _PROP.sub(lambda m: props.get(m.group(1), m.group(0)), value)
        if new == value:
            break
        value = new
    return value


def parse_pom(text: str, filename: str = "pom.xml") -> ParsedProject:
    try:
        root_el = SafeET.fromstring(text)
    except DefusedXmlException:
        raise ParseError("XML contains forbidden constructs (entities / DTD) and was rejected", filename) from None
    except Exception as exc:  # ParseError from expat
        raise ParseError(f"invalid XML: {exc}", filename) from None
    if _strip_ns(root_el.tag) != "project":
        raise ParseError("root element must be <project> - is this a Maven pom.xml?", filename)
    group = _text(root_el, "groupId")
    parent = _child(root_el, "parent")
    if group is None and parent is not None:
        group = _text(parent, "groupId")
    artifact = _text(root_el, "artifactId") or "maven-project"
    version = _text(root_el, "version") or (_text(parent, "version") if parent is not None else None) or "0.0.0"
    props: Dict[str, str] = {"project.version": version, "project.groupId": group or "", "project.artifactId": artifact}
    if parent is not None:
        props["project.parent.version"] = _text(parent, "version") or ""
    pe = _child(root_el, "properties")
    if pe is not None:
        for p in pe:
            if p.text:
                props[_strip_ns(p.tag)] = p.text.strip()
    name = f"{group}:{artifact}" if group else artifact
    root = make_key("app", name, None)
    proj = ParsedProject(name=name, root_key=root, sources=[filename])
    proj.add_package(ParsedPackage(root, name, version, None, ECO, "resolved", "application"))

    managed: Dict[str, str] = {}
    dm = _child(root_el, "dependencyManagement")
    if dm is not None:
        deps_el = _child(dm, "dependencies")
        for d in (deps_el if deps_el is not None else []):
            g, a, v = _text(d, "groupId"), _text(d, "artifactId"), _subst(_text(d, "version"), props)
            if g and a and v:
                managed[f"{g}:{a}"] = v

    deps = _child(root_el, "dependencies")
    count = 0
    for d in (deps if deps is not None else []):
        g = _subst(_text(d, "groupId"), props)
        a = _subst(_text(d, "artifactId"), props)
        if not g or not a:
            proj.warn("a <dependency> without groupId/artifactId was skipped")
            continue
        v = _subst(_text(d, "version"), props) or managed.get(f"{g}:{a}")
        if v and _PROP.search(v):
            proj.warn(f"{g}:{a}: version '{v}' references an undefined property")
            v = None
        scope = (_text(d, "scope") or "compile").lower()
        dep_type = {"compile": "runtime", "runtime": "runtime", "provided": "build", "system": "build",
                    "test": "dev"}.get(scope, "runtime")
        if (_text(d, "optional") or "").lower() == "true":
            dep_type = "optional"
        nm = f"{g}:{a}"
        key = make_key(ECO, nm, v)
        proj.add_package(ParsedPackage(key, nm, v, v, ECO, "resolved" if v else "unresolved"))
        proj.add_edge(root, key, dep_type, v, "declared")
        count += 1
    if count == 0:
        proj.warn(f"{filename} declares no dependencies")
    if _child(root_el, "modules") is not None:
        proj.warn("<modules> found: module POMs are not followed; upload them (or a ZIP) to include them")
    proj.warn("Maven analysis covers declared dependencies only; transitive dependencies would need "
              "`mvn dependency:tree`, which DependenSee never runs.")
    return proj


_GRADLE_DEP = re.compile(
    r"""^\s*(?P<conf>[A-Za-z][A-Za-z0-9_]*)\s*\(?\s*
        (?:platform\(\s*)?
        (?:"(?P<dq>[^"]+)"|'(?P<sq>[^']+)'|
           group\s*[:=]\s*["'](?P<g>[^"']+)["']\s*,\s*name\s*[:=]\s*["'](?P<n>[^"']+)["'](?:\s*,\s*version\s*[:=]\s*["'](?P<v>[^"']+)["'])?)""",
    re.VERBOSE)
_CONF_TYPE = {
    "implementation": "runtime", "api": "runtime", "compile": "runtime", "runtime": "runtime",
    "runtimeOnly": "runtime", "compileOnly": "build", "annotationProcessor": "build", "kapt": "build",
    "ksp": "build", "providedCompile": "build", "providedRuntime": "build", "classpath": "build",
    "testImplementation": "dev", "testCompile": "dev", "testRuntimeOnly": "dev", "testCompileOnly": "dev",
    "testApi": "dev", "androidTestImplementation": "dev", "testAnnotationProcessor": "dev",
}


def parse_gradle(text: str, filename: str = "build.gradle", project_name: Optional[str] = None) -> ParsedProject:
    name = project_name or "gradle-project"
    root = make_key("app", name, None)
    proj = ParsedProject(name=name, root_key=root, sources=[filename])
    proj.add_package(ParsedPackage(root, name, "0.0.0", None, ECO, "resolved", "application"))
    count = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith(("//", "/*", "*")):
            continue
        m = _GRADLE_DEP.match(line)
        if not m or m.group("conf") not in _CONF_TYPE:
            continue
        coord = m.group("dq") or m.group("sq")
        if coord:
            parts = coord.split(":")
            if len(parts) < 2:
                continue
            g, a = parts[0], parts[1]
            v = parts[2] if len(parts) > 2 else None
        else:
            g, a, v = m.group("g"), m.group("n"), m.group("v")
        if v and ("$" in v or v.startswith("@")):
            proj.warn(f"{filename}:{lineno}: version of {g}:{a} uses a variable ('{v}') and is unresolved")
            v = None
        if "$" in g or "$" in a:
            continue
        v = v.split("@")[0] if v else v
        nm = f"{g}:{a}"
        key = make_key(ECO, nm, v)
        proj.add_package(ParsedPackage(key, nm, v, v, ECO, "resolved" if v else "unresolved"))
        proj.add_edge(root, key, _CONF_TYPE[m.group("conf")], v, "declared")
        count += 1
    if count == 0:
        proj.warn(f"{filename}: no recognisable dependency declarations found (only string/map notation of "
                  "standard configurations is parsed)")
    proj.warn("Gradle analysis uses a static text scan of declared dependencies; the build script is never "
              "executed, so version catalogs, variables and transitive dependencies are not resolved.")
    return proj
