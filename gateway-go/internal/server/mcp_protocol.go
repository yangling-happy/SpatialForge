package server

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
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

func (g *Gateway) handleMCPGet(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"name":             "spatialforge-go-mcp",
		"version":          "0.3.0",
		"protocol_version": sharedMCPToolsSpec.ProtocolVersion,
		"transport":        "streamable-http",
		"endpoint":         "/mcp",
		"tools_count":      len(mcpToolDefinitions()),
		"mcp_app_uri":      sharedMCPToolsSpec.MCPAppResourceURI,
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

	writeJSON(w, http.StatusOK, g.dispatchMCP(req))
}

func (g *Gateway) dispatchMCP(req jsonRPCRequest) jsonRPCResponse {
	switch req.Method {
	case "initialize":
		return jsonRPCResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result: map[string]any{
				"protocolVersion": sharedMCPToolsSpec.ProtocolVersion,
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
			"uri":         sharedMCPToolsSpec.MCPAppResourceURI,
			"name":        "SpatialForge Interactive 3D Store Viewer",
			"description": "Lightweight Three.js MCP App card for 360-degree store exploration.",
			"mimeType":    "text/html;profile=mcp-app",
			"_meta": map[string]any{
				"ui": map[string]any{
					"prefersBorder": false,
					"csp": map[string]any{
						"connectDomains":  []string{sharedMCPToolsSpec.PagesBaseURL},
						"resourceDomains": []string{"https://cdn.jsdelivr.net", sharedMCPToolsSpec.PagesBaseURL},
					},
				},
			},
		},
	}
	if stores, err := g.readStoresCatalog(""); err == nil {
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
		data, err := g.readStoresCatalog("")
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
		data, err := g.inspectStoreSpatial(sid)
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
	if uri == sharedMCPToolsSpec.MCPAppResourceURI {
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
