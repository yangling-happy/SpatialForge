package server

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"sync"
	"testing"
	"time"

	"github.com/yangling-happy/SpatialForge/gateway-go/internal/registry"
)

func newMCPTestGateway(t *testing.T) *Gateway {
	t.Helper()
	docsDir, err := filepath.Abs("../../../docs")
	if err != nil {
		t.Fatalf("resolve docs dir: %v", err)
	}
	reg := registry.New(3, time.Second)
	return New(Config{DocsDir: docsDir, RateLimitRPS: 500, RateLimitBurst: 1000}, reg)
}

func postMCP(t *testing.T, gw *Gateway, payload any) jsonRPCResponse {
	t.Helper()
	b, err := json.Marshal(payload)
	if err != nil {
		t.Fatalf("marshal rpc: %v", err)
	}
	req := httptest.NewRequest(http.MethodPost, "/mcp", bytes.NewReader(b))
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected HTTP 200 for /mcp, got %d: %s", rec.Code, rec.Body.String())
	}
	var resp jsonRPCResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &resp); err != nil {
		t.Fatalf("decode rpc response: %v (%s)", err, rec.Body.String())
	}
	return resp
}

func TestMCPDiscoveryAndHandshake(t *testing.T) {
	gw := newMCPTestGateway(t)

	// GET /mcp returns transport discovery metadata
	getReq := httptest.NewRequest(http.MethodGet, "/mcp", nil)
	getRec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(getRec, getReq)
	if getRec.Code != http.StatusOK {
		t.Fatalf("GET /mcp expected 200, got %d", getRec.Code)
	}

	// initialize
	initResp := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0",
		"id":      1,
		"method":  "initialize",
		"params":  map[string]any{"protocolVersion": "2025-06-18"},
	})
	if initResp.Error != nil {
		t.Fatalf("initialize failed: %+v", initResp.Error)
	}
	resMap := initResp.Result.(map[string]any)
	if resMap["protocolVersion"] != mcpProtocolVersion {
		t.Fatalf("unexpected protocolVersion: %v", resMap["protocolVersion"])
	}

	// notifications/initialized returns 202 Accepted with empty body
	notifReq := httptest.NewRequest(http.MethodPost, "/mcp", bytes.NewBufferString(`{"jsonrpc":"2.0","method":"notifications/initialized"}`))
	notifRec := httptest.NewRecorder()
	gw.Handler().ServeHTTP(notifRec, notifReq)
	if notifRec.Code != http.StatusAccepted {
		t.Fatalf("expected 202 for notification, got %d", notifRec.Code)
	}

	// tools/list returns strictly 7 slim tools + MCP App _meta on viewer tools
	listResp := postMCP(t, gw, map[string]any{"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
	tools := listResp.Result.(map[string]any)["tools"].([]any)
	if len(tools) != 7 {
		t.Fatalf("expected strictly 7 MCP tools, got %d", len(tools))
	}
	foundViewerMeta := false
	for _, raw := range tools {
		tool := raw.(map[string]any)
		if tool["name"] == "get_store_viewer" {
			meta := tool["_meta"].(map[string]any)
			ui := meta["ui"].(map[string]any)
			if ui["resourceUri"] == mcpAppResourceURI {
				foundViewerMeta = true
			}
		}
	}
	if !foundViewerMeta {
		t.Fatalf("expected get_store_viewer to declare _meta.ui.resourceUri=%s", mcpAppResourceURI)
	}
}

func TestMCPToolCallsAndErrors(t *testing.T) {
	gw := newMCPTestGateway(t)

	// 1. list_stores
	r1 := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 10, "method": "tools/call",
		"params": map[string]any{"name": "list_stores", "arguments": map[string]any{}},
	})
	sc1 := r1.Result.(map[string]any)["structuredContent"].(map[string]any)
	if sc1["total"].(float64) < 6 {
		t.Fatalf("expected >=6 stores, got %v", sc1["total"])
	}

	// 2. inspect_store_spatial
	r2 := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 11, "method": "tools/call",
		"params": map[string]any{"name": "inspect_store_spatial", "arguments": map[string]any{"scene_id": "real_sh_mall"}},
	})
	sc2 := r2.Result.(map[string]any)["structuredContent"].(map[string]any)
	if sc2["scene_id"] != "real_sh_mall" {
		t.Fatalf("unexpected scene_id: %v", sc2["scene_id"])
	}

	// 3. plan_last100m_route
	r3 := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 12, "method": "tools/call",
		"params": map[string]any{
			"name":      "plan_last100m_route",
			"arguments": map[string]any{"scene_id": "real_sh_mall", "start_step": 2, "lod": "low"},
		},
	})
	sc3 := r3.Result.(map[string]any)["structuredContent"].(map[string]any)
	if sc3["viewer_resource_uri"] != mcpAppResourceURI {
		t.Fatalf("missing viewer_resource_uri on plan_last100m_route")
	}

	// 4. validate_store_blueprint
	r4 := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 13, "method": "tools/call",
		"params": map[string]any{
			"name": "validate_store_blueprint",
			"arguments": map[string]any{
				"blueprint": map[string]any{
					"store_name":         "Test B1 Tea",
					"signage_text":       "B1 茶饮",
					"archetype":          "underground_mall_b1",
					"pickup_window_code": "T08",
					"waypoints": []map[string]any{
						{"label": "Exit 7", "instruction": "Walk down escalator"},
						{"label": "Corner", "instruction": "Turn right"},
						{"label": "Pickup", "instruction": "Window T08"},
					},
				},
			},
		},
	})
	sc4 := r4.Result.(map[string]any)["structuredContent"].(map[string]any)
	if valid, _ := sc4["valid"].(bool); !valid {
		t.Fatalf("expected valid blueprint, got %+v", sc4)
	}

	// 5. get_store_viewer with empty arguments (MCP Apps entrypoint requirement)
	r5 := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 14, "method": "tools/call",
		"params": map[string]any{"name": "get_store_viewer", "arguments": map[string]any{}},
	})
	sc5 := r5.Result.(map[string]any)["structuredContent"].(map[string]any)
	if sc5["scene_id"] != "real_sh_mall" || sc5["resource_uri"] != mcpAppResourceURI {
		t.Fatalf("unexpected default get_store_viewer output: %+v", sc5)
	}

	// 6. Unknown tool returns JSON-RPC -32601
	rUnknown := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 15, "method": "tools/call",
		"params": map[string]any{"name": "nonexistent_tool", "arguments": map[string]any{}},
	})
	if rUnknown.Error == nil || rUnknown.Error.Code != -32601 {
		t.Fatalf("expected -32601 for unknown tool, got %+v", rUnknown)
	}

	// 7. Invalid scene_id returns tool isError=true
	rBadScene := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 16, "method": "tools/call",
		"params": map[string]any{"name": "inspect_store_spatial", "arguments": map[string]any{"scene_id": "../etc/passwd"}},
	})
	if isErr, _ := rBadScene.Result.(map[string]any)["isError"].(bool); !isErr {
		t.Fatalf("expected isError=true on path traversal scene_id")
	}
}

func TestMCPResourcesAndConcurrentRace(t *testing.T) {
	gw := newMCPTestGateway(t)

	resList := postMCP(t, gw, map[string]any{"jsonrpc": "2.0", "id": 20, "method": "resources/list"})
	resources := resList.Result.(map[string]any)["resources"].([]any)
	if len(resources) < 3 {
		t.Fatalf("expected >=3 resources, got %d", len(resources))
	}

	readStores := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 21, "method": "resources/read",
		"params": map[string]any{"uri": "spatialforge://stores"},
	})
	if readStores.Error != nil {
		t.Fatalf("resources/read spatialforge://stores failed: %+v", readStores.Error)
	}

	readViewer := postMCP(t, gw, map[string]any{
		"jsonrpc": "2.0", "id": 22, "method": "resources/read",
		"params": map[string]any{"uri": mcpAppResourceURI},
	})
	if readViewer.Error != nil {
		t.Fatalf("resources/read %s failed: %+v", mcpAppResourceURI, readViewer.Error)
	}
	viewerContents := readViewer.Result.(map[string]any)["contents"].([]any)
	if len(viewerContents) != 1 || viewerContents[0].(map[string]any)["mimeType"] != "text/html;profile=mcp-app" {
		t.Fatalf("unexpected MCP App viewer resource payload: %+v", viewerContents)
	}

	// Race-safety stress check under concurrent MCP POST calls
	var wg sync.WaitGroup
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			resp := postMCP(t, gw, map[string]any{
				"jsonrpc": "2.0", "id": 100 + idx, "method": "tools/call",
				"params": map[string]any{"name": "list_stores", "arguments": map[string]any{}},
			})
			if resp.Error != nil {
				t.Errorf("concurrent MCP call %d failed: %+v", idx, resp.Error)
			}
		}(i)
	}
	wg.Wait()
}
