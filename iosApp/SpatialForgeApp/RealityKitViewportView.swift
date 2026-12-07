import SwiftUI
#if canImport(RealityKit) && canImport(ARKit)
import RealityKit
import ARKit

/**
 * Native iOS RealityKit 3D + ARKit Tabletop Placement Viewport.
 *
 * - Studio mode: Non-AR interactive orbit viewport for inspecting generated 3D scenes.
 * - AR mode: Horizontal plane detection (`ARWorldTrackingConfiguration`) allowing the user
 *   to place the entire SpatialForge 3D scene onto their real desk at 1:1 or tabletop scale.
 */
struct RealityKitViewportView: UIViewRepresentable {
    let manifest: IOSSceneManifest?
    let lodTier: IOSLodTier
    let arModeEnabled: Bool
    let focusTarget: IOSCameraFocus?

    func makeUIView(context: Context) -> ARView {
        let arView = ARView(frame: .zero)
        arView.environment.background = arModeEnabled ? .cameraFeed() : .color(.init(red: 0.03, green: 0.05, blue: 0.10, alpha: 1.0))
        configureSession(arView)
        return arView
    }

    func updateUIView(_ arView: ARView, context: Context) {
        configureSession(arView)
        arView.scene.anchors.removeAll()

        guard let manifest = manifest else { return }
        let rootAnchor: AnchorEntity = arModeEnabled
            ? AnchorEntity(.plane(.horizontal, classification: .table, minimumBounds: [0.4, 0.4]))
            : AnchorEntity(world: .zero)

        let sceneScale: Float = arModeEnabled ? 0.35 : 1.0
        let container = Entity()
        container.scale = SIMD3<Float>(repeating: sceneScale)

        for obj in manifest.objects {
            // Render immediate PBR bounding proxy while async .glb/.usdz asset hydrates
            let mesh = MeshResource.generateBox(
                size: SIMD3<Float>(obj.bbox.width, obj.bbox.height, obj.bbox.depth),
                cornerRadius: 0.012
            )
            var material = SimpleMaterial()
            material.metallic = .float(0.65)
            material.roughness = .float(0.32)
            material.color = .init(tint: colorForCategory(obj.category))

            let entity = ModelEntity(mesh: mesh, materials: [material])
            entity.name = obj.id
            entity.position = SIMD3<Float>(
                obj.transform.position.x,
                obj.transform.position.y + obj.bbox.height * 0.5,
                obj.transform.position.z
            )
            entity.orientation = simd_quatf(
                angle: obj.transform.rotation_deg.y * .pi / 180.0,
                axis: SIMD3<Float>(0, 1, 0)
            )
            container.addChild(entity)
        }

        rootAnchor.addChild(container)
        arView.scene.addAnchor(rootAnchor)
    }

    private func configureSession(_ arView: ARView) {
        if arModeEnabled {
            arView.cameraMode = .ar
            arView.environment.background = .cameraFeed()
            let config = ARWorldTrackingConfiguration()
            config.planeDetection = [.horizontal]
            config.environmentTexturing = .automatic
            arView.session.run(config)
        } else {
            arView.cameraMode = .nonAR
            arView.environment.background = .color(.init(red: 0.03, green: 0.05, blue: 0.10, alpha: 1.0))
        }
    }

    private func colorForCategory(_ category: String) -> UIColor {
        switch category.lowercased() {
        case "monitor", "hologram": return UIColor(red: 0.13, green: 0.83, blue: 0.93, alpha: 1.0)
        case "planet_hologram": return UIColor(red: 0.92, green: 0.42, blue: 0.22, alpha: 1.0)
        case "keyboard": return UIColor(red: 0.95, green: 0.35, blue: 0.72, alpha: 1.0)
        case "bonsai": return UIColor(red: 0.20, green: 0.65, blue: 0.38, alpha: 1.0)
        case "desk": return UIColor(red: 0.22, green: 0.26, blue: 0.34, alpha: 1.0)
        default: return UIColor(red: 0.65, green: 0.72, blue: 0.82, alpha: 1.0)
        }
    }
}
#else
struct RealityKitViewportView: View {
    let manifest: IOSSceneManifest?
    let lodTier: IOSLodTier
    let arModeEnabled: Bool
    let focusTarget: IOSCameraFocus?
    var body: some View {
        ZStack {
            Color(red: 0.03, green: 0.05, blue: 0.10)
            Text("RealityKit Viewport (\(manifest?.title ?? "Loading..."))")
                .foregroundColor(.cyan)
        }
    }
}
#endif
