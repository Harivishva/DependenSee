import { expect, Page, test } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const fixtures = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "fixtures", "upload-app");

async function loadSample(page: Page, title: RegExp) {
  await page.goto("/projects");
  const row = page.getByRole("table", { name: "Sample projects" }).getByRole("row", { name: title });
  await expect(row).toBeVisible();
  await row.getByRole("button", { name: "Load" }).click();
  await expect(page.getByText(/^Loaded “/)).toBeVisible();
}

async function api<T>(page: Page, url: string): Promise<T> {
  return page.evaluate(async (u) => (await fetch(u)).json(), url) as Promise<T>;
}

test.describe("Workflow A: explore, simulate, compare, export", () => {
  test("small web app end to end", async ({ page }) => {
    await loadSample(page, /Sample A/);

    // overview shows computed values
    await page.goto("/");
    const metrics = page.getByLabel("Project metrics");
    await expect(metrics.getByText("Packages", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("23");

    // explore the graph and select a package through the global search
    await page.goto("/explorer");
    await expect(page.getByTestId("graph-canvas")).toBeVisible();
    await expect(page.getByText("24 nodes")).toBeVisible();
    await page.getByRole("combobox", { name: "Find a package" }).fill("lodash");
    await page.getByRole("option", { name: /lodash/ }).click();
    const inspector = page.getByRole("complementary", { name: "Package inspector" });
    await expect(inspector).toBeVisible();
    await expect(inspector.getByText("Transitive dependents").locator("xpath=following-sibling::dd")).toHaveText("4");

    // simulate failure from the inspector
    await inspector.getByRole("button", { name: /Simulate failure/ }).click();
    await expect(page).toHaveURL(/\/simulator$/);
    const results = page.getByRole("complementary", { name: "Simulation results" });
    await expect(results.getByText("Total potentially affected").locator("xpath=following-sibling::dd")).toHaveText("4");
    await expect(results.getByText("Initially failed", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("1");

    // verify affected nodes against an independent oracle (reverse reachability over the API's own edge list)
    const projects = await api<{ id: number }[]>(page, "/api/projects");
    const pid = projects[0].id;
    const graph = await api<{ nodes: { id: string; name: string; kind: string }[]; edges: { source: string; target: string }[] }>(page, `/api/projects/${pid}/graph`);
    const lodash = graph.nodes.find((n) => n.name === "lodash")!.id;
    const rev = new Map<string, string[]>();
    for (const e of graph.edges) rev.set(e.target, [...(rev.get(e.target) ?? []), e.source]);
    const seen = new Set<string>([lodash]);
    const stack = [lodash];
    while (stack.length) for (const s of rev.get(stack.pop()!) ?? []) if (!seen.has(s)) { seen.add(s); stack.push(s); }
    const expected = [...seen].filter((id) => id !== lodash && graph.nodes.find((n) => n.id === id)!.kind === "package").length;
    expect(expected).toBe(4);

    // save, then run a second scenario from the presets
    await page.getByLabel("Scenario name").fill("Lodash outage");
    await page.getByRole("button", { name: /Save scenario/ }).click();
    await expect(page.getByText(/Saved\./)).toBeVisible();
    await page.getByLabel("Scenario", { exact: true }).selectOption({ label: "A3 - express and axios fail together" });
    await expect(page.getByRole("list", { name: "Failed packages" })).toContainText("express@4.17.1");
    await expect(results.getByText("Initially failed", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("2");

    // compare scenarios
    await page.goto("/compare");
    await page.getByRole("checkbox", { name: /Lodash outage/ }).check();
    await page.getByRole("checkbox", { name: /A3 - express and axios/ }).check();
    await page.getByRole("button", { name: "Compare scenarios" }).click();
    const table = page.getByRole("table", { name: "Scenario comparison" });
    await expect(table).toBeVisible();
    await expect(table.getByRole("row", { name: /Affected packages/ })).toContainText("4");
    await expect(table.getByRole("row", { name: /Impact percentage/ })).toContainText("%");

    // export a report
    await page.goto("/reports");
    await page.getByRole("button", { name: /Generate JSON/ }).click();
    const download = page.waitForEvent("download");
    await page.getByRole("link", { name: /Download/ }).first().click();
    const file = await download;
    expect(file.suggestedFilename()).toMatch(/\.json$/);
    const stream = await file.createReadStream();
    const chunks: Buffer[] = [];
    for await (const c of stream) chunks.push(c as Buffer);
    const report = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    expect(report.dependency_summary.total_packages).toBe(23);
    expect(report.simulation_results[0].scenario).toBe("Lodash outage");
  });
});

test.describe("Workflow B: problematic network", () => {
  test("cycles, criticality and recovery", async ({ page }) => {
    await loadSample(page, /Sample C/);

    await page.goto("/cycles");
    const cycles = page.getByRole("list", { name: "Detected cycles" });
    await expect(cycles.getByRole("listitem")).toHaveCount(3);
    await expect(cycles).toContainText("auth-lib@1.0.0 -> session-lib@1.0.0 -> token-lib@1.0.0 -> auth-lib@1.0.0");
    await cycles.getByRole("button").nth(1).click();
    await expect(page.locator("p.mono").first()).toContainText("->");
    await expect(page.getByRole("table", { name: "Suggested edges" })).toBeVisible();

    await page.goto("/criticality");
    const rank = page.getByRole("table", { name: "Criticality ranking" });
    await expect(rank.getByRole("row").nth(1)).toContainText("core-hub");
    await page.getByLabel("Weight: Direct dependents").fill("1");
    await expect(rank.getByRole("row").nth(1)).toBeVisible();

    await page.goto("/recovery");
    await expect(page.getByText(/No package in this project has curated alternatives/)).toBeVisible();
    await page.getByRole("combobox", { name: /Analyse a specific failed package/ }).fill("core-hub");
    await page.getByRole("option", { name: /core-hub/ }).click();
    await expect(page.getByText(/No curated alternatives are recorded for core-hub/)).toBeVisible();
    await expect(page.getByText(/No replacement can be recommended on evidence/)).toBeVisible();
  });
});

test.describe("Workflow C: upload a real manifest", () => {
  test("parse, analyse and simulate", async ({ page }) => {
    await page.goto("/projects/import");
    await page.getByLabel("Choose manifest files").setInputFiles([path.join(fixtures, "package.json"), path.join(fixtures, "package-lock.json")]);
    await page.getByLabel("Project name (optional)").fill("Uploaded e2e app");
    await page.getByRole("button", { name: "Import and analyse" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "Uploaded e2e app" })).toBeVisible();
    const metrics = page.getByLabel("Project metrics");
    await expect(metrics.getByText("Packages", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("5");
    await expect(metrics.getByText("Direct", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("3");
    await expect(metrics.getByText("Transitive", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("2");

    // statistics + cycles + criticality come from the real parsed lockfile
    await page.goto("/cycles");
    await expect(page.getByText("No circular dependencies found")).toBeVisible();
    await page.goto("/criticality");
    const rank = page.getByRole("table", { name: "Criticality ranking" });
    await expect(rank.getByRole("row").nth(1)).toContainText("shared");   // used by alpha, beta and tester, and bridges them to leaf
    await expect(rank.getByRole("row").nth(2)).toContainText("leaf");

    // vulnerability scan honours the offline default of the e2e server and never claims safety
    await page.goto("/vulnerabilities");
    await page.getByRole("button", { name: "Run scan" }).click();
    await expect(page.getByText(/NOT evidence/)).toBeVisible();

    // failure simulation: leaf fails, every package that depends on it is reached
    await page.goto("/simulator");
    await page.getByRole("combobox", { name: "Add a package to fail…" }).fill("leaf");
    await page.getByRole("option", { name: /leaf/ }).click();
    const results = page.getByRole("complementary", { name: "Simulation results" });
    await expect(results.getByText("Total potentially affected").locator("xpath=following-sibling::dd")).toHaveText("4");
    await expect(results.getByText("Impact", { exact: true }).locator("xpath=following-sibling::dd")).toHaveText("80%");
    await expect(results.getByText("Application").locator("xpath=following-sibling::dd")).toContainText("affected");

    // restore
    await page.getByRole("button", { name: "Restore leaf@1.0.1" }).click();
    await expect(page.getByText(/No package failed yet/)).toBeVisible();
  });

  test("rejects unsafe or invalid uploads with helpful messages", async ({ page }) => {
    await page.goto("/projects/import");
    await page.getByLabel("Choose manifest files").setInputFiles({ name: "package.json", mimeType: "application/json", buffer: Buffer.from("{not json") });
    await page.getByRole("button", { name: "Import and analyse" }).click();
    await expect(page.getByRole("alert")).toContainText("invalid JSON");
  });
});

test.describe("Algorithm laboratory and settings", () => {
  test("runs a deterministic benchmark", async ({ page }) => {
    await page.goto("/lab");
    await page.getByLabel("Suite").selectOption("sorting");
    await page.getByRole("checkbox", { name: /Merge sort/ }).check();
    await page.getByRole("checkbox", { name: /Insertion sort/ }).check();
    await page.getByRole("button", { name: "Run benchmark" }).click();
    const table = page.getByRole("table", { name: "Benchmark results" });
    await expect(table).toBeVisible({ timeout: 40_000 });
    await expect(table.getByRole("row")).toHaveCount(1 + 6);        // header + 2 algorithms x 3 default sizes
    await expect(table).toContainText("O(n log n)");
    await expect(table).toContainText("comparisons");
  });

  test("offline mode setting is respected by the vulnerability page", async ({ page }) => {
    await loadSample(page, /Sample A/);
    await page.goto("/settings");
    await page.getByRole("checkbox", { name: /Offline mode/ }).check();
    await page.goto("/vulnerabilities");
    await expect(page.getByText(/Offline mode is on/)).toBeVisible();
  });
});
