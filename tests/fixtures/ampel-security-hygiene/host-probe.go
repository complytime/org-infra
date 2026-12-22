// SPDX-License-Identifier: Apache-2.0

// Exercise released host resolution/reporting and provider generation/scanning.
// Only collection is mocked; the "omit" case additionally injects a truncated
// evaluator result to characterize the missing-finding fallback.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"

	"github.com/complytime/complyctl/internal/output"
	"github.com/complytime/complyctl/internal/policy"
	"github.com/complytime/complyctl/pkg/provider"
	"github.com/complytime/complytime-providers/cmd/ampel-provider/scan"
	"github.com/complytime/complytime-providers/cmd/ampel-provider/server"
)

type localLoader struct{ directory string }

func (l localLoader) PolicyExists(string, string) bool                 { return true }
func (l localLoader) ResolveVersion(string, string) (string, error)    { return "test", nil }
func (l localLoader) DetectManifestShape(string, string) (bool, error) { return true, nil }
func (l localLoader) LoadLayerByMediaType(string, string, string) ([]byte, error) {
	return nil, fmt.Errorf("unexpected split-layer loading")
}
func (l localLoader) LoadBundleFiles(string, string) (map[string][]byte, error) {
	files := make(map[string][]byte)
	for _, name := range []string{"Policy", "ControlCatalog"} {
		data, err := os.ReadFile(filepath.Join(l.directory, name+".yaml"))
		if err != nil {
			return nil, err
		}
		files[name] = data
	}
	return files, nil
}

type fixtureRunner struct {
	evidence []byte
	omit     bool
}

func (r fixtureRunner) RunWithEnv(_ []string, name string, args ...string) ([]byte, error) {
	return r.Run(name, args...)
}
func (r fixtureRunner) Run(name string, args ...string) ([]byte, error) {
	if name == "snappy" {
		return r.evidence, nil
	}
	if name != "ampel" {
		return nil, fmt.Errorf("unexpected external command %s", name)
	}
	data, commandErr := (scan.ExecRunner{}).Run(name, args...)
	if !r.omit {
		return data, commandErr
	}
	for i, arg := range args {
		if arg == "--results-path" && i+1 < len(args) {
			if err := omitRequiredFinding(args[i+1]); err != nil {
				return nil, err
			}
		}
	}
	return data, commandErr
}

func omitRequiredFinding(path string) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	var statement map[string]any
	if err := json.Unmarshal(data, &statement); err != nil {
		return err
	}
	predicate, ok := statement["predicate"].(map[string]any)
	if !ok {
		return fmt.Errorf("missing result predicate")
	}
	policies, ok := predicate["results"].([]any)
	if !ok {
		return fmt.Errorf("missing policy results")
	}
	retained := make([]any, 0, len(policies))
	for _, entry := range policies {
		result, ok := entry.(map[string]any)
		if !ok {
			return fmt.Errorf("malformed policy result")
		}
		ref, ok := result["policy"].(map[string]any)
		if !ok {
			return fmt.Errorf("missing policy reference")
		}
		if ref["id"] != "synthetic-required" {
			retained = append(retained, entry)
		}
	}
	predicate["results"] = retained
	data, err = json.Marshal(statement)
	if err != nil {
		return err
	}
	return os.WriteFile(path, data, 0600)
}

func run() error {
	if len(os.Args) != 6 {
		return fmt.Errorf("expected staged pack, evidence, target URL, mode, Gemara directory")
	}
	ctx := context.Background()
	graph, err := policy.NewResolver(localLoader{os.Args[5]}).ResolvePolicyGraph("synthetic", "test")
	if err != nil {
		return fmt.Errorf("host policy resolution: %w", err)
	}
	configs := policy.ExtractAssessmentConfigs(graph)
	evidence, err := os.ReadFile(os.Args[2])
	if err != nil {
		return err
	}
	// Snappy itself is never executed. Ampel presence/version is checked by Python.
	server.SkipToolCheck = true
	server.ScanRunner = fixtureRunner{evidence, os.Args[4] == "omit"}
	service := server.New()
	variables := map[string]string{"url": os.Args[3], "specs": "synthetic.yaml"}
	generated, err := service.Generate(ctx, &provider.GenerateRequest{
		Configuration: configs, TargetVariables: variables, ComplypackContentPath: os.Args[1],
	})
	if err != nil {
		return err
	}
	if !generated.Success {
		return fmt.Errorf("provider generation: %s", generated.ErrorMessage)
	}
	response, err := service.Scan(ctx, &provider.ScanRequest{
		Targets: []provider.Target{{TargetID: "synthetic-target", Variables: variables}},
	})
	if err != nil {
		return err
	}
	controls, plans := make(map[string]string), make(map[string]string)
	for _, catalog := range graph.Controls {
		for _, control := range catalog.Parsed.Controls {
			for _, requirement := range control.AssessmentRequirements {
				controls[requirement.Id] = control.Id
			}
		}
	}
	for _, config := range configs {
		plans[config.RequirementID] = config.PlanID
	}
	evaluator := output.NewEvaluator("synthetic", "synthetic-target", controls, plans, nil, nil)
	evaluator.AddTarget(response.Assessments)
	logPath, err := evaluator.Write(".", "json")
	if err != nil {
		return err
	}
	result := struct {
		LogPath  string
		Response *provider.ScanResponse
	}{logPath, response}
	return json.NewEncoder(os.Stdout).Encode(result)
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
