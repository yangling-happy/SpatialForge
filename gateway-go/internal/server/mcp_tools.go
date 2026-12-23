package server

import (
	"encoding/json"
	"fmt"
	"strings"
)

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
		data, err := g.readStoresCatalog(mcpStringArg(args, "scene_type", ""))
		return mcpToolResult(data, err), true
	case "inspect_store_spatial":
		sid := mcpStringArg(args, "scene_id", "")
		if sid == "" {
			return mcpToolResult(nil, fmt.Errorf("missing required parameter: scene_id")), true
		}
		data, err := g.inspectStoreSpatial(sid)
		return mcpToolResult(data, err), true
	case "plan_last100m_route":
		sid := mcpStringArg(args, "scene_id", "")
		if sid == "" {
			return mcpToolResult(nil, fmt.Errorf("missing required parameter: scene_id")), true
		}
		data, err := g.planStoreRoute(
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
		data, err := g.resolveStoreViewer(
			mcpStringArg(args, "scene_id", "real_sh_mall"),
			mcpStringArg(args, "mode", "rider"),
			mcpStringArg(args, "lod", "low"),
			mcpStringArg(args, "lang", "zh-CN"),
			mcpStringArg(args, "focus_target", ""),
		)
		return mcpToolResult(data, err), true
	case "run_spatial_bench":
		data, err := g.readOfflineBenchSummary(mcpStringArg(args, "provider", "mock_hybrid_mcp"))
		return mcpToolResult(data, err), true
	default:
		return nil, false
	}
}
