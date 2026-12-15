#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Consume Gaze CRAP JSON using the production workflow's guards and outputs.
# Usage: bash compare-crapload.sh <crap-json> <has-baseline:true|false>
# Requires GITHUB_OUTPUT. A valid regression emits status=fail, not a shell error.
set -euo pipefail

CRAP_JSON="${1:?CRAP JSON path must be provided}"
HAS_BASELINE="${2:?Baseline presence must be provided}"
: "${GITHUB_OUTPUT:?GITHUB_OUTPUT must be set}"
if [[ "$HAS_BASELINE" != "true" && "$HAS_BASELINE" != "false" ]]; then
  echo "Baseline presence must be true or false" >&2
  exit 1
fi

# Guard: if gaze produced invalid JSON (e.g. unsupported
# flag), fail fast with a clear message instead of silently
# cascading to a false "fail" status downstream.
if ! jq -e '.summary' "$CRAP_JSON" >/dev/null 2>&1; then
  echo "::error::gaze crap produced invalid or empty JSON output."
  echo "::error::This usually means the installed gaze version" \
    "does not support a flag used by this workflow (e.g. --baseline)." \
    "Upgrade gaze or pin gaze-version to a compatible release."
  exit 1
fi

# Extract outputs from gaze crap JSON.
CRAPLOAD=$(jq -r '.summary.crapload // 0' "$CRAP_JSON")
GAZE_CRAPLOAD=$(jq -r '.summary.gaze_crapload // 0' "$CRAP_JSON")

if [ "$HAS_BASELINE" = "true" ]; then
  # Validate the type separately: jq's // replaces false,
  # while jq -e on the value would reject a valid false.
  if ! jq -e '.comparison.passed | type == "boolean"' "$CRAP_JSON" >/dev/null 2>&1; then
    echo "::error::gaze crap baseline comparison must include a boolean comparison.passed."
    exit 1
  fi
  PASSED=$(jq -r '.comparison.passed' "$CRAP_JSON")
  REGRESSIONS=$(jq -r '.comparison.regressions // 0' "$CRAP_JSON")
  IMPROVEMENTS=$(jq -r '.comparison.improvements // 0' "$CRAP_JSON")
  if [ "$PASSED" = "true" ]; then
    STATUS="pass"
  else
    STATUS="fail"
  fi
else
  REGRESSIONS=0
  IMPROVEMENTS=0
  STATUS="pass"
fi

{
  echo "status=${STATUS}"
  echo "crapload_count=${CRAPLOAD}"
  echo "gaze_crapload_count=${GAZE_CRAPLOAD}"
  echo "regressions_count=${REGRESSIONS}"
  echo "improvements_count=${IMPROVEMENTS}"
} >> "$GITHUB_OUTPUT"
