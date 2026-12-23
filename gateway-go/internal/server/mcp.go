package server

import (
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

const (
	mcpProtocolVersion = "2025-06-18"
	mcpAppResourceURI  = "ui://spatialforge/store-viewer"
	mcpPagesBaseURL    = "https://yangling-happy.github.io/SpatialForge"
)

type jsonRPCRequest struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      any             `json:"id,omitempty"`
	Method  string          `json:"method"`
	Params  json.RawMessage `json:"params,omitempty"`
}

type jsonRPCError struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
}

type jsonRPCResponse struct {
	JSONRPC string        `json:"jsonrpc"`
	ID      any           `json:"id"`
	Result  any           `json:"result,omitempty"`
	Error   *jsonRPCError `json:"error,omitempty"`
}

func mcpToolDefinitions() []map[string]any {
	viewerMeta := map[string]any{
		"ui":             map[string]any{"resourceUri": mcpAppResourceURI},
		"ui/resourceUri": mcpAppResourceURI,
	}
	return []map[string]any{
		{
			"name":        "list_stores",
			"title":       "List 3D Stores",
			"description": "List registered 3D stores with LOD sizes (KB), hygiene scores, pickup codes, and deep links.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"scene_type": map[string]any{
						"type": "string",
						"enum": []string{"real_video_architecture", "synthetic_store"},
					},
				},
				"additionalProperties": false,
			},
		},
		{
			"name":        "inspect_store_spatial",
			"title":       "Inspect Store 3D Spatial Layout",
			"description": "Inspect a store's 3D room bounds, landmarks, open-kitchen audit items, and privacy-masked keyframes.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"scene_id": map[string]any{"type": "string"},
				},
				"required":             []string{"scene_id"},
				"additionalProperties": false,
			},
		},
		{
			"name":        "plan_last100m_route",
			"title":       "Plan Last-100m Route",
			"description": "Plan step-by-step last-100m indoor/alley route with 3D turn hints, distance, walking seconds, and interactive 3D card.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"scene_id":   map[string]any{"type": "string"},
					"start_step": map[string]any{"type": "integer", "minimum": 1, "default": 1},
					"lod":        map[string]any{"type": "string", "enum": []string{"high", "mid", "low"}, "default": "low"},
					"mode":       map[string]any{"type": "string", "enum": []string{"rider", "consumer"}, "default": "rider"},
				},
				"required":             []string{"scene_id"},
				"additionalProperties": false,
			},
			"_meta": viewerMeta,
		},
		{
			"name":        "validate_store_blueprint",
			"title":       "Validate Store Blueprint",
			"description": "Validate a StoreBlueprint JSON against SpatialForge contracts, run AABB collision pre-check, and estimate 3-tier LOD sizes.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"blueprint": map[string]any{"type": "object"},
				},
				"required":             []string{"blueprint"},
				"additionalProperties": false,
			},
		},
		{
			"name":        "onboard_store",
			"title":       "Onboard Store to 3D",
			"description": "Dry-run validate a StoreBlueprint or return the recommended CLI command to bake 3-tier LOD GLB assets.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"blueprint": map[string]any{"type": "object"},
					"name":      map[string]any{"type": "string"},
					"archetype": map[string]any{"type": "string", "enum": []string{"urban_village_street", "underground_mall_b1", "hutong_courtyard", "mall_open_kitchen"}, "default": "urban_village_street"},
					"signage":   map[string]any{"type": "string"},
					"floor":     map[string]any{"type": "string"},
					"pickup":    map[string]any{"type": "string", "default": "A01"},
					"dry_run":   map[string]any{"type": "boolean", "default": true},
				},
				"additionalProperties": false,
			},
		},
		{
			"name":        "get_store_viewer",
			"title":       "Open Interactive 3D Store Viewer",
			"description": "Return camera pose, deep link, and interactive MCP App 3D store viewer for any store, mode, and LOD tier.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"scene_id":     map[string]any{"type": "string", "default": "real_sh_mall"},
					"mode":         map[string]any{"type": "string", "enum": []string{"rider", "consumer"}, "default": "rider"},
					"lod":          map[string]any{"type": "string", "enum": []string{"high", "mid", "low"}, "default": "low"},
					"lang":         map[string]any{"type": "string", "enum": []string{"zh-CN", "en", "ja"}, "default": "zh-CN"},
					"focus_target": map[string]any{"type": "string"},
				},
				"additionalProperties": false,
			},
			"_meta": viewerMeta,
		},
		{
			"name":        "run_spatial_bench",
			"title":       "Run SpatialForge Agent Bench",
			"description": "Return latest reproducible zero-key offline SpatialForge Agent Bench summary (Vision-Only vs Hybrid Vision+MCP).",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"provider": map[string]any{"type": "string", "default": "mock_hybrid_mcp"},
				},
				"additionalProperties": false,
			},
		},
	}
}

func (g *Gateway) handleMCPGet(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"name":             "spatialforge-go-mcp",
		"version":          "0.3.0",
		"protocol_version": mcpProtocolVersion,
		"transport":        "streamable-http",
		"endpoint":         "/mcp",
		"tools_count":      len(mcpToolDefinitions()),
		"mcp_app_uri":      mcpAppResourceURI,
	})
}

func (g *Gateway) handleMCPPost(w http.ResponseWriter, r *http.Request) {
	var req jsonRPCRequest
	if err := json.NewDecoder(io.LimitReader(r.Body, 1<<19)).Decode(&req); err != nil {
		writeJSON(w, http.StatusOK, jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      nil,
			Error:   &jsonRPCError{Code: -32700, Message: "Parse error: invalid JSON body"},
		})
		return
	}
	if req.JSONRPC != "2.0" {
		writeJSON(w, http.StatusOK, jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Error:   &jsonRPCError{Code: -32600, Message: "Invalid JSON-RPC 2.0 request"},
		})
		return
	}

	if req.Method == "notifications/initialized" || (req.ID == nil && strings.HasPrefix(req.Method, "notifications/")) {
		w.WriteHeader(http.StatusAccepted)
		return
	}

	resp := g.dispatchMCP(req)
	writeJSON(w, http.StatusOK, resp)
}

func (g *Gateway) dispatchMCP(req jsonRPCRequest) jsonRPCResponse {
	switch req.Method {
	case "initialize":
		return jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result: map[string]any{
				"protocolVersion": mcpProtocolVersion,
				"capabilities": map[string]any{
					"tools":     map[string]any{"listChanged": false},
					"resources": map[string]any{"subscribe": false, "listChanged": false},
				},
				"serverInfo": map[string]any{
					"name":    "spatialforge-go-mcp",
					"version": "0.3.0",
				},
				"instructions": "SpatialForge 3D store maps, last-100m routing, blueprint validation, MCP App viewer, and Agent Bench.",
			},
		}
	case "ping":
		return jsonRPCResponse{JSONRPC: "2.0", ID: req.ID, Result: map[string]any{}}
	case "tools/list":
		return jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result:  map[string]any{"tools": mcpToolDefinitions()},
		}
	case "resources/list":
		return jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result:  map[string]any{"resources": g.mcpListResources()},
		}
	case "resources/templates/list":
		return jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result: map[string]any{
				"resourceTemplates": []map[string]any{
					{
						"uriTemplate": "spatialforge://store/{scene_id}",
						"name":        "SpatialForge Store Spatial Manifest",
						"description": "3D bounds, objects, open-kitchen audit, and keyframes for a specific scene_id.",
						"mimeType":    "application/json",
					},
				},
			},
		}
	case "resources/read":
		var params struct {
			URI string `json:"uri"`
		}
		if err := json.Unmarshal(req.Params, &params); err != nil || strings.TrimSpace(params.URI) == "" {
			return jsonRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Error:   &jsonRPCError{Code: -32602, Message: "Missing resource uri"},
			}
		}
		res, err := g.mcpReadResource(params.URI)
		if err != nil {
			return jsonRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Error:   &jsonRPCError{Code: -32002, Message: err.Error()},
			}
		}
		return jsonRPCResponse{JSONRPC: "2.0", ID: req.ID, Result: res}
	case "tools/call":
		var params struct {
			Name      string         `json:"name"`
			Arguments map[string]any `json:"arguments"`
		}
		if err := json.Unmarshal(req.Params, &params); err != nil || strings.TrimSpace(params.Name) == "" {
			return jsonRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Error:   &jsonRPCError{Code: -32602, Message: "Missing tool name"},
			}
		}
		res, known := g.mcpCallTool(params.Name, params.Arguments)
		if !known {
			return jsonRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Error:   &jsonRPCError{Code: -32601, Message: "Unknown tool: " + params.Name},
			}
		}
		return jsonRPCResponse{JSONRPC: "2.0", ID: req.ID, Result: res}
	default:
		return jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Error:   &jsonRPCError{Code: -32601, Message: "Method not found: " + req.Method},
		}
	}
}

func (g *Gateway) mcpListResources() []map[string]any {
	resources := []map[string]any{
		{
			"uri":         "spatialforge://stores",
			"name":        "SpatialForge 3D Store Catalog",
			"description": "Registered 3D stores with LOD budgets and hygiene scores.",
			"mimeType":    "application/json",
		},
		{
			"uri":         mcpAppResourceURI,
			"name":        "SpatialForge Interactive 3D Store Viewer",
			"description": "Lightweight Three.js MCP App card for 360-degree store exploration.",
			"mimeType":    "text/html;profile=mcp-app",
			"_meta": map[string]any{
				"ui": map[string]any{
					"prefersBorder": false,
					"csp": map[string]any{
						"connectDomains":  []string{mcpPagesBaseURL},
						"resourceDomains": []string{"https://cdn.jsdelivr.net", mcpPagesBaseURL},
					},
				},
			},
		},
	}
	if stores, err := g.mcpReadStores(""); err == nil {
		if list, ok := stores["stores"].([]map[string]any); ok {
			for _, st := range list {
				sid, _ := st["scene_id"].(string)
				name, _ := st["store_name_zh"].(string)
				if name == "" {
					name = sid
				}
				resources = append(resources, map[string]any{
					"uri":      "spatialforge://store/" + sid,
					"name":     name,
					"mimeType": "application/json",
				})
			}
		}
	}
	return resources
}

func (g *Gateway) mcpReadResource(uri string) (map[string]any, error) {
	if uri == "spatialforge://stores" {
		data, err := g.mcpReadStores("")
		if err != nil {
			return nil, err
		}
		b, _ := json.MarshalIndent(data, "", "  ")
		return map[string]any{
			"contents": []map[string]any{
				{"uri": uri, "mimeType": "application/json", "text": string(b)},
			},
		}, nil
	}
	if strings.HasPrefix(uri, "spatialforge://store/") {
		sid := strings.Trim(strings.TrimPrefix(uri, "spatialforge://store/"), "/")
		data, err := g.mcpInspectStore(sid)
		if err != nil {
			return nil, err
		}
		b, _ := json.MarshalIndent(data, "", "  ")
		return map[string]any{
			"contents": []map[string]any{
				{"uri": uri, "mimeType": "application/json", "text": string(b)},
			},
		}, nil
	}
	if uri == mcpAppResourceURI {
		raw, err := os.ReadFile(filepath.Join(g.cfg.DocsDir, "mcp-app", "store-viewer.html"))
		if err != nil {
			return nil, fmt.Errorf("MCP App HTML not found: %w", err)
		}
		return map[string]any{
			"contents": []map[string]any{
				{"uri": uri, "mimeType": "text/html;profile=mcp-app", "text": string(raw)},
			},
		}, nil
	}
	return nil, fmt.Errorf("unknown resource URI: %s", uri)
}

func mcpToolResult(data any, err error) map[string]any {
	if err != nil {
		b, _ := json.Marshal(map[string]string{"error": err.Error()})
		return map[string]any{
			"content": []map[string]any{{"type": "text", "text": string(b)}},
			"isError": true,
		}
	}
	b, _ := json.MarshalIndent(data, "", "  ")
	return map[string]any{
		"content":           []map[string]any{{"type": "text", "text": string(b)}},
		"structuredContent": data,
		"isError":           false,
	}
}

func mcpStringArg(args map[string]any, key, def string) string {
	if v, ok := args[key].(string); ok && strings.TrimSpace(v) != "" {
		return strings.TrimSpace(v)
	}
	return def
}

func mcpIntArg(args map[string]any, key string, def int) int {
	if v, ok := args[key].(float64); ok {
		return int(v)
	}
	return def
}

func (g *Gateway) mcpCallTool(name string, args map[string]any) (map[string]any, bool) {
	if args == nil {
		args = map[string]any{}
	}
	switch name {
	case "list_stores":
		data, err := g.mcpReadStores(mcpStringArg(args, "scene_type", ""))
		return mcpToolResult(data, err), true
	case "inspect_store_spatial":
		sid := mcpStringArg(args, "scene_id", "")
		if sid == "" {
			return mcpToolResult(nil, fmt.Errorf("missing required parameter: scene_id")), true
		}
		data, err := g.mcpInspectStore(sid)
		return mcpToolResult(data, err), true
	case "plan_last100m_route":
		sid := mcpStringArg(args, "scene_id", "")
		if sid == "" {
			return mcpToolResult(nil, fmt.Errorf("missing required parameter: scene_id")), true
		}
		data, err := g.mcpPlanRoute(
			sid,
			mcpIntArg(args, "start_step", 1),
			mcpStringArg(args, "lod", "low"),
			mcpStringArg(args, "mode", "rider"),
		)
		return mcpToolResult(data, err), true
	case "validate_store_blueprint":
		bpRaw, ok := args["blueprint"]
		if !ok {
			return mcpToolResult(nil, fmt.Errorf("missing required parameter: blueprint")), true
		}
		b, err := json.Marshal(bpRaw)
		if err != nil {
			return mcpToolResult(nil, err), true
		}
		var req blueprintValidateRequest
		if err := json.Unmarshal(b, &req); err != nil {
			return mcpToolResult(nil, fmt.Errorf("invalid blueprint object: %w", err)), true
		}
		_, payload := evaluateBlueprintRequest(req)
		return mcpToolResult(payload, nil), true
	case "onboard_store":
		req := blueprintValidateRequest{
			StoreName:        mcpStringArg(args, "name", ""),
			StoreNameZh:      mcpStringArg(args, "name", ""),
			SignageText:      mcpStringArg(args, "signage", mcpStringArg(args, "name", "")),
			Archetype:        mcpStringArg(args, "archetype", "urban_village_street"),
			FloorTag:         mcpStringArg(args, "floor", "B1-08"),
			PickupWindowCode: mcpStringArg(args, "pickup", "A01"),
			Waypoints: []blueprintWaypointReq{
				{Label: "Entrance", Instruction: "Enter approach corridor", Zone: "entrance"},
				{Label: "Landmark", Instruction: "Follow signage to counter", Zone: "corridor"},
				{Label: "Pickup", Instruction: "Collect order at pickup window", Zone: "pickup"},
			},
		}
		if bpRaw, ok := args["blueprint"]; ok {
			b, _ := json.Marshal(bpRaw)
			_ = json.Unmarshal(b, &req)
		}
		_, validation := evaluateBlueprintRequest(req)
		status := "ready_to_onboard"
		if valid, _ := validation["valid"].(bool); !valid {
			status = "validation_failed"
		}
		return mcpToolResult(map[string]any{
			"dry_run":    true,
			"status":     status,
			"validation": validation,
			"note":       "Go edge gateway validates blueprints instantaneously; run recommended_command or Python CLI with dry_run=false to bake GLB files.",
		}, nil), true
	case "get_store_viewer":
		data, err := g.mcpStoreViewer(
			mcpStringArg(args, "scene_id", "real_sh_mall"),
			mcpStringArg(args, "mode", "rider"),
			mcpStringArg(args, "lod", "low"),
			mcpStringArg(args, "lang", "zh-CN"),
			mcpStringArg(args, "focus_target", ""),
		)
		return mcpToolResult(data, err), true
	case "run_spatial_bench":
		data, err := g.mcpReadBenchSummary(mcpStringArg(args, "provider", "mock_hybrid_mcp"))
		return mcpToolResult(data, err), true
	default:
		return nil, false
	}
}

func mcpDeepLink(sceneID, mode, lod, lang string) string {
	q := url.Values{}
	q.Set("scene", sceneID)
	q.Set("mode", mode)
	q.Set("lod", lod)
	q.Set("lang", lang)
	return mcpPagesBaseURL + "/?" + q.Encode()
}

func mcpAppLink(sceneID, mode, lod, lang string) string {
	q := url.Values{}
	q.Set("scene", sceneID)
	q.Set("mode", mode)
	q.Set("lod", lod)
	q.Set("lang", lang)
	return mcpPagesBaseURL + "/mcp-app/store-viewer.html?" + q.Encode()
}

func (g *Gateway) loadSceneMap(sceneID string) (map[string]any, error) {
	clean := strings.TrimSpace(sceneID)
	if !validSceneIDRe.MatchString(clean) {
		return nil, fmt.Errorf("invalid scene_id: %s", sceneID)
	}
	raw, err := os.ReadFile(filepath.Join(g.cfg.DocsDir, "scenes", clean, "scene.json"))
	if err != nil {
		return nil, fmt.Errorf("store scene '%s' not found", clean)
	}
	var m map[string]any
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, fmt.Errorf("corrupted manifest for '%s'", clean)
	}
	return m, nil
}

func (g *Gateway) mcpReadStores(sceneType string) (map[string]any, error) {
	raw, err := os.ReadFile(filepath.Join(g.cfg.DocsDir, "scenes", "catalog.json"))
	if err != nil {
		return nil, fmt.Errorf("catalog.json not found")
	}
	var cat struct {
		Scenes []map[string]any `json:"scenes"`
	}
	if err := json.Unmarshal(raw, &cat); err != nil {
		return nil, err
	}
	out := make([]map[string]any, 0, len(cat.Scenes))
	for _, s := range cat.Scenes {
		st, _ := s["scene_type"].(string)
		if st == "" {
			st = "synthetic_store"
		}
		if sceneType != "" && st != sceneType {
			continue
		}
		sid, _ := s["scene_id"].(string)
		meta, _ := s["store_meta"].(map[string]any)
		bench, _ := s["benchmark"].(map[string]any)
		lowB, _ := bench["low_total_bytes"].(float64)
		highB, _ := bench["high_total_bytes"].(float64)
		midB, _ := bench["mid_total_bytes"].(float64)
		out = append(out, map[string]any{
			"scene_id":           sid,
			"scene_type":         st,
			"store_name":         meta["store_name"],
			"store_name_zh":      meta["store_name_zh"],
			"floor_tag":          meta["floor_tag"],
			"pickup_window_code": meta["pickup_window_code"],
			"hygiene_grade":      meta["hygiene_grade"],
			"hygiene_score":      meta["hygiene_score"],
			"object_count":       s["object_count"],
			"lod_kb": map[string]any{
				"high":              math.Round(highB/102.4) / 10,
				"mid":               math.Round(midB/102.4) / 10,
				"low":               math.Round(lowB/102.4) / 10,
				"low_reduction_pct": bench["low_size_reduction_pct"],
			},
			"deep_link":   mcpDeepLink(sid, "rider", "low", "zh-CN"),
			"mcp_app_url": mcpAppLink(sid, "rider", "low", "zh-CN"),
		})
	}
	return map[string]any{"total": len(out), "stores": out}, nil
}

func (g *Gateway) mcpInspectStore(sceneID string) (map[string]any, error) {
	m, err := g.loadSceneMap(sceneID)
	if err != nil {
		return nil, err
	}
	rawObjs, _ := m["objects"].([]any)
	objs := make([]map[string]any, 0, len(rawObjs))
	for _, it := range rawObjs {
		o, ok := it.(map[string]any)
		if !ok {
			continue
		}
		tr, _ := o["transform"].(map[string]any)
		objs = append(objs, map[string]any{
			"id":       o["id"],
			"name":     o["name"],
			"category": o["category"],
			"position": tr["position"],
			"bbox":     o["bbox"],
			"tags":     o["tags"],
		})
	}
	return map[string]any{
		"scene_id":         sceneID,
		"scene_type":       m["scene_type"],
		"title":            m["title"],
		"room_bounds":      m["room_bounds"],
		"store_meta":       m["store_meta"],
		"object_count":     len(objs),
		"objects":          objs,
		"kitchen_audit":    m["kitchen_audit"],
		"source_keyframes": m["source_keyframes"],
		"deep_link":        mcpDeepLink(sceneID, "rider", "low", "zh-CN"),
		"mcp_app_url":      mcpAppLink(sceneID, "rider", "low", "zh-CN"),
	}, nil
}

func (g *Gateway) mcpPlanRoute(sceneID string, startStep int, lod, mode string) (map[string]any, error) {
	if lod != "high" && lod != "mid" && lod != "low" {
		return nil, fmt.Errorf("invalid lod: %s", lod)
	}
	if mode != "rider" && mode != "consumer" {
		return nil, fmt.Errorf("invalid mode: %s", mode)
	}
	m, err := g.loadSceneMap(sceneID)
	if err != nil {
		return nil, err
	}
	nav, _ := m["navigation_route"].(map[string]any)
	rawWps, _ := nav["waypoints"].([]any)
	if len(rawWps) == 0 {
		return nil, fmt.Errorf("no waypoints found for %s", sceneID)
	}
	wps := make([]map[string]any, 0, len(rawWps))
	for _, w := range rawWps {
		if wm, ok := w.(map[string]any); ok {
			wps = append(wps, wm)
		}
	}
	sort.Slice(wps, func(i, j int) bool {
		a, _ := wps[i]["step_index"].(float64)
		b, _ := wps[j]["step_index"].(float64)
		return a < b
	})
	idx0 := startStep - 1
	if idx0 < 0 {
		idx0 = 0
	}
	if idx0 >= len(wps) {
		idx0 = len(wps) - 1
	}
	startDist, _ := wps[idx0]["distance_from_start_m"].(float64)
	endDist, _ := wps[len(wps)-1]["distance_from_start_m"].(float64)
	rem := math.Max(0, math.Round((endDist-startDist)*100)/100)
	estSec := int(math.Max(5, math.Round(rem/1.15)))

	steps := make([]map[string]any, 0, len(wps)-idx0)
	for i := idx0; i < len(wps); i++ {
		maneuver := "straight"
		if i == 0 {
			maneuver = "enter"
		} else if i == len(wps)-1 {
			maneuver = "arrive_pickup"
		}
		steps = append(steps, map[string]any{
			"step_index":            wps[i]["step_index"],
			"id":                    wps[i]["id"],
			"label":                 wps[i]["label"],
			"instruction":           wps[i]["instruction"],
			"zone":                  wps[i]["zone"],
			"maneuver":              maneuver,
			"distance_from_start_m": wps[i]["distance_from_start_m"],
			"position":              wps[i]["position"],
			"look_at":               wps[i]["look_at"],
		})
	}
	meta, _ := m["store_meta"].(map[string]any)
	return map[string]any{
		"scene_id":             sceneID,
		"store_name":           meta["store_name_zh"],
		"floor_tag":            meta["floor_tag"],
		"pickup_window_code":   meta["pickup_window_code"],
		"mode":                 mode,
		"lod":                  lod,
		"start_step":           idx0 + 1,
		"total_steps":          len(wps),
		"remaining_distance_m": rem,
		"estimated_walk_sec":   estSec,
		"steps":                steps,
		"deep_link":            mcpDeepLink(sceneID, mode, lod, "zh-CN"),
		"mcp_app_url":          mcpAppLink(sceneID, mode, lod, "zh-CN"),
		"viewer_resource_uri":  mcpAppResourceURI,
	}, nil
}

func (g *Gateway) mcpStoreViewer(sceneID, mode, lod, lang, focusTarget string) (map[string]any, error) {
	m, err := g.loadSceneMap(sceneID)
	if err != nil {
		return nil, err
	}
	meta, _ := m["store_meta"].(map[string]any)
	camPos := map[string]any{"x": 0.8, "y": 3.8, "z": 10.6}
	lookAt := map[string]any{"x": 0.0, "y": 1.4, "z": -0.3}
	var focused any
	if focusTarget != "" {
		q := strings.ToLower(focusTarget)
		if audits, ok := m["kitchen_audit"].([]any); ok {
			for _, it := range audits {
				if a, ok := it.(map[string]any); ok {
					area, _ := a["area_name"].(string)
					if strings.Contains(strings.ToLower(area), q) {
						if cp, ok := a["camera_position"].(map[string]any); ok {
							camPos = cp
						}
						if pos, ok := a["position"].(map[string]any); ok {
							lookAt = pos
						}
						focused = area
						break
					}
				}
			}
		}
	}
	return map[string]any{
		"scene_id":           sceneID,
		"store_name":         meta["store_name_zh"],
		"floor_tag":          meta["floor_tag"],
		"pickup_window_code": meta["pickup_window_code"],
		"hygiene_grade":      meta["hygiene_grade"],
		"hygiene_score":      meta["hygiene_score"],
		"mode":               mode,
		"lod":                lod,
		"lang":               lang,
		"camera": map[string]any{
			"position":      camPos,
			"look_at":       lookAt,
			"focused_label": focused,
		},
		"deep_link":    mcpDeepLink(sceneID, mode, lod, lang),
		"mcp_app_url":  mcpAppLink(sceneID, mode, lod, lang),
		"resource_uri": mcpAppResourceURI,
	}, nil
}

func (g *Gateway) mcpReadBenchSummary(provider string) (map[string]any, error) {
	compPath := filepath.Join(g.cfg.DocsDir, "bench", "reports", "offline_demo", "comparison.json")
	raw, err := os.ReadFile(compPath)
	if err != nil {
		return nil, fmt.Errorf("offline demo comparison report not found at %s", compPath)
	}
	var bundle map[string]any
	if err := json.Unmarshal(raw, &bundle); err != nil {
		return nil, err
	}
	return map[string]any{
		"source":             "offline_demo_comparison_bundle",
		"requested_provider": provider,
		"is_simulated":       true,
		"workbench_url":      mcpPagesBaseURL + "/bench/",
		"comparison":         bundle,
	}, nil
}
