package server

import (
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"regexp"
	"strings"
)

var (
	validHexColorRe = regexp.MustCompile(`^#[0-9a-fA-F]{6}$`)
	validSceneIDRe  = regexp.MustCompile(`^[a-z0-9_]{2,48}$`)
)

type blueprintWaypointReq struct {
	Label              string  `json:"label"`
	Instruction        string  `json:"instruction"`
	Zone               string  `json:"zone"`
	DistanceFromStartM float64 `json:"distance_from_start_m"`
}

type blueprintAuditReq struct {
	AreaName string `json:"area_name"`
	Summary  string `json:"summary"`
	Score    int    `json:"score"`
}

type blueprintVec3 struct {
	X float64 `json:"x"`
	Y float64 `json:"y"`
	Z float64 `json:"z"`
}

type blueprintHeroPropReq struct {
	ID            string        `json:"id"`
	Name          string        `json:"name"`
	Position      blueprintVec3 `json:"position"`
	TargetHeightM float64       `json:"target_height_m"`
}

type blueprintValidateRequest struct {
	SceneID          string                 `json:"scene_id"`
	StoreName        string                 `json:"store_name"`
	StoreNameZh      string                 `json:"store_name_zh"`
	SignageText      string                 `json:"signage_text"`
	Archetype        string                 `json:"archetype"`
	PrimaryColor     string                 `json:"primary_color"`
	FloorTag         string                 `json:"floor_tag"`
	PickupWindowCode string                 `json:"pickup_window_code"`
	Waypoints        []blueprintWaypointReq `json:"waypoints"`
	AuditItems       []blueprintAuditReq    `json:"audit_items"`
	HeroProps        []blueprintHeroPropReq `json:"hero_props"`
}

type aabbBox struct {
	id         string
	minX, maxX float64
	minY, maxY float64
	minZ, maxZ float64
}

func (a aabbBox) overlaps(b aabbBox) bool {
	const eps = 1e-3
	return a.minX < b.maxX-eps && a.maxX > b.minX+eps &&
		a.minY < b.maxY-eps && a.maxY > b.minY+eps &&
		a.minZ < b.maxZ-eps && a.maxZ > b.minZ+eps
}

type archetypeEstimate struct {
	highTris int
	highKB   float64
	midKB    float64
	lowKB    float64
}

var archetypeBudgets = map[string]archetypeEstimate{
	"urban_village_street": {highTris: 96000, highKB: 1980, midKB: 890, lowKB: 380},
	"underground_mall_b1":  {highTris: 68000, highKB: 1020, midKB: 480, lowKB: 225},
	"hutong_courtyard":     {highTris: 138000, highKB: 2240, midKB: 1120, lowKB: 590},
	"mall_open_kitchen":    {highTris: 112000, highKB: 1860, midKB: 780, lowKB: 345},
}

func archetypeCoreBoxes() []aabbBox {
	// Ground-level fixture AABBs matching blueprint_builder.py placement
	return []aabbBox{
		{id: "main_storefront", minX: -2.32, maxX: 2.32, minY: 0.20, maxY: 3.35, minZ: -2.22, maxZ: 0.12},
		{id: "open_kitchen_counter", minX: -2.04, maxX: -0.26, minY: 0.20, maxY: 1.92, minZ: 0.36, maxZ: 1.08},
		{id: "pickup_station", minX: 0.64, maxX: 1.80, minY: 0.20, maxY: 1.62, minZ: 0.41, maxZ: 1.03},
		{id: "entry_landmark", minX: -2.71, maxX: -1.99, minY: 0.20, maxY: 2.02, minZ: 1.39, maxZ: 1.85},
		{id: "culinary_equipment", minX: -2.92, maxX: -2.12, minY: 0.20, maxY: 1.52, minZ: 0.37, maxZ: 0.99},
		{id: "courtyard_seating", minX: 1.41, maxX: 2.83, minY: 0.20, maxY: 1.28, minZ: 1.21, maxZ: 1.89},
	}
}

func (g *Gateway) handleValidateBlueprint(w http.ResponseWriter, r *http.Request) {
	var req blueprintValidateRequest
	if err := json.NewDecoder(io.LimitReader(r.Body, 1<<18)).Decode(&req); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]any{
			"valid":  false,
			"errors": []string{"invalid JSON payload"},
		})
		return
	}
	status, payload := evaluateBlueprintRequest(req)
	writeJSON(w, status, payload)
}

func evaluateBlueprintRequest(req blueprintValidateRequest) (int, map[string]any) {
	var errs []string
	budget, ok := archetypeBudgets[req.Archetype]
	if !ok {
		errs = append(errs, "archetype must be one of urban_village_street, underground_mall_b1, hutong_courtyard, mall_open_kitchen")
	}
	if strings.TrimSpace(req.StoreName) == "" && strings.TrimSpace(req.StoreNameZh) == "" {
		errs = append(errs, "store_name is required")
	}
	if strings.TrimSpace(req.SignageText) == "" {
		errs = append(errs, "signage_text is required")
	}
	if strings.TrimSpace(req.PickupWindowCode) == "" {
		errs = append(errs, "pickup_window_code is required")
	}
	if req.SceneID != "" && !validSceneIDRe.MatchString(req.SceneID) {
		errs = append(errs, "scene_id must match ^[a-z0-9_]{2,48}$")
	}
	if req.PrimaryColor != "" && !validHexColorRe.MatchString(req.PrimaryColor) {
		errs = append(errs, "primary_color must be a 6-digit hex color like #167644")
	}
	if len(req.Waypoints) < 3 {
		errs = append(errs, "at least 3 navigation waypoints are required")
	}
	for i, wp := range req.Waypoints {
		if strings.TrimSpace(wp.Label) == "" || strings.TrimSpace(wp.Instruction) == "" {
			errs = append(errs, fmt.Sprintf("waypoint #%d requires both label and instruction", i+1))
		}
	}
	if len(req.AuditItems) > 0 {
		for i, a := range req.AuditItems {
			if strings.TrimSpace(a.AreaName) == "" {
				errs = append(errs, fmt.Sprintf("audit item #%d requires area_name", i+1))
			}
			if a.Score < 0 || a.Score > 100 {
				errs = append(errs, fmt.Sprintf("audit item #%d score must be within 0..100", i+1))
			}
		}
	}

	// Deterministic AABB collision pre-check across core fixtures and custom hero props
	boxes := archetypeCoreBoxes()
	for i, h := range req.HeroProps {
		ht := h.TargetHeightM
		if ht <= 0 {
			ht = 1.0
		}
		halfW := math.Max(0.22, ht*0.32)
		id := h.ID
		if strings.TrimSpace(id) == "" {
			id = fmt.Sprintf("hero_%d", i+1)
		}
		boxes = append(boxes, aabbBox{
			id:   id,
			minX: h.Position.X - halfW,
			maxX: h.Position.X + halfW,
			minY: 0.20 + h.Position.Y,
			maxY: 0.20 + h.Position.Y + ht,
			minZ: h.Position.Z - halfW,
			maxZ: h.Position.Z + halfW,
		})
	}

	var collisionPairs []string
	for i := 0; i < len(boxes); i++ {
		for j := i + 1; j < len(boxes); j++ {
			if boxes[i].overlaps(boxes[j]) {
				collisionPairs = append(collisionPairs, boxes[i].id+" <-> "+boxes[j].id)
			}
		}
	}

	if len(errs) > 0 {
		return http.StatusBadRequest, map[string]any{
			"valid":               false,
			"errors":              errs,
			"collisions_detected": len(collisionPairs),
			"collision_pairs":     collisionPairs,
		}
	}

	heroExtraKB := float64(len(req.HeroProps)) * 185.0
	highKB := math.Round((budget.highKB+heroExtraKB)*10) / 10
	midKB := math.Round((budget.midKB+heroExtraKB*0.42)*10) / 10
	lowKB := math.Round((budget.lowKB+heroExtraKB*0.18)*10) / 10
	midSav := math.Round((1.0-midKB/highKB)*1000) / 10
	lowSav := math.Round((1.0-lowKB/highKB)*1000) / 10

	displayName := strings.TrimSpace(req.StoreNameZh)
	if displayName == "" {
		displayName = strings.TrimSpace(req.StoreName)
	}
	onboardCmd := fmt.Sprintf(
		`make onboard VIDEO=path/to/store.mp4 NAME="%s" SIGNAGE="%s" ARCHETYPE=%s FLOOR="%s" PICKUP="%s"`,
		displayName,
		strings.TrimSpace(req.SignageText),
		req.Archetype,
		strings.TrimSpace(req.FloorTag),
		strings.TrimSpace(req.PickupWindowCode),
	)

	return http.StatusOK, map[string]any{
		"valid":                  true,
		"archetype":              req.Archetype,
		"object_count":           8 + len(req.HeroProps),
		"collisions_detected":    len(collisionPairs),
		"collision_pairs":        collisionPairs,
		"auto_solver_guaranteed": true,
		"estimated_lod": map[string]any{
			"high_triangles":   budget.highTris + len(req.HeroProps)*6500,
			"low_triangles":    int(float64(budget.highTris)*0.18) + len(req.HeroProps)*1100,
			"high_kb":          highKB,
			"mid_kb":           midKB,
			"low_kb":           lowKB,
			"mid_savings_pct":  midSav,
			"low_savings_pct":  lowSav,
			"weak_signal_safe": lowKB <= 650,
		},
		"recommended_command": onboardCmd,
	}
}
