package server_test

import (
	"encoding/json"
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

type jsonSchemaDoc struct {
	Required   []string                 `json:"required"`
	Properties map[string]jsonSchemaProp `json:"properties"`
}

type jsonSchemaProp struct {
	Type       any                      `json:"type"`
	Enum       []string                 `json:"enum"`
	Required   []string                 `json:"required"`
	Properties map[string]jsonSchemaProp `json:"properties"`
}

func loadContractSchema(t *testing.T, name string) jsonSchemaDoc {
	t.Helper()
	p := filepath.Join("..", "..", "..", "contracts", name)
	raw, err := os.ReadFile(p)
	if err != nil {
		t.Fatalf("failed reading SSOT contract %s: %v", p, err)
	}
	var doc jsonSchemaDoc
	if err := json.Unmarshal(raw, &doc); err != nil {
		t.Fatalf("invalid contract JSON %s: %v", p, err)
	}
	return doc
}

func TestContractBlueprintValidationResponseMatchesSSOTSchema(t *testing.T) {
	bpSchema := loadContractSchema(t, "store-blueprint.schema.json")
	respSchema := loadContractSchema(t, "blueprint-validation.schema.json")

	// 1. Verify Go accepts every archetype declared in contracts/store-blueprint.schema.json
	archetypes := bpSchema.Properties["archetype"].Enum
	if len(archetypes) < 4 {
		t.Fatalf("expected >=4 archetypes in SSOT schema, got %v", archetypes)
	}

	docs := setupTestDocs(t)
	reg := registry.New(2, time.Second)
	gw := server.New(server.Config{DocsDir: docs, RateLimitRPS: 100, RateLimitBurst: 100}, reg)

	for _, arch := range archetypes {
		payload := `{
			"scene_id": "contract_` + arch + `",
			"store_name": "Contract Store",
			"store_name_zh": "契约校验门店",
			"signage_text": "契约门店",
			"archetype": "` + arch + `",
			"primary_color": "#167644",
			"floor_tag": "B1-01",
			"pickup_window_code": "A01",
			"waypoints": [
				{"label": "Step 1", "instruction": "Enter corridor", "zone": "corridor", "distance_from_start_m": 0},
				{"label": "Step 2", "instruction": "Turn right", "zone": "entrance", "distance_from_start_m": 10},
				{"label": "Step 3", "instruction": "Pickup window", "zone": "pickup", "distance_from_start_m": 18}
			]
		}`
		rec := httptest.NewRecorder()
		gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/blueprints/validate", strings.NewReader(payload)))
		if rec.Code != http.StatusOK {
			t.Fatalf("archetype %s failed validation: %d %s", arch, rec.Code, rec.Body.String())
		}

		var body map[string]any
		if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
			t.Fatalf("invalid JSON response for %s: %v", arch, err)
		}

		// Verify all top-level keys belong to contracts/blueprint-validation.schema.json
		for _, reqKey := range respSchema.Required {
			if _, ok := body[reqKey]; !ok {
				t.Fatalf("response for %s missing required schema key %q", arch, reqKey)
			}
		}
		for key := range body {
			if _, defined := respSchema.Properties[key]; !defined {
				t.Fatalf("response for %s emitted undocumented key %q not in blueprint-validation.schema.json", arch, key)
			}
		}

		// Verify nested estimated_lod required keys match SSOT contract 100%
		lodMap, ok := body["estimated_lod"].(map[string]any)
		if !ok {
			t.Fatalf("expected estimated_lod object for %s", arch)
		}
		for _, lodReq := range respSchema.Properties["estimated_lod"].Required {
			if _, exists := lodMap[lodReq]; !exists {
				t.Fatalf("estimated_lod for %s missing SSOT key %q", arch, lodReq)
			}
		}
	}

	// 2. Verify invalid payload response also adheres strictly to blueprint-validation.schema.json
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/blueprints/validate", strings.NewReader(`{"archetype":"bad"}`)))
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 on invalid archetype, got %d", rec.Code)
	}
	var errBody map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &errBody); err != nil {
		t.Fatalf("invalid error JSON: %v", err)
	}
	for key := range errBody {
		if _, defined := respSchema.Properties[key]; !defined {
			t.Fatalf("error response emitted undocumented key %q not in blueprint-validation.schema.json", key)
		}
	}
}

func TestContractEmbeddedSpecsExactParityWithRepoContracts(t *testing.T) {
	pairs := []string{
		"archetype-specs.json",
		"mcp-tools.json",
	}
	for _, name := range pairs {
		repoBytes, err := os.ReadFile(filepath.Join("..", "..", "..", "contracts", name))
		if err != nil {
			t.Fatalf("failed reading repo SSOT contract %s: %v", name, err)
		}
		embedBytes, err := os.ReadFile(filepath.Join("specs", name))
		if err != nil {
			t.Fatalf("failed reading Go embedded spec %s: %v", name, err)
		}
		if string(repoBytes) != string(embedBytes) {
			t.Fatalf("DRIFT DETECTED: gateway-go/internal/server/specs/%s differs from contracts/%s — copy contracts/%s into gateway-go/internal/server/specs/", name, name, name)
		}
	}
}
