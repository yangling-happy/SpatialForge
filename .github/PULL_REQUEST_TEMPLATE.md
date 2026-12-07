## Summary
<!-- Concise explanation of what changed and why -->

## Scope
- [ ] `cloud` (Spatial-LLM / AABB Solver / LOD / FastAPI SSE)
- [ ] `colab` (A100 Notebooks)
- [ ] `shared` (Kotlin Multiplatform Core)
- [ ] `android` (Compose + Filament)
- [ ] `ios` (SwiftUI + RealityKit / ARKit)
- [ ] `desktop` (Tauri v2 PC)
- [ ] `web` / `docs` (Three.js Showcase & Documentation)

## Verification Checklist
- [ ] Commits follow Conventional Commits (`<type>(<scope>): <subject>`)
- [ ] `ruff check` and `pytest` pass in `cloud/`
- [ ] `./gradlew :shared:jvmTest :shared:compileKotlinJs` passes with zero warnings
- [ ] Binary `.glb` showcase assets verified if modified
