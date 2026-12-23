package server

import (
	"encoding/json"
	"fmt"
	"math"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

func sanitizeSceneID(raw string) (string, bool) {
	clean := strings.TrimSpace(raw)
	if !validSceneIDRe.MatchString(clean) {
		return "", false
	}
	return clean, true
}

func storeDeepLink(sceneID, mode, lod, lang string) string {
	q := url.Values{}
	q.Set("scene", sceneID)
	q.Set("mode", mode)
	q.Set("lod", lod)
	q.Set("lang", lang)
	return strings.TrimRight(sharedMCPToolsSpec.PagesBaseURL, "/") + "/?" + q.Encode()
}

func storeMCPAppLink(sceneID, mode, lod, lang string) string {
	q := url.Values{}
	q.Set("scene", sceneID)
	q.Set("mode", mode)
	q.Set("lod", lod)
	q.Set("lang", lang)
	return strings.TrimRight(sharedMCPToolsSpec.PagesBaseURL, "/") + "/mcp-app/store-viewer.html?" + q.Encode()
}

func (g *Gateway) loadSceneMap(sceneID string) (map[string]any, error) {
	clean, ok := sanitizeSceneID(sceneID)
	if !ok {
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

func (g *Gateway) readStoresCatalog(sceneType string) (map[string]any, error) {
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
			"deep_link":   storeDeepLink(sid, "rider", "low", "zh-CN"),
			"mcp_app_url": storeMCPAppLink(sid, "rider", "low", "zh-CN"),
		})
	}
	return map[string]any{"total": len(out), "stores": out}, nil
}

func (g *Gateway) inspectStoreSpatial(sceneID string) (map[string]any, error) {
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
		"deep_link":        storeDeepLink(sceneID, "rider", "low", "zh-CN"),
		"mcp_app_url":      storeMCPAppLink(sceneID, "rider", "low", "zh-CN"),
	}, nil
}

func (g *Gateway) planStoreRoute(sceneID string, startStep int, lod, mode string) (map[string]any, error) {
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
	idx0 := max(0, min(len(wps)-1, startStep-1))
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
		"deep_link":            storeDeepLink(sceneID, mode, lod, "zh-CN"),
		"mcp_app_url":          storeMCPAppLink(sceneID, mode, lod, "zh-CN"),
		"viewer_resource_uri":  sharedMCPToolsSpec.MCPAppResourceURI,
	}, nil
}

func (g *Gateway) resolveStoreViewer(sceneID, mode, lod, lang, focusTarget string) (map[string]any, error) {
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
		"deep_link":    storeDeepLink(sceneID, mode, lod, lang),
		"mcp_app_url":  storeMCPAppLink(sceneID, mode, lod, lang),
		"resource_uri": sharedMCPToolsSpec.MCPAppResourceURI,
	}, nil
}

func (g *Gateway) readOfflineBenchSummary(provider string) (map[string]any, error) {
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
		"workbench_url":      strings.TrimRight(sharedMCPToolsSpec.PagesBaseURL, "/") + "/bench/",
		"comparison":         bundle,
	}, nil
}
