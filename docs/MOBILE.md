# Flutter app

**Status: source written, never analysed, compiled or run.** Expect to fix some build issues.
The presentation names Flutter 3.11; the current plugins require a newer SDK (Dart 3.5 or later).

```powershell
cd mobile
flutter create . --platforms=android,ios --project-name droneguard_mobile   # adds platform folders
flutter pub get
flutter analyze
flutter test
flutter run --dart-define=API_URL=http://10.0.2.2:8000     # Android emulator
```
For a phone on your network, set `HOST=0.0.0.0` in `.env` (trusted networks only) and enter
`http://<PC-IP>:8000` on the login screen.

## Android changes after `flutter create`
- `AndroidManifest.xml`: add `INTERNET`, `USE_BIOMETRIC`, `ACCESS_FINE_LOCATION`, `POST_NOTIFICATIONS`;
  for plain-HTTP development add `android:usesCleartextTraffic="true"` (remove for production).
- `MainActivity`: extend `FlutterFragmentActivity` (needed by `local_auth`).
- Set `minSdk` to what the plugins request if Gradle asks.

## Google Maps
Add your key as `<meta-data android:name="com.google.android.geo.API_KEY" android:value="..."/>` and run with
`--dart-define=GOOGLE_MAPS=true`. Without it the Map tab lists coordinates.

## Firebase push
1. Create a Firebase project; run `flutterfire configure` or add `google-services.json` and the
   Google services Gradle plugin.
2. Backend: `pip install -r backend/requirements-optional.txt` and set `FIREBASE_CREDENTIALS_FILE` to a
   service-account JSON kept outside the project.
Without this the app shows in-app notifications while open. Push delivery has never been tested.

## Offline behaviour
Dashboard, alerts, the 10 most recent incidents, drones and cameras lists are cached; incident notes
written offline are queued and sent later. Map tiles are not cached and there is no OS background sync.
The geofence warning is checked while the Map tab is open, not in the background.
