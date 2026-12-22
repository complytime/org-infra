// SPDX-License-Identifier: Apache-2.0

// Characterize the real production-pinned provider without collection or credentials.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"time"

	"github.com/complytime/complyctl/pkg/provider"
	"github.com/complytime/complytime-providers/cmd/ampel-provider/results"
)

func main() {
	if len(os.Args) != 3 {
		fmt.Fprintln(os.Stderr, "expected an Ampel attestation path and synthetic target URL")
		os.Exit(1)
	}
	raw, err := os.ReadFile(os.Args[1])
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	result, err := results.ParseAmpelOutput(raw, os.Args[2], "main")
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	result.ScannedAt = time.Date(2026, time.December, 17, 0, 0, 0, 0, time.UTC)
	result.AmpelAttestationPath = os.Args[1]
	// The second requirement deliberately has no finding. No evidence is invented for it.
	response := results.ToScanResponse(
		[]*results.PerRepoResult{result},
		[]string{"synthetic-hygiene-probe", "synthetic-missing-evidence"},
	)
	missingEvidencePassed := false
	mappedResults := make(map[string]string)
	for _, assessment := range response.Assessments {
		if len(assessment.Steps) == 1 {
			switch assessment.Steps[0].Result {
			case provider.ResultPassed:
				mappedResults[assessment.RequirementID] = "Passed"
			case provider.ResultFailed:
				mappedResults[assessment.RequirementID] = "Failed"
			case provider.ResultSkipped:
				mappedResults[assessment.RequirementID] = "Skipped"
			default:
				mappedResults[assessment.RequirementID] = "Error"
			}
		}
		if assessment.RequirementID == "synthetic-missing-evidence" {
			missingEvidencePassed = len(assessment.Steps) == 1 &&
				assessment.Steps[0].Result == provider.ResultPassed
		}
	}
	output := struct {
		Response              *provider.ScanResponse
		MissingEvidencePassed bool
		FindingResults        []results.Finding
		MappedResults         map[string]string
	}{response, missingEvidencePassed, result.Findings, mappedResults}
	if err := json.NewEncoder(os.Stdout).Encode(output); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
