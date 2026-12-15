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

go test -coverprofile=coverage.out ./...
"$gaze" report --format=json --coverprofile=coverage.out ./... > report.json
jq -e '.crap.summary | type == "object"' report.json > /dev/null
"$gaze" crap --format=json --coverprofile=coverage.out ./... > baseline.json
jq -e '(.summary | type == "object") and (.scores | length > 0)' baseline.json > /dev/null
"$gaze" crap --format=json --coverprofile=coverage.out \
  --baseline=baseline.json ./... > comparison.json
jq -e '.comparison.passed == true' comparison.json > /dev/null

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
echo "Gaze ${version}: report, CRAP, and passing/failing baseline contracts passed."
