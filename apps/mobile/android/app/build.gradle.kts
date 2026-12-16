import java.util.Base64
import java.util.Properties

plugins {
    id("com.android.application")
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// ---- Release signing ----------------------------------------------------------------------------
// The upload keystore lives outside git. `android/key.properties` (git-ignored) points at it:
//   storeFile=/absolute/path/to/upload-keystore.jks
//   storePassword=...
//   keyAlias=upload
//   keyPassword=...
// See docs/deployment/MOBILE_ANDROID_RELEASE.md. Without it a release build fails (below) rather
// than quietly shipping a debug-signed app that Google Play rejects.
val keyProperties = Properties().apply {
    val file = rootProject.file("key.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}
val hasReleaseKey = keyProperties.getProperty("storeFile") != null

android {
    namespace = "com.staffspectrum.hrms_mobile"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }

    kotlinOptions {
        jvmTarget = JavaVersion.VERSION_11.toString()
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "com.staffspectrum.hrms_mobile"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (hasReleaseKey) {
            create("release") {
                storeFile = file(keyProperties.getProperty("storeFile"))
                storePassword = keyProperties.getProperty("storePassword")
                keyAlias = keyProperties.getProperty("keyAlias")
                keyPassword = keyProperties.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            // The task-graph check below refuses a release build with neither the release key nor
            // the explicit debug-signing opt-out, so the debug fallback is only ever a local test build.
            signingConfig = if (hasReleaseKey) signingConfigs.getByName("release") else signingConfigs.getByName("debug")
        }
    }
}

// ---- Release build guards ------------------------------------------------------------------------
// A release build must be signed with the upload key and must talk to the API over https. Android
// blocks cleartext traffic in release, so an app built against the default http://localhost:8000
// would install fine and then never get past the login screen (MOB-001).
//   HRMS_ALLOW_DEBUG_SIGNING=1  allows a debug-signed release build for local testing only.
gradle.taskGraph.whenReady {
    val releaseBuild = allTasks.any { task ->
        task.project == project &&
            (task.name.startsWith("assemble") || task.name.startsWith("bundle") || task.name.startsWith("package")) &&
            task.name.endsWith("Release")
    }
    if (!releaseBuild) return@whenReady

    if (!hasReleaseKey && System.getenv("HRMS_ALLOW_DEBUG_SIGNING") != "1") {
        throw GradleException(
            "Release build refused: android/key.properties is missing, so the app would be signed with " +
                "the debug key (Google Play rejects it). Create the upload keystore and key.properties " +
                "(docs/deployment/MOBILE_ANDROID_RELEASE.md), or set HRMS_ALLOW_DEBUG_SIGNING=1 for a local test build."
        )
    }

    // Flutter passes every --dart-define as comma-separated base64 "KEY=value" pairs.
    val defines = (project.findProperty("dart-defines") as String?)
        ?.split(",")
        ?.filter { it.isNotEmpty() }
        ?.mapNotNull { String(Base64.getDecoder().decode(it)).split("=", limit = 2).takeIf { kv -> kv.size == 2 } }
        ?.associate { it[0] to it[1] }
        ?: emptyMap()
    val apiBaseUrl = defines["API_BASE_URL"]
    if (apiBaseUrl == null || !apiBaseUrl.startsWith("https://")) {
        throw GradleException(
            "Release build refused: --dart-define=API_BASE_URL must be an https:// address " +
                "(got: ${apiBaseUrl ?: "nothing, so the app would default to http://localhost:8000"}). " +
                "Example: flutter build apk --release --dart-define=API_BASE_URL=https://api.krewoxa.com"
        )
    }
}

flutter {
    source = "../.."
}

// Firebase push. The plugin needs google-services.json (a per-project file from the Firebase
// console, not committed); without it the plugin would fail the build, so apply it only when the
// file is present. A build without it still compiles and runs, with push switched off.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}
