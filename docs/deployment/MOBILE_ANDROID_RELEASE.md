# Android release build

How to build the Krewoxa Android app so it can be installed on staff phones and uploaded to Google Play.
Covers MOB-001. Android only; iOS is not set up (MOB-004).

A release build now **refuses to build** unless both of these are true:

1. It is signed with your upload key (`apps/mobile/android/key.properties` exists).
2. `--dart-define=API_BASE_URL=` is an `https://` address.

This stops a debug-signed app, or one pointing at `http://localhost:8000`, from ever reaching a phone.

## One-time: create the upload keystore

Run this yourself, keep the file **outside the repository**, and choose your own passwords.

```bash
mkdir -p ~/keys && keytool -genkeypair -v -keystore ~/keys/krewoxa-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
```

**Back up `krewoxa-upload.jks` and both passwords somewhere safe (a password manager and a second copy).**
If the file or password is lost you cannot update the app on Google Play without Google's key-reset process.

Then create `apps/mobile/android/key.properties` (already git-ignored; never commit it):

```properties
storeFile=/home/varun/keys/krewoxa-upload.jks
storePassword=<the keystore password>
keyAlias=upload
keyPassword=<the key password>
```

## Build

From `apps/mobile`:

```bash
export PATH=$HOME/flutter/bin:$PATH ANDROID_HOME=$HOME/Android/Sdk
flutter build apk --release --dart-define=API_BASE_URL=https://api.krewoxa.com
```

- An APK to install directly on a phone: `build/app/outputs/flutter-apk/app-release.apk`.
- A bundle for the Play Store: use `flutter build appbundle --release ...` instead;
  the file is `build/app/outputs/bundle/release/app-release.aab`.

## Every release: raise the build number

In `apps/mobile/pubspec.yaml`, `version: 0.1.0+1` is `name+buildNumber`. Google Play (and Android, when updating
over an installed copy) needs the build number after the `+` to **go up on every build you hand out**.
Change `0.1.0+1` to `0.1.0+2`, then `0.1.1+3`, and so on.

## Check a build before you hand it out

```bash
~/Android/Sdk/build-tools/*/apksigner verify --print-certs build/app/outputs/flutter-apk/app-release.apk
```

The certificate must be yours (the upload key), not "Android Debug".

## Phones that already have a debug-signed build

The owner's phone has an earlier release build signed with the debug key. Android refuses to install an app over
a copy signed with a different key. **Uninstall the old app first**, then install the new one and sign in again.
Nothing is lost: all data is on the server.

## Local test builds only

To build a release without the real key (for example on a machine that does not have it), you must say so:

```bash
HRMS_ALLOW_DEBUG_SIGNING=1 flutter build apk --release --dart-define=API_BASE_URL=https://api.krewoxa.com
```

The result is debug-signed. Never hand it to staff and never upload it to Play. The `https://` rule still applies.

## Push notifications (optional until Firebase is set up)

Put the project's `google-services.json` at `apps/mobile/android/app/google-services.json` (not committed).
The build applies the Firebase plugin only when the file is there; without it the app works and push stays off.

## Not covered here

- A Google Play Console account and the store listing.
- The Firebase project and `google-services.json`.
- iOS (MOB-004).
- A CI job that builds the release bundle. It needs the keystore or the debug-signing opt-out in CI and a change under
  `.github/`, which a person must merge (see `AGENTS.md`).
