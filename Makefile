.PHONY: help lint test build run verify package ingest onboard bench-test bench-demo mcp-test cli-test commercial film50 clean

SHELL := /bin/bash
PYTHON := cloud/.venv/bin/python
RUFF := cloud/.venv/bin/ruff
PYTEST := cloud/.venv/bin/pytest
GATEWAY_BIN := dist/spatialforge-gateway
ADDR ?= :8080

help: ## Show available SpatialForge engineering commands
	@awk 'BEGIN {FS = ":.*##"; printf "SpatialForge Monorepo Commands:\n\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

lint: ## Run linters across Python, Go, Web JS, Agent Bench and iOS Swift
	cd cloud && .venv/bin/ruff check .
	cd agent-bench && ../cloud/.venv/bin/ruff check .
	cd gateway-go && go vet ./...
	for f in docs/src/*.js docs/src/app/*.js docs/src/engine/*.js docs/src/ui/*.js docs/src/ui/locales/*.js docs/sw.js docs/bench/src/*.js agent-bench/capture/*.mjs; do node --check "$$f"; done
	@if command -v swiftc >/dev/null 2>&1; then swiftc -parse iosApp/SpatialForgeApp/*.swift; fi

test: ## Run unit & race-checked test suites (Python, Agent Bench, Go, KMP, Web Node)
	cd cloud && PYTHONPATH=. .venv/bin/pytest -v
	cd agent-bench && PYTHONPATH=. ../cloud/.venv/bin/pytest -v
	cd gateway-go && go test -v -race ./...
	./gradlew :shared:jvmTest --no-daemon
	node --test docs/tests/*.test.mjs

build: ## Build Go gateway binary, KMP targets and Android debug Kotlin
	mkdir -p dist
	cd gateway-go && go build -trimpath -ldflags="-s -w" -o ../$(GATEWAY_BIN) ./cmd/spatialforge-gateway
	./gradlew :shared:jvmJar :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64 :androidApp:compileDebugKotlin --no-daemon

run: ## Start Go Edge Gateway serving interactive 3D Store Map UI & Store APIs
	@if [ ! -x "$(GATEWAY_BIN)" ]; then $(MAKE) build; fi
	./$(GATEWAY_BIN) --addr $(ADDR) --docs ./docs --rps 120 --burst 240

verify: ## Run full multi-language CI parity verification gate
	bash scripts/verify_all.sh

package: ## Build out-of-the-box release deliverables into dist/
	bash scripts/package_deliverables.sh

ingest: ## Run real video ingest pipeline: make ingest VIDEO=path/to/clip.mp4 OUT=tmp/out
	@test -n "$(VIDEO)" || (echo "Usage: make ingest VIDEO=clip.mp4 OUT=tmp/out" && exit 1)
	cd cloud && PYTHONPATH=. .venv/bin/python -m spatial_forge.cli ingest "$(abspath $(VIDEO))" --out "$(abspath $(or $(OUT),real_video_test/cli_out))"

onboard: ## Onboard any new store video or blueprint into 3-tier LOD 3D store: make onboard VIDEO=clip.mp4 NAME="My Store" ARCHETYPE=underground_mall_b1
	@test -n "$(VIDEO)$(BLUEPRINT)$(FRAMES)" || (echo "Usage: make onboard VIDEO=store.mp4 NAME='My Store' [ARCHETYPE=urban_village_street|underground_mall_b1|hutong_courtyard|mall_open_kitchen] [PICKUP=A01] [DOCS=docs]" && exit 1)
	cd cloud && PYTHONPATH=. .venv/bin/python -m spatial_forge.cli onboard \
		$(if $(VIDEO),--video "$(abspath $(VIDEO))",) \
		$(if $(FRAMES),--frames-dir "$(abspath $(FRAMES))",) \
		$(if $(BLUEPRINT),--blueprint "$(abspath $(BLUEPRINT))",) \
		$(if $(NAME),--name "$(NAME)",) \
		--archetype "$(or $(ARCHETYPE),urban_village_street)" \
		$(if $(SIGNAGE),--signage "$(SIGNAGE)",) \
		$(if $(FLOOR),--floor "$(FLOOR)",) \
		--pickup "$(or $(PICKUP),A01)" \
		--docs-dir "$(abspath $(or $(DOCS),docs))" \
		--work-dir "$(abspath $(or $(OUT),real_video_test/onboard_tmp))"

bench-test: ## Run SpatialForge Agent Bench linter, dataset integrity check, and unit tests
	cd agent-bench && ../cloud/.venv/bin/ruff check . && PYTHONPATH=. ../cloud/.venv/bin/pytest -v

bench-demo: ## Reproduce zero-key SpatialForge Agent Bench v1.0.0 offline demo reports
	bash agent-bench/scripts/reproduce_offline_demo.sh

mcp-test: ## Run Python stdio MCP & Go Streamable HTTP /mcp protocol tests (with -race)
	cd cloud && PYTHONPATH=. .venv/bin/pytest -v tests/test_mcp_and_cli.py
	cd gateway-go && go test -v -race -run TestMCP ./...

cli-test: ## Run Agent-Native CLI JSON & exit-code smoke tests
	./scripts/spatialforge stores list --json >/dev/null
	./scripts/spatialforge route plan real_sh_mall --lod low --json >/dev/null
	cd cloud && PYTHONPATH=. .venv/bin/pytest -v tests/test_mcp_and_cli.py -k cli

commercial: ## Render 20s 1080p60 Apple-style commercial promo video (docs/media/spatialforge-commercial-20s.mp4)
	$(PYTHON) scripts/commercial/compose_soundtrack.py --out /tmp/sf_commercial_build/soundtrack.wav
	node scripts/commercial/render_commercial.mjs docs/media/spatialforge-commercial-20s.mp4 /tmp/sf_commercial_build/soundtrack.wav
	rm -rf /tmp/sf_commercial_build

film50: ## Render 50s 1080p30 Apple/OpenAI launch film & poster (docs/media/spatialforge-film-50s.mp4)
	$(PYTHON) scripts/commercial/compose_soundtrack_50s.py --out /tmp/sf_film50_build/soundtrack_50s.wav
	node scripts/commercial/render_film_50s.mjs docs/media/spatialforge-film-50s.mp4 /tmp/sf_film50_build/soundtrack_50s.wav
	$(PYTHON) scripts/commercial/build_poster_50s.py --video docs/media/spatialforge-film-50s.mp4 --out docs/media/spatialforge-film-50s-poster.png --hero-png /tmp/sf_film50_build/poster_clean_hero.png
	rm -rf /tmp/sf_film50_build

clean: ## Clean local temporary caches and scratch artifacts
	rm -rf cloud/.pytest_cache cloud/.ruff_cache agent-bench/.pytest_cache agent-bench/.ruff_cache docs/scenes/_cache docs/scenes/_jobs.sqlite3
