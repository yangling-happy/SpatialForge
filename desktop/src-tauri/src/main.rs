#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::Serialize;

#[derive(Serialize)]
struct DesktopHardwareProfile {
    platform: &'static str,
    os: &'static str,
    arch: &'static str,
    logical_cores: usize,
    recommended_lod: &'static str,
}

#[tauri::command]
fn get_desktop_hardware_profile() -> DesktopHardwareProfile {
    let cores = std::thread::available_parallelism()
        .map(|n| n.get())
        .unwrap_or(4);
    DesktopHardwareProfile {
        platform: "pc_desktop",
        os: std::env::consts::OS,
        arch: std::env::consts::ARCH,
        logical_cores: cores,
        recommended_lod: if cores >= 4 { "high" } else { "mid" },
    }
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_desktop_hardware_profile])
        .run(tauri::generate_context!())
        .expect("failed to launch SpatialForge Desktop");
}
