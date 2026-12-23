package server

import (
	"encoding/json"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/yangling-happy/SpatialForge/gateway-go/internal/middleware"
	"github.com/yangling-happy/SpatialForge/gateway-go/internal/proxy"
	"github.com/yangling-happy/SpatialForge/gateway-go/internal/registry"
)

type Config struct {
	DocsDir        string
	RateLimitRPS   float64
	RateLimitBurst int
}

type Gateway struct {
	cfg      Config
	registry *registry.WorkerRegistry
	metrics  *middleware.Metrics
	limiter  *middleware.TokenBucketLimiter
	client   *http.Client
	handler  http.Handler
}

func New(cfg Config, reg *registry.WorkerRegistry) *Gateway {
	g := &Gateway{
		cfg:      cfg,
		registry: reg,
		metrics:  &middleware.Metrics{},
		limiter:  middleware.NewTokenBucketLimiter(cfg.RateLimitRPS, cfg.RateLimitBurst),
		client:   &http.Client{Timeout: 8 * time.Second},
	}

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", g.handleHealthz)
	mux.HandleFunc("GET /health", g.handleHealthz)
	mux.HandleFunc("GET /metrics", g.handleMetrics)
	mux.HandleFunc("POST /internal/workers/register", g.handleRegisterWorker)
	mux.HandleFunc("GET /api/v1/workers", g.handleListWorkers)
	mux.HandleFunc("GET /api/v1/scenes", g.handleListScenes)
	mux.HandleFunc("GET /api/v1/scenes/{sceneId}", g.handleGetScene)
	mux.HandleFunc("GET /api/v1/stores/{sceneId}/navigation", g.handleGetStoreNavigation)
	mux.HandleFunc("GET /api/v1/stores/{sceneId}/audit", g.handleGetStoreAudit)
	mux.HandleFunc("GET /api/v1/stores/{sceneId}/portals", g.handleGetStorePortals)
	mux.HandleFunc("POST /api/v1/blueprints/validate", g.handleValidateBlueprint)
	mux.HandleFunc("POST /api/v1/generate", g.handleGenerate)
	mux.HandleFunc("POST /mcp", g.handleMCPPost)
	mux.HandleFunc("GET /mcp", g.handleMCPGet)

	if cfg.DocsDir != "" {
		fs := http.FileServer(http.Dir(cfg.DocsDir))
		mux.Handle("GET /", g.withStaticCacheHeaders(fs))
	}

	g.handler = middleware.WithCORS(g.withGuardMiddleware(mux))
	return g
}

func (g *Gateway) Handler() http.Handler {
	return g.handler
}

func (g *Gateway) withGuardMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		g.metrics.RequestsTotal.Add(1)
		if !g.limiter.Allow(middleware.ClientIP(r)) {
			g.metrics.RateLimited.Add(1)
			writeJSON(w, http.StatusTooManyRequests, map[string]any{
				"error": "rate limit exceeded",
			})
			return
		}
		next.ServeHTTP(w, r)
	})
}

func (g *Gateway) withStaticCacheHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		p := r.URL.Path
		if strings.HasSuffix(p, ".glb") || strings.HasSuffix(p, ".hdr") {
			w.Header().Set("Cache-Control", "public, max-age=604800, immutable")
		} else {
			if strings.HasSuffix(p, ".webmanifest") {
				w.Header().Set("Content-Type", "application/manifest+json; charset=utf-8")
			}
			w.Header().Set("Cache-Control", "no-cache")
		}
		next.ServeHTTP(w, r)
	})
}

func (g *Gateway) handleHealthz(w http.ResponseWriter, _ *http.Request) {
	active := g.registry.SelectHealthy()
	mode := "offline-showcase"
	gpuName := "Pre-Baked Edge Showcase"
	vramGB := 0.0
	if active != nil {
		mode = "live-colab-gpu"
		gpuName = active.GPUName
		vramGB = active.VRAMGB
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"status":          "ok",
		"service":         "spatialforge-go-gateway",
		"mode":            mode,
		"healthy_workers": g.registry.HealthyCount(),
		"hardware": map[string]any{
			"cuda_available": active != nil,
			"device_name":    gpuName,
			"total_vram_gb":  vramGB,
		},
	})
}

func (g *Gateway) handleMetrics(w http.ResponseWriter, _ *http.Request) {
	w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write([]byte(g.metrics.RenderPrometheus(g.registry.HealthyCount())))
}

type registerWorkerRequest struct {
	WorkerID string  `json:"worker_id"`
	BaseURL  string  `json:"base_url"`
	GPUName  string  `json:"gpu_name"`
	VRAMGB   float64 `json:"vram_gb"`
}

func (g *Gateway) handleRegisterWorker(w http.ResponseWriter, r *http.Request) {
	var req registerWorkerRequest
	if err := json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&req); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "invalid JSON body"})
		return
	}
	node, err := g.registry.Register(req.WorkerID, req.BaseURL, req.GPUName, req.VRAMGB)
	if err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": err.Error()})
		return
	}
	writeJSON(w, http.StatusCreated, map[string]any{"worker": node})
}

func (g *Gateway) handleListWorkers(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"healthy": g.registry.HealthyCount(),
		"workers": g.registry.Snapshot(),
	})
}

func (g *Gateway) handleListScenes(w http.ResponseWriter, r *http.Request) {
	if worker := g.registry.SelectHealthy(); worker != nil {
		if g.proxyJSON(w, r, worker, "/api/v1/scenes") {
			g.metrics.WorkerProxies.Add(1)
			return
		}
	}
	g.metrics.FallbackServes.Add(1)
	g.serveLocalJSON(w, filepath.Join(g.cfg.DocsDir, "scenes", "catalog.json"))
}

func (g *Gateway) handleGetScene(w http.ResponseWriter, r *http.Request) {
	sceneID := filepath.Clean(r.PathValue("sceneId"))
	if strings.Contains(sceneID, "..") || strings.Contains(sceneID, "/") {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "invalid scene_id"})
		return
	}
	if worker := g.registry.SelectHealthy(); worker != nil {
		if g.proxyJSON(w, r, worker, "/api/v1/scenes/"+sceneID) {
			g.metrics.WorkerProxies.Add(1)
			return
		}
	}
	g.metrics.FallbackServes.Add(1)
	g.serveLocalJSON(w, filepath.Join(g.cfg.DocsDir, "scenes", sceneID, "scene.json"))
}

func (g *Gateway) handleGetStoreNavigation(w http.ResponseWriter, r *http.Request) {
	sceneID := filepath.Clean(r.PathValue("sceneId"))
	if strings.Contains(sceneID, "..") || strings.Contains(sceneID, "/") {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "invalid scene_id"})
		return
	}
	if worker := g.registry.SelectHealthy(); worker != nil {
		if g.proxyJSON(w, r, worker, "/api/v1/stores/"+sceneID+"/navigation") {
			g.metrics.WorkerProxies.Add(1)
			return
		}
	}
	g.metrics.FallbackServes.Add(1)
	g.serveLocalStoreProjection(w, sceneID, "navigation")
}

func (g *Gateway) handleGetStoreAudit(w http.ResponseWriter, r *http.Request) {
	sceneID := filepath.Clean(r.PathValue("sceneId"))
	if strings.Contains(sceneID, "..") || strings.Contains(sceneID, "/") {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "invalid scene_id"})
		return
	}
	if worker := g.registry.SelectHealthy(); worker != nil {
		if g.proxyJSON(w, r, worker, "/api/v1/stores/"+sceneID+"/audit") {
			g.metrics.WorkerProxies.Add(1)
			return
		}
	}
	g.metrics.FallbackServes.Add(1)
	g.serveLocalStoreProjection(w, sceneID, "audit")
}

func (g *Gateway) handleGetStorePortals(w http.ResponseWriter, r *http.Request) {
	sceneID := filepath.Clean(r.PathValue("sceneId"))
	if strings.Contains(sceneID, "..") || strings.Contains(sceneID, "/") {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "invalid scene_id"})
		return
	}
	if worker := g.registry.SelectHealthy(); worker != nil {
		if g.proxyJSON(w, r, worker, "/api/v1/stores/"+sceneID+"/portals") {
			g.metrics.WorkerProxies.Add(1)
			return
		}
	}
	g.metrics.FallbackServes.Add(1)
	g.serveLocalStoreProjection(w, sceneID, "portals")
}

func (g *Gateway) serveLocalStoreProjection(w http.ResponseWriter, sceneID, kind string) {
	raw, err := os.ReadFile(filepath.Join(g.cfg.DocsDir, "scenes", sceneID, "scene.json"))
	if err != nil {
		writeJSON(w, http.StatusNotFound, map[string]any{"error": "store scene not found"})
		return
	}
	var manifest map[string]any
	if err := json.Unmarshal(raw, &manifest); err != nil {
		writeJSON(w, http.StatusInternalServerError, map[string]any{"error": "corrupted store manifest"})
		return
	}
	w.Header().Set("X-SpatialForge-Source", "offline-fallback")
	if kind == "navigation" {
		writeJSON(w, http.StatusOK, map[string]any{
			"scene_id":         sceneID,
			"store_meta":       manifest["store_meta"],
			"navigation_route": manifest["navigation_route"],
		})
		return
	}
	if kind == "portals" {
		writeJSON(w, http.StatusOK, map[string]any{
			"scene_id":         sceneID,
			"scene_type":       manifest["scene_type"],
			"source_bvid":      manifest["source_bvid"],
			"source_url":       manifest["source_url"],
			"store_meta":       manifest["store_meta"],
			"source_keyframes": manifest["source_keyframes"],
			"portals":          manifest["portals"],
		})
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"scene_id":      sceneID,
		"store_meta":    manifest["store_meta"],
		"kitchen_audit": manifest["kitchen_audit"],
	})
}

func (g *Gateway) handleGenerate(w http.ResponseWriter, r *http.Request) {
	worker := g.registry.SelectHealthy()
	if worker == nil {
		g.metrics.FallbackServes.Add(1)
		proxy.WriteOfflineGenerateNotice(w)
		return
	}
	g.metrics.SSEStreams.Add(1)
	g.metrics.WorkerProxies.Add(1)
	if err := proxy.StreamGenerateSSE(w, r, worker, g.registry); err != nil {
		proxy.WriteOfflineGenerateNotice(w)
	}
}

func (g *Gateway) proxyJSON(w http.ResponseWriter, r *http.Request, worker *registry.WorkerNode, path string) bool {
	req, err := http.NewRequestWithContext(r.Context(), http.MethodGet, worker.BaseURL+path, nil)
	if err != nil {
		return false
	}
	resp, err := g.client.Do(req)
	if err != nil {
		g.registry.RecordFailure(worker.ID)
		return false
	}
	defer resp.Body.Close()

	if resp.StatusCode >= 500 {
		g.registry.RecordFailure(worker.ID)
		return false
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("X-SpatialForge-Source", "colab-worker:"+worker.ID)
	w.WriteHeader(resp.StatusCode)
	_, _ = io.Copy(w, resp.Body)
	return true
}

func (g *Gateway) serveLocalJSON(w http.ResponseWriter, path string) {
	raw, err := os.ReadFile(path)
	if err != nil {
		writeJSON(w, http.StatusNotFound, map[string]any{"error": "scene not found"})
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("X-SpatialForge-Source", "offline-fallback")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write(raw)
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(payload)
}
