package registry

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"strings"
	"sync"
	"time"
)

// WorkerNode represents a registered ephemeral Colab Pro+ GPU worker.
type WorkerNode struct {
	ID                  string    `json:"worker_id"`
	BaseURL             string    `json:"base_url"`
	GPUName             string    `json:"gpu_name"`
	VRAMGB              float64   `json:"vram_gb"`
	Healthy             bool      `json:"healthy"`
	ConsecutiveFailures int       `json:"consecutive_failures"`
	LastLatencyMs       int64     `json:"last_latency_ms"`
	LastCheckedAt       time.Time `json:"last_checked_at"`
}

// WorkerRegistry manages active Colab GPU workers with heartbeat probing and circuit breaking.
type WorkerRegistry struct {
	mu               sync.RWMutex
	workers          map[string]*WorkerNode
	failureThreshold int
	httpClient       *http.Client
}

func New(failureThreshold int, timeout time.Duration) *WorkerRegistry {
	if failureThreshold <= 0 {
		failureThreshold = 3
	}
	if timeout <= 0 {
		timeout = 3 * time.Second
	}
	return &WorkerRegistry{
		workers:          make(map[string]*WorkerNode),
		failureThreshold: failureThreshold,
		httpClient:       &http.Client{Timeout: timeout},
	}
}

func (r *WorkerRegistry) Register(id, baseURL, gpuName string, vramGB float64) (*WorkerNode, error) {
	cleanURL := strings.TrimRight(strings.TrimSpace(baseURL), "/")
	if cleanURL == "" || (!strings.HasPrefix(cleanURL, "http://") && !strings.HasPrefix(cleanURL, "https://")) {
		return nil, errors.New("base_url must be a valid http(s) URL")
	}
	if strings.TrimSpace(id) == "" {
		id = cleanURL
	}
	if gpuName == "" {
		gpuName = "Colab GPU"
	}

	node := &WorkerNode{
		ID:            id,
		BaseURL:       cleanURL,
		GPUName:       gpuName,
		VRAMGB:        vramGB,
		Healthy:       true,
		LastCheckedAt: time.Now().UTC(),
	}

	r.mu.Lock()
	r.workers[id] = node
	r.mu.Unlock()
	return node, nil
}

// SelectHealthy returns the lowest-latency healthy worker, or nil if all are down.
func (r *WorkerRegistry) SelectHealthy() *WorkerNode {
	r.mu.RLock()
	defer r.mu.RUnlock()

	var best *WorkerNode
	for _, w := range r.workers {
		if !w.Healthy {
			continue
		}
		if best == nil || w.LastLatencyMs < best.LastLatencyMs {
			cp := *w
			best = &cp
		}
	}
	return best
}

func (r *WorkerRegistry) RecordFailure(id string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	w, ok := r.workers[id]
	if !ok {
		return
	}
	w.ConsecutiveFailures++
	w.LastCheckedAt = time.Now().UTC()
	if w.ConsecutiveFailures >= r.failureThreshold {
		w.Healthy = false
	}
}

func (r *WorkerRegistry) Snapshot() []WorkerNode {
	r.mu.RLock()
	defer r.mu.RUnlock()
	out := make([]WorkerNode, 0, len(r.workers))
	for _, w := range r.workers {
		out = append(out, *w)
	}
	return out
}

func (r *WorkerRegistry) HealthyCount() int {
	r.mu.RLock()
	defer r.mu.RUnlock()
	n := 0
	for _, w := range r.workers {
		if w.Healthy {
			n++
		}
	}
	return n
}

type workerHealthPayload struct {
	Status   string `json:"status"`
	Hardware struct {
		DeviceName  string  `json:"device_name"`
		TotalVRAMGB float64 `json:"total_vram_gb"`
	} `json:"hardware"`
}

// ProbeAll pings /health on every registered worker and updates circuit-breaker state.
func (r *WorkerRegistry) ProbeAll(ctx context.Context) {
	snap := r.Snapshot()
	for _, w := range snap {
		start := time.Now()
		req, err := http.NewRequestWithContext(ctx, http.MethodGet, w.BaseURL+"/health", nil)
		if err != nil {
			r.RecordFailure(w.ID)
			continue
		}
		resp, err := r.httpClient.Do(req)
		if err != nil {
			r.RecordFailure(w.ID)
			continue
		}

		var payload workerHealthPayload
		_ = json.NewDecoder(resp.Body).Decode(&payload)
		_ = resp.Body.Close()

		latency := time.Since(start).Milliseconds()
		if resp.StatusCode >= 200 && resp.StatusCode < 300 {
			r.mu.Lock()
			if cur, ok := r.workers[w.ID]; ok {
				cur.Healthy = true
				cur.ConsecutiveFailures = 0
				cur.LastLatencyMs = latency
				cur.LastCheckedAt = time.Now().UTC()
				if payload.Hardware.DeviceName != "" {
					cur.GPUName = payload.Hardware.DeviceName
				}
				if payload.Hardware.TotalVRAMGB > 0 {
					cur.VRAMGB = payload.Hardware.TotalVRAMGB
				}
			}
			r.mu.Unlock()
		} else {
			r.RecordFailure(w.ID)
		}
	}
}

func (r *WorkerRegistry) StartHeartbeatLoop(ctx context.Context, interval time.Duration) {
	if interval <= 0 {
		interval = 15 * time.Second
	}
	ticker := time.NewTicker(interval)
	go func() {
		defer ticker.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
				r.ProbeAll(ctx)
			}
		}
	}()
}
