# Example Lessons

Real lessons from Android, React Native and Expo work, kept here as examples of
what a good lesson looks like: one line, exact names, a verified fix.
Your own lessons live in `~/.sentinel/lessons.md` (global, shared by every agent)
and `<project>/.agent/lessons.md` (project). Import these with:
`python3 scripts/log_lesson.py --import references/example-lessons.md`

- **[Android/Gradle] Duplicate BouncyCastle classes with pdfbox-android** (added 2026-12-08): Exclude `org.bouncycastle:bcprov-jdk15to18` from `com.tom-roush:pdfbox-android` when `bcprov-jdk18on` is also declared in `build.gradle`.
- **[Android/Manifest] ML Kit DEPENDENCIES merger conflict** (added 2026-12-08): When combining `document_ui` with `expo-camera` or `expo-dev-launcher` (`barcode_ui`), declare `android:value="document_ui,barcode_ui" tools:replace="android:value"` in `android/app/src/main/AndroidManifest.xml` so both debug and release builds succeed.
- **[Android/R8] pdfbox-android missing JP2 classes in release** (added 2026-12-08): Add `-dontwarn com.gemalto.jp2.**` to `android/app/proguard-rules.pro` when `minifyEnabled true` is used with `pdfbox-android`.
- **[React/Compiler] react-hooks/immutability & set-state-in-effect** (added 2026-12-08): With React Compiler ESLint rules enabled, update Reanimated shared values with `.set(...)` instead of `.value = ...`, never call `setState` synchronously inside `useEffect` (defer or initialize state directly), and declare all state setters before any hook that references them.
- **[Android/ADB] Wireless debugging port & HyperOS pm list** (added 2026-12-08): Run `adb mdns services` to get the active wireless port (which changes across reconnects), and pass `--user 0` to `adb shell pm list packages` on HyperOS/MIUI devices to avoid user-10 `SecurityException`.
- **[SQLite/Expo] Safe schema evolution** (added 2026-12-08): Always check `PRAGMA table_info(<table>)` before running `ALTER TABLE ADD COLUMN` so existing installs upgrade without crashing.
