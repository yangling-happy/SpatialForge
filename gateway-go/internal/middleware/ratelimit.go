package middleware

import (
	"fmt"
	"net"
	"net/http"
	"sync"
	"sync/atomic"
	"time"
)

// Metrics tracks real-time gateway traffic and fallback telemetry for Prometheus scraping.
type Metrics struct {
	RequestsTotal  atomic.Int64
	RateLimited    atomic.Int64
	SSEStreams     atomic.Int64
	FallbackServes atomic.Int64
	WorkerProxies  atomic.Int64
}

func (m *Metrics) RenderPrometheus(healthyWorkers int) string {
	return fmt.Sprintf(
		"# HELP spatialforge_http_requests_total Total HTTP requests handled by Go Edge Gateway.\n"+
			"# TYPE spatialforge_http_requests_total counter\n"+
			"spatialforge_http_requests_total %d\n"+
			"# HELP spatialforge_rate_limited_total Total requests rejected by token-bucket limiter.\n"+
			"# TYPE spatialforge_rate_limited_total counter\n"+
			"spatialforge_rate_limited_total %d\n"+
			"# HELP spatialforge_sse_streams_total Total live SSE generation streams proxied.\n"+
			"# TYPE spatialforge_sse_streams_total counter\n"+
			"spatialforge_sse_streams_total %d\n"+
			"# HELP spatialforge_fallback_serves_total Total scene/asset requests served via offline fallback.\n"+
			"# TYPE spatialforge_fallback_serves_total counter\n"+
			"spatialforge_fallback_serves_total %d\n"+
			"# HELP spatialforge_worker_proxies_total Total requests routed to live Colab GPU workers.\n"+
			"# TYPE spatialforge_worker_proxies_total counter\n"+
			"spatialforge_worker_proxies_total %d\n"+
			"# HELP spatialforge_active_gpu_workers Current number of healthy Colab GPU workers.\n"+
			"# TYPE spatialforge_active_gpu_workers gauge\n"+
			"spatialforge_active_gpu_workers %d\n",
		m.RequestsTotal.Load(),
		m.RateLimited.Load(),
		m.SSEStreams.Load(),
		m.FallbackServes.Load(),
		m.WorkerProxies.Load(),
		healthyWorkers,
	)
}

type bucket struct {
	tokens     float64
	lastRefill time.Time
}

// TokenBucketLimiter implements per-client-IP rate limiting without external dependencies.
type TokenBucketLimiter struct {
	mu       sync.Mutex
	rate     float64 // tokens per second
	capacity float64
	buckets  map[string]*bucket
}

func NewTokenBucketLimiter(ratePerSec float64, burst int) *TokenBucketLimiter {
	if ratePerSec <= 0 {
		ratePerSec = 30
	}
	if burst <= 0 {
		burst = 60
	}
	return &TokenBucketLimiter{
		rate:     ratePerSec,
		capacity: float64(burst),
		buckets:  make(map[string]*bucket),
	}
}

func (l *TokenBucketLimiter) Allow(clientKey string) bool {
	now := time.Now()
	l.mu.Lock()
	defer l.mu.Unlock()

	b, ok := l.buckets[clientKey]
	if !ok {
		l.buckets[clientKey] = &bucket{tokens: l.capacity - 1, lastRefill: now}
		return true
	}

	elapsed := now.Sub(b.lastRefill).Seconds()
	b.tokens += elapsed * l.rate
	if b.tokens > l.capacity {
		b.tokens = l.capacity
	}
	b.lastRefill = now

	if b.tokens < 1.0 {
		return false
	}
	b.tokens -= 1.0
	return true
}

func ClientIP(r *http.Request) string {
	if fwd := r.Header.Get("X-Forwarded-For"); fwd != "" {
		return fwd
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}

func WithCORS(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Accept, Authorization")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		next.ServeHTTP(w, r)
	})
}
