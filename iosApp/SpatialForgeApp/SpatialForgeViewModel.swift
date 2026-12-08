import Foundation
import SwiftUI
#if canImport(SpatialForgeShared)
import SpatialForgeShared
#endif

enum IOSLodTier: String, CaseIterable, Identifiable {
    case high = "high"
    case mid = "mid"
    case low = "low"
    var id: String { rawValue }
    var label: String { rawValue.uppercased() }
}

enum IOSUserPersona: String, CaseIterable, Identifiable {
    case rider = "rider"
    case consumer = "consumer"
    var id: String { rawValue }
    var label: String {
        switch self {
        case .rider: return "Rider 骑手找店"
        case .consumer: return "Consumer 明厨探店"
        }
    }
}

struct IOSStoreMetadata: Codable {
    let store_name: String
    let store_name_zh: String?
    let floor_tag: String?
    let pickup_window_code: String?
    let hygiene_grade: String?
    let hygiene_score: Int?
    let avg_pickup_sec: Int?
}

struct IOSNavigationWaypoint: Identifiable, Codable {
    let id: String
    let step_index: Int
    let label: String
    let instruction: String
    let position: IOSVec3
    let look_at: IOSVec3
    let distance_from_start_m: Float?
    let zone: String?
}

struct IOSNavigationRoute: Codable {
    let route_id: String
    let entry_label: String
    let pickup_label: String
    let total_distance_m: Float
    let estimated_walk_sec: Int
    let waypoints: [IOSNavigationWaypoint]
}

struct IOSKitchenAuditItem: Identifiable, Codable {
    let id: String
    let area_name: String
    let status: String
    let score: Int
    let summary: String
    let target_object_id: String?
    let position: IOSVec3
    let camera_position: IOSVec3
    let inspected_at: String?
}

struct IOSSceneEntry: Identifiable, Codable {
    let scene_id: String
    let title: String
    let prompt: String
    let lighting: String
    var id: String { scene_id }
}

struct IOSSceneCatalog: Codable {
    let scenes: [IOSSceneEntry]
}

struct IOSVec3: Codable {
    let x: Float
    let y: Float
    let z: Float
}

struct IOSTransform: Codable {
    let position: IOSVec3
    let rotation_deg: IOSVec3
    let scale: IOSVec3
}

struct IOSBBox: Codable {
    let width: Float
    let height: Float
    let depth: Float
}

struct IOSLodAsset: Codable {
    let tier: String
    let url: String
    let triangles: Int
    let vertices: Int
    let size_bytes: Int
    let sha256: String
}

struct IOSSceneObject: Identifiable, Codable {
    let id: String
    let name: String
    let category: String
    let description: String
    let support_surface: String
    let transform: IOSTransform
    let bbox: IOSBBox
    let tags: [String]
    let lods: [String: IOSLodAsset]
}

struct IOSSceneManifest: Codable {
    let scene_id: String
    let title: String
    let prompt: String
    let lighting: String
    let objects: [IOSSceneObject]
    let store_meta: IOSStoreMetadata?
    let navigation_route: IOSNavigationRoute?
    let kitchen_audit: [IOSKitchenAuditItem]?
}

struct IOSCameraFocus {
    let objectId: String
    let objectName: String
    let target: SIMD3<Float>
    let cameraPos: SIMD3<Float>
}

@MainActor
final class SpatialForgeViewModel: ObservableObject {
    @Published var catalog: [IOSSceneEntry] = []
    @Published var activeScene: IOSSceneManifest?
    @Published var persona: IOSUserPersona = .rider
    @Published var selectedLod: IOSLodTier = .mid
    @Published var arModeEnabled: Bool = false
    @Published var workerUrl: String = ""
    @Published var isWorkerLive: Bool = false
    @Published var statusLine: String = "Edge Local Store Map"
    @Published var bannerNote: String?
    @Published var focusTarget: IOSCameraFocus?
    @Published var totalTriangles: Int = 0
    @Published var totalKilobytes: Double = 0.0

    let fallbackBaseUrl = "https://yangling-happy.github.io/SpatialForge"

    init() {
        Task { await bootstrap() }
    }

    func bootstrap() async {
        let ramGb = Double(ProcessInfo.processInfo.physicalMemory) / (1024.0 * 1024.0 * 1024.0)
        selectedLod = ramGb >= 6.0 ? .mid : .low

        if !workerUrl.isEmpty {
            await probeWorker()
        }
        await fetchCatalog()
    }

    func selectPersona(_ next: IOSUserPersona) {
        persona = next
        selectedLod = (next == .rider) ? .mid : .high
        recomputeBudget()
    }

    func focusWaypoint(_ wp: IOSNavigationWaypoint) {
        bannerNote = "\(wp.label) · \(wp.instruction)"
        focusTarget = IOSCameraFocus(
            objectId: wp.id,
            objectName: wp.label,
            target: SIMD3<Float>(wp.look_at.x, wp.look_at.y, wp.look_at.z),
            cameraPos: SIMD3<Float>(wp.position.x, 1.55, wp.position.z)
        )
    }

    func inspectAudit(_ item: IOSKitchenAuditItem) {
        bannerNote = "\(item.area_name) (\(item.score)/100) · \(item.summary)"
        focusTarget = IOSCameraFocus(
            objectId: item.target_object_id ?? item.id,
            objectName: item.area_name,
            target: SIMD3<Float>(item.position.x, item.position.y, item.position.z),
            cameraPos: SIMD3<Float>(item.camera_position.x, item.camera_position.y, item.camera_position.z)
        )
    }

    func probeWorker() async {
        let clean = workerUrl.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        guard let url = URL(string: "\(clean)/health") else {
            isWorkerLive = false
            return
        }
        do {
            let (_, resp) = try await URLSession.shared.data(from: url)
            if let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode) {
                isWorkerLive = true
                statusLine = "Colab A100 Worker LIVE"
            } else {
                isWorkerLive = false
                statusLine = "Edge Local Store Map"
            }
        } catch {
            isWorkerLive = false
            statusLine = "Edge Local Store Map"
        }
    }

    func fetchCatalog() async {
        let urlStr = isWorkerLive
            ? "\(workerUrl.trimmingCharacters(in: CharacterSet(charactersIn: "/")))/api/v1/scenes"
            : "\(fallbackBaseUrl)/scenes/catalog.json"
        guard let url = URL(string: urlStr) else { return }
        do {
            let (data, _) = try await URLSession.shared.data(from: url)
            let decoded = try JSONDecoder().decode(IOSSceneCatalog.self, from: data)
            self.catalog = decoded.scenes
            if let first = decoded.scenes.first {
                await loadScene(sceneId: first.scene_id)
            }
        } catch {
            self.statusLine = "Catalog error: \(error.localizedDescription)"
        }
    }

    func loadScene(sceneId: String) async {
        let urlStr = isWorkerLive
            ? "\(workerUrl.trimmingCharacters(in: CharacterSet(charactersIn: "/")))/api/v1/scenes/\(sceneId)"
            : "\(fallbackBaseUrl)/scenes/\(sceneId)/scene.json"
        guard let url = URL(string: urlStr) else { return }
        do {
            let (data, _) = try await URLSession.shared.data(from: url)
            let manifest = try JSONDecoder().decode(IOSSceneManifest.self, from: data)
            self.activeScene = manifest
            self.bannerNote = nil
            recomputeBudget()
        } catch {
            self.statusLine = "Scene load failed: \(error.localizedDescription)"
        }
    }

    func selectLod(_ tier: IOSLodTier) {
        selectedLod = tier
        recomputeBudget()
    }

    func focusObject(query: String) {
        guard let scene = activeScene, !scene.objects.isEmpty else { return }
        let q = query.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        var best = scene.objects[0]
        var bestScore = -1.0

        for obj in scene.objects {
            var score = 0.0
            let hay = ([obj.id, obj.name, obj.category, obj.description] + obj.tags).joined(separator: " ").lowercased()
            if !q.isEmpty && hay.contains(q) { score += 4.0 }
            for tag in obj.tags where !tag.isEmpty {
                let t = tag.lowercased()
                if q.contains(t) || t.contains(q) { score += 3.5 }
            }
            if score > bestScore {
                bestScore = score
                best = obj
            }
        }

        let p = best.transform.position
        let cy = p.y + best.bbox.height * 0.52
        let r = max(best.bbox.width, max(best.bbox.height, best.bbox.depth))
        let dist = max(0.85, r * 2.2)
        self.focusTarget = IOSCameraFocus(
            objectId: best.id,
            objectName: best.name,
            target: SIMD3<Float>(p.x, cy, p.z),
            cameraPos: SIMD3<Float>(p.x + dist * 0.55, cy + dist * 0.42, p.z + dist * 0.85)
        )
    }

    private func recomputeBudget() {
        guard let scene = activeScene else { return }
        var tris = 0
        var bytes = 0
        for obj in scene.objects {
            if let asset = obj.lods[selectedLod.rawValue] ?? obj.lods["mid"] ?? obj.lods["high"] {
                tris += asset.triangles
                bytes += asset.size_bytes
            }
        }
        totalTriangles = tris
        totalKilobytes = Double(bytes) / 1024.0
    }
}
