# SPDX-License-Identifier: Apache-2.0
"""Read the Gaze default from the production workflow for compatibility checks."""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/reusable_crapload_analysis.yml"
STABLE_RELEASE = re.compile(r"v\d+\.\d+\.\d+")


def extract_version(content: str) -> str:
    """Return the stable Gaze default, rejecting missing or malformed input data.

    Raise ValueError for invalid workflow structures and yaml.YAMLError for
    malformed YAML. BaseLoader preserves GitHub Actions' literal `on` key.
    """
    workflow = yaml.load(content, Loader=yaml.BaseLoader)
    try:
        definition = workflow["on"]["workflow_call"]["inputs"]["gaze-version"]
        version = definition["default"]
        if definition["type"] != "string" or STABLE_RELEASE.fullmatch(version) is None:
            raise ValueError("Gaze default must be a stable release string")
    except (KeyError, TypeError) as error:
        raise ValueError("Missing Gaze workflow input or stable default") from error
    return version


def main() -> int:
    """Print only the selected version, or fail without partial stdout."""
    try:
        version = extract_version(WORKFLOW.read_text())
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"Cannot read production Gaze release: {error}", file=sys.stderr)
        return 1
    print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
