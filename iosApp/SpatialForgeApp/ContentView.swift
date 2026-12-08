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
                // Top Neutral Minimalist Glass HUD
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(viewModel.activeScene?.store_meta?.store_name_zh ?? "SpatialForge · 3D Store Map")
                                .font(.headline)
                                .foregroundColor(.white)
                            if let meta = viewModel.activeScene?.store_meta {
                                Text("\(meta.floor_tag ?? "1F") · Pickup \(meta.pickup_window_code ?? "A01") · Grade \(meta.hygiene_grade ?? "A") (\(meta.hygiene_score ?? 98))")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            } else {
                                Text("● \(viewModel.statusLine)")
                                    .font(.caption2)
                                    .foregroundColor(viewModel.isWorkerLive ? .green : .secondary)
                            }
                        }
                        Spacer()
                        Button(viewModel.arModeEnabled ? "Studio" : "AR Map") {
                            viewModel.arModeEnabled.toggle()
                        }
                        .buttonStyle(.borderedProminent)
                        .tint(.primary)

                        Button("Colab") {
                            showColabSheet = true
                        }
                        .buttonStyle(.bordered)
                    }

                    // Dual Persona Switcher (Rider vs Consumer)
                    Picker("Persona", selection: Binding(
                        get: { viewModel.persona },
                        set: { viewModel.selectPersona($0) }
                    )) {
                        ForEach(IOSUserPersona.allCases) { mode in
                            Text(mode.label).tag(mode)
                        }
                    }
                    .pickerStyle(.segmented)

                    // Store Pills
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

                    // Rider Waypoints OR Consumer Open-Kitchen Audit Chips
                    if viewModel.persona == .rider, let waypoints = viewModel.activeScene?.navigation_route?.waypoints {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 6) {
                                ForEach(waypoints) { wp in
                                    Button(wp.label) {
                                        viewModel.focusWaypoint(wp)
                                    }
                                    .font(.caption2)
                                    .padding(.horizontal, 10)
                                    .padding(.vertical, 5)
                                    .background(Color.white.opacity(0.10))
                                    .clipShape(Capsule())
                                    .foregroundColor(.white)
                                }
                            }
                        }
                    } else if let audits = viewModel.activeScene?.kitchen_audit {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 6) {
                                ForEach(audits) { item in
                                    Button("\(item.area_name) · \(item.score)") {
                                        viewModel.inspectAudit(item)
                                    }
                                    .font(.caption2)
                                    .padding(.horizontal, 10)
                                    .padding(.vertical, 5)
                                    .background(Color.white.opacity(0.10))
                                    .clipShape(Capsule())
                                    .foregroundColor(.white)
                                }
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

                // Bottom Spatial Query Bar
                VStack(alignment: .leading, spacing: 6) {
                    if let note = viewModel.bannerNote {
                        Text(note)
                            .font(.caption)
                            .foregroundColor(.primary)
                    } else if let focus = viewModel.focusTarget {
                        Text("Located · \(focus.objectName)")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                    HStack(spacing: 8) {
                        TextField("Ask store (e.g. 取餐口在哪 / 看看后厨)...", text: $queryText)
                            .textFieldStyle(.roundedBorder)
                        Button("Locate") {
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
                    Button("Baked Stores") {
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
