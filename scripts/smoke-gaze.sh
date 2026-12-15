#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Exercise the production Gaze installation and JSON/baseline contracts without
# changing consumer baselines or trusting a pre-existing Gaze binary on PATH.
set -euo pipefail

version="${1:?usage: bash scripts/smoke-gaze.sh <stable-release>}"
if [[ ! "$version" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Gaze smoke check requires a stable release tag" >&2
  exit 1
fi

script_directory=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
directory=$(mktemp -d "${TMPDIR:-/tmp}/gaze-smoke.XXXXXX")
trap 'rm -rf "$directory"' EXIT
mkdir -p "$directory/bin" "$directory/module"

# Keep this install path in sync with the production Install Gaze step.
# A new Gaze module major requires an explicit, reviewed migration.
GOBIN="$directory/bin" GOTOOLCHAIN=auto \
  go install "github.com/unbound-force/gaze/cmd/gaze@${version}"
gaze="$directory/bin/gaze"

cd "$directory/module"
go mod init example.com/gaze-smoke
cat > check.go <<'EOF'
// SPDX-License-Identifier: Apache-2.0
package smoke

func Positive(value int) bool {
	return value > 0
}
EOF
cat > check_test.go <<'EOF'
// SPDX-License-Identifier: Apache-2.0
package smoke

import "testing"

func TestPositive(t *testing.T) {
	for _, value := range []int{-1, 0, 1} {
		if got := Positive(value); got != (value > 0) {
			t.Fatalf("Positive(%d) = %t", value, got)
		}
	}
}
EOF

# Exercise the same consumers as production, not a parallel schema approximation.
# Every output stays inside the disposable fixture, including generated comments.
check_consumption() {
  local json="$1" has_baseline="$2" expected_status="$3" baseline="$4"
  local outputs="${json}.outputs" comment="${json}.md"
  GITHUB_OUTPUT="$outputs" \
    bash "$script_directory/compare-crapload.sh" "$json" "$has_baseline"
  grep -Fx "status=${expected_status}" "$outputs" > /dev/null
  BASELINE="$baseline" GAZE_VERSION="$version" STATUS="$expected_status" \
    GITHUB_SERVER_URL="https://github.com" GITHUB_REPOSITORY="example/gaze-smoke" \
    GITHUB_RUN_ID="0" COMMENT_FILE="$comment" \
    bash "$script_directory/generate-crapload-comment.sh" "$json" report.json
  grep -F '<!-- crapload-analysis-marker -->' "$comment" > /dev/null
  grep -F "CRAP Load Analysis: ${expected_status^^}" "$comment" > /dev/null
  grep -F '| Functions analysed |' "$comment" > /dev/null
}

go test -coverprofile=coverage.out ./...
"$gaze" report --format=json --coverprofile=coverage.out ./... > report.json
jq -e '.crap.summary | type == "object"' report.json > /dev/null
"$gaze" crap --format=json --coverprofile=coverage.out ./... > baseline.json
jq -e '(.summary | type == "object") and (.scores | length > 0)' baseline.json > /dev/null
check_consumption baseline.json false pass missing-baseline.json
"$gaze" crap --format=json --coverprofile=coverage.out \
  --baseline=baseline.json ./... > comparison.json
jq -e '.comparison.passed == true' comparison.json > /dev/null
check_consumption comparison.json true pass baseline.json

# Verify the failure-side schema too, without mutating a real project baseline.
jq '.scores |= map(.crap = 0 | .gaze_crap = 0)' baseline.json > strict-baseline.json
status=0
"$gaze" crap --format=json --coverprofile=coverage.out \
  --baseline=strict-baseline.json ./... > regression.json || status=$?
if [[ "$status" -ne 1 ]]; then
  echo "Expected a baseline regression to exit 1, got $status" >&2
  exit 1
fi
jq -e '.comparison.passed == false' regression.json > /dev/null
check_consumption regression.json true fail strict-baseline.json
echo "Gaze ${version}: report, CRAP, baseline contracts, production outputs and comments passed."
