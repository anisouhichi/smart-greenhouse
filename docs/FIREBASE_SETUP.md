# Firebase Project Configuration & Setup Guide

This guide walks you through setting up Firebase for the Smart Greenhouse Digital Twin on the **Spark Free Plan**.

---

## 1. Create the Firebase Project
1. Go to the [Firebase Console](https://console.firebase.google.com/).
2. Click **Add project**.
3. Name your project (e.g. `smart-greenhouse-iot`).
4. Disable Google Analytics (optional, not required for this project) and click **Create project**.

---

## 2. Set Up Realtime Database
1. In the left sidebar, navigate to **Build** > **Realtime Database**.
2. Click **Create Database**.
3. Select a database location (e.g. `us-central1` or `europe-west1`).
4. Choose **Start in locked mode** and click **Enable**.
5. Note your Realtime Database URL (e.g., `https://smart-greenhouse-iot-default-rtdb.firebaseio.com/`).
6. Click on the **Rules** tab in the Realtime Database view:
   - Replace the default rules with the contents of [firebase/database.rules.json](../firebase/database.rules.json).
   - Click **Publish**.

---

## 3. Enable Authentication (Device Account)
1. In the left sidebar, navigate to **Build** > **Authentication**.
2. Click **Get Started**.
3. In the **Sign-in method** tab, click **Email/Password**:
   - Enable **Email/Password**.
   - Leave **Email link (passwordless sign-in)** disabled.
   - Click **Save**.
4. Go to the **Users** tab:
   - Click **Add user**.
   - Email: `esp32-greenhouse-01@greenhouse.internal`
   - Password: Choose a strong password (e.g. `GreenhouseDev2026!`).
   - Click **Add user**.
   - This device account will be used by the ESP32 firmware to authenticate and receive an `idToken`.

---

## 4. Obtain the Web API Key
1. In the left sidebar, click the **Gear icon (Project Settings)**.
2. In the **General** tab, look for **Web API Key** (e.g., `AIzaSy...`).
3. You will need this key for the ESP32 firmware configuration in `firmware/include/secrets.h`.

---

## 5. Generate Admin SDK Service Account Key (Backend)
1. In **Project Settings**, switch to the **Service accounts** tab.
2. Ensure **Firebase Admin SDK** is selected.
3. Click **Generate new private key**, then confirm by clicking **Generate key**.
4. A `.json` file will download to your computer.
5. Rename the downloaded file to:
   ```
   firebase/serviceAccountKey.json
   ```
   *(Note: This file is already strictly gitignored in `.gitignore`)*.

---

## 6. Configure Local Environment (`.env`)
1. In the repository root, copy the template:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Open `.env` and set:
   ```env
   FIREBASE_DATABASE_URL=https://your-project-id-default-rtdb.firebaseio.com
   FIREBASE_CREDENTIALS_PATH=firebase/serviceAccountKey.json
   ```
