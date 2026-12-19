#!/usr/bin/env bash
# ReadKeep 本机构建脚本（复用 CardWallet 验证过的本机工具链，不改系统环境变量）
# 用法: bash build-apk.sh [debug|release]   默认 release
# 前置: android-app 下已 npm install + npx cap sync android
set -euo pipefail

WORK="$(cd "$(dirname "$0")" && pwd)"          # android-app 根
ANDROID="$WORK/android"
TASK="assembleRelease"
[ "${1:-release}" = "debug" ] && TASK="assembleDebug"

export JAVA_HOME="D:/Environment/Mobile/jdk-21"
export GRADLE_USER_HOME="D:/Environment/Mobile/gradle-home"
export ANDROID_HOME="/d/Environment/Mobile/android-sdk"
export ANDROID_SDK_ROOT="/d/Environment/Mobile/android-sdk"

# 1) 同步 www → assets/public（重复执行保险，cap sync 已做）
if [ -d "$WORK/www" ]; then
  PUB="$ANDROID/app/src/main/assets/public"
  mkdir -p "$PUB"
  cp -r "$WORK/www/." "$PUB/"
fi

# 2) 构建
cd "$ANDROID"
"D:/Environment/Mobile/gradle-8.11.1/bin/gradle" "$TASK" --console=plain --no-daemon \
  -Dorg.gradle.jvmargs="-Xmx2g -Dfile.encoding=UTF-8"

# 3) 产物
if [ "$TASK" = "assembleDebug" ]; then
  ls -lh "$ANDROID/app/build/outputs/apk/debug/app-debug.apk"
else
  ls -lh "$ANDROID/app/build/outputs/apk/release/app-release.apk"
fi