"""Package only the public source files, then run the offline checks in isolation."""

from contextlib import contextmanager
from pathlib import Path
from subprocess import run
import sys
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED


ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
FILES = """
README.md ROADMAP.md START.md AGENTS.md .gitignore starter.py verify_release.py
docs/brief.md docs/architecture.md docs/experiments.md docs/decisions.md
field_lens/web/index.html field_lens/web/style.css field_lens/web/app.js
fixtures/silhouettes/manifest.csv
""".split()
MODULES = """
__init__ baseline evaluation masks mask_comparison notebook photo_experiment photo_pilot
photo_readiness point_trial segmentation silhouettes specimens
""".split()
TESTS = """
__init__ test_masks test_mask_comparison test_notebook test_photo_experiment
test_photo_readiness test_segmentation test_silhouettes
""".split()


@contextmanager
def staging():
    # Inherit the workspace ACL. Windows can restrict TemporaryDirectory to another user.
    work = BUILD / ("check-" + uuid4().hex)
    work.mkdir()
    try:
        yield work
    finally:
        # Only the fresh local staging tree is cleaned up.
        for path in sorted(work.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            else:
                path.rmdir()
        work.rmdir()


def verify():
    paths = FILES + [f"field_lens/{m}.py" for m in MODULES] + [f"tests/{t}.py" for t in TESTS]
    paths += [f"fixtures/silhouettes/masks/s{i:02}.txt" for i in range(1, 13)]
    BUILD.mkdir(exist_ok=True)
    with staging() as work:
        bundle = work / "FieldLens.zip"
        clean = work / "check"
        with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as archive:
            for name in sorted(paths):
                path = ROOT / name
                if not path.resolve().is_relative_to(ROOT) or not path.is_file():
                    raise ValueError(f"Missing or external release input: {name}")
                archive.writestr(name, path.read_bytes())
        with ZipFile(bundle) as archive:
            archive.extractall(clean)
        # Ignore PYTHONPATH to prevent the working checkout from masking missing modules.
        for args in (["starter.py"], ["-S", "-m", "unittest", "-q"], ["-m", "unittest", "-q"]):
            run([sys.executable, "-E", "-B", *args], cwd=clean, check=True)
        run([sys.executable, "-E", "-B", "-c",
             "from field_lens.evaluation import evaluate; print(evaluate()[2])"], cwd=clean, check=True)
        bundle.replace(BUILD / bundle.name)
        print(f"Verified {len(paths)} files in build/FieldLens.zip")


if __name__ == "__main__":
    verify()
