import SwiftUI

struct ContentView: View {
    @ObservedObject var viewModel: SpatialForgeViewModel
    @State private var queryText: String = ""
    @State private var showColabSheet: Bool = false

    var body: some View {
        ZStack {
            RealityKitViewportView(
                manifest: viewModel.activeScene,
                lodTier: viewModel.selectedLod,
                arModeEnabled: viewModel.arModeEnabled,
                focusTarget: viewModel.focusTarget
            )
            .ignoresSafeArea()

            VStack {
                // Top Glass HUD
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("SpatialForge · iOS RealityKit")
                                .font(.headline)
                                .foregroundColor(.white)
                            Text("● \(viewModel.statusLine)")
                                .font(.caption2)
                                .foregroundColor(viewModel.isWorkerLive ? .green : .secondary)
                        }
                        Spacer()
                        Button(viewModel.arModeEnabled ? "Studio" : "AR Desk") {
                            viewModel.arModeEnabled.toggle()
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(.primary)

                        Button("Colab") {
                            showColabSheet = true
                        }
                        .buttonStyle(.bordered)
                    }

                    // Scene Pills
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(viewModel.catalog) { entry in
                                Button(entry.title) {
                                    Task { await viewModel.loadScene(sceneId: entry.scene_id) }
                                }
                                .font(.caption)
                                .padding(.horizontal, 12)
                                .padding(.vertical, 6)
                                .background(
                                    viewModel.activeScene?.scene_id == entry.scene_id
                                        ? Color.white.opacity(0.18)
                                        : Color.white.opacity(0.06)
                                )
                                .clipShape(RoundedRectangle(cornerRadius: 8))
                                .foregroundColor(.white)
                            }
                        }
                    }

                    // Adaptive LOD Picker & Budget Telemetry
                    HStack {
                        Picker("LOD", selection: Binding(
                            get: { viewModel.selectedLod },
                            set: { viewModel.selectLod($0) }
                        )) {
                            ForEach(IOSLodTier.allCases) { tier in
                                Text(tier.label).tag(tier)
                            }
                        }
                        .pickerStyle(.segmented)

                        Spacer(minLength: 10)
                        Text("\(viewModel.totalTriangles) tris · \(String(format: "%.1f", viewModel.totalKilobytes)) KB")
                            .font(.caption2.monospacedDigit())
                            .foregroundColor(.gray)
                    }
                }
                .padding(14)
                .background(.ultraThinMaterial)
                .clipShape(RoundedRectangle(cornerRadius: 16))
                .padding(.horizontal, 12)
                .padding(.top, 8)

                Spacer()

                // Bottom Spatial Focus Bar
                VStack(alignment: .leading, spacing: 6) {
                    if let focus = viewModel.focusTarget {
                        Text("Focused · \(focus.objectName)")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                    HStack(spacing: 8) {
                        TextField("Focus asset (e.g. 古董相机 / 战术头盔)...", text: $queryText)
                            .textFieldStyle(.roundedBorder)
                        Button("Focus") {
                            viewModel.focusObject(query: queryText)
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(.primary)
                    }
                }
                .padding(12)
                .background(.ultraThinMaterial)
                .clipShape(RoundedRectangle(cornerRadius: 16))
                .padding(.horizontal, 12)
                .padding(.bottom, 12)
            }
        }
        .sheet(isPresented: $showColabSheet) {
            VStack(spacing: 16) {
                Text("Connect Colab Pro+ A100 Worker")
                    .font(.title3.bold())
                TextField("https://xxx.trycloudflare.com", text: $viewModel.workerUrl)
                    .textFieldStyle(.roundedBorder)
                    .autocapitalization(.none)
                HStack {
                    Button("Offline Showcase") {
                        viewModel.workerUrl = ""
                        viewModel.isWorkerLive = false
                        showColabSheet = false
                        Task { await viewModel.bootstrap() }
                    }
                    .buttonStyle(.bordered)

                    Button("Probe & Connect") {
                        showColabSheet = false
                        Task { await viewModel.bootstrap() }
                    }
                    .buttonStyle(.borderedProminent)
                }
            }
            .padding(24)
            .presentationDetents([.medium])
        }
    }
}
