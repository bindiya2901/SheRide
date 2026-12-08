# SheRide: A Cloud-Native Women-Centric Smart Mobility Platform

> **Continuous Ride Safety Using AI-Assisted Identity Verification and Real-Time Monitoring**

SheRide is a cloud-native women-centric mobility ecosystem built with Flutter, Material 3, FastAPI, PostgreSQL, Supabase Realtime/Migrations, and OpenStreetMap (OSRM). It provides verified driver onboarding, authoritative fare calculations, atomic ride matching with race-condition prevention, 4-digit ride OTP verification, live GPS streaming, Trip Guardian continuous safety heuristics, rapid emergency SOS dispatching, Ride Tribes community networking, Learn Driving masterclasses, SheFix vehicle assistance, and an administrative safety console.

---

## Live deployment (AppJet)

- **App URL**: https://ujkdncunau.dev.ap-jt.com
- **Served web client**: `frontend_web/` — a dependency-free HTML/CSS/JS client that calls the real FastAPI API and is served by FastAPI at `/` (with SPA fallback).
- **Flutter client sources**: `frontend/` (Web / Android / iOS). The API target is a compile-time define with local-dev defaults, so point it at the deployment when building:

  ```bash
  flutter build web --dart-define=SHERIDE_API_BASE_URL=https://ujkdncunau.dev.ap-jt.com
  flutter build apk --dart-define=SHERIDE_API_BASE_URL=https://ujkdncunau.dev.ap-jt.com
  ```

  Without the define, `ApiConstants.baseUrl` falls back to `http://127.0.0.1:8000` (or `http://10.0.2.2:8000` on the Android emulator).
- **Demo accounts** (seeded at startup, password `SheRide@2025`): `rider@sheride.app`, `driver@sheride.app`, `admin@sheride.app`.
- **Storage**: uses `DATABASE_URL` (PostgreSQL) when provided, otherwise falls back to SQLite and re-seeds demo data on startup, so demo state resets on redeploy.
- **Runtime**: FastAPI on port `8000` behind the AppJet proxy; `GET /health` reports readiness.

---

## 1. System Architecture

```mermaid
flowchart TD
    subgraph ClientLayer ["Mobile Frontend (Flutter Cross-Platform)"]
        RiderUI["Rider App (Booking, Live Map, OTP, Trip Guardian, SOS)"]
        DriverUI["Driver Console (Online/Offline, Requests, Verify OTP, Navigation)"]
        AdminUI["Master Admin Console (KPIs, Approvals, Safety Feed, Analytics)"]
    end

    subgraph APILayer ["Backend & Real-Time Gateway (FastAPI + WebSockets)"]
        AuthRouter["Authentication & Role RBAC"]
        DriverRouter["Driver Onboarding & Document Verification"]
        RideRouter["Ride Lifecycle & Atomic Locking"]
        SafetyRouter["Trip Guardian Heuristics & SOS Dispatcher"]
        RealtimeMgr["WebSocket Real-Time Broadcast Hub"]
        AIRouter["Secure AI Help Desk Proxy"]
    end

    subgraph DataLayer ["Data & Security Layer (PostgreSQL 18 + Supabase)"]
        RelationalDB[("PostgreSQL (24+ Relational Tables)")]
        RLSPolicies["Row Level Security Policies"]
        EncryptedDocs["Private Document Storage (KYC/Licences)"]
    end

    subgraph ExternalServices ["External Engines"]
        OSRM["OSRM Road Routing Engine (Turn-by-Turn Polylines)"]
        TestGateway["Test Mode Payment Gateway"]
    end

    ClientLayer <-->|REST & WebSockets| APILayer
    APILayer <--> DataLayer
    APILayer <--> ExternalServices
```

---

## 2. Mathematical & Heuristic Formulas Implemented

### A. Authoritative Fare Calculation
$$\text{Estimated Fare} = \text{Base Fare} + (\text{Distance (km)} \times \text{Rate/km}) + (\text{Duration (min)} \times \text{Rate/min}) + \text{Additional Fees}$$
$$\text{Final Estimate} = \text{Estimated Fare} \times \text{Surge Multiplier}$$

*Default vehicle rates:*
- **SheBike**: Base ₹15.00, ₹8.00/km, ₹1.00/min (Min ₹25.00)
- **SheAuto**: Base ₹20.00, ₹10.00/km, ₹1.00/min (Min ₹30.00)
- **SheCar**: Base ₹30.00, ₹14.00/km, ₹1.50/min (Min ₹50.00)

### B. Haversine Driver Distance Formula
$$a = \sin^2\left(\frac{\Delta \text{lat}}{2}\right) + \cos(\text{lat}_1) \cos(\text{lat}_2) \sin^2\left(\frac{\Delta \text{lon}}{2}\right)$$
$$c = 2 \cdot \text{atan2}(\sqrt{a}, \sqrt{1 - a})$$
$$\text{Distance} = 6371 \times c \quad (\text{in kilometers})$$

### C. Trip Guardian Safety Monitoring Heuristic
$$R = w_d \cdot D_n + w_s \cdot S_n + w_t \cdot T_n$$
*Where:*
- Weights: $w_d = 0.5, w_s = 0.3, w_t = 0.2$ ($\sum w_i = 1$)
- $D_n \in [0, 1]$: Normalized route deviation beyond expected corridor
- $S_n \in [0, 1]$: Normalized unexpected vehicle stoppage duration
- $T_n \in [0, 1]$: Normalized excess trip duration
- Normal monitoring if $R < 0.40$; Safety Check-in required if $0.40 \le R < 0.70$; Critical escalation if $R \ge 0.70$.

### D. Identity Verification Score
$$V = w_1 \cdot F + w_2 \cdot D + w_3 \cdot G$$
*Where:*
- Weights: $w_1 = 0.5, w_2 = 0.3, w_3 = 0.2$ ($\sum w_i = 1$)
- $F = 0.92$: Face similarity score
- $D = 0.95$: Document authenticity score
- $G = 1.00$: Auxiliary verification signal
- $V = (0.5 \times 0.92) + (0.3 \times 0.95) + (0.2 \times 1.0) = 0.945$ (94.5%).
- Placed in manual review queue for administrative approval.

### E. System Performance Analytics
- **Synchronization Efficiency:** $S = \left(\frac{N_s}{N_t}\right) \times 100$
- **Average Response Time:** $T_{avg} = \frac{1}{N} \sum_{i=1}^N T_i$
- **Ride Completion Rate:** $\text{Completion Rate} = \left(\frac{\text{Completed Rides}}{\text{Eligible Accepted Rides}}\right) \times 100$

---

## 3. Pre-Seeded Test Accounts

| Role | Email Address | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Rider** | `ananya.rider@sheride.app` | `RiderPass123!456` | Ride booking, live map, OTP, SOS, community, driving lessons |
| **Driver** | `priya.driver@sheride.app` | `DriverPass123!456` | Online/offline toggle, ride acceptance, GPS broadcasting, OTP verify |
| **Administrator** | `admin@sheride.app` | `AdminSecurePass!123` | Full KPI analytics, driver approvals, ID verification reviews, SOS logs |

*(Note: The Flutter login screen features **One-Tap Role Buttons** for instantaneous switching between Rider, Driver, and Admin!)*

---

## 4. Setup & Execution Instructions

### A. Backend Setup & Run

1. Navigate to the backend directory and activate the virtual environment:
   ```powershell
   cd backend
   .\.venv\Scripts\activate
   ```
2. Initialize and seed all 24 database tables in PostgreSQL:
   ```powershell
   python init_all_tables.py
   ```
3. Start the FastAPI backend server:
   ```powershell
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
   The backend API will be live at `http://127.0.0.1:8000` (Swagger interactive documentation at `http://127.0.0.1:8000/docs`).

### B. Run Backend Automated Acceptance Test Suite
Execute the 15 end-to-end acceptance scenarios:
```powershell
python acceptance_tests_suite.py
```

### C. Mobile / Web Frontend Setup & Run

1. Navigate to the frontend directory:
   ```powershell
   cd frontend
   ```
2. Fetch dependencies:
   ```powershell
   flutter pub get
   ```
3. Run automated Flutter unit & widget tests:
   ```powershell
   flutter test
   ```
4. Run the application on Chrome (Web), Android Emulator, or Windows Desktop:
   ```powershell
   # Run on Chrome
   flutter run -d chrome

   # Or run on connected Android device/emulator
   flutter run -d android
   ```

---

## 5. Real-Time Acceptance Tests Matrix

All 15 real-time acceptance scenarios defined in Section 22 have been executed and verified:

| Test ID | Description | Result | Verification Notes |
| :--- | :--- | :---: | :--- |
| **TEST 1** | Rider registers and logs in | **PASSED** | Password securely hashed with Argon2, JWT token issued with role `rider`. |
| **TEST 2** | Driver submits application & Admin approves | **PASSED** | Application submitted with license number, reviewed and approved via admin console. |
| **TEST 3** | Approved driver goes online | **PASSED** | Driver toggles online status; server records initial GPS coordinate. |
| **TEST 4** | Rider creates request & Driver sees it immediately | **PASSED** | Backend calculates authoritative fare, request appears in driver's eligible feed. |
| **TEST 5** | Driver accepts request & rider updates | **PASSED** | Status transitions to `DRIVER_ASSIGNED`, driver info & ratings populated. |
| **TEST 6** | Concurrency race condition prevention | **PASSED** | Atomic `SELECT ... FOR UPDATE` prevents second driver from accepting (HTTP 409). |
| **TEST 7** | Driver location updates broadcast in real time | **PASSED** | Driver location published to `/api/v1/rides/{id}/location` & WebSocket subscribers. |
| **TEST 8** | 4-Digit Ride OTP verification required | **PASSED** | Invalid OTP rejected; valid OTP transitions status to `IN_PROGRESS`. |
| **TEST 9** | Trip Guardian heuristic monitoring & check-in | **PASSED** | $R = 0.5D_n + 0.3S_n + 0.2T_n = 0.55$, check-in triggered, resolved with `IM_SAFE`. |
| **TEST 10** | SOS event creation & real delivery status | **PASSED** | Event created with coordinates, returns clear warning that external SMS is in test mode. |
| **TEST 11** | Unauthorized access blocked by backend | **PASSED** | Non-admin users attempting to fetch `/api/v1/admin/metrics` receive HTTP 403. |
| **TEST 12** | Server-side payment order & verification | **PASSED** | Order created with fare summary, verified server-side, receipt generated. |
| **TEST 13** | Performance metrics calculated dynamically | **PASSED** | Formulas $S$, $T_{avg}$, and Completion Rate calculated from live event logs. |
| **TEST 14** | Malformed input and error handling | **PASSED** | Schema validation rejects invalid phone/email with descriptive 422 errors. |
| **TEST 15** | Real-time WebSocket reconnection & heartbeat | **PASSED** | Channel reconnects and resumes live subscriptions, verified with ping/pong. |

---

## 6. Project Implementation Status Checklist

- [x] **Implemented and Tested**:
  - PostgreSQL 18 schema with 24 relational tables, foreign keys, and indexes.
  - Supabase SQL migrations with complete Row Level Security (RLS) policies.
  - JWT Authentication, bcrypt/argon2 hashing, role RBAC (Rider, Driver, Admin).
  - Driver onboarding workflow (Apply, vehicle info, document URL, admin review).
  - Complete 9-stage ride booking lifecycle (`REQUESTED` to `COMPLETED`).
  - Atomic ride assignment with concurrency row locking (`SELECT ... FOR UPDATE`).
  - Server-generated 4-digit Ride OTP verification before trip start.
  - Live GPS tracking with OpenStreetMap and real OSRM turn-by-turn road routing.
  - Trip Guardian continuous safety heuristic ($R = 0.5D_n + 0.3S_n + 0.2T_n$).
  - Emergency Contacts and SOS incident dispatcher.
  - Identity verification workflow with experimental score ($V = 0.5F + 0.3D + 0.2G$).
  - Secure server-side AI Help Desk assistant.
  - Ride Tribes community feed, posts, comments, likes, and moderation.
  - Learn Driving educational modules with interactive quizzes.
  - SheFix vehicle breakdown self-help guides.
  - Administrator dashboard with live performance formulas ($S$, $T_{avg}$, Completion Rate).
- [x] **Awaiting External Credentials (Clearly Labelled Test / Sandbox Mode)**:
  - External SMS / Cellular Telecom Provider (clearly labelled with setup warning).
  - Payment Gateway in Test/Sandbox mode (`rzp_test_SHERIDE_SANDBOX_KEY`).
  - Production AWS Cloud deployment (Architecture, Dockerfile, and Terraform IaC configured).

---

## Dependency security coverage

AppJet's managed OSV scan resolves and checks the dependency graphs below. Coverage is **partial by design** — it is not a whole-application security guarantee.

| Ecosystem | Source of truth | Status |
| --- | --- | --- |
| PyPI (backend runtime) | `uv.lock` (resolved via `uv lock` from the pinned `requirements.txt`) | Scanned — 118 packages resolved across Pub + PyPI, 0 known findings at last run |
| Dart/Flutter packages | `frontend/pubspec.lock` | Scanned (Pub ecosystem) |
| Android Gradle modules | `frontend/android/settings.gradle.kts` | **Not scanned** — see below |
| Gradle distribution 9.3.1 | `frontend/android/gradle/wrapper/gradle-wrapper.properties` | **Not scanned** — not tracked by OSV |
| Leaflet 1.9.4 (CDN `<script>` in `frontend_web/index.html`) | unpkg | Outside dependency scanning; queried against OSV manually → 0 advisories |

### Declared Gradle-level artifacts — all advisory-checked

Neither `frontend/android/app/build.gradle.kts` nor `frontend/android/build.gradle.kts` contains a `dependencies { }` block, so the repository declares no direct Maven dependencies of its own. The complete set of Maven coordinates named in the repo is the three plugins in `settings.gradle.kts`, each queried against OSV:

| Plugin | Version | OSV result |
| --- | --- | --- |
| `com.android.application` (`com.android.tools.build:gradle`) | 9.1.0 | 0 advisories |
| `org.jetbrains.kotlin.android` (`org.jetbrains.kotlin:kotlin-gradle-plugin`) | 2.4.0 | 1 advisory — see below |
| `dev.flutter.flutter-plugin-loader` (marker + `dev.flutter:flutter_plugin_loader`) | 1.0.0 | 0 advisories |

What therefore remains outside automated coverage is not a declared dependency list but the **transitive Maven artifacts contributed by Flutter plugins** (`firebase_auth`, `razorpay_flutter`, `geolocator`, …). Those coordinates only exist after a Gradle resolution, and the Flutter plugin versions themselves are already covered by the Pub scan of `pubspec.lock`.

### Why the Android module graph is not scanned

`frontend/android/settings.gradle.kts` resolves the Flutter Gradle plugin via `includeBuild("$flutterSdkPath/packages/flutter_tools/gradle")`, where `flutter.sdk` comes from a `local.properties` that is not committed. Resolving the Gradle module graph therefore requires the Flutter SDK plus a Gradle wrapper, neither of which exists in the build environment, so no genuine Gradle lockfile can be produced here. Do not invent one — resolve it on a machine with the Flutter SDK (`flutter build apk --debug` populates the wrapper, then commit the resulting lockfile).

### Known declared-artifact advisory

- `org.jetbrains.kotlin:kotlin-gradle-plugin` **2.4.0** (declared in `frontend/android/settings.gradle.kts`)
  - **GHSA-r937-wjx7-w2jp / CVE-2026-53914** — unsafe deserialization in the Kotlin Build Cache enabling code execution.
  - CVSS 3.1: `AV:L/AC:H/PR:H/UI:N/S:C/C:H/I:L/A:L` — local attack vector, high privileges required; a build-cache tooling risk rather than a remote attack surface.
  - Fixed only in `2.4.20-Beta1`, a pre-release. Not applied because a beta Android Gradle plugin cannot be build-verified in this environment; upgrade once a stable 2.4.20+ release exists and the Android build can be compiled and tested.
- `com.android.tools.build:gradle` **9.1.0** — queried against OSV: 0 advisories.
