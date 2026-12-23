# Garmin Integration Feasibility – Research Report

Research date: 2026-12-23. Scope: one amateur runner in Italy building a personal, non-commercial, local-first app (Windows, Python/web).

**Evidence labels**
- **VERIFIED**: confirmed on an official Garmin, Strava or intervals.icu page, or on official package metadata (URL given).
- **REPORTED**: community sources such as press, GitHub, forums or blogs (cited).
- **ASSUMPTION**: our own inference. Must be checked before we rely on it.

> **Headline finding:** The landscape changed a great deal in 2026. Garmin now offers an **official Personal API**: a self-service key for your own data, pull-only, free of charge as far as we can tell. It covers activities (JSON + FIT), health/wellness (JSON) and women's health. It does **not** push workouts. At the same time, Garmin tightened its terms for third-party redistribution (October 2026), so intervals.icu can no longer be considered a safe "data bridge". The old unofficial login libraries broke in March 2026. `garth` is dead. `python-garminconnect` survives with its own login flow, but this means an ongoing arms race with Garmin's anti-bot measures.

---

## 1. Garmin Connect Developer Program (official)

### 1.1 Tiers and eligibility
| Tier | Who | APIs | Delivery | Notes |
|---|---|---|---|---|
| **Personal** | Individuals accessing **their own** data | Activity (JSON + FIT), Health (JSON), Women's Health (JSON) | **Pull only** | Self-service key from Connect web settings (`connect.garmin.com/app/settings/personalApiToken`). No application step. |
| **Starter** (business) | Organisations, including individual developers | Activity, Courses, Health, **Training**, Women's Health | Push only | Apply via form. No historical data. Limited user count. |
| **Enterprise** (business) | Companies at scale | All of Starter + Golf | Push or ping/pull | Historical data from 1 month+. Terms negotiated. |

- VERIFIED: tier table, eligibility wording, pull/push model and how to get the Personal key. Source: https://developer.garmin.com/gc-developer-program/overview (fetched 2026-12-23, ©2026).
- VERIFIED: Personal API rules (Personal FAQ, https://developer.garmin.com/gc-developer-program/personal/personal-faq/):
  - The API is "not intended for commercial applications serving multiple end users" and must stay personal and non-commercial.
  - Key lifetime is selectable: 30 days, 90 days, 180 days or 1 year. Garmin shows the key only once.
  - Access tokens last 24 h. There are no refresh tokens.
  - Rate limits exist but are not published.
  - The API offers "a selection of commonly used data attributes", which may not be everything Connect shows.
  - Third-party AI processing of your own data is allowed under the same personal, non-commercial rules.
- VERIFIED: the token endpoint is `POST https://personal.connectapi.garmin.com/personalapitoken-service/personal-api/personal-api-key/token`. Garmin points to Swagger docs at `developer.garmin.com/gc-developer-program/personal/swagger-docs` for the endpoint list. Source: Garmin Personal API page, https://developer.garmin.com/gc-developer-program/personal/personal-api.
- VERIFIED: Garmin publishes an official Apache-2.0 Python client, https://github.com/garmin/connect-personal-api-python (requires Python ≥ 3.12). Its wrappers cover:
  - Daily wellness: daily summaries, stress, steps, heart rate, **HRV**, **Body Battery**, SpO2, hydration
  - Sleep and sleep summaries
  - Fitness: **VO2 max**, fitness age, HR zones
  - Body: weight
  - Menstrual cycle
  - Activities: search, single activity, download (ZIP/FIT)
- REPORTED: launched around October 2026, when Garmin reopened the developer programme after a freeze of about seven months (applications paused from May 2026). Sources: the5krunner, 22 Oct 2026 (updated 16 Dec 2026), https://the5krunner.com/2026/10/22/garmin-personal-api/ and https://the5krunner.com/2026/10/14/garmin-api-intervals-third-party-apps/.
- REPORTED: practical quirks (kelvinism.com, Nov 2026, https://www.kelvinism.com/2026/11/garmin-personal-api.html):
  - The token comes back as plain-text JWT.
  - The stress endpoint caps at about 28 days per request.
  - Weight is returned in grams.
  - Historical sync back to 2019 worked for the author.
  - Garmin's OpenAPI spec reportedly lists 28 endpoints. Fields are often null or omitted. Source: https://github.com/mic-sob/garmin-connect-personal-api.
- REPORTED, conflicting: a Garmin developer-forum thread (late 2026) states that **VO2 max is not exposed** by any Personal API endpoint or API-delivered FIT file. Garmin staff only "forwarded the feedback" (https://forums.garmin.com/developer/fit-sdk/f/discussion/446690/). The official client now wraps a VO2 max endpoint, so it may have been added since. **Requires validation with the user's own key.**

### 1.2 Metric coverage
| Metric | Personal API | Business Health/Activity API | Status |
|---|---|---|---|
| Sleep (stages, score), resting HR, stress, Body Battery, SpO2, respiration | Yes | Yes | VERIFIED (client wrappers; Health API page https://developer.garmin.com/gc-developer-program/enterprise/health-api/) |
| HRV (overnight values) | Yes (HRV endpoint) | Yes | VERIFIED that an endpoint exists. Whether **HRV Status** (baseline/balanced) is included is unknown |
| Activities: pace, HR, cadence, power, running dynamics | Via FIT download + JSON | Yes | VERIFIED (FIT download exists). Field completeness: see §2 |
| VO2 max | Endpoint wrapped; reports conflict | – | Needs validation |
| Training Effect (aerobic/anaerobic) | In FIT session message (documented field) | Same | ASSUMPTION that it survives API delivery (documented fields are kept, per Garmin, see §2) |
| **Training Readiness, Training Status, Acute/Chronic Load, Load Focus, Recovery Time, Race Predictor, Lactate Threshold history, Performance Condition, Endurance/Hill Score** | **No evidence of any endpoint** | No evidence | **Treat as UNAVAILABLE** (ASSUMPTION based on absence in docs and clients). We must compute our own equivalents |

### 1.3 Workouts (Training API)
- VERIFIED: the Training API publishes workouts and training plans to the Garmin Connect calendar, from which they sync to the device. It is available **only in the Starter and Enterprise business tiers**. Source: https://developer.garmin.com/gc-developer-program/enterprise/training-api/.
- REPORTED: a Personal key cannot push workouts (the5krunner, 22 Oct 2026).
- REPORTED: Starter applicants need a public website and a privacy policy, and apps stay "unverified" until review (the5krunner).
- ASSUMPTION: a hobbyist *could* apply for Starter, but approval is not guaranteed and the bar is business-oriented.
- VERIFIED: sending scheduled workouts from Connect overwrites the device's training calendar. Source: Garmin manual "About the Training Calendar", https://www8.garmin.com/manuals/webhelp/GUID-3A791586-B59F-4B37-B9C5-5A41F8C6BE0B/EN-US/GUID-F5EB9C7C-A74E-4A26-BFB5-1E6DA4399067.html.

## 2. Manual and file-based routes

### 2.1 Bulk export (Account Data Management → "Export Your Data")
- REPORTED: you receive a ZIP containing a `DI_CONNECT/` tree:
  - `DI-Connect-Uploaded-Files` / `DI-Connect-UploadGDPR`: original activity FIT files, zipped.
  - `DI-Connect-Wellness`: `*_sleepData.json`, `userBioMetrics`, monitoring JSON.
  - `DI-Connect-Fitness`: activity summaries JSON.
  - `DI-Connect-Aggregator`: `UDSFile`, daily summaries including resting HR, and hydration.
  - `DI-Connect-Metrics`: `ActivityVo2Max`, `TrainingReadiness` files.

  Sources: intervals.icu forum, April 2025, https://forum.intervals.icu/t/which-files-are-needed-for-importing-all-garmin-data/97571, and https://github.com/tintin305/GarminSleepAnalytics.

  **This is the only route found that reportedly contains Training Readiness and VO2 max history as data.**
- REPORTED: overnight HRV in the bulk archive is buried in generic FIT files and is hard to locate. Source: https://forums.garmin.com/apps-software/mobile-apps-web/f/garmin-connect-web/423807/hrv-in-garmin-data-export.
- REPORTED: delivery takes anywhere from about 1 day to 30 days by e-mail link, and the download link is short-lived (about 3 days per Mozilla's review). This makes the export a one-off historical backfill, not a sync. The JSON schema is undocumented and may change (ASSUMPTION).

### 2.2 Single-activity downloads from Connect
- Connect offers "Export Original" (FIT, the richest), TCX, GPX and CSV (splits). ASSUMPTION based on common knowledge; not re-verified today.
- TCX and GPX lose running dynamics, Training Effect and most device-specific fields. Use FIT only.
- REPORTED: since about March 2026, Garmin **strips undocumented FIT messages and fields from files delivered through its APIs to third parties**. This removes VO2 max estimate, recovery time, performance condition and sweat loss. Garmin's quoted position (16 Mar 2026) is that "all messages and fields previously documented in the FIT SDK are still available". A manual "Export Original" still contains the undocumented fields. Sources: Runalyze blog, https://blog.runalyze.com/allgemein-en/garmin-api-fit-file-issue-missing-, and intervals.icu forum, https://forum.intervals.icu/t/garmin-fit-fields-not-coming-in-possible-garmin-is-filtering-data-prior-to-sending-to-intervals-icu/124287.
- ASSUMPTION: Personal API FIT downloads may also be stripped. Garmin has not said either way.

### 2.3 Where metrics live in the FIT profile
VERIFIED against the field names in Garmin's FIT Python SDK profile v21.223.0 (`garmin_fit_sdk/profile.py`, https://github.com/garmin/fit-python-sdk):

| Data | FIT message → fields |
|---|---|
| Running dynamics (per sample) | `record`: `vertical_oscillation`, `stance_time` (GCT), `vertical_ratio`, `step_length`, `cadence`, `power` |
| Running dynamics / power (summary) | `session` / `lap`: `avg_vertical_ratio`, `avg_stance_time`, `avg_step_length`, `avg_power`, `normalized_power` |
| Training Effect | `session`: `total_training_effect`, `total_anaerobic_training_effect`, `training_load_peak` |
| HR zones | `time_in_zone` |
| Beat-to-beat HRV during activity | `hrv` message (`time` array of RR intervals), `beat_intervals`. **Requires "Log HRV" enabled on the watch** (field `hrm_profile.log_hrv` exists) |
| Overnight HRV status | `hrv_status_summary`, `hrv_value` (in wellness/monitoring FIT files, not in activity files) |
| VO2 max (documented) | `max_met_data`: `vo2_max`, `max_met_category` |
| Wellness monitoring | `monitoring`, `stress_level`, `respiration_rate`, `spo2_data`, `sleep_level`, `sleep_assessment`, `hsa_body_battery_data` |
| Structured workouts | `workout`, `workout_step` (encodable, see §4) |

**Proprietary / Connect-only (no documented FIT field or API endpoint found):**
- Training Readiness score
- Training Status
- Acute Load and Load Focus
- HRV Status baseline band (there is a summary message, but its contents are device-dependent)
- Recovery Time (undocumented field, stripped from API files)
- Performance Condition
- Race Predictor
- Endurance Score and Hill Score
- Lactate threshold trend (LT may appear only as user-profile or device settings)

ASSUMPTION, partially REPORTED: the bulk export is the only known source for some of these values.

## 3. Unofficial libraries

| Library | Status (2026-12-23) | Evidence |
|---|---|---|
| **garth** (matin) | **Deprecated, dead.** README: "Garth is deprecated and no longer maintained… This is the final release." Garmin changed its auth flow and new logins no longer work. Existing OAuth1 tokens may work until they expire (about 1 year). | VERIFIED (https://github.com/matin/garth). Deprecation around 28 Mar 2026: REPORTED |
| **python-garminconnect** (cyberjunky) | **Active.** v0.3.22 released 6 Dec 2026 (0.3.21 on 28 Nov). Since 0.3.0 it no longer uses garth. It now emulates the **iOS app mobile SSO** (`sso.garmin.com/mobile/api/login`, `diauth.garmin.com`) with `curl_cffi` **TLS impersonation** and multiple fallback login strategies. Supports MFA. Includes typed workout upload/schedule/"push to device" for running workouts. Python ≥ 3.12. | VERIFIED (https://pypi.org/project/garminconnect/) |
| garmin-health-data, garmin-auth, garmin-givemydata | Newer community packages that emerged after the March 2026 breakage | REPORTED (PyPI listings) |

**Breakages in 2025-2026 (REPORTED):**
- Garmin introduced Cloudflare **TLS fingerprinting** that blocked non-browser clients. Source: Garmin forum thread "TLS fingerprinting blocks third-party clients", https://forums.garmin.com/apps-software/mobile-apps-web/f/garmin-connect-web/433892/.
- In March 2026 Garmin changed SSO, which killed garth.
- Recurrent 401 and 429 errors on login. Sources: python-garminconnect issues #332, #337 and #439, https://github.com/cyberjunky/python-garminconnect/issues.

**Terms of service and account risk:**
- These libraries impersonate the official mobile app. They are not endorsed by Garmin and can break at any time (VERIFIED as each project's own disclaimer).
- ASSUMPTION: this kind of access is very likely outside Garmin's consumer Terms of Use. We could not retrieve the exact clause today.
- REPORTED: the realistic risk is rate-limiting, temporary blocks or forced MFA. We found no reports of permanent account bans for low-volume personal use.
- Now that an official Personal API exists, Garmin has less reason to tolerate scraping. Expect further hardening (ASSUMPTION).

## 4. Pushing workouts to the watch

| Method | Official? | Works for a hobbyist today? |
|---|---|---|
| **Training API** (Connect calendar → device) | VERIFIED official | **Only with Starter/Enterprise business access.** Not with a Personal key (REPORTED) |
| **FIT workout file copied over USB** to `GARMIN\NewFiles` (some devices use `GARMIN\Workouts`) | Official format: FIT SDK workout file type and cookbook "Encoding FIT Workout Files", https://developer.garmin.com/fit/cookbook/encoding-workout-files/. Garmin manuals document `NewFiles` | **Yes.** Fully offline and robust. Generate the file with `garmin-fit-sdk`'s Encoder (VERIFIED encoder exists). The workout appears in the watch's Training > Workouts menu, sometimes after a restart. It does **not** appear in the Connect calendar (REPORTED: https://www.8020endurance.com/how-to-load-a-fit-file-on-your-garmin-device/, Garmin forum 389325) |
| **Garmin Connect workout builder** (manual) | Official | Yes, but manual |
| **python-garminconnect `upload_running_workout` + schedule** | Unofficial | Yes, currently (VERIFIED feature on PyPI), with the account and breakage risks above |
| **intervals.icu → Garmin Connect calendar** | Uses intervals.icu's own Garmin business app | Yes, currently (REPORTED). The developer states a 7-day calendar window, and edits do not always propagate: https://forum.intervals.icu/t/garmin-planned-workout-sync/130704 |
| **Connect IQ app** (on-watch workout player) | Official SDK, separate programme unaffected by the API changes (REPORTED) | Possible, but high effort (Monkey C, own workout runner) |

## 5. Third-party hubs

- **intervals.icu:**
  - Free, with a documented REST API. Personal use authenticates with Basic auth, username `API_KEY` (REPORTED: forum).
  - It receives Garmin activities (FIT) and wellness data: HRV, resting HR, sleep, weight and more (REPORTED).
  - It can push planned workouts to the Garmin calendar (REPORTED).
  - **However:** on **9 Oct 2026** its developer wrote that because of Garmin's changed terms "it is likely that we will have to block access to Garmin data via the API soon". Garmin-sourced activities, streams, files and wellness data, **including history**, may be returned as stubs, as already happens with Strava data. As of today no block is confirmed (REPORTED: https://forum.intervals.icu/t/api-access-to-intervals-icu/609/752; the5krunner, 14 Oct 2026). Intervals Pro shut down on 12 Oct 2026 for this reason.
  - Its own API terms are effective 31 Dec 2026, with a carve-out for personal keys used on one's own data (REPORTED: https://www.intervals.icu/api-terms/).
  - API-delivered FIT files are also stripped (see §2.2).
  - **Verdict: not a sanctioned or durable bridge for Garmin data.** It is fine as an optional analytics companion, or for workout push via its UI.
- **Strava API:**
  - The 2026 API Policy took effect on 1 Jun 2026. New developers on the Standard tier need a Strava subscription, and new apps start at a 1-athlete limit (REPORTED: https://tryterra.co/blog/strava-api-changes-2026; policy at https://www.strava.com/legal/api_policy).
  - AI use of API data is restricted, and it is unclear whether single-athlete AI inference is allowed (REPORTED: Strava community hub threads, 2026).
  - Streams carry only basic channels (HR, cadence, power, altitude, speed). No running dynamics, no Training Effect, no wellness data (ASSUMPTION from the API reference; not re-verified today).
  - **Verdict: unsuitable.**
- **Runalyze:**
  - A good reference for analytics methodology.
  - It is affected by the same FIT stripping (REPORTED, March 2026 blog).
  - We found no evidence that it is a practical API bridge. **Not recommended as a data source.**

## 6. FIT parsing libraries

| Library | Status | Recommendation |
|---|---|---|
| **garmin-fit-sdk** (official) | v21.223.0, released 1 Dec 2026. Decoder **and encoder**. FIT Protocol License (VERIFIED: https://pypi.org/project/garmin-fit-sdk/) | **Primary choice.** It is always current with new profile fields and is the official way to write workout files |
| **fitdecode** | v0.11.0, released 6 Aug 2025, after a four-year gap. MIT license. Frame-level, thread-safe, includes CLI tools (VERIFIED: https://pypi.org/project/fitdecode/) | Good secondary option for fast low-level or raw reading and debugging |
| **fitparse** (dtcooper) | Last release 1.2.0, Sep 2020. Maintainer is seeking help (REPORTED) | Avoid. Its profile is outdated |

## 7. Open-source projects worth studying

- **GarminDB** (tcgoetz): SQLite schema for activities and monitoring, offline rebuild from downloaded files. A listing reports v3.8.0 (May 2026). Its login dependency status is unclear (REPORTED). Useful as a reference **data model**.
- **garmin-grafana** (arpanghosh8453): python-garminconnect → InfluxDB/Postgres → Grafana. It documents real-world limits: 429 errors on repeated logins, intraday data older than about 6 months moved to cold storage (VERIFIED from its README, https://github.com/arpanghosh8453/garmin-grafana).
- **garmin/connect-personal-api-python**: the official reference client. The TypeScript port **mic-sob/garmin-connect-personal-api** documents schema quirks.
- **intervals.icu ecosystem**: its forum "API Integration Cookbook" and its training-load methodology (fitness/fatigue/form, HRV-guided training) are good references for the analytics layer.
- **python-garminconnect**: its `demo.py` and workout models are the best documentation of Connect's workout JSON schema.

---

## 8. Comparison

| Route | Data coverage | Officiality | Effort | Risk |
|---|---|---|---|---|
| **Garmin Personal API** | Activities (JSON + FIT), sleep, HRV, stress, Body Battery, RHR, SpO2, weight, possibly VO2 max. **No** readiness, load or status metrics. **No workout push** | **Official**, personal use | Low-medium | Low. Key expires (max 1 year), rate limits unpublished, FIT may be stripped |
| Garmin Starter (business) | + Training API (workout push), Courses | Official | High (application, website, privacy policy, review) | Approval uncertain |
| Bulk "Export Your Data" | Broadest history, including Training Readiness, VO2 max and original FIT | Official (GDPR right) | Medium (undocumented JSON) | Low. One-off and slow |
| Manual FIT "Export Original" | Full activity FIT with undocumented fields | Official | Low per file, tedious at scale | None |
| FIT from watch over USB | Activities (and monitoring files) directly from the device | Official file format | Medium | None. Some daily data is wiped after sync (REPORTED) |
| python-garminconnect | Almost everything Connect shows, including readiness, load and status endpoints. Workout upload and schedule | **Unofficial** (impersonates the iOS app) | Low-medium | **High.** Breakages in 2026, ToS exposure, MFA and 429 friction |
| intervals.icu API | Activities and wellness (Garmin-sourced) | Official for intervals.icu, but Garmin redistribution is restricted | Low | **High.** Block announced as "likely", history included |
| Strava API | Basic activity streams only | Official | Medium | Medium. AI restrictions, subscription requirement |
| FIT workout file → `NewFiles` | Workout push (device only) | **Official format** | Medium (encoder + USB) | None |

## 9. Recommended integration strategy

1. **Primary data route: Garmin Personal API.** Run scheduled pulls into local SQLite. Store the raw JSON alongside parsed fields. Download activity FITs and parse them with `garmin-fit-sdk`. Keep the key in Windows Credential Manager (`keyring`), never in plain files or logs.
2. **Historical backfill: one bulk export** imported once. It is the only source found for historical Training Readiness and VO2 max. Activity FITs can also be dropped manually into an import folder.
3. **Derived metrics computed in-house**:
   - acute/chronic load (TRIMP / ATL-CTL-TSB)
   - HRV baseline bands (rolling 7 d / 60 d)
   - aerobic decoupling, threshold estimates, race predictions

   This removes the dependency on Garmin's proprietary scores and fits the "independent of Garmin's recommendations" goal.
4. **Workout delivery: encode FIT workout files** with `garmin-fit-sdk` and copy them to `GARMIN\NewFiles` over USB. This works offline and is officially supported. **Optional fallback**, behind a feature flag and with the user's explicit consent to the ToS risk: python-garminconnect workout upload/schedule, which puts workouts in the Connect calendar and syncs them wirelessly.
5. **Provider abstraction**: a `DataProvider` interface with these implementations: PersonalAPI, FileImport (FIT/bulk export) and, optionally, GarminConnectUnofficial. Garmin's policy has changed three times in 2026, so this abstraction is essential.
6. **Do not build on intervals.icu or Strava as the Garmin bridge.** Re-evaluate the Starter tier only if wireless workout push becomes essential.

**Validate before implementation:**
- Generate a Personal key, list the Swagger endpoints and pull 30 days of data.
- Check whether VO2 max, HRV Status and Training Effect are present, and whether API FIT files contain running dynamics and undocumented fields.
- Test the history depth limit.
- Test a FIT workout file on the user's specific watch model.
