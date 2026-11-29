import io
import json
import zipfile

import pytest

from app.parsers import java, native, npm, python_pkgs
from app.parsers.ingest import classify, ingest_files, ingest_upload, read_zip_safely
from app.parsers.model import ParseError

LOCK_V3 = {
    "name": "demo", "version": "1.0.0", "lockfileVersion": 3,
    "packages": {
        "": {"name": "demo", "version": "1.0.0", "dependencies": {"a": "^1.0.0"}, "devDependencies": {"t": "^2.0.0"},
             "optionalDependencies": {"opt": "^1"}},
        "node_modules/a": {"version": "1.2.0", "dependencies": {"b": "^2.0.0", "c": "^1.0.0"}},
        "node_modules/b": {"version": "2.1.0", "dependencies": {"c": "^2.0.0"}},
        "node_modules/b/node_modules/c": {"version": "2.5.0"},
        "node_modules/c": {"version": "1.4.0"},
        "node_modules/t": {"version": "2.0.0", "dev": True, "dependencies": {"c": "^1.0.0"}},
        "node_modules/opt": {"version": "1.0.0", "optional": True},
    }}


def edges(proj):
    return {(e.source.split(":", 1)[1], e.target.split(":", 1)[1], e.dep_type) for e in proj.edges}


def test_package_json_declared_only():
    p = npm.parse_package_json(json.dumps({"name": "x", "dependencies": {"a": "^1"}, "devDependencies": {"b": "~2"},
                                           "optionalDependencies": {"c": "1"}, "peerDependencies": {"d": ">=1"}}))
    assert edges(p) == {("x", "a", "runtime"), ("x", "b", "dev"), ("x", "c", "optional"), ("x", "d", "peer")}
    assert all(pk.resolution in ("declared", "resolved") for pk in p.packages.values())
    assert p.packages["npm:a"].resolution == "declared" and p.packages["npm:a"].constraint == "^1"
    assert any("transitive" in w for w in p.warnings)           # honest about being shallow


def test_exact_pin_in_package_json_is_resolved_but_ranges_are_not():
    p = npm.parse_package_json(json.dumps({"name": "x", "dependencies": {"pinned": "2.29.4", "ranged": "^2.29.4"}}))
    assert p.packages["npm:pinned@2.29.4"].resolution == "resolved"
    assert p.packages["npm:ranged"].resolution == "declared" and p.packages["npm:ranged"].version is None


def test_package_lock_v3_resolution_follows_node_lookup():
    p = npm.parse_package_lock(json.dumps(LOCK_V3))
    e = edges(p)
    assert ("demo", "npm:a@1.2.0".split(":", 1)[1], "runtime") in e
    assert ("a@1.2.0", "b@2.1.0", "runtime") in e
    assert ("a@1.2.0", "c@1.4.0", "runtime") in e
    assert ("b@2.1.0", "c@2.5.0", "runtime") in e                  # nested copy wins for b
    assert ("demo", "t@2.0.0", "dev") in e and ("demo", "opt@1.0.0", "optional") in e
    assert p.packages["npm:c@2.5.0"].resolution == "resolved"
    assert all(ed.relation == "resolved" for ed in p.edges)


def test_package_lock_missing_required_dep_is_unresolved_not_dropped():
    lock = {"lockfileVersion": 3, "packages": {"": {"dependencies": {"ghost": "^1"}}}}
    p = npm.parse_package_lock(json.dumps(lock))
    assert p.packages["npm:ghost"].resolution == "unresolved"
    assert any("ghost" in w for w in p.warnings)


def test_package_lock_v1():
    lock = {"name": "old", "lockfileVersion": 1, "dependencies": {
        "a": {"version": "1.0.0", "requires": {"b": "^1"}, "dependencies": {"b": {"version": "1.5.0"}}},
        "b": {"version": "2.0.0"}, "d": {"version": "1.0.0", "dev": True}}}
    p = npm.parse_package_lock(json.dumps(lock))
    e = edges(p)
    assert ("a@1.0.0", "b@1.5.0", "runtime") in e                # nested b shadows top-level b
    assert ("old", "d@1.0.0", "dev") in e
    assert any("inferred" in w.lower() for w in p.warnings)


@pytest.mark.parametrize("bad", ["not json", "[1,2]"])
def test_npm_errors_are_helpful(bad):
    with pytest.raises(ParseError) as exc:
        npm.parse_package_json(bad, "package.json")
    assert "package.json" in str(exc.value)


def test_lock_without_sections_is_rejected():
    with pytest.raises(ParseError):
        npm.parse_package_lock("{}")


def test_requirements():
    text = "# c\nrequests==2.31.0\nflask>=2.0,<3 ; python_version>'3.8'\nnumpy[extra]~=1.24\n-r other.txt\n-e .\n" \
           "git+https://example.com/x.git\nPyYAML==6.0\n"
    p = python_pkgs.parse_requirements(text)
    e = edges(p)
    assert ("python-project", "requests@2.31.0", "runtime") in e
    assert ("python-project", "flask", "runtime") in e and ("python-project", "numpy", "runtime") in e
    assert ("python-project", "pyyaml@6.0", "runtime") in e        # name normalised (PEP 503)
    assert p.packages["pypi:flask"].constraint == ">=2.0,<3"
    assert len([w for w in p.warnings if "skipped" in w or "include" in w]) >= 3


def test_requirements_dev_file_types():
    p = python_pkgs.parse_requirements("pytest==8.0.0\n", "requirements-dev.txt")
    assert {x[2] for x in edges(p)} == {"dev"}


def test_requirements_bad_line():
    with pytest.raises(ParseError):
        python_pkgs.parse_requirements("==1.0\n")


PYPROJECT = """
[project]
name = "My_App"
version = "0.3.0"
dependencies = ["httpx>=0.25", "pydantic==2.5.0"]
[project.optional-dependencies]
dev = ["pytest>=8"]
speed = ["orjson"]
[build-system]
requires = ["setuptools>=61"]
"""

POETRY_PYPROJECT = """
[tool.poetry]
name = "poet"
version = "1.0.0"
[tool.poetry.dependencies]
python = "^3.10"
requests = "^2.31"
rich = {version = "^13", optional = true}
local = {path = "../local"}
[tool.poetry.group.dev.dependencies]
pytest = "^8.0"
"""

POETRY_LOCK = """
[[package]]
name = "requests"
version = "2.31.0"
[package.dependencies]
urllib3 = ">=1.21,<3"
idna = ">=2.5,<4"
[[package]]
name = "urllib3"
version = "2.0.7"
[[package]]
name = "idna"
version = "3.4"
[[package]]
name = "pytest"
version = "8.0.0"
[package.dependencies]
pluggy = ">=1.3"
[[package]]
name = "pluggy"
version = "1.4.0"
"""


def test_pyproject_pep621():
    p = python_pkgs.parse_pyproject(PYPROJECT)
    e = edges(p)
    assert ("my-app", "httpx", "runtime") in e and ("my-app", "pydantic@2.5.0", "runtime") in e
    assert ("my-app", "pytest", "dev") in e and ("my-app", "orjson", "optional") in e
    assert ("my-app", "setuptools", "build") in e


def test_pyproject_poetry_groups_and_skips():
    p = python_pkgs.parse_pyproject(POETRY_PYPROJECT)
    e = edges(p)
    assert ("poet", "requests", "runtime") in e and ("poet", "rich", "optional") in e and ("poet", "pytest", "dev") in e
    assert not any(x[1] == "local" for x in e) and not any(x[1] == "python" for x in e)
    assert any("local" in w for w in p.warnings)


def test_poetry_lock_with_pyproject_resolves_tree():
    p = python_pkgs.parse_poetry_lock(POETRY_LOCK, pyproject=POETRY_PYPROJECT)
    e = edges(p)
    assert ("requests@2.31.0", "urllib3@2.0.7", "runtime") in e
    assert ("poet", "requests@2.31.0", "runtime") in e and ("poet", "pytest@8.0.0", "dev") in e
    assert ("pytest@8.0.0", "pluggy@1.4.0", "runtime") in e


def test_poetry_lock_alone_marks_root_edges_inferred():
    p = python_pkgs.parse_poetry_lock(POETRY_LOCK)
    root_edges = [x for x in p.edges if x.source == p.root_key]
    assert {x.relation for x in root_edges} == {"inferred"}
    assert {p.packages[x.target].name for x in root_edges} == {"requests", "pytest"}
    assert any("INFERRED" in w for w in p.warnings)


POM = """<?xml version="1.0"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <groupId>com.acme</groupId><artifactId>shop</artifactId><version>2.0.0</version>
  <properties><spring.version>5.3.30</spring.version></properties>
  <dependencyManagement><dependencies>
    <dependency><groupId>org.slf4j</groupId><artifactId>slf4j-api</artifactId><version>1.7.36</version></dependency>
  </dependencies></dependencyManagement>
  <dependencies>
    <dependency><groupId>org.springframework</groupId><artifactId>spring-core</artifactId><version>${spring.version}</version></dependency>
    <dependency><groupId>org.slf4j</groupId><artifactId>slf4j-api</artifactId></dependency>
    <dependency><groupId>junit</groupId><artifactId>junit</artifactId><version>4.13.2</version><scope>test</scope></dependency>
    <dependency><groupId>javax.servlet</groupId><artifactId>javax.servlet-api</artifactId><version>4.0.1</version><scope>provided</scope></dependency>
    <dependency><groupId>x</groupId><artifactId>opt</artifactId><version>1</version><optional>true</optional></dependency>
    <dependency><groupId>y</groupId><artifactId>noversion</artifactId></dependency>
  </dependencies>
</project>"""


def test_pom_properties_management_and_scopes():
    p = java.parse_pom(POM)
    e = edges(p)
    root = "com.acme:shop"
    assert (root, "org.springframework:spring-core@5.3.30", "runtime") in e         # property substituted
    assert (root, "org.slf4j:slf4j-api@1.7.36", "runtime") in e                      # from dependencyManagement
    assert (root, "junit:junit@4.13.2", "dev") in e
    assert (root, "javax.servlet:javax.servlet-api@4.0.1", "build") in e
    assert (root, "x:opt@1", "optional") in e
    assert p.packages["maven:y:noversion"].resolution == "unresolved"
    assert any("transitive" in w for w in p.warnings)


def test_pom_rejects_entity_expansion_and_bad_xml():
    bomb = '<?xml version="1.0"?><!DOCTYPE p [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><project>&b;</project>'
    with pytest.raises(ParseError):
        java.parse_pom(bomb)
    with pytest.raises(ParseError):
        java.parse_pom("<project><unclosed></project>")
    with pytest.raises(ParseError):
        java.parse_pom("<notproject/>")


GRADLE = """
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web:2.7.0'
    api("com.google.guava:guava:31.1-jre")
    runtimeOnly group: 'org.postgresql', name: 'postgresql', version: '42.5.0'
    compileOnly 'org.projectlombok:lombok:1.18.24'
    testImplementation "junit:junit:4.13.2"
    implementation "org.x:y:$ver"
    // implementation 'commented:out:1'
    implementation 'org.noversion:lib'
}"""


def test_gradle_static_scan():
    p = java.parse_gradle(GRADLE, project_name="svc")
    e = edges(p)
    assert ("svc", "org.springframework.boot:spring-boot-starter-web@2.7.0", "runtime") in e
    assert ("svc", "com.google.guava:guava@31.1-jre", "runtime") in e
    assert ("svc", "org.postgresql:postgresql@42.5.0", "runtime") in e
    assert ("svc", "org.projectlombok:lombok@1.18.24", "build") in e
    assert ("svc", "junit:junit@4.13.2", "dev") in e
    assert not any("commented" in x[1] for x in e)
    assert p.packages["maven:org.x:y"].resolution == "unresolved"
    assert p.packages["maven:org.noversion:lib"].resolution == "unresolved"


def test_native_format_validation():
    ok = {"format": "dependensee-graph/1", "name": "n", "root": "r", "synthetic": True,
          "packages": [{"id": "r", "kind": "application"}, {"id": "a"}], "edges": [{"from": "r", "to": "a", "type": "dev"}]}
    p = native.parse_native(json.dumps(ok))
    assert p.synthetic and [(e.source, e.target, e.dep_type) for e in p.edges] == [("r", "a", "dev")]
    assert any("SYNTHETIC" in w for w in p.warnings)
    for broken in ({**ok, "format": "x"}, {**ok, "root": "zzz"}, {**ok, "edges": [{"from": "r", "to": "nope"}]},
                   {**ok, "edges": [{"from": "r", "to": "a", "type": "weird"}]}):
        with pytest.raises(ParseError):
            native.parse_native(json.dumps(broken))


def test_strongest_dependency_type_wins_for_duplicate_pairs():
    p = npm.parse_package_json(json.dumps({"name": "x", "dependencies": {"a": "1"}, "devDependencies": {"a": "1"}}))
    assert len(p.edges) == 1 and p.edges[0].dep_type == "runtime"


def test_classify():
    assert classify("a/b/package.json") == "package.json" and classify("requirements-dev.txt") == "requirements"
    assert classify("poetry.lock") == "poetry-lock" and classify("build.gradle.kts") == "gradle"
    assert classify("x.dg-graph.json") == "native" and classify("README.md") is None


def test_multi_manifest_zip_becomes_modules():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("web/package.json", json.dumps({"name": "web", "dependencies": {"a": "1"}}))
        z.writestr("api/requirements.txt", "flask==2.0.0\n")
        z.writestr("node_modules/ignored/package.json", "{}")
        z.writestr("README.md", "hi")
    proj = ingest_upload([("bundle.zip", buf.getvalue())], "Bundle")
    kinds = {p.kind for p in proj.packages.values()}
    assert kinds == {"application", "module", "package"}
    assert len([p for p in proj.packages.values() if p.kind == "module"]) == 2
    assert not any("ignored" in k for k in proj.packages)


def test_no_supported_manifest_message():
    with pytest.raises(ParseError) as exc:
        ingest_files([("notes.txt", b"hello")], "x")
    assert "Supported" in str(exc.value)
