# 11 — AI and ML Architecture

## 0. Scope statement ✅
The only AI/ML functionality in this repository is **biometric face verification and liveness detection for attendance punches** (module `modules/attendance`). There is **no** LLM integration, prompt engineering, RAG, vector database, semantic/hybrid search, resume parsing, or recommendation engine (searched `apps/api/src`, `apps/web/src`, `apps/mobile/lib`, `pyproject.toml`, `package.json`, `pubspec.yaml`). Chapters on those topics in the original brief are therefore **not applicable** and are not invented here. (ADR-0009 "AI non-blocking" is a 📋 principle without an implementing feature.)

## 1. What is built

```mermaid
flowchart LR
  subgraph Mobile
    CAM[camera + google_mlkit_face_detection<br/>on-device framing] --> UP[N frames multipart]
  end
  UP --> R[POST /v1/attendance/face-punches/me]
  subgraph API["FacePunchService.punch_self (face_service.py)"]
    G1[sniff images, N frames == face_liveness_frames, distinct SHA-256 digests]
    G2[idempotency replay check]
    G3[geofence + shift-window pre-checks]
    G4[attempt limit; consume one-time liveness session]
    G5[replay: any digest seen before? → CAPTURE_REPLAYED]
    G6[load ENROLLED profile; provider must match profile.provider]
    G7[release DB connection]
    L[assess_liveness → MiniFASNet ONNX]
    V[provider.verify per frame<br/>best-liveness frame first]
    S[shadow provider — observe only]
    P[record_punch_outcome source=FACE]
  end
  R --> G1 --> G2 --> G3 --> G4 --> G5 --> G6 --> G7 --> L --> V --> P
  V -.-> S
```

### 1.1 Components (all ✅ read at the level stated)

| Component | File | Role |
|---|---|---|
| Provider port | `face_verification.py` | `FaceVerificationProvider` Protocol; result `FaceMatchResult` with `MatchDecision ∈ {MATCHED, NO_MATCH, NO_FACE, MULTIPLE_FACES}`; factory by `Settings.face_verification_provider`; Face++ adapter over `httpx` (no SDK) |
| Face++ adapter | `face_verification.py` | one **FaceSet per employee**; `faceset_token` stored as `employee_face_profile.provider_person_id`; confidence 0–100 normalised to 0–1 before comparing to `face_match_min_similarity` (0.90) |
| Azure adapter | `azure_face_provider.py` | ⚠️ present, settings `azure_*`; not read in detail |
| CompreFace adapter | `compreface_face_provider.py` | self-hosted (docker profile `compreface`); thresholds `compreface_*` (det prob 0.8, match 0.90, enrolment angle 0.80) |
| Open-source engine | `opensource_face/{engine,embedding_service,similarity,store,assets}.py` | in-process **OpenCV DNN with YuNet detector + SFace recognizer ONNX models** (`face_detection_yunet_2023mar.onnx`, `face_recognition_sface_2021dec.onnx`, `assets.py`); 128-dim embeddings; L2-normalised; cosine similarity (`similarity.py`, `EMBEDDING_DIM = 128`); person id `osf1.<company uuid>.<person_ref uuid>`; 1:1 verification only (never tenant-wide search); embeddings stored encrypted via `DbEmbeddingStore` (table `face_embedding`); sample cap |
| Liveness | `liveness.py` | server-side **passive** presentation-attack detection, Silent-Face-Anti-Spoofing MiniFASNet V2 + V1SE fusion, RetinaFace detector, ONNX via OpenCV DNN; assets SHA-256-pinned (`_PINNED_SHA256`); `LIVE / SPOOF_SUSPECTED / INCONCLUSIVE` by thresholds `face_liveness_live_threshold=0.90`, `face_liveness_spoof_threshold=0.50`; optional extra `opencv-python-headless` |
| Enrolment | `face_service.py: FaceEnrollmentService` | A time-boxed **enrolment window** (`face_enrollment_window_hours=168`) opens when the employee sets up their login (if the company requires enrolment) or when HR opens it; only HR can reopen it, employee captures front + angles, similarity between angles ≥ `face_enrollment_angle_min_similarity` (0.80), HR **approves/rejects/revokes**; states `NOT_ENROLLED → ENROLLMENT_AVAILABLE → PENDING_APPROVAL → ENROLLED | REJECTED | REVOKED` (`face_policy.derive_enrollment_state`) |
| Policy | `face_policy.py`, table `company_face_policy` | whether enrolment is a required onboarding step; one function derives the user-visible state |
| Rate/attempt limits | `face_rate_limit.py`, `_enforce_attempt_limit` | per-IP request limits; failed attempts `face_punch_max_failed_attempts=5` per `face_punch_attempt_window_minutes=10`; infrastructure failures (`PROVIDER_ERROR`) do **not** count toward lockout |
| Shadow comparison | `face_comparison.py`, `face_shadow_enrollment.py`, `platform/face_comparison_router.py`, tables `face_shadow_enrollment`, `face_verification_comparison` | run a *second* provider on the same frames **observationally**; never affects the punch; no frames/embeddings/bodies stored — only decisions, scores, thresholds, latencies, error codes; scores never compared across providers, only matched/not-matched agreement |
| Lifecycle/cleanup | `face_cleanup.py`, `face_deletion.py`, tables `face_external_deletion`, Beat `run_face_cleanup`, `run_face_deletions` | retention and provider-side deletions |
| Ground-truth labelling | `face_comparison_admin.py`, route `PATCH …/ground-truth` | platform super admin labels comparisons to compute provider accuracy |
| Debug aid | `_dump_debug_captures` | writes received photos to disk **only if** `HRMS_DEBUG_FACE_DUMP_DIR` is set **and** `environment == "development"` |

## 2. The punch decision, step by step (`FacePunchService.punch_self`, `face_service.py:1630`)

1. **Issue a liveness session** (`issue_liveness_session`, 1572): per-employee advisory lock `pg_advisory_xact_lock(hashtextextended('face-liveness-session:<company>:<employee>'))` serialises "supersede then insert" (there is a one-ISSUED-per-employee unique index); attempt-limit + sessions-per-window limit; must have an `ENROLLED` profile; TTL `face_liveness_session_ttl_seconds` (120 s); returns `frames_required`.
2. **Submit**: exactly `face_liveness_frames` (default 3) frames, each content-sniffed (`sniff_face_image`, size-capped) and **all distinct** (digest set size) else `FaceCaptureReplayedError`.
3. Optional **idempotency key** (16–64 chars of `[A-Za-z0-9_-]`): replay returns the original result without a new verification; the stored key is derived (`_stored_face_key`).
4. **Cheap pre-checks before spending the one-time challenge or paying for inference:** geofence, shift window (`enforce_shift_window`), attempt limit, in-flight duplicate wait.
5. `_consume_session`: marks the liveness session used and records frame digests; `any_digest_seen` across sessions ⇒ `CAPTURE_REPLAYED` (a recorded video/previous photo replayed).
6. Load profile: must be `ENROLLED` **and** `profile.provider == provider.provider_name` (switching engines requires re-enrolment — "no fallback exists").
7. **`_release_request_connection`** — end the DB transaction so no connection/advisory lock is held during slow ML/HTTP work.
8. **Liveness:** `assess_liveness` over all frames; rejections map to decisions (`LIVENESS_INCONCLUSIVE`, `LIVENESS_ERROR`, spoof …) and are persisted by `_record_rejection` (separate transaction) so HR can review them.
9. **Identity on every frame:** best-liveness frame first; `provider.verify(person_id=…, image=…)` against *this employee's own* enrolled set. **All frames must be MATCHED and ≥ threshold** (the threshold is re-checked in the service, not only in the adapter). Final similarity reported = `min(matched)`.
10. `_resume_request_transaction(session, company_id)` (re-sets the RLS GUC), re-check idempotent replay, then `PunchService.record_punch_outcome(source="FACE", requested_punch_time=None, …)` — the same punch pipeline as doc 04 §4 (geofence, shift window, locks, audit).

**Why this order:** cheap deterministic DB checks first; expensive/paid/slow work last; DB connection released before external calls; each rejection is recorded; the shadow provider can never change the verdict.

## 3. Concepts (from fundamentals)

* **Face embedding:** a neural network maps a face crop to a fixed vector (here 128 floats for SFace). Two photos of the same person land close together. **Cosine similarity** = dot product of L2-normalised vectors ∈ [−1, 1]; compare to a threshold (0.90 by default for the match settings; the open-source engine's own threshold lives in `engine.py` ❓).
* **1:1 verification vs 1:N identification:** this system only verifies "is this the claimed employee" against that employee's samples — a deliberately lower-risk design than searching everyone.
* **Passive liveness (PAD):** a classifier decides if a still frame is a live face vs a printed photo/screen replay. **Limits (module docstring):** not active challenge-response, no depth/IR, cannot prove capture time or camera — so a good replay or injection attack may pass. It is **disabled by default** (`face_liveness_engine: "disabled"`).
* **Threshold trade-off:** higher match threshold ⇒ fewer false accepts (buddy punching) but more false rejects (honest employee refused). `face_provider_comparison_enabled` + ground-truth labelling exists to measure this on real data before changing providers.
* **Defence against replay:** one-time liveness session + TTL + per-frame SHA-256 digests tracked across sessions.

## 4. Data model (tables, `attendance/models.py`) ✅
`company_face_policy`, `employee_face_profile` (status, provider, `provider_person_id`), `face_enrollment_window`, `face_enrollment_attempt`, `face_embedding` (open-source engine), `face_liveness_session` (`frame_digests`), `face_verification_attempt` (decision, similarity, liveness score, response JSON evidence), `face_shadow_enrollment`, `face_verification_comparison`, `face_external_deletion`. Punch rows from this path carry `source="FACE"`.

## 5. Configuration cheat-sheet (`core/config/settings.py` ~lines 270–360)
`face_verification_provider` (disabled/facepp/opensource/compreface/azure…), `face_verification_shadow_provider`, `face_provider_comparison_enabled`, `face_match_min_similarity`, `face_provider_timeout_seconds=15`, `face_punch_*`, `face_enrollment_*`, `face_liveness_engine` ∈ {disabled, minifasnet}, `face_liveness_model_dir`, `face_liveness_frames=3`, `face_liveness_min_face_px=80`, `face_liveness_timeout_seconds=10`, `face_os_enabled`, `face_os_model_dir`. Provider selection happens in `get_face_verification_provider(settings)`; `lifespan` warms up models and **fails boot** if assets are missing/tampered.

## 6. Failure modes & debugging

| Symptom | Likely cause | Check |
|---|---|---|
| API won't boot after enabling liveness | model dir missing / checksum mismatch | `scripts/liveness/verify_assets.py`, `Dockerfile` build step, `face_liveness_model_dir` |
| 503-style face errors | provider down/timeouts | `FaceProviderFailedError`, `face_verification_attempt.decision=PROVIDER_ERROR`, metrics `hrms_dependency_*` (DEPENDENCY_CALLS/ERRORS/DURATION used by adapters) |
| Everyone `NO_MATCH` | wrong threshold/provider switched | `profile.provider` vs configured provider; re-enrol |
| Many `LIVENESS_INCONCLUSIVE` | lighting/camera/thresholds uncalibrated | `liveness_score` in attempts; `HRMS_DEBUG_FACE_DUMP_DIR` in dev |
| `CAPTURE_REPLAYED` | client re-sent frames / retried with same images | client idempotency; digests |
| Lockout | 5 failed attempts / 10 min | `face_verification_attempt` rows |

**Testing:** `tests/unit/modules/attendance/test_face_comparison.py` (shadow safety rules) and liveness/face suites under `tests/unit` & `tests/integration` (names in doc 21d); mobile has `active_liveness_*_test.dart`; offline evaluation harness `opensource_face/evaluation/` and `scripts/face`, `scripts/liveness`.

## 7. Privacy and compliance notes
Biometric data is sensitive personal data. Positives in code: embeddings only (CompreFace `save_images_to_db=false`), encrypted embedding store, retention/cleanup jobs gated by configuration, no frames persisted by shadow comparison, debug dumps dev-only. **Open decisions** (called out in code comments): retention periods are "a privacy/legal decision, none defaulted"; thresholds are "uncalibrated engineering defaults". A regulated deployment (e.g. India's DPDP Act) needs those decided and documented ❓.
