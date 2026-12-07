import SwiftUI

@main
struct SpatialForgeApp: App {
    @StateObject private var viewModel = SpatialForgeViewModel()

    var body: some Scene {
        WindowGroup {
            ContentView(viewModel: viewModel)
                .preferredColorScheme(.dark)
        }
    }
}
