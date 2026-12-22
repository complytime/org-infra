# SPDX-License-Identifier: Apache-2.0

.DEFAULT_GOAL := help

PYTHON := python3
VENV := .venv
VENV_PYTHON := $(VENV)/bin/python3
VENV_PIP := $(VENV)/bin/pip
SYNC_SCRIPT := scripts/sync-org-repositories.py
# Match the Renovate major used by renovatebot/github-action.
RENOVATE_PACKAGE := renovate@45
# Real CEL probe release gate; tests read this single authoritative pin.
AMPEL_VERSION := v1.4.2

##@ General

.PHONY: help
help: ## Display this help message
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m<target>\033[0m\n"} /^[a-zA-Z_0-9-]+:.*?##/ { printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) }' $(MAKEFILE_LIST)

##@ Setup

.PHONY: venv
venv: $(VENV)/bin/activate ## Create Python virtual environment and install dependencies

$(VENV)/bin/activate: requirements.txt
	@if [ -d "$(VENV)" ]; then \
		echo "Updating Python virtual environment in $(VENV)..."; \
		$(VENV_PIP) install --upgrade pip; \
		$(VENV_PIP) install -r requirements.txt; \
		touch $(VENV)/bin/activate; \
	else \
		echo "Creating Python virtual environment in $(VENV)..."; \
		$(PYTHON) -m venv $(VENV); \
		echo "Installing dependencies..."; \
		$(VENV_PIP) install --upgrade pip; \
		$(VENV_PIP) install -r requirements.txt; \
	fi
	@echo ""
	@echo "✓ Virtual environment ready at $(VENV)"
	@echo ""
	@echo "To activate the virtual environment, run:"
	@echo "  source $(VENV)/bin/activate"
	@echo ""

##@ Lint

.PHONY: lint
lint: lint-yaml lint-python lint-policies ## Run all linters

.PHONY: lint-yaml
lint-yaml: $(VENV)/bin/activate ## Lint YAML files
	@echo "Linting YAML files..."
	@$(VENV)/bin/yamllint -c .yamllint.yml .

.PHONY: lint-python
lint-python: $(VENV)/bin/activate ## Lint Python files
	@echo "Linting Python files..."
	@$(VENV)/bin/ruff check scripts/ tests/

.PHONY: lint-policies
lint-policies: ## Lint policy when-guard consistency with tenet predicate types
	@echo "Linting policy when-guards..."
	@if ! command -v jq >/dev/null 2>&1; then \
		echo "ERROR: jq is required for policy linting"; \
		exit 1; \
	fi; \
	policy_dir="compliance/ampel"; \
	if [ ! -d "$$policy_dir" ]; then \
		echo "ERROR: policy directory '$$policy_dir' not found"; \
		exit 1; \
	fi; \
	fail=0; \
	for f in $$(find "$$policy_dir" -name '*.json' -type f); do \
		if ! jq empty "$$f" 2>/dev/null; then \
			echo "ERROR: $$f: invalid JSON"; \
			fail=1; \
			continue; \
		fi; \
		has_when=$$(jq 'has("when")' "$$f") || { \
			echo "ERROR: $$f: failed to evaluate when guard"; \
			fail=1; \
			continue; \
		}; \
		if [ "$$has_when" != "true" ]; then \
			continue; \
		fi; \
		missing=$$(jq -r \
			'[.when.expression | match("'"'"'([^'"'"']+)'"'"'"; "g") | .captures[0].string] as $$expr_urls | [.tenets[].predicates.types[]] | unique[] | select(. as $$url | $$expr_urls | index($$url) | not)' \
			"$$f") || { \
			echo "ERROR: $$f: failed to validate when expression"; \
			fail=1; \
			continue; \
		}; \
		if [ -n "$$missing" ]; then \
			for url in $$missing; do \
				echo "ERROR: $$f: predicate type '$$url' missing from when.expression"; \
			done; \
			fail=1; \
		fi; \
	done; \
	if [ "$$fail" -eq 1 ]; then exit 1; fi

##@ Sync

.PHONY: sync-dry-run
sync-dry-run: $(VENV)/bin/activate ## Run sync script in dry-run mode
	@echo "Running sync script in dry-run mode..."
	@$(VENV_PYTHON) $(SYNC_SCRIPT) --org complytime --dry-run

##@ Test

.PHONY: test
test: $(VENV)/bin/activate test-renovate ## Run lightweight tests (real evaluator: make test-ampel)
	@echo "Running lightweight tests..."
	@$(VENV_PYTHON) -m pytest tests/ -m "not ampel" -v

.PHONY: test-renovate
test-renovate: ## Test Renovate config and regex matching (requires Node.js 22+)
	node --test tests/test_compliance_dependencies.cjs tests/test_gaze_dependencies.cjs

.PHONY: test-gaze
test-gaze: $(VENV)/bin/activate ## Build production-pinned Gaze and check JSON/baseline compatibility
	@version=$$($(VENV_PYTHON) scripts/gaze-dependency.py) && \
		bash scripts/smoke-gaze.sh "$$version"

.PHONY: test-ampel
test-ampel: $(VENV)/bin/activate ## Run real Ampel probes (requires the pinned ampel binary)
	@$(VENV_PYTHON) -m pytest tests/test_ampel_security_hygiene.py tests/test_ampel_granular_policies.py tests/test_ampel_complypack_assembly.py tests/test_ampel_complypack_publish.py tests/test_lint_policies.py -v

.PHONY: install-ampel
install-ampel: $(VENV)/bin/activate ## Install the pinned test evaluator into the local venv
	env GOBIN="$(abspath $(VENV)/bin)" go install github.com/policylabs/ampel/cmd/ampel@$(AMPEL_VERSION)

.PHONY: validate-renovate
validate-renovate: ## Validate Renovate configs (requires Node.js 24.22.3+ and npm)
	npx --yes --package=$(RENOVATE_PACKAGE) renovate-config-validator --strict --no-global renovate.json gaze-releases.json
	npx --yes --package=$(RENOVATE_PACKAGE) renovate-config-validator go-toolchain-patches.json renovate-config.js

##@ Clean

.PHONY: clean
clean: ## Remove generated artifacts (cache, pyc files)
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	rm -rf megalinter-reports

.PHONY: clean-venv
clean-venv: ## Remove Python virtual environment
	rm -rf $(VENV)
