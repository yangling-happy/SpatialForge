package server_test

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/yangling-happy/SpatialForge/gateway-go/internal/registry"
	"github.com/yangling-happy/SpatialForge/gateway-go/internal/server"
)

func setupTestDocs(t *testing.T) string {
	t.Helper()
	dir := t.TempDir()
	scenesDir := filepath.Join(dir, "scenes", "mall_b1_coffee")
	if err := os.MkdirAll(scenesDir, 0o755); err != nil {
		t.Fatal(err)
	}
	_ = os.WriteFile(filepath.Join(dir, "scenes", "catalog.json"),
		[]byte(`{"scenes":[{"scene_id":"mall_b1_coffee","title":"B1 Specialty Coffee Bar"}]}`), 0o644)
	_ = os.WriteFile(filepath.Join(scenesDir, "scene.json"),
		[]byte(`{
			"scene_id":"mall_b1_coffee",
			"title":"B1 Specialty Coffee Bar",
			"objects":[],
			"store_meta":{"store_name":"B1 Specialty Coffee Bar","floor_tag":"B1-W14","pickup_window_code":"A04","hygiene_grade":"A","hygiene_score":98},
			"navigation_route":{"route_id":"route_mall_b1_coffee","entry_label":"B1 West Escalator","pickup_label":"Pickup A04","total_distance_m":16.8,"estimated_walk_sec":20,"waypoints":[{"id":"wp_1","step_index":1,"label":"Entry","instruction":"Walk straight","position":{"x":-1.8,"y":0.04,"z":1.8},"look_at":{"x":0,"y":1.0,"z":0}}]},
			"kitchen_audit":[{"id":"audit_prep","area_name":"Open Kitchen Bench","status":"verified","score":98,"summary":"304 stainless spotless"}]
		}`), 0o644)
	return dir
}

func TestOfflineFallbackAndMetrics(t *testing.T) {
	docs := setupTestDocs(t)
	reg := registry.New(2, time.Second)
	gw := server.New(server.Config{DocsDir: docs, RateLimitRPS: 50, RateLimitBurst: 50}, reg)

	// 1. Health reports offline-showcase when no worker is registered
	req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}
	if !strings.Contains(rec.Body.String(), `"offline-showcase"`) {
		t.Fatalf("expected offline-showcase mode, got %s", rec.Body.String())
	}

	// 2. Scenes endpoint gracefully serves pre-baked catalog.json
	req = httptest.NewRequest(http.MethodGet, "/api/v1/scenes", nil)
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK || rec.Header().Get("X-SpatialForge-Source") != "offline-fallback" {
		t.Fatalf("expected offline fallback 200, got %d (%s)", rec.Code, rec.Header().Get("X-SpatialForge-Source"))
	}

	// 3. Generate returns structured offline SSE event when no worker is available
	req = httptest.NewRequest(http.MethodPost, "/api/v1/generate", strings.NewReader(`{"prompt":"test"}`))
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusServiceUnavailable || !strings.Contains(rec.Body.String(), "data: ") {
		t.Fatalf("expected offline SSE notice, got %d %s", rec.Code, rec.Body.String())
	}

	// 4. Prometheus /metrics reports counters
	req = httptest.NewRequest(http.MethodGet, "/metrics", nil)
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, req)
	if !strings.Contains(rec.Body.String(), "spatialforge_fallback_serves_total 2") {
		t.Fatalf("unexpected metrics output:\n%s", rec.Body.String())
	}
}

func TestLiveColabWorkerRegistrationSSEProxyAndCircuitBreaker(t *testing.T) {
	// Mock Colab Pro+ Python Worker
	mockColab := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/health":
			w.Header().Set("Content-Type", "application/json")
			_, _ = w.Write([]byte(`{"status":"ok","hardware":{"device_name":"NVIDIA A100-SXM4-40GB","total_vram_gb":40.0}}`))
		case "/api/v1/generate":
			w.Header().Set("Content-Type", "text/event-stream")
			flusher, _ := w.(http.Flusher)
			fmt.Fprint(w, "event: planning\ndata: {\"phase\":\"planning\",\"progress\":0.2,\"message\":\"Planning\"}\n\n")
			if flusher != nil {
				flusher.Flush()
			}
			fmt.Fprint(w, "event: ready\ndata: {\"phase\":\"ready\",\"progress\":1.0,\"message\":\"Done\"}\n\n")
		default:
			http.NotFound(w, r)
		}
	}))
	defer mockColab.Close()

	docs := setupTestDocs(t)
	reg := registry.New(2, time.Second)
	gw := server.New(server.Config{DocsDir: docs, RateLimitRPS: 50, RateLimitBurst: 50}, reg)

	// Register worker via internal HTTP endpoint
	regBody, _ := json.Marshal(map[string]any{
		"worker_id": "colab-a100-01",
		"base_url":  mockColab.URL,
		"gpu_name":  "NVIDIA A100",
		"vram_gb":   40.0,
	})
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/internal/workers/register", bytes.NewReader(regBody)))
	if rec.Code != http.StatusCreated {
		t.Fatalf("expected 201 on worker registration, got %d", rec.Code)
	}

	// Probe health updates hardware info
	reg.ProbeAll(context.Background())
	wNode := reg.SelectHealthy()
	if wNode == nil || !strings.Contains(wNode.GPUName, "A100-SXM4-40GB") {
		t.Fatalf("expected updated A100 GPU info, got %+v", wNode)
	}

	// Stream SSE through Go proxy
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/generate", strings.NewReader(`{"prompt":"studio"}`)))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), `"phase":"ready"`) {
		t.Fatalf("expected proxied SSE stream, got %d: %s", rec.Code, rec.Body.String())
	}

	// Trigger circuit breaker by recording failures
	reg.RecordFailure("colab-a100-01")
	reg.RecordFailure("colab-a100-01")
	if reg.SelectHealthy() != nil {
		t.Fatal("expected circuit breaker to open after 2 consecutive failures")
	}
}

func TestTokenBucketRateLimiter(t *testing.T) {
	docs := setupTestDocs(t)
	reg := registry.New(2, time.Second)
	gw := server.New(server.Config{DocsDir: docs, RateLimitRPS: 1, RateLimitBurst: 2}, reg)

	for i := 0; i < 2; i++ {
		rec := httptest.NewRecorder()
		gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/healthz", nil))
		if rec.Code != http.StatusOK {
			t.Fatalf("burst request %d expected 200, got %d", i, rec.Code)
		}
	}
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/healthz", nil))
	if rec.Code != http.StatusTooManyRequests {
		t.Fatalf("expected 429 after burst exhausted, got %d", rec.Code)
	}
}

func TestStoreNavigationAndKitchenAuditEndpoints(t *testing.T) {
	docs := setupTestDocs(t)
	reg := registry.New(2, time.Second)
	gw := server.New(server.Config{DocsDir: docs, RateLimitRPS: 50, RateLimitBurst: 50}, reg)

	// Rider navigation route endpoint
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/v1/stores/mall_b1_coffee/navigation", nil))
	if rec.Code != http.StatusOK || rec.Header().Get("X-SpatialForge-Source") != "offline-fallback" {
		t.Fatalf("expected 200 offline fallback for navigation, got %d", rec.Code)
	}
	if !strings.Contains(rec.Body.String(), `"pickup_window_code":"A04"`) || !strings.Contains(rec.Body.String(), `"total_distance_m":16.8`) {
		t.Fatalf("unexpected navigation payload: %s", rec.Body.String())
	}

	// Consumer open-kitchen audit endpoint
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/v1/stores/mall_b1_coffee/audit", nil))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), `"Open Kitchen Bench"`) {
		t.Fatalf("unexpected audit payload (%d): %s", rec.Code, rec.Body.String())
	}

	// Real-video topological portal endpoint
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/v1/stores/mall_b1_coffee/portals", nil))
	if rec.Code != http.StatusOK || rec.Header().Get("X-SpatialForge-Source") != "offline-fallback" {
		t.Fatalf("unexpected portals response (%d): %s", rec.Code, rec.Body.String())
	}
}

func TestBlueprintValidationEndpoint(t *testing.T) {
	docs := setupTestDocs(t)
	reg := registry.New(2, time.Second)
	gw := server.New(server.Config{DocsDir: docs, RateLimitRPS: 50, RateLimitBurst: 50}, reg)

	// 1. Valid self-serve store blueprint returns 200 with 0 collisions and LOD budget
	validPayload := `{
		"scene_id": "b1_tea_shop",
		"store_name": "B1 Craft Tea Bar",
		"store_name_zh": "地下街手作茶饮",
		"signage_text": "手作鲜茶",
		"archetype": "underground_mall_b1",
		"primary_color": "#ea580c",
		"floor_tag": "B1-16",
		"pickup_window_code": "T16",
		"waypoints": [
			{"label": "① 地铁7号口", "instruction": "乘下行扶梯至B1", "zone": "corridor", "distance_from_start_m": 0},
			{"label": "② 连廊拐角", "instruction": "右转直行15米", "zone": "entrance", "distance_from_start_m": 15},
			{"label": "③ 取餐窗 T16", "instruction": "凭尾号快速取餐", "zone": "pickup", "distance_from_start_m": 24}
		],
		"audit_items": [
			{"area_name": "明厨制茶台", "summary": "不锈钢冰槽洁净", "score": 97}
		]
	}`
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/blueprints/validate", strings.NewReader(validPayload)))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 for valid blueprint, got %d: %s", rec.Code, rec.Body.String())
	}
	var okResp map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &okResp); err != nil {
		t.Fatalf("failed to parse validation response: %v", err)
	}
	if okResp["valid"] != true || okResp["collisions_detected"].(float64) != 0 {
		t.Fatalf("unexpected validation payload: %+v", okResp)
	}

	// 2. Overlapping external hero prop is flagged by AABB collision pre-check
	overlapPayload := `{
		"scene_id": "overlap_check",
		"store_name": "Overlap Check",
		"signage_text": "Overlap",
		"archetype": "urban_village_street",
		"primary_color": "#167644",
		"pickup_window_code": "A01",
		"waypoints": [
			{"label": "1", "instruction": "A"},
			{"label": "2", "instruction": "B"},
			{"label": "3", "instruction": "C"}
		],
		"hero_props": [
			{"id": "blocked_prop", "name": "Prop", "position": {"x": 1.22, "y": 0, "z": 0.72}, "target_height_m": 1.2}
		]
	}`
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/blueprints/validate", strings.NewReader(overlapPayload)))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 with collision report, got %d: %s", rec.Code, rec.Body.String())
	}
	if !strings.Contains(rec.Body.String(), `"collisions_detected":1`) {
		t.Fatalf("expected 1 detected collision, got %s", rec.Body.String())
	}

	// 3. Invalid blueprint returns 400 with structured error list
	invalidPayload := `{"archetype":"unknown_type","store_name":"","signage_text":"","primary_color":"green","waypoints":[]}`
	rec = httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/blueprints/validate", strings.NewReader(invalidPayload)))
	if rec.Code != http.StatusBadRequest || !strings.Contains(rec.Body.String(), `"valid":false`) {
		t.Fatalf("expected 400 invalid blueprint, got %d: %s", rec.Code, rec.Body.String())
	}
}
