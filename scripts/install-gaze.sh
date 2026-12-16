#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Share the reviewed module-major policy between production and smoke checks.
set -euo pipefail

version="${1:-}"
if [[ "$#" -ne 1 || ! "$version" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Gaze installation requires one stable release tag (vMAJOR.MINOR.PATCH)" >&2
  exit 1
fi

module="github.com/unbound-force/gaze"
case "$version" in
  v1.*) ;;
  v2.*) module+="/v2" ;;
  *)
    echo "Unsupported Gaze major: review installation and compatibility before adding support" >&2
    exit 1
    ;;
esac

GOTOOLCHAIN=auto go install "${module}/cmd/gaze@${version}"
