# Contributing to SpatialForge

SpatialForge enforces strict multi-language engineering constraints across Python, Kotlin Multiplatform, Swift, Rust, and WebGL/JS.

## 1. Commit Message Convention (Mandatory)

All commits MUST follow **Conventional Commits** (`<type>(<scope>): <imperative summary>`), validated automatically by `.githooks/commit-msg` and GitHub Actions CI:

```bash
git config core.hooksPath .githooks
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
Keep every commit **atomic and small** — one logical concern per commit.

## 2. Local Quality Gates (Run Before Pushing)

### Cloud AI Pipeline (Python)
```bash
cd cloud
ruff check .
PYTHONPATH=. pytest -v tests/test_pipeline.py
```

### Kotlin Multiplatform Core & Android
```bash
./gradlew :shared:jvmTest :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64 :androidApp:compileDebugKotlin --no-daemon
```

### iOS Swift Syntax Check (macOS)
```bash
swiftc -parse iosApp/SpatialForgeApp/*.swift
```

### Web Showcase Syntax & Asset Integrity
```bash
node --check docs/app.js
```
