#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
fn main() {
    tauri::Builder::default()
        .setup(|app| {
            tauri::WebviewWindowBuilder::new(app, "main", tauri::WebviewUrl::App("index.html".into()))
                .title("Lisbook — Tauri POC").inner_size(1280.0,800.0)
                .on_navigation(|url| {
                    matches!(url.scheme(), "tauri" | "http" | "https")
                        && matches!(url.host_str(), Some("localhost") | Some("tauri.localhost"))
                        && url.port().is_none()
                        && (url.scheme()=="tauri" || url.host_str()==Some("tauri.localhost"))
                })
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("failed to start experimental Lisbook shell");
}
