fn main() {
    // Declaring the app's commands makes them need a permission, so the page gets only what its capability grants.
    tauri_build::try_build(
        tauri_build::Attributes::new()
            .app_manifest(tauri_build::AppManifest::new().commands(&["engine", "save_video", "settings", "set_settings", "answer_prompt", "sign_in", "signed_in", "setup", "setup_done"])),
    )
    .expect("tauri build script failed");
}
