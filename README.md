# NitoMatch

**Local badminton video analysis with an iPhone-friendly web app.**

Film a match from a fixed spot. NitoMatch tracks the players and the shuttle, keeps score,
measures speed, explains points and renders a HUD video — all on your own PC.

This edition keeps **badminton only**, ships a **Chinese / English / French** interface and
reports, and presents the app as an iOS-style web app that can be added to an iPhone's Home
Screen.

## Quick start (Windows)

Requirements: Python 3.12, Node.js 20+, ffmpeg. A graphics card (8 GB recommended) makes the
analysis much faster; a CPU works too, slowly.

```powershell
.\setup.ps1     # once: Python environment, PyTorch, models, frontend dependencies
.\start.ps1     # build the interface if needed, serve it on 0.0.0.0:8000, show the phone URL
```

Open <http://localhost:8000> on the PC. `start.ps1` delegates to `start-lan.ps1`, which:

- serves the built frontend and the API from one port (8000);
- prints the address the iPhone should open, for example `http://192.168.1.7:8000`;
- adds a Windows Firewall rule for port 8000 (local subnet only) on first use;
- opens the app on the computer.

For development with hot reload use `.\start-dev.ps1` (API on 127.0.0.1:8000, Vite UI on
http://localhost:5173).

### Open the app on an iPhone

1. Connect the iPhone and the computer to the same Wi-Fi network, or turn on the iPhone
   Personal Hotspot and connect the computer to it.
2. Run `.\start.ps1` (or `.\start-lan.ps1`) on the computer and allow the firewall prompt once.
3. On the iPhone, open the printed `http://<computer-ip>:8000` address in Safari.
4. Tap **Share → Add to Home Screen**. The icon opens the app full screen like a native app.
5. Upload a video from Photos on the iPhone, or use the computer. Start the analysis from the
   setup page; watch the HUD video and read the report on the iPhone.

There is no account system and nothing is uploaded to the internet. The iPhone only sees the
computer while both are on the same local network and the computer is running. The print and
Settings page show the current address. If the iPhone cannot open the page, allow TCP port
8000 in Windows Firewall.

### Video and language tips

- Film in **1080p, 60 fps** (30 fps also works), main lens ×1, fixed on a tripod; keep the whole
  court in frame and lock focus/exposure. 4K costs a lot of time for little extra analysis
  precision.
- Chinese can be selected in the app for the interface, the web report and the HUD video. The
  language for the HUD video is chosen separately on the setup page.
- Analyses made before the Chinese update may only contain English/French coaching text; run
  them again to get Chinese.
- An iPhone video is usually HEVC in a `.mov` file. The backend accepts `.mov`; if a particular
  iPhone file fails to decode, set the camera to "Most Compatible" (H.264) and film again.
- On the computer, battery power saving can interrupt a long analysis: keep it plugged in and
  prevent sleep.

### Low camera angles and far players

A top-down view is **not** required. A fixed side or diagonal view at a moderate height works,
as long as the whole court and the players' feet are visible. To give the detector the best
chance with a low camera:

- Upload the original phone video (1080p/60 or 4K), not a compressed chat copy or a recording of
  a screen. At 480×360 the far players are only about 30–40 pixels high.
- Use the main 1× lens, avoid the ultra-wide lens, and raise the phone modestly (2–3 m) rather
  than putting it at court level. Do not start recording, then pan, zoom or walk with the phone.
- Re-pick the four court corners if the dashed court does not follow the painted lines. Corners
  outside the picture may be placed in the dark margin; keep the requested order.
- If setup says that not every player was found on this frame, try another moment or simply
  continue. The analysis retries player detection at a higher resolution (1920 px) and ignores
  an accidental "other camera" split before giving up. A second zoomed pass then follows the
  far players.
- If a far player is completely hidden behind a near player or the net for the whole rally,
  no camera-based tracker can recover them; a slightly higher or more diagonal position fixes
  that.

## What it does

- **Players**: YOLO11-pose keypoints for every player, tracking on the court, speed, distance,
  heatmaps, doubles formations, knee bend and footwork.
- **Shuttle**: TrackNetV3 tracking, hits and rallies, 3D flights (gravity + drag) from one
  camera: speed off the racket, net clearance, landing in / out / net even when unseen.
- **Score**: the match is decoded with the rules of the game; the final score or score sheet
  can be given, and any rally can be corrected by hand.
- **Coaching**: why each point was won or lost, team priorities, per-player advice with links
  to moments in the video, from an editable knowledge base (`knowledge/`).
- **3D replay**: rebuild a point in 3D, orbit the camera, switch TV / side / top views, step
  frame by frame and save captures.
- **HUD video**: themes, colours, elements, club name and logo, live preview, templates. The
  shuttle reticle and its fading flight trail (about 0.6 s, the same duration at 24/30/60 fps)
  are on by default; the **Shuttle & trail** group turns them off or back on.
- **Data export**: `match.json`, CSV tables and a bundle for another computer.

Analysis runs locally on a graphics card (NVIDIA, AMD, Intel Arc, Apple silicon) or on the
CPU. See [docs/badminton.md](docs/badminton.md) for the engine and
[docs/install.md](docs/install.md) for installation and graphics-card details.

## Other entry points

- Command line: `.\analyse.ps1 C:\videos\match.mp4 --lang zh` (`./analyse.sh` on Linux/macOS).
- Docker: `docker compose --profile cpu up -d --build` and open <http://localhost:8000>;
  NVIDIA/AMD profiles are in `docker-compose.yml`.
- Remote worker: `python -m nitobad.worker --server ... --token ...`; badminton only.

## Project layout

```
backend/nitobad/                 badminton engine + FastAPI app + job store
backend/nitomatch/exchange.py    shared match-bundle reader/writer
frontend/                        Vue 3 + Vite app (iOS-style interface, PWA manifest, i18n)
frontend/src/i18n/               Chinese, English and French UI strings
knowledge/                       badminton knowledge base with zh / en / fr texts
schema/badminton.match.schema.json
scripts/                         PyTorch and model download scripts
docs/                            engine, install and format notes
data/                            analyses (videos, results, logs; ignored by git)
start.ps1 / start-lan.ps1        normal LAN mode on Windows
start-dev.ps1                    Vite development mode
```

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest tests -q

cd ..\frontend
npm run build
```

The backend tests cover the parts that run without models or a GPU: geometry, score decoding,
shot rules, the badminton API, the knowledge base in all three languages and the worker.

## License

NitoMatch is released under the [GNU AGPL-3.0](LICENSE). It builds on
[Ultralytics YOLO](https://github.com/ultralytics/ultralytics) (AGPL-3.0) and TrackNetV3 (MIT).
The name "NitoMatch" and its logo are not covered by the code licence
([TRADEMARKS.md](TRADEMARKS.md)). Third-party components: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
