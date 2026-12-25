PY ?= python3
OUT ?= out
RECEIPT ?= receipts/arc_sample.json
SNAPSHOT_INPUTS ?= "seeds/*.yaml" "audit/*.yaml"
STATUS ?= PASS
H ?= 0.84
DMI ?= 4.7
PHI ?= 0.72
REFRACTORY ?= 120
JS_VERIFY_CMD ?= pnpm turbo run typecheck lint build test

# Python-Werkzeuge (pytest, ruff, black, mypy) und die Skripte unter tools/
# laufen aus der von `make install-dev` erzeugten Projektumgebung, auch wenn sie
# nicht aktiviert ist. CI erreicht dasselbe, indem es .venv/bin vor PATH setzt.
# Ist bereits eine Umgebung aktiviert (VIRTUAL_ENV) oder fehlt .venv, gilt wie
# bisher PATH bzw. $(PY). Die Install-Targets nutzen bewusst weiter $(PY).
VENV ?= .venv
VENV_PY = $(if $(VIRTUAL_ENV),,$(shell test -x $(VENV)/bin/python && echo $(VENV)/bin/python))
PYRUN = $(if $(VENV_PY),$(VENV_PY) -m,)
TOOLPY = $(or $(VENV_PY),$(PY))

.PHONY: help install install-dev install-hooks test test-unit test-integration test-ethics coverage lint format type-check clean gate-test port-lint frame-lint voids-backlog voids-backlog-check voidmap-ui-drift-check pipeline-essentials workflow-posture-check verify verify-core verify-governance verify-js verify-all verify-pointers claim-lint receipt-lint verify-json status status-verify snapshot all deepjump benchmark-replay intake reentry-save reentry-verify chronik chronik-check demo erk-drill erk-intake

help:
	@echo "entaENGELment Framework - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install         Install package"
	@echo "  make install-dev     Install package with dev dependencies"
	@echo "  make install-hooks   Install pre-commit guard hooks"
	@echo ""
	@echo "Testing:"
	@echo "  make test            Run all tests"
	@echo "  make test-unit       Run unit tests only"
	@echo "  make test-integration Run integration tests only"
	@echo "  make test-ethics     Run ethics/fail-safe tests only"
	@echo "  make coverage        Run tests with coverage report"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint            Run linting (ruff)"
	@echo "  make format          Format code (black)"
	@echo "  make type-check      Run type checking (mypy)"
	@echo "  make frame-lint      Run Frame Operator lint v0.1.1 (scope TBD; set FRAME_LINT_PATHS)"
	@echo ""
	@echo "Gate Policy:"
	@echo "  make gate-test       Test gate toggle functionality"
	@echo ""
	@echo "DeepJump Protocol v1.2:"
	@echo "  make verify          Phase 1: Core verify (ports, tests, pointers, claims, receipts)"
	@echo "  make verify-core     Same core membrane as make verify, without status/snapshot"
	@echo "  make verify-governance Check workflow posture and VOID backlog drift"
	@echo "  make verify-js       Check JS/TS workspace with frozen pnpm lockfile + Turbo"
	@echo "  make verify-all      Run core + governance + JS/TS verifier layers"
	@echo "  make verify-pointers Check for dead pointers in index/modules"
	@echo "  make claim-lint      Detect untagged claims in core artefacts"
	@echo "  make receipt-lint    Reject duplicate keys and legacy refs in receipts"
	@echo "  make status          Phase 2: Emit HMAC status (use status_emit.py for receipts)"
	@echo "  make snapshot        Phase 3: Generate snapshot manifest"
	@echo "  make all             Core verify + tests + snapshot (without status)"
	@echo "  make deepjump        Alias for 'make all'"
	@echo ""
	@echo "Legacy DeepJump:"
	@echo "  make verify-json     Verify JSON receipts"
	@echo "  make status-verify   Emit and verify status"
	@echo ""
	@echo "Demo:"
	@echo "  make demo            Run minimal receipt cycle (emit + verify)"
	@echo ""
	@echo "Benchmark:"
	@echo "  make benchmark-replay Run deterministic benchmark replay"
	@echo ""
	@echo "Evidence Routing Kernel:"
	@echo "  make erk-drill       Replay ERK fixtures as guard drills (read-only)"
	@echo "  make erk-intake FILE=<path> [LEDGER=<jsonl>]  Intake -> MATERIAL_REGISTERED"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean           Remove build artifacts and cache"
	@echo ""
	@echo "Docs:"
	@echo "  make voids-backlog       Regenerate docs/voids_backlog.md from VOIDMAP.yml"
	@echo "  make voids-backlog-check Verify docs/voids_backlog.md is in sync (exit 1 on drift)"
	@echo "  make chronik             Regenerate docs/CHRONIK.md from Git history"
	@echo "  make chronik-check       Compare docs/CHRONIK.md with the commit it names"
	@echo "  make voidmap-ui-drift-check Verify ui-app VOIDMAP mirror (status/priority/title) matches VOIDMAP.yml"
	@echo "  make pipeline-essentials  Report pipeline essentials and next expansion options"
	@echo "  make workflow-posture-check Verify workflows declare permissions + concurrency (exit 1 on drift)"
	@echo ""
	@echo "Intake (Calm Intake Layer):"
	@echo "  make intake FILE=<path> TITLE=\"<title>\" SOURCE=\"<source>\""
	@echo "                       Capture a document into docs/intake/raw/ (no canonisation)"
	@echo ""
	@echo "Re-Entry (tesser3TAKT Save State, RO-Crate 1.2):"
	@echo "  make reentry-save MANIFEST=<savestate.yaml> [REENTRY_OUT=out/reentry]"
	@echo "                       Seal a private save state (default: gitignored out/reentry/)"
	@echo "  make reentry-verify CRATE=<dir>  Check hashes + seal (PASS/HOLD)"

# === Setup ===
install:
	$(PY) tools/python_lock.py sync --group runtime

install-dev:
	$(PY) tools/python_lock.py sync --group dev

# === Hooks ===
install-hooks:
	git config core.hooksPath .githooks
	@echo "Pre-commit hooks installed."

# === Testing ===
test:
	$(PYRUN) pytest -v

test-unit:
	$(PYRUN) pytest tests/unit/ -v

test-integration:
	$(PYRUN) pytest tests/integration/ -v

test-ethics:
	$(PYRUN) pytest tests/ethics/ -v

coverage:
	$(PYRUN) pytest --cov --cov-report=html --cov-report=term
	@echo ""
	@echo "Coverage report generated in htmlcov/index.html"

# === Code Quality ===
lint:
	$(PYRUN) ruff check src/ tools/ tests/

port-lint:
	@echo "🔍 Running Port-Matrix linter (K0..K4)..."
	@$(TOOLPY) tools/port_lint.py

# Frame Operator Lint (v0.1.1) — see tools/frame_lint.py and
# policies/frame_taxonomy_v0_1_1.yml.
#
# NOTE: input scope is not yet fixed. The tool expects YAML paths as positional
# arguments (claim/receipt files with `operative_frame`). Until a canonical
# scope is agreed (e.g. ark/p4/receipts/*.yaml, receipts/*.json), this target
# is NOT wired into `verify`. Override FRAME_LINT_PATHS to run it locally,
# e.g.: `make frame-lint FRAME_LINT_PATHS="ark/p4/receipts/*.yaml"`.
FRAME_LINT_PATHS ?=
frame-lint:
	@echo "🔍 Running Frame Operator linter (v0.1.1)..."
	@if [ -z "$(FRAME_LINT_PATHS)" ]; then \
		echo "frame-lint: no FRAME_LINT_PATHS set; scope to be defined."; \
		echo "Usage: make frame-lint FRAME_LINT_PATHS=\"path/to/file.yaml ...\""; \
		$(TOOLPY) tools/frame_lint.py --help >/dev/null 2>&1 || true; \
	else \
		$(TOOLPY) tools/frame_lint.py $(FRAME_LINT_PATHS); \
	fi

format:
	$(PYRUN) black src/ tools/ tests/

type-check:
	$(PYRUN) mypy src/ tools/

# === Gate Policy ===
gate-test:
	@echo "Testing gate with valid context (should open):"
	$(TOOLPY) tools/mzm/gate_toggle.py 0.9 true true 1.0 true
	@echo ""
	@echo "Testing gate with low phi (should close):"
	$(TOOLPY) tools/mzm/gate_toggle.py 0.5 true true 1.0 true
	@echo ""
	@echo "Testing gate without consent (should close):"
	$(TOOLPY) tools/mzm/gate_toggle.py 0.9 false true 1.0 true

# === DeepJump Protocol v1.2 ===

# Phase 1: VERIFY (core evidence for the relevant working state)
# Keep `verify` as the stable core membrane. Governance and JS/TS checks are
# explicit layered gates so dependency PRs cannot be treated as covered by a
# Python-only run, while small local edits stay ergonomically verifiable.
verify: verify-core
	@echo ""
	@echo "=== VERIFY COMPLETE ==="
	@echo "✅ Core verify membrane passed"
	@echo ""
	@echo "Next layered gates when relevant:"
	@echo "  make verify-governance  # workflow posture + VOID backlog drift"
	@echo "  make verify-js          # ui-app / packages / pnpm workspace"
	@echo ""

verify-core: port-lint test verify-pointers claim-lint receipt-lint
	@echo "✅ Core: ports, tests, pointers, claims, and receipts checked"

verify-governance: workflow-posture-check voids-backlog-check voidmap-ui-drift-check
	@echo "✅ Governance membrane checked"

verify-js:
	@echo "=== JS/TS WORKSPACE VERIFY ==="
	@command -v pnpm >/dev/null 2>&1 || { \
		echo "pnpm not found. Run 'corepack enable' so packageManager can provide pnpm."; \
		exit 2; \
	}
	@pnpm install --frozen-lockfile
	@$(JS_VERIFY_CMD)
	@echo "✅ JS/TS workspace verified with frozen lockfile"

verify-all: verify verify-governance verify-js
	@echo "✅ All verifier layers passed"

verify-pointers:
	@echo "=== VERIFY POINTERS ==="
	@$(TOOLPY) tools/verify_pointers.py --strict

claim-lint:
	@echo "=== CLAIM LINT ==="
	@$(TOOLPY) tools/claim_lint.py --scope index,spec,receipts,tools --strict

receipt-lint:
	@echo "=== RECEIPT LINT ==="
	@$(TOOLPY) tools/receipt_lint.py --strict ark/p4/receipts receipts data/receipts

# Docs generator: regenerate docs/voids_backlog.md from VOIDMAP.yml.
# Not wired into `verify` — opt-in. Use `voids-backlog-check` for drift detection.
voids-backlog:
	@$(TOOLPY) tools/voids_backlog_gen.py

voids-backlog-check:
	@$(TOOLPY) tools/voids_backlog_gen.py --check

# Chronik: Inhaltsverzeichnis nach Entstehungszeit, erzeugt aus der Git-Geschichte.
# Kein Gate: Neue Dokumente fehlen bis zum nächsten Lauf; `tools/auskunft.py stand` zählt sie.
chronik:
	@$(TOOLPY) tools/chronik_seite.py

chronik-check:
	@$(TOOLPY) tools/chronik_seite.py --check

# Drift check: ensure ui-app/lib/voidmap-parser.ts mirrors VOIDMAP.yml statuses.
voidmap-ui-drift-check:
	@$(TOOLPY) tools/voidmap_ui_drift_check.py

pipeline-essentials:
	@$(TOOLPY) tools/pipeline_essentials.py

# CI/CD posture drift check: verify workflows declare permissions + concurrency.
workflow-posture-check:
	@$(TOOLPY) tools/workflow_posture_check.py

# Calm Intake Layer: capture a document into docs/intake/raw/ (no canonisation).
# Thin wrapper around tools/intake_add.py. See docs/intake/README.md.
intake:
	@if [ -z "$(FILE)" ] || [ -z "$(TITLE)" ] || [ -z "$(SOURCE)" ]; then \
		echo "Usage: make intake FILE=<path> TITLE=\"<title>\" SOURCE=\"<source>\""; \
		exit 2; \
	fi
	@$(TOOLPY) tools/intake_add.py --file "$(FILE)" --title "$(TITLE)" --source "$(SOURCE)"

# tesser3TAKT Save State / Re-Entry (tools/reentry_crate.py). Privat per Default:
# Ziel out/reentry/ ist gitignored; committbare Ziele verlangen --publish.
REENTRY_OUT ?= out/reentry

reentry-save:
	@if [ -z "$(MANIFEST)" ]; then \
		echo "Usage: make reentry-save MANIFEST=<savestate.yaml> [REENTRY_OUT=out/reentry]"; \
		exit 2; \
	fi
	@$(TOOLPY) tools/reentry_crate.py save --manifest "$(MANIFEST)" --out "$(REENTRY_OUT)"

reentry-verify:
	@if [ -z "$(CRATE)" ]; then \
		echo "Usage: make reentry-verify CRATE=<dir>"; \
		exit 2; \
	fi
	@$(TOOLPY) tools/reentry_crate.py verify --crate "$(CRATE)"

# ERK Guard-Drill: Fixtures als lebende Grenz-Übung replayen (rein lesend).
# Siehe docs/annex/ERK_CONNECTIONS_v0_1.md.
erk-drill:
	@$(TOOLPY) tools/erk_drill.py

# ERK Intake-Adapter: Intake-Artefakt als MATERIAL_REGISTERED-Event erfassen.
# Ohne LEDGER= läuft der Adapter als Dry-Run (zeigt nur das Payload).
erk-intake:
	@if [ -z "$(FILE)" ]; then \
		echo "Usage: make erk-intake FILE=<path> [LEDGER=out/erk/erk_events.jsonl]"; \
		exit 2; \
	fi
	@$(TOOLPY) tools/erk_intake_adapter.py --file "$(FILE)" $(if $(LEDGER),--ledger "$(LEDGER)")

# Demo: Minimal receipt cycle (emit → verify)
demo:
	@echo "=== EntaENGELment Demo: Receipt Cycle ==="
	@mkdir -p $(OUT)/demo
	@echo "Step 1: Emitting status receipt (HMAC-signed only if ENTA_HMAC_SECRET or CI_SECRET is set)..."
	@$(TOOLPY) tools/status_emit.py \
		--outdir $(OUT)/demo \
		--status PASS \
		--H $(H) --dmi $(DMI) --phi $(PHI) --refractory $(REFRACTORY)
	@echo ""
	@echo "Step 2: Verifying receipt signature..."
	@$(TOOLPY) tools/status_verify.py $(OUT)/demo/status/deepjump_status.json
	@echo ""
	@if [ -n "$$ENTA_HMAC_SECRET$$CI_SECRET" ]; then \
		echo "=== Demo PASS: Receipt emitted, signed and signature verified ==="; \
	else \
		echo "=== Demo PASS (UNSIGNED): Receipt emitted; no secret, signature not verified ==="; \
	fi

# Phase 2: STATUS (HMAC Receipt)
status:
	@mkdir -p $(OUT)
	@$(TOOLPY) tools/status_emit.py \
		--outdir $(OUT) \
		--status $(STATUS) \
		--H $(H) \
		--dmi $(DMI) \
		--phi $(PHI) \
		--refractory $(REFRACTORY)

status-verify: status
	@$(TOOLPY) tools/status_verify.py $(OUT)/status/deepjump_status.json

# Phase 3: SNAPSHOT (strict)
snapshot:
	@echo "=== SNAPSHOT ==="
	@mkdir -p $(OUT)
	@$(TOOLPY) tools/snapshot_guard.py $(OUT)/snapshot_manifest.json $(SNAPSHOT_INPUTS) --strict

# Core verify, tests and snapshot; status and scope-specific layers are separate.
all: verify test snapshot
	@echo ""
	@echo "✅ Core verify, tests and snapshot passed."
	@echo "Status signing and scope-specific gates require their own evidence."

deepjump: all

# Legacy: Verify JSON receipts
verify-json:
	@mkdir -p $(OUT)
	@$(TOOLPY) tests/verify_deep_jump.py --receipt $(RECEIPT) --json > $(OUT)/verify.json

# === Benchmark ===
benchmark-replay:
	@echo "=== Benchmark Replay: Phasor Determinism ==="
	$(TOOLPY) tests/benchmark/test_phasor_replay.py
	@echo "=== Benchmark Replay: Receipt Lint ==="
	$(TOOLPY) tools/receipt_lint.py receipts/arc_sample.json
	@echo "=== Benchmark PASS ==="

# === Cleanup ===
clean:
	rm -rf $(OUT)
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	rm -rf .mypy_cache/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
