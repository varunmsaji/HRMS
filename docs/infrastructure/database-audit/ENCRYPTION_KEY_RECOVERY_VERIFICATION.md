# Encryption Key Recovery Verification (objective 8)

No secret is printed or stored in this report. **I did not read, derive from or open the private key or any env file**: my probe of them was blocked, and I did not work around it. Everything below is documentary evidence plus a procedure for you to run.

## 1. What must survive
| Secret | Role | If lost | Documented custody |
|---|---|---|---|
| age **private** key | Opens every backup archive (Postgres, MinIO, env files) | **All backups unreadable** | [note]: one file on the laptop at `/home/varun/hrms-backup-age.key`, mode 600; advice: password manager + one offline copy. **Whether the second copy exists is not evidenced** |
| age public key | On VPS `/etc/hrms-backup/age-recipients.txt`; only encrypts | none | public |
| `PII_MASTER_KEY` | Wraps the data-encryption keys for PAN, Aadhaar, bank numbers (AES-256-GCM) | **PII permanently unrecoverable** | `docs/deployment/DISASTER_RECOVERY.md`: must be in a vault that is **not the VPS and not a backup on the VPS** |
| JWT secrets | Session signing | Everyone logs in again; no data loss | env file |

## 2. Findings
| ID | Finding | Evidence | Confidence | Severity | Action |
|---|---|---|---|---|---|
| K-01 | **Circular custody risk.** The daily archive copies `/opt/hrms/.env` and `apps/api/env/.env.production` (which hold `PII_MASTER_KEY`) into the age archive. If the only copy of `PII_MASTER_KEY` is in those archives, it depends entirely on the one age private key. If the vault copy required by DR docs does not exist, one lost file loses both the backups and the PII key | `hrms_backup.sh` (ENV_FILES copy); DR doc §1; [note] says the env files "contain PII_MASTER_KEY" | High | **High** | Prove an **independent** vault copy of `PII_MASTER_KEY` exists (procedure §3) |
| K-02 | Single recipient. One private key, one laptop file in the notes | env example; [note] | High | **High** | Add a second age recipient (a separate offline key). Adding a recipient only affects new archives. Existing ones stay readable with the first key. Requires approval since it edits `age-recipients.txt` |
| K-03 | The 10 Nov note says a daily archive was decrypted on the laptop, which is good evidence the key pair matched **on that date** | [note] | Medium | Info | Repeat now (§3 step 2) on a recent archive |
| K-04 | The private key sits on the same laptop used for development; the note says it should not be on the VPS or in Drive. Good, but a laptop failure with no second copy equals K-01 | [note] | Medium | Medium | Confirm second copy |
| K-05 | The age public key is recorded in a local note. It is public, and I did not reproduce it here | [note] | High | Info | none |
| K-06 | No evidence that the DR doc's "custodian produces `PII_MASTER_KEY` without the VPS" test (semi-annual) has ever been done | `HRMS_BACKUP_AND_DISASTER_RECOVERY.md` §4 | Medium | Medium | Do it once now |

## 3. Non-exposing verification procedure (read-only)
The key-in-use fingerprint is `sha256(secret)[:16]`, which `master_key.py:fingerprint` also stores as `encryption_keys.wrapping_key_id`. A 16-hex hash reveals nothing usable.

1. **VPS:** run `04-phase0-vps-checks.sh` section G. It prints the recipient count, a hash of the *public* recipients file, whether `PII_MASTER_KEY` is set (yes/no), the fingerprint, and the `wrapping_key_id` values stored in each database. They must all agree. A mismatch between the env key and the stored id means the running key is not the one that wrapped the data.
2. **Laptop:** download the newest `hrms_*_daily.tar.age` and its `.sha256` from Drive, then run `05-key-recovery-check-laptop.sh <archive>`. It checks key file mode, the sha256, lists the archive's file names (nothing written to disk), and prints the `PII_MASTER_KEY` fingerprint from inside the archive. That must equal step 1.
3. **Vault:** by hand, retrieve `PII_MASTER_KEY` from the vault entry (not the VPS, not an archive), hash it (`printf %s "$KEY" | sha256sum | cut -c1-16`) and compare with step 1. Do not paste it anywhere.
4. **Second private-key copy:** confirm the offline copy exists and `age-keygen -y <copy>` yields the same public key as the first.
5. Record date, who ran it and PASS/FAIL (no values) in `docs/`.

## 4. Verdict on this objective
**Not verified.** Procedure and tooling are ready. Until steps 1-4 pass, treat K-01 and K-02 as live High risks.
