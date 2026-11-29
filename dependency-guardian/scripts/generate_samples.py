"""Deterministically (re)generate the three bundled sample projects into ../sample-projects.

    python scripts/generate_samples.py

Sample A: small web application (package.json + package-lock.json, real npm names/versions, simplified tree)
Sample B: enterprise application (synthetic native graph, ~80 packages, layered, deep chains)
Sample C: problematic network (synthetic native graph: cycles, hubs, isolated nodes, diamonds)
Everything is derived from literals / a fixed LCG, so output is byte-for-byte reproducible.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "sample-projects"


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- Sample A
A_PACKAGES = {  # install path -> (version, dependencies)
    "express": ("4.17.1", {"body-parser": "1.19.0", "cookie": "0.4.0", "debug": "2.6.9", "qs": "6.7.0", "lodash": "^4.17.20"}),
    "body-parser": ("1.19.0", {"bytes": "3.1.0", "debug": "2.6.9", "qs": "6.7.0"}),
    "bytes": ("3.1.0", {}),
    "cookie": ("0.4.0", {}),
    "debug": ("2.6.9", {"ms": "2.0.0"}),
    "ms": ("2.0.0", {}),
    "qs": ("6.7.0", {}),
    "axios": ("0.21.1", {"follow-redirects": "^1.10.0"}),
    "follow-redirects": ("1.14.0", {}),
    "lodash": ("4.17.20", {}),
    "dotenv": ("8.2.0", {}),
    "cors": ("2.8.5", {"vary": "^1"}),
    "vary": ("1.1.2", {}),
    "morgan": ("1.10.0", {"debug": "2.6.9", "on-finished": "~2.3.0"}),
    "on-finished": ("2.3.0", {}),
    "jest": ("26.6.3", {"jest-cli": "^26.6.3"}),
    "jest-cli": ("26.6.3", {"chalk": "^4.0.0", "lodash": "^4.17.20", "minimist": "^1.2.5"}),
    "chalk": ("4.1.0", {}),
    "minimist": ("1.2.5", {}),
    "eslint": ("7.20.0", {"chalk": "^4.0.0", "debug": "^4.0.1", "lodash": "^4.17.20"}),
    "eslint/node_modules/debug": ("4.3.1", {"ms": "2.1.2"}),
    "eslint/node_modules/ms": ("2.1.2", {}),
    "nodemon": ("2.0.7", {"debug": "^2.6.9", "minimist": "^1.2.5"}),
}
A_RUNTIME_ROOT = {"express": "^4.17.1", "axios": "^0.21.1", "lodash": "^4.17.20", "dotenv": "^8.2.0",
                  "cors": "^2.8.5", "morgan": "^1.10.0"}
A_DEV_ROOT = {"jest": "^26.6.3", "eslint": "^7.20.0", "nodemon": "^2.0.7"}


def sample_a() -> None:
    d = OUT / "small-web-app"
    pkg = {"name": "small-web-app", "version": "1.0.0", "description": "Sample A - simplified illustrative tree",
           "dependencies": A_RUNTIME_ROOT, "devDependencies": A_DEV_ROOT}
    write(d / "package.json", pkg)

    def closure(seeds):  # install paths reachable from the runtime roots (everything else is dev-only)
        seen, st = set(), list(seeds)
        while st:
            n = st.pop()
            for dep in A_PACKAGES[n][1]:
                key = f"{n}/node_modules/{dep}" if f"{n}/node_modules/{dep}" in A_PACKAGES else dep
                if key not in seen:
                    seen.add(key)
                    st.append(key)
        return seen | set(seeds)

    runtime = closure(A_RUNTIME_ROOT)
    packages = {"": {"name": "small-web-app", "version": "1.0.0", "dependencies": A_RUNTIME_ROOT,
                     "devDependencies": A_DEV_ROOT}}
    for path, (version, deps) in A_PACKAGES.items():
        entry = {"version": version, "resolved": f"https://registry.npmjs.org/{path.split('/')[-1]}/-/{path.split('/')[-1]}-{version}.tgz"}
        if path not in runtime:
            entry["dev"] = True
        if deps:
            entry["dependencies"] = deps
        packages[f"node_modules/{path}"] = entry
    write(d / "package-lock.json", {"name": "small-web-app", "version": "1.0.0", "lockfileVersion": 3,
                                    "requires": True, "packages": packages})
    write(d / "meta.json", {
        "key": "small-web-app", "title": "Sample A - Small web application",
        "description": "Express API with dev tooling. Real npm package names and versions with a simplified, "
                       "illustrative dependency tree (parsed from package-lock.json). Vulnerability scans query "
                       "OSV.dev for the exact versions listed.",
        "synthetic": False, "scannable": True, "files": ["package.json", "package-lock.json"],
        "scenarios": [
            {"name": "A1 - debug fails (shared transitive)", "failed": ["debug@2.6.9"]},
            {"name": "A2 - lodash fails (widely shared)", "failed": ["lodash"]},
            {"name": "A3 - express and axios fail together", "failed": ["express", "axios"]},
            {"name": "A4 - jest fails (dev tooling only)", "failed": ["jest"]},
        ]})


# ----------------------------------------------------------------------------- Sample B
class LCG:
    def __init__(self, seed: int) -> None:
        self.s = seed

    def next(self, n: int) -> int:
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return (self.s >> 8) % n


LAYERS = {
    "modules": ["ui-shell", "api-gateway", "auth-service", "billing-service", "inventory-service",
                "reporting-service", "notification-service", "search-service", "admin-console"],
    "services": ["session-manager", "payment-processor", "order-engine", "catalog-sync", "report-builder",
                 "email-dispatcher", "sms-dispatcher", "index-writer", "permission-engine", "audit-trail",
                 "pricing-engine", "tax-calculator", "stock-tracker", "template-renderer"],
    "platform": ["http-client", "http-server", "db-driver", "orm-core", "cache-client", "queue-client",
                 "validation-core", "serializer", "crypto-kit", "i18n-core", "metrics-core", "tracing-core",
                 "feature-flags", "retry-policy", "rate-limiter", "scheduler", "file-storage", "pdf-writer"],
    "foundation": ["logger", "config-loader", "error-types", "id-generator", "date-utils", "string-utils",
                   "collection-utils", "env-detect", "json-schema", "event-bus", "async-utils", "buffer-utils"],
    "leaf": ["utf8-codec", "base64-codec", "uuid-core", "semver-lite", "color-lite", "tz-data",
             "pad-left", "is-plain-object", "deep-freeze", "noop-fn"],
}
DEV_TOOLS = ["bundler", "bundler-plugin-ts", "test-runner", "test-assertions", "linter", "linter-rules",
             "formatter", "type-checker", "mock-server", "coverage-reporter"]


def sample_b() -> None:
    rnd = LCG(20240601)
    pkgs, edges = [], []
    names = {k: [f"ent-{n}" for n in v] for k, v in LAYERS.items()}
    version = lambda i: f"{1 + i % 4}.{(i * 7) % 10}.{(i * 3) % 9}"
    idx = 0

    def add(name, kind="package"):
        nonlocal idx
        pkgs.append({"id": name if kind != "package" else f"npm:{name}@{version(idx)}", "name": name,
                     "version": version(idx), "ecosystem": "npm", "kind": kind})
        idx += 1
        return pkgs[-1]["id"]

    root = "app:enterprise-suite"
    pkgs.append({"id": root, "name": "enterprise-suite", "version": "7.3.0", "ecosystem": "npm", "kind": "application"})
    ids = {}
    for layer in ("modules", "services", "platform", "foundation", "leaf"):
        for n in names[layer]:
            ids[n] = add(n)
    dev_ids = [add(f"ent-dev-{n}") for n in DEV_TOOLS]
    opt_ids = [add(f"ent-plugin-{n}") for n in ("sso-saml", "geo-ip", "legacy-importer", "ocr-engine")]
    order = ["modules", "services", "platform", "foundation", "leaf"]
    # root -> modules (runtime) and a few shared libs directly
    for n in names["modules"]:
        edges.append({"from": root, "to": ids[n], "type": "runtime"})
    for n in ("ent-logger", "ent-config-loader", "ent-http-server"):
        edges.append({"from": root, "to": ids[n], "type": "runtime"})
    seen = set()

    def link(a, b, t="runtime"):
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            edges.append({"from": a, "to": b, "type": t})

    # each package depends on 2-4 packages from the NEXT one or two layers (DAG by construction)
    for li, layer in enumerate(order[:-1]):
        for n in names[layer]:
            for _ in range(2 + rnd.next(3)):
                tgt_layer = order[min(li + 1 + rnd.next(2), len(order) - 1)]
                link(ids[n], ids[names[tgt_layer][rnd.next(len(names[tgt_layer]))]])
    # high-impact shared dependencies referenced from many places
    for n in names["services"] + names["platform"]:
        link(ids[n], ids["ent-logger"])
    for n in names["platform"]:
        link(ids[n], ids["ent-config-loader"])
    for n in names["modules"][:6]:
        link(ids[n], ids["ent-http-client"])
    # a deliberately deep chain: 8 hops
    chain = ["ent-order-engine", "ent-pricing-engine", "ent-tax-calculator", "ent-validation-core",
             "ent-json-schema", "ent-string-utils", "ent-buffer-utils", "ent-utf8-codec"]
    for a, b in zip(chain, chain[1:]):
        link(ids[a], ids[b])
    # leaves reached through foundation so every leaf has a dependent
    for n in names["leaf"]:
        link(ids[names["foundation"][rnd.next(len(names["foundation"]))]], ids[n])
    # dev tooling: root dev deps, with its own small tree
    for d in dev_ids[:6]:
        edges.append({"from": root, "to": d, "type": "dev"})
    for a, b in ((0, 1), (0, 8), (2, 3), (2, 9), (4, 5), (6, 5), (7, 3)):
        link(dev_ids[a], dev_ids[b], "runtime")
    link(dev_ids[2], ids["ent-logger"])
    # optional plugins (fallback exists) and peer dependency
    for i, o in enumerate(opt_ids):
        link(ids[names["modules"][i]], o, "optional")
        link(o, ids["ent-crypto-kit"] if i % 2 == 0 else ids["ent-http-client"])
    link(ids["ent-ui-shell"], ids["ent-i18n-core"], "peer")
    link(ids["ent-pdf-writer"], ids["ent-buffer-utils"], "build")
    write(OUT / "enterprise-suite" / "enterprise-suite.dg-graph.json", {
        "format": "dependensee-graph/1", "name": "enterprise-suite", "synthetic": True,
        "description": "Synthetic enterprise application graph (fabricated package names).",
        "root": root, "packages": pkgs, "edges": edges})
    write(OUT / "enterprise-suite" / "meta.json", {
        "key": "enterprise-suite", "title": "Sample B - Enterprise application",
        "description": "Synthetic layered application: modules, services, platform libraries, shared foundation "
                       "packages, dev tooling, optional plugins and a deep dependency chain. Package names are "
                       "fabricated; vulnerability scanning is disabled for synthetic data.",
        "synthetic": True, "scannable": False, "files": ["enterprise-suite.dg-graph.json"],
        "scenarios": [
            {"name": "B1 - logger fails (foundation hub)", "failed": ["ent-logger"]},
            {"name": "B2 - http-client and db-driver fail", "failed": ["ent-http-client", "ent-db-driver"]},
            {"name": "B3 - deep leaf utf8-codec fails", "failed": ["ent-utf8-codec"]},
            {"name": "B4 - test-runner fails (dev only)", "failed": ["ent-dev-test-runner"]},
            {"name": "B5 - optional SSO plugin fails", "failed": ["ent-plugin-sso-saml"]},
        ]})


# ----------------------------------------------------------------------------- Sample C
def sample_c() -> None:
    root = "app:legacy-platform"
    pkgs = [{"id": root, "name": "legacy-platform", "version": "0.9.1", "ecosystem": "npm", "kind": "application"}]
    edges = []
    ids = {}

    def p(name, version="1.0.0"):
        ids[name] = f"npm:{name}@{version}"
        pkgs.append({"id": ids[name], "name": name, "version": version, "ecosystem": "npm", "kind": "package"})

    def e(a, b, t="runtime"):
        edges.append({"from": root if a == "ROOT" else ids[a], "to": ids[b], "type": t})

    for n in ["core-hub", "auth-lib", "session-lib", "token-lib", "user-model", "profile-model", "avatar-service",
              "image-codec", "cache-layer", "store-adapter", "sync-engine", "queue-lib", "worker-pool",
              "job-runner", "metrics-agent", "log-shipper", "net-utils", "tls-wrapper", "retry-lib",
              "config-service", "plugin-loader", "plugin-a", "plugin-b", "report-lib", "export-lib",
              "legacy-xml", "xml-parser", "string-tools", "date-tools", "id-tools", "validator",
              "schema-core", "orphan-helper", "unused-polyfill", "stale-shim"]:
        p(n)
    # cycle 1: auth-lib -> session-lib -> token-lib -> auth-lib
    e("auth-lib", "session-lib"); e("session-lib", "token-lib"); e("token-lib", "auth-lib")
    # cycle 2 (4 nodes): cache-layer -> store-adapter -> sync-engine -> queue-lib -> cache-layer
    e("cache-layer", "store-adapter"); e("store-adapter", "sync-engine"); e("sync-engine", "queue-lib")
    e("queue-lib", "cache-layer")
    # cycle 3: plugin-a <-> plugin-b via plugin-loader
    e("plugin-loader", "plugin-a"); e("plugin-a", "plugin-b"); e("plugin-b", "plugin-loader")
    # app wiring
    for n in ("auth-lib", "user-model", "worker-pool", "plugin-loader", "report-lib", "config-service"):
        e("ROOT", n)
    e("ROOT", "metrics-agent", "optional")
    e("ROOT", "validator", "dev")
    # core-hub: the highly connected hub (depended on by many)
    for n in ("auth-lib", "session-lib", "user-model", "profile-model", "cache-layer", "store-adapter",
              "worker-pool", "job-runner", "metrics-agent", "log-shipper", "net-utils", "config-service",
              "plugin-loader", "report-lib", "export-lib", "sync-engine", "queue-lib", "xml-parser"):
        e(n, "core-hub")
    e("core-hub", "string-tools"); e("core-hub", "id-tools"); e("core-hub", "date-tools")
    # multiple failure paths (diamonds)
    e("user-model", "profile-model"); e("user-model", "avatar-service"); e("profile-model", "image-codec")
    e("avatar-service", "image-codec")
    e("worker-pool", "job-runner"); e("worker-pool", "queue-lib"); e("job-runner", "retry-lib")
    e("queue-lib", "retry-lib"); e("retry-lib", "net-utils"); e("net-utils", "tls-wrapper")
    e("report-lib", "export-lib"); e("report-lib", "legacy-xml"); e("export-lib", "xml-parser")
    e("legacy-xml", "xml-parser"); e("xml-parser", "string-tools")
    e("config-service", "schema-core"); e("schema-core", "validator"); e("validator", "string-tools")
    e("metrics-agent", "log-shipper"); e("log-shipper", "net-utils")
    e("token-lib", "id-tools"); e("session-lib", "date-tools")
    e("plugin-a", "validator", "peer")
    # isolated nodes: orphan-helper, unused-polyfill, stale-shim have no edges
    write(OUT / "problematic-network" / "problematic-network.dg-graph.json", {
        "format": "dependensee-graph/1", "name": "legacy-platform", "synthetic": True,
        "description": "Synthetic dependency network with deliberate structural problems.",
        "root": root, "packages": pkgs, "edges": edges})
    write(OUT / "problematic-network" / "meta.json", {
        "key": "problematic-network", "title": "Sample C - Problematic dependency network",
        "description": "Synthetic network with three circular dependency groups, a highly connected hub, "
                       "diamond-shaped failure paths and isolated packages. Package names are fabricated.",
        "synthetic": True, "scannable": False, "files": ["problematic-network.dg-graph.json"],
        "scenarios": [
            {"name": "C1 - core-hub fails", "failed": ["core-hub"]},
            {"name": "C2 - image-codec fails (diamond)", "failed": ["image-codec"]},
            {"name": "C3 - token-lib fails (inside a cycle)", "failed": ["token-lib"]},
            {"name": "C4 - tls-wrapper and xml-parser fail", "failed": ["tls-wrapper", "xml-parser"]},
        ]})


if __name__ == "__main__":
    sample_a()
    sample_b()
    sample_c()
    print("samples written to", OUT)
