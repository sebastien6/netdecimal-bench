"""tools/site/build.py: the index lists what exists, escapes what it prints and copies the chart files."""

import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("site_build", Path(__file__).with_name("build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


def test_index_links_each_runtime_and_copies_the_files(tmp_path: Path) -> None:
    results, site = tmp_path / "results", tmp_path / "site"
    for rel in ("accuracy/net3.1.html", "accuracy/net11.html", "parity/net11.html", "parity/net11.json", "compare/libraries.png"):
        (results / rel).parent.mkdir(parents=True, exist_ok=True)
        (results / rel).write_text("x")
    (results / "notes.txt").write_text("not copied")
    (results / "provenance.json").write_text(json.dumps({"netdecimal": {"describe": "v1.4.0<b>"}, "date": "2026-12-27T10:18Z", "runtimes": ["3.1.32"]}))
    assert build.main(results, site) == 0
    index = (site / "index.html").read_text()
    assert "accuracy/net3.1.html" in index and "parity/net11.html" in index and "perf/net11.html" not in index
    assert index.index(".NET Core 3.1") < index.index(".NET 11")  # oldest first, numerically
    assert "v1.4.0&lt;b&gt;" in index and "<b>" not in index.split("Provenance")[1].split("</table>")[0]
    assert (site / "parity/net11.json").is_file() and (site / "compare/libraries.png").is_file() and not (site / "notes.txt").exists()


def test_index_shows_the_stj_counts(tmp_path: Path) -> None:
    results, site = tmp_path / "results", tmp_path / "site"
    (results / "stj").mkdir(parents=True)
    (results / "stj" / "writer.json").write_text(json.dumps({"cases": 1234567, "reference": "8.0.34", "runtimes": ["3.1.32", "8.0.34"],
                                                            "per_runtime": {"3.1.32": {"differs_from_reference": 99}, "8.0.34": {"differs_from_reference": 0}}}))
    assert build.main(results, site) == 0
    index = (site / "index.html").read_text()
    assert "1,234,567 cases" in index and "<td>99</td>" in index and (site / "stj" / "writer.json").is_file()


def test_a_missing_results_folder_is_an_error(tmp_path: Path) -> None:
    assert build.main(tmp_path / "nope", tmp_path / "site") == 1
