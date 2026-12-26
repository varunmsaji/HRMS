# Adaptive face punches

Off by default. `FACE_PUNCH_ADAPTIVE_ENABLED=true` turns it on, for Face++ only. The rules live in
`apps/api/src/hrms/modules/attendance/face_punch_policy.py`; enrollment never uses them.

| | Off (original) | On |
|---|---|---|
| Unclear photo (no face found, or too small) | Rejects | One is dropped if two live ones remain |
| Looks like a photo or screen, several faces, or unsure | Rejects | Rejects |
| Photos sent to Face++ | All | Best one; a second if the first is between the pass mark and 0.90 |
| Pass mark | `FACE_MATCH_MIN_SIMILARITY` (0.90) | Face++'s own `1e-5` threshold, at least `FACEPP_PUNCH_MIN_SIMILARITY` (0.80), at most 0.90 |

Fewer photos are sent only when our own model (SFace) finds a face in every usable photo and they all
show one person (`FACE_PUNCH_SAME_PERSON_MIN_SIMILARITY`, cosine, 0.60). It cannot approve or reject
anyone. If it disagrees, fails or times out, every usable photo goes to Face++ at the original 0.90.

## Before switching it on in production

The 0.80 floor and the 0.60 same-person mark are **uncalibrated**. First run a trial on staging with
5 to 10 people on different phones, in good and poor light, including attempts by a different person
and with a printed photo and a screen. No impostor attempt may pass.

1. Release the API, with the setting still off.
2. Try the new app first with the setting still off. Its sharper photos and retakes work as soon as
   it is installed, whatever the server setting, and the live-person threshold has only been used
   with the older, smaller photos. Check that photos stay under 1 MB on every phone.
3. Set `FACE_PUNCH_ADAPTIVE_ENABLED=true`, `FACE_OS_ENABLED=true` and `FACE_OS_MODEL_DIR` in the
   API's environment and recreate the API container. It refuses to start if the model files are
   missing. Use the same `FACE_OS_DETECTOR_SCORE_THRESHOLD` as production (0.6; the default 0.9
   finds fewer faces, so the trial would not represent production).
4. Watch the attempts. HR sees refused scans, with each photo's scores, under Face Scans on the web
   (`GET /attendance/face-scans`; `outcome=ALL` adds the passed ones). In the database,
   `provider_response.identity` has `policy` (`ONE_PERSON` or `EVERY_FRAME`) and the `pass_mark`
   applied to each photo. The API log line `face_same_person_check` says why our own model did or
   did not agree, with the lowest similarity.

To go back, set it to `false` and recreate the container. No data changes either way.

## The app

The phone takes 720p photos, checks each one (one face, size, angle, eyes, sharpness), takes up to
three spares and sends the best ones. It sends the same number of photos as before, so old and new
app versions work with either server setting. The phone never decides who someone is.
