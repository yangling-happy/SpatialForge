package proxy

import (
	"bufio"
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"time"

	"github.com/yangling-happy/SpatialForge/gateway-go/internal/registry"
)

// StreamGenerateSSE proxies POST /api/v1/generate with zero buffering to the active Colab GPU worker.
func StreamGenerateSSE(
	w http.ResponseWriter,
	r *http.Request,
	worker *registry.WorkerNode,
	reg *registry.WorkerRegistry,
) error {
	bodyBytes, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
	if err != nil {
		return err
	}

	upstreamReq, err := http.NewRequestWithContext(
		r.Context(),
		http.MethodPost,
		worker.BaseURL+"/api/v1/generate",
		bytes.NewReader(bodyBytes),
	)
	if err != nil {
		return err
	}
	upstreamReq.Header.Set("Content-Type", "application/json")
	upstreamReq.Header.Set("Accept", "text/event-stream")

	client := &http.Client{Timeout: 0} // SSE streams stay open for full 3D generation
	resp, err := client.Do(upstreamReq)
	if err != nil {
		reg.RecordFailure(worker.ID)
		return err
	}
	defer resp.Body.Close()

	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("X-SpatialForge-Worker", worker.ID)
	w.WriteHeader(resp.StatusCode)

	flusher, _ := w.(http.Flusher)
	reader := bufio.NewReader(resp.Body)
	for {
		line, readErr := reader.ReadBytes('\n')
		if len(line) > 0 {
			if _, wErr := w.Write(line); wErr != nil {
				return wErr
			}
			if flusher != nil {
				flusher.Flush()
			}
		}
		if readErr != nil {
			if readErr == io.EOF {
				return nil
			}
			return readErr
		}
	}
}

// WriteOfflineGenerateNotice emits a well-formed SSE error event when no Colab worker is active.
func WriteOfflineGenerateNotice(w http.ResponseWriter) {
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("X-SpatialForge-Source", "offline-fallback")
	w.WriteHeader(http.StatusServiceUnavailable)

	ev := map[string]any{
		"phase":    "error",
		"progress": 1.0,
		"message":  "No live Colab Pro+ GPU worker registered. Run colab/03_realtime_gpu_worker.ipynb or explore pre-baked 3A scenes.",
		"ts":       time.Now().UTC().Format(time.RFC3339),
	}
	raw, _ := json.Marshal(ev)
	_, _ = w.Write([]byte("event: error\ndata: "))
	_, _ = w.Write(raw)
	_, _ = w.Write([]byte("\n\n"))
}
