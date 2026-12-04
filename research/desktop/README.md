# POC-01 — equal desktop shells
Experimental only. Run from repository root with Python, Node/npm, Rust and OS prerequisites installed. Windows first.

```powershell
python research/desktop/prepare.py
python research/desktop/fixtures.py "$env:TEMP/lisbook-fixtures-01"
cd research/desktop/electron
npm install
npm start
```

In a separate terminal from repo root:
```powershell
cd research/desktop/tauri/src-tauri
cargo build --release
.\target\release\lisbook-tauri-poc.exe
```

No installation package yet; do not publish these binaries. Both shells use the same staged HTML, CSS, JS. Inspect Home, catalogue search and local WAV playback with the valid playback.wav. The MP3 placeholders are NOT playable. Native file operations and IPC are not enabled. Tauri remote navigation policy must be explicitly validated before distribution. First installs require internet and toolchain prerequisites; app offline behavior must be tested after installation. Generate and retain npm and Cargo lockfiles and audit before distributing. Compare only measurements taken on equivalent hardware. See docs/04-00-desktop-feasibility.md.

## Execute the research contracts
From repository root:
```powershell
python research/desktop/storage_contract.py -- node research/desktop/electron/storage-poc.cjs
cargo build --release --manifest-path research/desktop/tauri/native-poc/Cargo.toml
python research/desktop/storage_contract.py -- research/desktop/tauri/native-poc/target/release/lisbook-native-poc.exe
python research/desktop/backup_restore.py
```
Use temporary directories only. On Linux, install Playwright and Chromium using requirements-test.txt, then run browser/test_browser.py and browser/test_large_media.py under research/desktop. Serve the repository over localhost for the actual browser picker (research/desktop/browser/index.html); an IndexedDB export must use the same origin/profile as the source library. Keep originals, verify export, never import over an existing directory. Android debug APK is for controlled testing only; see manual-test-plan.md.

## Windows portable test
The comparative-windows job generates a test-only artifact with Electron and Tauri folders, the same WAV, SHA256SUMS.txt and a PowerShell measurement script. Extract locally. Run Electron/electron.exe or Tauri/lisbook-tauri-poc.exe. Tauri needs WebView2 installed. Use the provided WAV and catalogue, then repeat without internet. From the extracted folder run `powershell -NoProfile -File .\windows-measure.ps1` (subject to your normal execution policy). It records window handle time and process-tree memory at idle, not full render readiness. Close other experimental windows before benchmarking. These builds are unsigned and experimental, not a release. Do not disable OS security or use personal files.
