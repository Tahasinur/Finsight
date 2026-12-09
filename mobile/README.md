# FinSight mobile (Flutter)

An Android app for the FinSight FastAPI backend, with the same pages as the web app. Pages are grouped in a navigation drawer:
- **Workspace:** Overview (Month / 30 days / Year), Transactions (search, filter, add, edit, delete, CSV import with column mapping, CSV export), Clean My Data
- **Insights:** Spending Profile, Risk Score, Unusual Transactions, Smart Categorization
- **Plan:** Should I Buy This?, Budget Helper, Money Rules, Goals, FinSight AI
- **Account:** Settings, Profile (name, picture, starting balance, password, data export)
- **Admin only:** Admin Console, Model Evaluation

Sign-in and account registration are on the first screen.

It signs in through `POST /api/auth/token` and sends `Authorization: Bearer <token>` with every request. The web app keeps using its cookie.

## One-time setup

You need Flutter 3.50 or later (the app uses `package:material_ui`), JDK 17, and the Android SDK with platform 36 and build-tools 36. Run `flutter doctor` until the Android toolchain is green, then run `flutter pub get`.

On the machine this was built on:

| What | Where |
|---|---|
| Flutter | `D:\dev\flutter` (`flutter.bat` is not on PATH, so add `D:\dev\flutter\bin`) |
| Android SDK | `D:\dev\Android\Sdk` (cmdline-tools, platform-tools, platforms;android-36, build-tools;36.0.0) |
| JDK 17 | `C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot` (set with `flutter config --jdk-dir`) |

The Android manifest already requests INTERNET and allows plain-http traffic (`usesCleartextTraffic`) so the app can reach the dev API on your LAN. Switch the API to `https://` and remove that flag before shipping a release.

## Running

Start the API so other devices can reach it. Run this from the repo root:

```powershell
.venv\Scripts\python.exe -m uvicorn api.main:create_app --factory --host 0.0.0.0 --port 8000
```

- **Emulator:** the default server, `10.0.2.2:8000`, already points at your PC.
- **Real phone on the same Wi-Fi:** on the sign-in screen, tap **Server** and enter your PC's LAN IP, for example `192.168.0.10:8000`. You may need to allow Python through Windows Firewall.

Then run `flutter run`. To build an APK, run `flutter build apk --debug`, or `--release` once signing is set up. The APK is written to `build/app/outputs/flutter-apk/`.

To build the smaller release APK for a modern phone (arm64), run `flutter build apk --release --split-per-abi --target-platform android-arm64`. This writes `app-arm64-v8a-release.apk`.

To run the tests, use `flutter test`. `test/pages_smoke_test.dart` renders every page against real API payloads stored in `test/fixtures/api_pages.json`. When an endpoint changes shape, recapture that file from the FastAPI app with an empty ledger and with the demo ledger.

## Differences from the web app

- Charts are drawn natively (`lib/widgets/charts.dart`), so tooltips are simpler than Recharts.
- Downloads (CSV, ZIP) open Android's save dialog instead of the browser download bar.
