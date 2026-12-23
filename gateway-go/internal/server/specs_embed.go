package server

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"sort"
)

//go:embed specs/archetype-specs.json
var embeddedArchetypeSpecsJSON []byte

//go:embed specs/mcp-tools.json
var embeddedMCPToolsJSON []byte

type heroPropBudgetSpec struct {
	HighKBPerProp        float64 `json:"high_kb_per_prop"`
	MidKBRatio           float64 `json:"mid_kb_ratio"`
	LowKBRatio           float64 `json:"low_kb_ratio"`
	HighTrianglesPerProp int     `json:"high_triangles_per_prop"`
	LowTrianglesPerProp  int     `json:"low_triangles_per_prop"`
}

type archetypeEstimateSpec struct {
	HighTris int     `json:"high_tris"`
	HighKB   float64 `json:"high_kb"`
	MidKB    float64 `json:"mid_kb"`
	LowKB    float64 `json:"low_kb"`
}

type fixtureAABBSpec struct {
	ID   string  `json:"id"`
	MinX float64 `json:"min_x"`
	MaxX float64 `json:"max_x"`
	MinY float64 `json:"min_y"`
	MaxY float64 `json:"max_y"`
	MinZ float64 `json:"min_z"`
	MaxZ float64 `json:"max_z"`
}

type archetypeSpecsFile struct {
	Version           string                           `json:"version"`
	WeakSignalMaxKB   float64                          `json:"weak_signal_max_low_kb"`
	HeroPropBudget    heroPropBudgetSpec               `json:"hero_prop_budget"`
	LowTriangleRatio  float64                          `json:"low_triangle_ratio"`
	BaseObjectCount   int                              `json:"base_object_count"`
	Archetypes        map[string]archetypeEstimateSpec `json:"archetypes"`
	CoreFixtureAABBs  []fixtureAABBSpec                `json:"core_fixture_aabbs"`
}

type mcpToolsSpecFile struct {
	ProtocolVersion   string           `json:"protocol_version"`
	MCPAppResourceURI string           `json:"mcp_app_resource_uri"`
	PagesBaseURL      string           `json:"pages_base_url"`
	Tools             []map[string]any `json:"tools"`
}

var (
	sharedArchetypeSpecs archetypeSpecsFile
	sharedMCPToolsSpec   mcpToolsSpecFile
	sortedArchetypeKeys  []string
	mcpProtocolVersion   string
	mcpAppResourceURI    string
	mcpPagesBaseURL      string
)

func init() {
	if err := json.Unmarshal(embeddedArchetypeSpecsJSON, &sharedArchetypeSpecs); err != nil {
		panic(fmt.Sprintf("invalid embedded specs/archetype-specs.json: %v", err))
	}
	if err := json.Unmarshal(embeddedMCPToolsJSON, &sharedMCPToolsSpec); err != nil {
		panic(fmt.Sprintf("invalid embedded specs/mcp-tools.json: %v", err))
	}
	mcpProtocolVersion = sharedMCPToolsSpec.ProtocolVersion
	mcpAppResourceURI = sharedMCPToolsSpec.MCPAppResourceURI
	mcpPagesBaseURL = sharedMCPToolsSpec.PagesBaseURL
	sortedArchetypeKeys = make([]string, 0, len(sharedArchetypeSpecs.Archetypes))
	for k := range sharedArchetypeSpecs.Archetypes {
		sortedArchetypeKeys = append(sortedArchetypeKeys, k)
	}
	sort.Strings(sortedArchetypeKeys)
}

func mcpToolDefinitions() []map[string]any {
	return sharedMCPToolsSpec.Tools
}
