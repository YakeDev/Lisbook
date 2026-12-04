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
