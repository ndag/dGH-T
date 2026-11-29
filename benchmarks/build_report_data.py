"""Build compact experiment reports and the static GitHub Pages demo.

The Pages build is intentionally data-only: it reads the archived benchmark
artifacts, extracts the established standalone report shell, and writes a
deterministic static site.  It never recomputes a tree distance.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, NamedTuple


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RESULTS_ROOT = REPOSITORY_ROOT / "benchmarks" / "results"
ARCHIVED_REPORT = (
    RESULTS_ROOT
    / "experiment_02_pronounced_pendants_seed_20260829"
    / "interactive_report.html"
)


class Experiment(NamedTuple):
    slug: str
    title: str
    eyebrow: str
    directory: str
    description: str


EXPERIMENTS = (
    Experiment(
        "short-pendants",
        "Short pendant perturbations",
        "Experiment 01 · local stability",
        "pendant_clusters_seed_20260829",
        "A deliberately easy stability regime: one to three short additions leave the ten core families sharply separated.",
    ),
    Experiment(
        "pronounced-pendants",
        "Pronounced pendant perturbations",
        "Experiment 02 · stress test",
        "experiment_02_pronounced_pendants_seed_20260829",
        "A stronger perturbation regime with three to six longer additions. Recovery remains exact while the within-family clouds spread.",
    ),
)


PUBLIC_ARTIFACTS = (
    "SUMMARY.md",
    "dataset.json",
    "distances_exact.csv",
    "distances_float.csv",
    "eigenvalues.json",
    "embedding.csv",
    "linkage.csv",
    "metrics.json",
    "overview.png",
    "visualization.json",
    "interactive_report.html",
)


def _number(value: str) -> float:
    return float(Fraction(value))


def _edges(tree: Dict[str, object], *, core_maximum: int, mark_pendants: bool) -> List[List[object]]:
    raw_edges = tree["edges"]
    degree: Dict[int, int] = {}
    for u, v, _ in raw_edges:
        degree[int(u)] = degree.get(int(u), 0) + 1
        degree[int(v)] = degree.get(int(v), 0) + 1

    rows: List[List[object]] = []
    for u, v, length in raw_edges:
        is_pendant = mark_pendants and (
            (int(u) > core_maximum and degree[int(u)] == 1)
            or (int(v) > core_maximum and degree[int(v)] == 1)
        )
        rows.append([int(u), int(v), round(_number(str(length)), 6), int(is_pendant)])
    return rows


def report_payload(result_directory: Path) -> Dict[str, object]:
    dataset = json.loads((result_directory / "dataset.json").read_text(encoding="utf-8"))
    visual = json.loads((result_directory / "visualization.json").read_text(encoding="utf-8"))

    core_maximums = {
        int(row["family"]): max(int(vertex) for vertex in row["tree"]["vertices"])
        for row in dataset["cores"]
    }
    cores = [
        {
            "id": "F{:02d}".format(int(row["family"])),
            "e": _edges(
                row["tree"],
                core_maximum=core_maximums[int(row["family"])],
                mark_pendants=False,
            ),
        }
        for row in dataset["cores"]
    ]

    variants: Dict[str, List[Dict[str, object]]] = {}
    for row in dataset["variants"]:
        family = int(row["family"])
        variants.setdefault(str(family), []).append(
            {
                "id": row["tree_id"],
                "p": int(row["pendant_count"]),
                "e": _edges(
                    row["tree"],
                    core_maximum=core_maximums[family],
                    mark_pendants=True,
                ),
            }
        )

    points = [
        {
            "id": row["id"],
            "f": int(row["family"]),
            "v": int(row["variant"]),
            "p": int(row["pendants"]),
            "x": round(float(row["x"]), 6),
            "y": round(float(row["y"]), 6),
            "c": int(row["cluster"]),
        }
        for row in visual["points"]
    ]
    linkage = [
        [int(row["left"]), int(row["right"]), round(float(row["distance"]), 6), int(row["count"])]
        for row in visual["linkage"]
    ]
    return {
        "metrics": visual["metrics"],
        "cores": cores,
        "variants": variants,
        "points": points,
        "linkage": linkage,
    }


def _experiment_details(experiment: Experiment, result_directory: Path) -> Dict[str, object]:
    dataset = json.loads((result_directory / "dataset.json").read_text(encoding="utf-8"))
    metrics = json.loads((result_directory / "metrics.json").read_text(encoding="utf-8"))
    config = dataset["config"]
    pendant_counts = [int(row["pendant_count"]) for row in dataset["variants"]]
    return {
        "slug": experiment.slug,
        "title": experiment.title,
        "eyebrow": experiment.eyebrow,
        "description": experiment.description,
        "source_directory": experiment.directory,
        "tree_count": int(metrics["tree_count"]),
        "pair_count": int(metrics["pair_count"]),
        "family_count": int(metrics["family_count"]),
        "variants_per_family": int(metrics["variants_per_family"]),
        "pendant_count_min": min(pendant_counts),
        "pendant_count_max": max(pendant_counts),
        "pendant_min": str(config["pendant_min"]),
        "pendant_max": str(config["pendant_max"]),
        "one_nearest_neighbor_accuracy": float(metrics["one_nearest_neighbor_accuracy"]),
        "adjusted_rand_index": float(metrics["adjusted_rand_index"]),
        "max_distance_to_own_core": float(metrics["max_distance_to_own_core"]),
        "strict_pairwise_gap": float(metrics["strict_pairwise_gap"]),
        "mean_silhouette": float(metrics["mean_silhouette"]),
        "top_2_positive_share": float(metrics["top_2_positive_share"]),
    }


def _substitute_once(pattern: str, replacement: str, text: str, label: str) -> str:
    rendered, count = re.subn(pattern, lambda _: replacement, text, flags=re.DOTALL)
    if count != 1:
        raise ValueError("archived report must contain exactly one {}".format(label))
    return rendered


def _report_navigation(current_slug: str) -> str:
    links = []
    for experiment in EXPERIMENTS:
        current = ' aria-current="page"' if experiment.slug == current_slug else ""
        links.append(
            '<a href="../{}/"{}>{}</a>'.format(
                experiment.slug,
                current,
                html.escape(experiment.title),
            )
        )
    return """<header class="site-bar">
  <a class="site-brand" href="../../" aria-label="dGH–T companion home">
    <span>dGH–T</span><small>experiment companion</small>
  </a>
  <nav aria-label="Experiment switcher">{}</nav>
</header>""".format("".join(links))


def _report_css() -> str:
    return """<style>
  body {
    max-width: 1440px;
    margin: 0 auto;
    padding: 0 28px 56px;
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }
  .site-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    margin-bottom: 38px;
    padding: 18px 0;
    border-bottom: 1px solid var(--border);
  }
  .site-brand {
    display: flex;
    align-items: baseline;
    gap: 10px;
    color: var(--foreground);
    text-decoration: none;
  }
  .site-brand span { font-size: 18px; font-weight: 720; letter-spacing: -0.02em; }
  .site-brand small { color: var(--muted-foreground); font-size: 12px; }
  .site-bar nav { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 7px; }
  .site-bar nav a {
    padding: 7px 11px;
    border: 1px solid transparent;
    border-radius: 999px;
    color: var(--muted-foreground);
    font-size: 12px;
    text-decoration: none;
  }
  .site-bar nav a:hover { color: var(--foreground); border-color: var(--border); }
  .site-bar nav a[aria-current="page"] {
    color: var(--primary-foreground);
    background: var(--primary);
  }
  #pendant-experiment > h1 { font-size: clamp(28px, 4vw, 48px); letter-spacing: -0.035em; }
  #pendant-experiment .ppe-subtitle { font-size: 14px; }
  .ppe-context {
    max-width: 820px;
    margin: 10px 0 0;
    color: var(--muted-foreground);
    font-size: 13px;
  }
  .ppe-downloads {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 16px;
    margin-top: 12px;
    font-size: 12px;
  }
  .ppe-downloads a { color: var(--foreground); text-underline-offset: 3px; }
  #pendant-experiment .card { background: color-mix(in srgb, var(--card) 84%, transparent); }
  @media (max-width: 680px) {
    body { padding: 0 14px 38px; }
    .site-bar { align-items: flex-start; flex-direction: column; margin-bottom: 28px; }
    .site-bar nav { justify-content: flex-start; }
    .site-brand small { display: none; }
  }
</style>"""


def render_report(
    template: str,
    experiment: Experiment,
    result_directory: Path,
) -> str:
    details = _experiment_details(experiment, result_directory)
    payload = json.dumps(report_payload(result_directory), separators=(",", ":"))
    subtitle = (
        "{tree_count} exact rational trees | {family_count} fixed cores | "
        "{variants_per_family} variants per core | {pendant_count_min}-{pendant_count_max} "
        "pendants of length {pendant_min}-{pendant_max}"
    ).format(**details)
    context = (
        "A controlled synthetic benchmark using the same ten fixed cores as the companion run. "
        + experiment.description
    )

    rendered = template.replace("pronounced-pendant-experiment", "pendant-experiment")
    rendered = rendered.replace(
        "<title>Pronounced pendant experiment</title>",
        "<title>{} · dGH–T companion</title>".format(html.escape(experiment.title)),
    )
    rendered = rendered.replace(
        "<h1>Pronounced pendant experiment</h1>",
        "<h1>{}</h1>".format(html.escape(experiment.title)),
    )
    rendered = rendered.replace(
        '<div class="ppe-subtitle text-muted"></div>',
        '<div class="ppe-subtitle text-muted"></div>\n'
        '  <p class="ppe-context">{}</p>\n'
        '  <div class="ppe-downloads" aria-label="Experiment downloads">\n'
        '    <a href="../../data/{}/SUMMARY.md">Methods summary</a>\n'
        '    <a href="../../data/{}/dataset.json">Dataset JSON</a>\n'
        '    <a href="../../data/{}/distances_exact.csv">Exact distance matrix</a>\n'
        '    <a href="../../data/{}/metrics.json">Metrics JSON</a>\n'
        "  </div>".format(
            html.escape(context),
            experiment.slug,
            experiment.slug,
            experiment.slug,
            experiment.slug,
        ),
    )
    rendered = rendered.replace("<body>", "<body>\n" + _report_navigation(experiment.slug), 1)
    rendered = rendered.replace(
        '<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>',
        _report_css()
        + '\n<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>',
        1,
    )
    rendered = _substitute_once(
        r"  const data = \{.*?\};\n  const metrics = data\.metrics;",
        "  const data = {};\n  const metrics = data.metrics;".format(payload),
        rendered,
        "embedded report payload",
    )
    rendered = _substitute_once(
        r'  root\.querySelector\("\.ppe-subtitle"\)\.textContent = .*?;',
        '  root.querySelector(".ppe-subtitle").textContent = {};'.format(
            json.dumps(subtitle)
        ),
        rendered,
        "subtitle assignment",
    )
    rendered = _substitute_once(
        r"  const statRows = \[\n.*?\n  \];",
        """  const statRows = [
    ["Direct-distance recovery", `${(metrics.one_nearest_neighbor_accuracy * 100).toFixed(0)}%`, `1-NN | SLHC ARI ${metrics.adjusted_rand_index.toFixed(3)}`],
    ["Perturbation radius", metrics.max_distance_to_own_core.toFixed(3), `strict pairwise gap ${metrics.strict_pairwise_gap.toFixed(3)}`],
    ["2-D cMDS fidelity", `${(metrics.top_2_positive_share * 100).toFixed(1)}%`, `silhouette ${metrics.mean_silhouette.toFixed(3)}`]
  ];""",
        rendered,
        "summary statistic rows",
    )
    rendered = rendered.replace(
        '  const familyId = family => `F${String(family).padStart(2, "0")}`;',
        '  const familyId = family => `F${String(family).padStart(2, "0")}`;\n'
        '  const pendantLabel = count => `${count} pendant${count === 1 ? "" : "s"}`;',
        1,
    )
    rendered = rendered.replace(
        '${point.p} pendants | cluster ${point.c}',
        '${pendantLabel(point.p)} | cluster ${point.c}',
        1,
    )
    rendered = rendered.replace(
        '${leaf.data.point.p} pendants',
        '${pendantLabel(leaf.data.point.p)}',
        1,
    )
    rendered = rendered.replace(
        '${record.id} | ${record.p} pendants',
        '${record.id} | ${pendantLabel(record.p)}',
        1,
    )
    return rendered


def _landing_card(details: Dict[str, object]) -> str:
    recovery = float(details["one_nearest_neighbor_accuracy"]) * 100
    return """<article class="experiment-card">
  <div class="card-topline"><span>{eyebrow}</span><span>{pendant_count_min}–{pendant_count_max} pendants</span></div>
  <h2>{title}</h2>
  <p>{description}</p>
  <dl>
    <div><dt>1-NN / SLHC ARI</dt><dd>{recovery:.0f}% / {adjusted_rand_index:.3f}</dd></div>
    <div><dt>Perturbation radius</dt><dd>{max_distance_to_own_core:.3f}</dd></div>
    <div><dt>Strict pairwise gap</dt><dd>{strict_pairwise_gap:.3f}</dd></div>
    <div><dt>Full-matrix silhouette</dt><dd>{mean_silhouette:.3f}</dd></div>
  </dl>
  <div class="actions">
    <a class="primary" href="experiments/{slug}/">Open interactive report <span aria-hidden="true">→</span></a>
    <a href="data/{slug}/distances_exact.csv">Exact matrix</a>
    <a href="data/{slug}/dataset.json">Dataset</a>
  </div>
</article>""".format(
        **{key: html.escape(str(value)) if key in {"eyebrow", "title", "description", "slug"} else value for key, value in details.items()},
        recovery=recovery,
    )


def landing_html(experiment_details: List[Dict[str, object]]) -> str:
    cards = "\n".join(_landing_card(details) for details in experiment_details)
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Explore the arboreal Gromov–Hausdorff distance with exact finite-tree experiments.">
  <title>The Arboreal Gromov–Hausdorff Distance · Interactive demo</title>
  <style>
    :root {{ color-scheme: light dark; --ink:#132119; --muted:#5d6a62; --paper:#f7f7f2; --panel:#fffef9; --line:#cfd5cd; --accent:#145f43; --accent-2:#d8eee3; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; background:var(--paper); color:var(--ink); font:15px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }}
    a {{ color:inherit; }}
    .shell {{ width:min(1180px,calc(100% - 40px)); margin:0 auto; }}
    header {{ display:flex; justify-content:space-between; align-items:center; padding:22px 0; border-bottom:1px solid var(--line); }}
    .brand {{ font-weight:780; letter-spacing:-.025em; text-decoration:none; }}
    header span {{ color:var(--muted); font-size:12px; }}
    .hero {{ display:grid; grid-template-columns:minmax(0,1.25fr) minmax(260px,.75fr); gap:64px; padding:86px 0 70px; }}
    h1 {{ max-width:800px; margin:0; font-size:clamp(34px,6vw,70px); font-weight:650; letter-spacing:-.05em; line-height:1.02; overflow-wrap:anywhere; }}
    .lede {{ max-width:690px; margin:25px 0 0; color:var(--muted); font-size:18px; }}
    .fact-panel {{ align-self:end; padding:24px; border:1px solid var(--line); border-radius:18px; background:var(--panel); box-shadow:0 16px 50px rgba(20,45,31,.07); }}
    .fact-panel strong {{ display:block; font-size:32px; letter-spacing:-.035em; }}
    .fact-panel p {{ margin:3px 0 17px; color:var(--muted); font-size:13px; }}
    .fact-panel p:last-child {{ margin-bottom:0; }}
    .section-head {{ display:flex; justify-content:space-between; align-items:end; gap:24px; margin-bottom:18px; }}
    .section-head h2 {{ margin:0; font-size:27px; letter-spacing:-.025em; }}
    .section-head p {{ max-width:540px; margin:0; color:var(--muted); font-size:13px; }}
    .exemplars {{ margin-bottom:44px; }}
    .exemplars figure {{ margin:0; }}
    .exemplars img {{ display:block; width:100%; height:auto; border:1px solid var(--line); border-radius:12px; }}
    .exemplars figcaption {{ margin-top:8px; color:var(--muted); font-size:13px; }}
    .experiments {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px; }}
    .experiment-card {{ display:flex; flex-direction:column; min-height:460px; padding:28px; border:1px solid var(--line); border-radius:20px; background:var(--panel); }}
    .card-topline {{ display:flex; justify-content:space-between; gap:14px; color:var(--accent); font-size:11px; font-weight:720; letter-spacing:.08em; text-transform:uppercase; }}
    .experiment-card h2 {{ margin:24px 0 8px; font-size:29px; line-height:1.12; letter-spacing:-.035em; }}
    .experiment-card > p {{ min-height:70px; margin:0 0 24px; color:var(--muted); }}
    dl {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1px; margin:0; overflow:hidden; border:1px solid var(--line); border-radius:12px; background:var(--line); }}
    dl div {{ padding:15px; background:var(--panel); }}
    dt {{ color:var(--muted); font-size:11px; }}
    dd {{ margin:3px 0 0; font-variant-numeric:tabular-nums; font-size:18px; }}
    .actions {{ display:flex; flex-wrap:wrap; align-items:center; gap:10px 18px; margin-top:auto; padding-top:28px; }}
    .actions a {{ font-size:12px; text-underline-offset:3px; }}
    .actions .primary {{ padding:10px 14px; border-radius:9px; background:var(--accent); color:white; font-size:13px; font-weight:680; text-decoration:none; }}
    .method {{ display:grid; grid-template-columns:1fr 2fr; gap:38px; margin:68px 0 72px; padding:30px 0; border-top:1px solid var(--line); border-bottom:1px solid var(--line); }}
    .method h2 {{ margin:0; font-size:20px; }}
    .method p {{ margin:0; color:var(--muted); }}
    footer {{ display:flex; justify-content:space-between; gap:18px; padding-bottom:42px; color:var(--muted); font-size:11px; }}
    @media (prefers-color-scheme:dark) {{ :root {{ --ink:#eff5f0; --muted:#abb6ae; --paper:#111713; --panel:#172019; --line:#354038; --accent:#73d5a8; --accent-2:#203a2c; }} .fact-panel {{ box-shadow:none; }} }}
    @media (max-width:760px) {{ .shell {{ width:min(100% - 26px,1180px); }} .hero {{ grid-template-columns:1fr; gap:34px; padding:58px 0; }} .experiments {{ grid-template-columns:1fr; }} .section-head,.method,footer {{ display:block; }} .section-head p,.method p {{ margin-top:10px; }} footer span {{ display:block; margin-top:6px; }} }}
  </style>
</head>
<body>
  <div class="shell">
    <header><a class="brand" href="./">dGH–T</a><span>Exact tree-distance experiments · publication companion</span></header>
    <main>
      <section class="hero">
        <div>
          <h1>The Arboreal Gromov–Hausdorff Distance</h1>
          <p class="lede">Two reproducible finite experiments explore whether exact dGH–T distances preserve ten generating tree families as added pendants become longer and more numerous.</p>
        </div>
        <aside class="fact-panel" aria-label="Benchmark at a glance">
          <strong>2 × 100</strong><p>exact rational metric trees</p>
          <strong>9,900</strong><p>within-run pairwise distances across both experiments</p>
          <strong>10</strong><p>fixed generating cores shared by both runs</p>
        </aside>
      </section>
      <section class="exemplars" aria-labelledby="exemplars-heading">
        <div class="section-head">
          <h2 id="exemplars-heading">Exemplar trees</h2>
          <p>One pronounced-pendant variant from each family, F01–F10.</p>
        </div>
        <figure>
          <a href="assets/tree-exemplars.png" aria-label="View the full-size exemplar gallery">
            <img src="assets/tree-exemplars.png" width="2620" height="1088" alt="Exemplar trees F01-V04 through F10-V04, each with six added pendant edges highlighted" decoding="async">
          </a>
          <figcaption>Dark edges trace the generating core. Orange edges are added pendants. Layouts are schematic.</figcaption>
        </figure>
      </section>
      <section aria-labelledby="experiments-heading">
        <div class="section-head">
          <h2 id="experiments-heading">Choose an experiment</h2>
          <p>Each report includes the cMDS embedding, the full single-linkage hierarchy, all ten cores (F01–F10), and the ten variants generated from every core.</p>
        </div>
        <div class="experiments">{cards}</div>
      </section>
      <section class="method">
        <h2>Reading the evidence</h2>
        <p>Distances and reported recovery metrics are exact or derived from the archived exact matrices; cMDS is a two-dimensional diagnostic, not the clustering input. These are controlled synthetic benchmarks, not a general guarantee for arbitrary trees. Downloadable datasets, matrices, summaries, and metric files accompany both reports.</p>
      </section>
    </main>
    <footer><span>Built from the archived benchmark artifacts.</span><a href="https://github.com/ndag/dGH-T">Source on GitHub</a></footer>
  </div>
</body>
</html>
""".format(cards=cards)


def build_site(output_directory: Path, archive_template: Path) -> None:
    archive_template = archive_template.resolve()
    if not archive_template.is_file():
        raise FileNotFoundError("archived report template not found: {}".format(archive_template))
    try:
        template_name = archive_template.relative_to(REPOSITORY_ROOT).as_posix()
    except ValueError:
        template_name = archive_template.name
    output_directory.mkdir(parents=True, exist_ok=True)
    (output_directory / ".nojekyll").write_text("", encoding="utf-8")
    asset_directory = output_directory / "assets"
    asset_directory.mkdir(exist_ok=True)
    shutil.copyfile(
        REPOSITORY_ROOT / "docs" / "assets" / "tree-exemplars.png",
        asset_directory / "tree-exemplars.png",
    )
    template = archive_template.read_text(encoding="utf-8")
    details_rows: List[Dict[str, object]] = []
    manifest_experiments = []

    for experiment in EXPERIMENTS:
        result_directory = RESULTS_ROOT / experiment.directory
        if not result_directory.is_dir():
            raise FileNotFoundError("experiment directory not found: {}".format(result_directory))
        details = _experiment_details(experiment, result_directory)
        details_rows.append(details)

        report_directory = output_directory / "experiments" / experiment.slug
        report_directory.mkdir(parents=True, exist_ok=True)
        (report_directory / "index.html").write_text(
            render_report(template, experiment, result_directory),
            encoding="utf-8",
        )

        data_directory = output_directory / "data" / experiment.slug
        data_directory.mkdir(parents=True, exist_ok=True)
        copied_artifacts = []
        for filename in PUBLIC_ARTIFACTS:
            source = result_directory / filename
            if source.is_file():
                shutil.copy2(source, data_directory / filename)
                copied_artifacts.append(filename)
        manifest_experiments.append(
            {
                "slug": experiment.slug,
                "source": "benchmarks/results/{}".format(experiment.directory),
                "report": "experiments/{}/index.html".format(experiment.slug),
                "artifacts": copied_artifacts,
            }
        )

    (output_directory / "index.html").write_text(
        landing_html(details_rows),
        encoding="utf-8",
    )
    (output_directory / "build-manifest.json").write_text(
        json.dumps(
            {
                "generator": "benchmarks/build_report_data.py",
                "archive_template": template_name,
                "experiments": manifest_experiments,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output_directory / "README.md").write_text(
        "# Generated GitHub Pages site\n\n"
        "Rebuild from the repository root with:\n\n"
        "```console\n"
        "python3 benchmarks/build_report_data.py --build-site _site\n"
        "```\n\n"
        "The builder uses the archived benchmark artifacts.\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_directory", nargs="?", type=Path)
    parser.add_argument("fragment", nargs="?", type=Path)
    parser.add_argument(
        "--build-site",
        metavar="DIRECTORY",
        type=Path,
        help="write the two-experiment static site to DIRECTORY",
    )
    parser.add_argument(
        "--archive-template",
        type=Path,
        default=ARCHIVED_REPORT,
        help="archived standalone HTML used as the interactive report shell",
    )
    arguments = parser.parse_args()

    if arguments.build_site is not None:
        if arguments.result_directory is not None or arguments.fragment is not None:
            parser.error("positional arguments cannot be combined with --build-site")
        build_site(arguments.build_site, arguments.archive_template)
        return

    if arguments.result_directory is None or arguments.fragment is None:
        parser.error("result_directory and fragment are required unless --build-site is used")

    text = arguments.fragment.read_text(encoding="utf-8")
    marker = "__REPORT_DATA__"
    if text.count(marker) != 1:
        raise SystemExit("fragment must contain exactly one {} marker".format(marker))
    payload = json.dumps(report_payload(arguments.result_directory), separators=(",", ":"))
    arguments.fragment.write_text(text.replace(marker, payload), encoding="utf-8")


if __name__ == "__main__":
    main()
