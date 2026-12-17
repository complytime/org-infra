#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Assemble canonical Ampel policy domains into fresh, namespaced staging."""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PACK_DOMAINS = {
    "branch-protection": ("branch-protection",),
    "security-hygiene": ("security-hygiene",),
    "repository-security": ("branch-protection", "security-hygiene"),
}
POLICY_ID_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# New identities remain opt-in and fail closed until native coverage is verified.
RELEASE_READY_PACKS = frozenset({"branch-protection"})
SHARED_PATHS = frozenset(
    {
        "Makefile",
        "requirements.txt",
        "pytest.ini",
        "ruff.toml",
        ".yamllint.yml",
        "scripts/assemble-ampel-complypack.py",
        "tests/conftest.py",
        ".github/workflows/ci_publish_complypack.yml",
        ".github/workflows/reusable_publish_complypack.yml",
        ".github/workflows/reusable_publish_ampel_pack.yml",
        ".github/workflows/ci_test_ampel.yml",
        ".github/workflows/reusable_compliance.yml",
    }
)
SHARED_PREFIXES = ("tests/test_ampel", "tests/fixtures/ampel-security-hygiene/")


def metadata(selection: str) -> dict[str, Any]:
    """Return authoritative source/artifact identities; reject unknown selections."""
    if selection not in PACK_DOMAINS:
        raise ValueError(f"unknown Ampel pack: {selection}")
    return {
        "ampel_pack": selection,
        "domains": list(PACK_DOMAINS[selection]),
        "complypack_id": f"io.complytime.ampel-{selection}",
        "image_name": f"complytime/complypack-ampel-{selection}",
        "evaluator_id": "ampel",
        "release_ready": selection in RELEASE_READY_PACKS,
    }


def publication_matrix(selection: str, changed_paths: list[str] | None = None) -> dict[str, Any]:
    """Select affected standalone packs plus their union, or an explicit manual choice."""
    if selection not in (*PACK_DOMAINS, "all"):
        raise ValueError(f"unknown Ampel pack: {selection}")
    if changed_paths is None:
        selected = set(PACK_DOMAINS) if selection == "all" else {selection}
    elif any(
        path in SHARED_PATHS
        or path.startswith(SHARED_PREFIXES)
        or path == "tests/test_lint_policies.py"
        for path in changed_paths
    ):
        selected = set(PACK_DOMAINS)
    else:
        selected = set()
        for domain in ("branch-protection", "security-hygiene"):
            if any(path.startswith(f"compliance/ampel/{domain}/") for path in changed_paths):
                selected.update((domain, "repository-security"))
    return {"include": [metadata(pack) for pack in PACK_DOMAINS if pack in selected]}


def require_release_ready(selection: str) -> None:
    """Prevent publishing fixture-only hygiene content, even if JSON files are added."""
    if not metadata(selection)["release_ready"]:
        raise ValueError(
            f"{selection} release blocked: native evidence contracts and the "
            "host/provider missing-evidence gate are not validated"
        )


def policy_sources(root: Path, selection: str) -> list[tuple[Path, Path]]:
    """Validate non-empty domains and unique policy identities without copying."""
    sources = []
    identities: dict[str, Path] = {}
    for domain in metadata(selection)["domains"]:
        directory = root / "compliance/ampel" / domain
        source_chain = (directory, root / "compliance/ampel", root / "compliance", root)
        if any(path.is_symlink() for path in source_chain) or not directory.is_dir():
            raise ValueError(f"missing or symlinked canonical domain: {directory}")
        files = sorted(directory.glob("*.json"))
        if not files:
            raise ValueError(f"no released policies in canonical domain: {directory}")
        for source in files:
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"policy must be a regular, non-symlink file: {source}")
            try:
                policy = json.loads(source.read_text(encoding="utf-8"))
                identity = policy["id"]
                if not isinstance(identity, str) or not POLICY_ID_PATTERN.fullmatch(identity):
                    raise ValueError("expected a semantic policy ID")
                if not policy["tenets"] or not policy["when"]["expression"]:
                    raise ValueError("policy requires tenets and when guard")
            except (OSError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"invalid policy {source}: {error}") from error
            if identity in identities:
                raise ValueError(
                    f"duplicate policy ID {identity!r}: {identities[identity]} and {source}"
                )
            identities[identity] = source
            sources.append((source, Path(domain) / source.name))
    return sources


def validate_destination(root: Path, output: Path) -> Path:
    """Reject reused, symlinked, or canonical-source destinations without deleting."""
    absolute = output.absolute()
    if any(part.is_symlink() for part in (absolute, *absolute.parents)):
        raise ValueError(f"staging path must not contain symlinks: {output}")
    resolved = absolute.resolve()
    canonical = (root / "compliance/ampel").resolve()
    if resolved == canonical or canonical in resolved.parents or resolved in canonical.parents:
        raise ValueError("staging must not overlap canonical policy roots")
    if resolved.exists():
        raise ValueError(f"staging directory already exists; refusing reuse: {output}")
    if not resolved.parent.is_dir():
        raise ValueError(f"staging parent must already exist: {resolved.parent}")
    return resolved


def assemble(root: Path, selection: str, output: Path) -> dict[str, Any]:
    """Copy validated policies byte-for-byte to a new directory; never reuse output."""
    sources = policy_sources(root, selection)
    destination = validate_destination(root, output)
    destination.mkdir(mode=0o700)
    for source, relative in sources:
        target = destination / relative
        target.parent.mkdir(exist_ok=True)
        # Exclusive creation avoids accidentally replacing a staging file.
        with source.open("rb") as reader, target.open("xb") as writer:
            shutil.copyfileobj(reader, writer)
    return {
        **metadata(selection),
        "content_path": str(destination),
        "policies": [str(relative) for _, relative in sources],
    }


def main() -> int:
    """Print JSON metadata or assemble a selected pack, returning nonzero on errors."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", choices=(*PACK_DOMAINS, "all"), required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--metadata", action="store_true")
    mode.add_argument("--matrix", action="store_true")
    mode.add_argument("--output", type=Path)
    parser.add_argument("--changed-files", type=Path)
    parser.add_argument("--require-release-ready", action="store_true")
    args = parser.parse_args()
    try:
        if args.require_release_ready:
            require_release_ready(args.pack)
        if args.matrix:
            paths = args.changed_files.read_text().splitlines() if args.changed_files else None
            result = publication_matrix(args.pack, paths)
        elif args.changed_files:
            raise ValueError("--changed-files requires --matrix")
        else:
            result = (
                metadata(args.pack) if args.metadata else assemble(ROOT, args.pack, args.output)
            )
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError) as error:
        print(f"Ampel assembly failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
