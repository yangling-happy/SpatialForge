package main

import (
	"context"
	"flag"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/yangling-happy/SpatialForge/gateway-go/internal/registry"
	"github.com/yangling-happy/SpatialForge/gateway-go/internal/server"
)

func main() {
	addr := flag.String("addr", ":8080", "HTTP listen address")
	docsDir := flag.String("docs", "./docs", "Path to SpatialForge static showcase directory")
	workerURL := flag.String("worker", os.Getenv("SPATIALFORGE_COLAB_WORKER"), "Optional initial Colab GPU Worker URL")
	rps := flag.Float64("rps", 60, "Per-IP token bucket refill rate (req/sec)")
	burst := flag.Int("burst", 120, "Per-IP token bucket burst capacity")
	flag.Parse()

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	reg := registry.New(3, 3*time.Second)
	if *workerURL != "" {
		if node, err := reg.Register("colab-primary", *workerURL, "Colab Pro+ A100", 40.0); err == nil {
			log.Printf("registered initial GPU worker %s -> %s", node.ID, node.BaseURL)
		}
	}
	reg.StartHeartbeatLoop(ctx, 15*time.Second)

	gw := server.New(server.Config{
		DocsDir:        *docsDir,
		RateLimitRPS:   *rps,
		RateLimitBurst: *burst,
	}, reg)

	srv := &http.Server{
		Addr:              *addr,
		Handler:           gw.Handler(),
		ReadHeaderTimeout: 10 * time.Second,
	}

	go func() {
		log.Printf("SpatialForge Go Edge Gateway listening on http://localhost%s (docs=%s)", *addr, *docsDir)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("server error: %v", err)
		}
	}()

	<-ctx.Done()
	log.Println("shutting down SpatialForge Go Edge Gateway...")
	shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	_ = srv.Shutdown(shutdownCtx)
}
