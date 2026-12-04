"""Validates the CO-META ontology and its individuals:
  1. OWL 2 DL profile of the ontology, of each individuals file and of everything merged.
  2. Consistency and class satisfiability of everything merged, with HermiT.
  3. OWL tests: tests/owl/inconsistent/*.ttl must be inconsistent, tests/owl/consistent/*.ttl
     must be consistent, and for each tests/owl/inferences/<name>.ttl the ASK query <name>.rq
     must be true once the inferred class and property assertions are added.
  4. SHACL: the individuals and every tests/owl/consistent/*.ttl must conform to SHACL/*.ttl,
     and every tests/shacl/invalid/*.ttl must violate them.

Imports of CO-META, of its modules (imports/*.ttl) and of the problems are resolved to the local
files through catalog-v001.xml, so the published versions are never used.

Requirements: Java 11+ and pyshacl (pip install pyshacl). ROBOT is downloaded into .tools/ on the
first run, in the version fixed in scripts/robot.sh. The checks run in parallel, up to JOBS at
once (all the cores by default); the output keeps the order above.

Usage: python scripts/validate.py
"""

import io
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from pyshacl import validate
from rdflib import Graph

ROOT = Path(__file__).resolve().parent.parent
_found = re.search(r'ROBOT_VERSION="(.+)"', (ROOT / "scripts/robot.sh").read_text())
if not _found:
    sys.exit("ROBOT_VERSION not found in scripts/robot.sh")
VERSION = _found.group(1)
JAR = ROOT / f".tools/robot-{VERSION}.jar"
JOBS = int(os.environ.get("JOBS") or os.cpu_count() or 1)


def files(pattern: str) -> list[str]:
    return sorted(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern))


def robot(*args: str | Path) -> tuple[bool, str]:
    """Runs ROBOT with the catalog; returns whether it succeeded and its output."""
    run = subprocess.run(
        ["java", "-jar", str(JAR), "--catalog", "catalog-v001.xml", *map(str, args)],
        cwd=ROOT, capture_output=True, text=True,
    )
    return run.returncode == 0, run.stdout + run.stderr


def ok(label: str) -> list[str]:
    return [f"  OK    {label}"]


def fail(label: str, *details: str) -> list[str]:
    lines = "\n".join(details).splitlines()[:30]
    return [f"  FAIL  {label}", *(f"        {line}" for line in lines)]


# 1-3: one ROBOT run (one JVM) per check, each in its own scratch directory.

def profile(label: str, inputs: list[str]) -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        report = Path(t, "profile.txt")
        done, log = robot("merge", *inputs, "validate-profile", "--profile", "DL", "--output", report)
        return ok(label) if done else fail(label, report.read_text() if report.exists() else "", log)


def consistency(everything: Path) -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        done, log = robot("reason", "--input", everything, "--reasoner", "HermiT",
                          "--equivalent-classes-allowed", "all", "--output", Path(t, "reasoned.ttl"))
        if done:
            return ok("consistent, no unsatisfiable classes")
        return fail("inconsistent or with unsatisfiable classes", log)


def reason(test: str, t: str, *options: str) -> tuple[bool, str]:
    return robot("reason", "--input", test, "--reasoner", "HermiT", *options, "--output", Path(t, "test.ttl"))


def inconsistent(test: str) -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        done, log = reason(test, t)
        if done:
            return fail(f"{test} (expected inconsistent, but it is consistent)")
        if "inconsistent" in log.lower():
            return ok(test)
        return fail(f"{test} (expected inconsistent, but ROBOT failed for another reason)", log)


def consistent(test: str) -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        done, log = reason(test, t)
        return ok(test) if done else fail(f"{test} (expected consistent)", log)


def inferences(test: str) -> list[str]:
    query = test.removesuffix(".ttl") + ".rq"
    with tempfile.TemporaryDirectory() as t:
        done, log = reason(test, t, "--axiom-generators", "ClassAssertion PropertyAssertion", "--include-indirect", "true")
        if done:
            done, log = robot("query", "--input", Path(t, "test.ttl"), "--query", query, Path(t, "ask.txt"))
        if not done:
            return fail(f"{test} (reasoning or query failed)", log)
        if "true" in Path(t, "ask.txt").read_text().splitlines():
            return ok(test)
        return fail(f"{test} (the expected inferences in {query} do not hold)")


# 4: pyshacl in worker processes, each reading the shapes and CO-META once.

shapes: Graph
cometa: Graph


def load(cometa_file: Path) -> None:
    global shapes, cometa
    shapes = Graph()
    for f in files("SHACL/*.ttl"):
        shapes.parse(ROOT / f, format="turtle")
    cometa = Graph().parse(cometa_file, format="turtle")


def shacl(file: str | Path, label: str, conform: bool, violated: str, alone: bool = False) -> list[str]:
    """`violated`: the FAIL message when it must conform and does not; `alone`: the file already
    contains CO-META. A test is checked together with CO-META, as `robot merge` gives it (the
    tests only import CO-META)."""
    data = Graph()
    if not alone:
        data += cometa
    data.parse(ROOT / file, format="turtle")
    try:
        conforms, _, report = validate(data, shacl_graph=shapes)
    except Exception as error:  # a malformed shape
        return fail(f"{label} (pyshacl error)", str(error))
    if conforms == conform:
        return ok(label)
    if conform:
        return fail(violated, str(report))
    return fail(f"{label} (expected a SHACL violation, but it conforms)")


def main() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):  # LF also on Windows
        sys.stdout.reconfigure(newline="\n")
    if not JAR.exists():
        print(f"Downloading ROBOT {VERSION}...", file=sys.stderr)
        JAR.parent.mkdir(exist_ok=True)
        url = f"https://github.com/ontodev/robot/releases/download/v{VERSION}/robot.jar"
        urllib.request.urlretrieve(url, JAR.with_suffix(".part"))
        JAR.with_suffix(".part").replace(JAR)

    individuals = files("individuals/**/*.ttl")
    everything_inputs = [arg for f in ["CO-META.ttl", *individuals] for arg in ("--input", f)]
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(JOBS) as threads:
        everything, alone = Path(t, "all.ttl"), Path(t, "cometa.ttl")
        merges = [threads.submit(robot, "merge", *everything_inputs, "--output", everything),
                  threads.submit(robot, "merge", "--input", "CO-META.ttl", "--output", alone)]
        for merge in merges:
            done, log = merge.result()
            if not done:
                sys.exit(log)

        with ProcessPoolExecutor(JOBS, initializer=load, initargs=(alone,)) as processes:
            sections = {
                "1. OWL 2 DL profile": [
                    threads.submit(profile, f, ["--input", f]) for f in [*files("imports/*.ttl"), "CO-META.ttl", *individuals]
                ] + [threads.submit(profile, "everything merged", everything_inputs)],
                "2. Consistency of everything merged (HermiT)": [threads.submit(consistency, everything)],
                "3. OWL tests": [threads.submit(inconsistent, f) for f in files("tests/owl/inconsistent/*.ttl")]
                + [threads.submit(consistent, f) for f in files("tests/owl/consistent/*.ttl")]
                + [threads.submit(inferences, f) for f in files("tests/owl/inferences/*.ttl")],
                "4. SHACL": [
                    processes.submit(shacl, everything, "individuals conform to SHACL/*.ttl", True,
                                     "individuals violate SHACL/*.ttl", alone=True)
                ] + [processes.submit(shacl, f, f, True, f"{f} (expected to conform to SHACL)")
                     for f in files("tests/owl/consistent/*.ttl")]
                + [processes.submit(shacl, f, f, False, "") for f in files("tests/shacl/invalid/*.ttl")],
            }
            failures = 0
            for heading, checks in sections.items():
                print(heading, flush=True)
                for check in checks:
                    lines = check.result()
                    failures += lines[0].startswith("  FAIL")
                    print("\n".join(lines), flush=True)

    print()
    if failures:
        sys.exit(f"{failures} check(s) failed.")
    print("All checks passed.")


if __name__ == "__main__":
    main()
