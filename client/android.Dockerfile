# Builds the Android APK when the container starts (scripts/build-apk.sh), not in the image:
# `docker compose up --build` builds every image before starting anything, and the APK
# takes minutes. The image only holds the tools: Java, Node, the Android SDK tools.
FROM node:22-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-17-jdk-headless unzip \
 && rm -rf /var/lib/apt/lists/*

# Only the SDK command line tools and the licenses. Gradle downloads the exact NDK,
# build tools and platform the project asks for into ANDROID_HOME (a volume, so once).
ENV ANDROID_HOME=/opt/android-sdk
ARG CMDLINE_TOOLS=13114758
RUN curl -fsSL -o /tmp/tools.zip \
      "https://dl.google.com/android/repository/commandlinetools-linux-${CMDLINE_TOOLS}_latest.zip" \
 && mkdir -p "$ANDROID_HOME/cmdline-tools" \
 && unzip -q /tmp/tools.zip -d "$ANDROID_HOME/cmdline-tools" \
 && mv "$ANDROID_HOME/cmdline-tools/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest" \
 && rm /tmp/tools.zip \
 && yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses > /dev/null

# No prompts from Expo
ENV CI=1
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
CMD ["sh", "scripts/build-apk.sh"]
