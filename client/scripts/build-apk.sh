#!/bin/sh
# Run by the `mobile` service: builds the APK into /apk, which the web container serves.
set -eu

start=$(date +%s)

# Generates android/ from app.json (never committed, see docs/MOBILE.md)
npx expo prebuild --platform android --no-install

cd android
# Release build: the JS bundle is inside, signed with the generated debug key.
# Only phones (arm64) and emulators (x86_64): half the native compilation.
# 4 workers keep the C++ compilers under the container's memory cap (compose mem_limit).
./gradlew assembleRelease --no-daemon --build-cache --max-workers=4 \
  -PreactNativeArchitectures=arm64-v8a,x86_64

# Copy then rename: the web server never serves a half-written file
cp app/build/outputs/apk/release/app-release.apk /apk/area.apk.tmp
mv /apk/area.apk.tmp /apk/area.apk

echo "APK built in $(( $(date +%s) - start ))s: http://localhost:8081/apk/area.apk"
