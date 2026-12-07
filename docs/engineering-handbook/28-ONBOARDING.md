# 28 — Onboarding

A case is a staged hire. It becomes an employee only in `activate_case`, and that method calls the employee services from doc 27. It does not write `employee` rows itself.

## 1. Statuses

`ONBOARDING_CASE_STATUS_VALUES`: `DRAFT`, `INVITED`, `IN_PROGRESS`, `SUBMITTED`, `UNDER_REVIEW`, `CHANGES_REQUESTED`, `VERIFIED`, `ACTIVATED`, `EXPIRED`, `CANCELLED`.

| Set | Statuses | What it gates |
|---|---|---|
| Writable | `INVITED`, `IN_PROGRESS`, `CHANGES_REQUESTED` | candidate may patch sections, submit, upload |
| Reviewable | `SUBMITTED`, `UNDER_REVIEW` | HR section review |
| Invitable | `DRAFT`, `EXPIRED`, `INVITED`, `IN_PROGRESS`, `ACTIVATED` | send or resend the link |
| Cancellable | everything except `ACTIVATED`, `EXPIRED`, `CANCELLED` | cancel |
| Terminal | `ACTIVATED`, `EXPIRED`, `CANCELLED` | duplicate-email check ignores these |

`SUBMITTED` and `UNDER_REVIEW` and `VERIFIED` are not invitable. A fresh link there would let the candidate edit past HR. `ACTIVATED` is invitable on purpose: the link still resolves, but writable is false, so the new employee can look at what they submitted and cannot change it.

The comment above `ONBOARDING_CASE_WRITABLE_STATUSES` still says changes-requested "hasn't landed". `request_changes` is implemented. Trust the method, not that sentence. The comment that names "five" sections is also behind the tuple, which has eight.

## 2. The public link

Same shape as an account invite. `secrets.token_urlsafe(32)`, only SHA-256 stored, default TTL 7 days. Issuing revokes the previous live token for the case. `DRAFT` or `EXPIRED` becomes `INVITED`. A resend while `INVITED` or `IN_PROGRESS` does not change status.

`resolve_and_touch` is the only door into the public routes. Unknown, revoked, expired, and a dead case are the same 404, so a guesser cannot tell those apart. It then `set_rls_company_id` from the token row. That column is server-written. The next query loads `onboarding_case`, which does have RLS, so a forged company id on the token table cannot be created by a client and would still fail the case lookup. `onboarding_token` itself has no RLS (doc 26).

The public read model omits internal ids. The candidate never sees `company_id` or `employee_id`.

## 3. What the candidate fills in

Sections (`ONBOARDING_SECTION_NAMES`): personal info, address, emergency contact, bank, statutory, previous employment, education, nominees. Submit requires each of those columns to be non-empty. It does **not** require documents. `compensation_info` is not a section: a candidate cannot set their own pay. The column remains so old cases still read.

A section HR has marked `VERIFIED` cannot be patched, even if the case status would otherwise allow a write. Editing a `REJECTED` section resets that review to pending.

Bank account number, PAN, and Aadhaar are encrypted on the case with AAD bound to the case row. Activation decrypts and asks the employee services to encrypt again under the new employee or bank row. Passing the ciphertext through would double-encrypt it.

Documents are magic-byte checked, stored in the documents bucket, and shown to HR by a presigned URL. The API does not proxy the bytes.

## 4. Review and activation

Opening a submitted case for review moves `SUBMITTED` to `UNDER_REVIEW`. That move is a no-op for any other status. When every section review is `VERIFIED` and every uploaded document is `VERIFIED` (zero documents counts as vacuously verified), the case becomes `VERIFIED`.

`request_changes` only runs from `UNDER_REVIEW`, and only if something was actually rejected. It moves the case to `CHANGES_REQUESTED`, which is writable again.

`activate_case` row-locks the case. Only `VERIFIED`, and only with a legal entity. Concurrent activations queue on that lock; the loser re-reads `ACTIVATED` and writes nothing.

In one transaction it calls, with `scope=None`:

1. `create_employee` from personal, address, and emergency fields, plus the case email and mobile. PAN and Aadhaar are stripped and applied with `update_identity`, together with UAN from statutory info.
2. `create_employment` at `proposed_joining_date` (this is what moves the person to `PROBATION`).
3. `create_assignment` with `change_type="INITIAL"`.
4. Bank and statutory only if those dicts are non-empty, `effective_from` set to the joining date.
5. Experience, education, and dependents from the list sections.
6. Copies verified documents onto the employee document store (the copy loop was not read line by line ⚠️).
7. Sets the case `ACTIVATED` and stores `employee_id`.
8. Tries to issue an account invite with `send_email=False`. A failure there is logged and does **not** roll back the employee. The welcome email is queued with `queue_email_after_commit` and includes the set-password URL when the invite succeeded. If activation itself fails later, that email is not sent.

Pay is still entered by HR on the employee record after this. Activation does not create compensation.

## 5. Email

The outbox (`email_outbox.py`) is the durable send path: write the row in the business transaction, a worker delivers it after commit. Providers are logging (the default), SMTP, Mailtrap, or Hostinger, chosen by settings. HR can compose an invitation from an allowlisted placeholder set (`invitation_compose.py`). Preview renders without minting a token or writing the outbox. The stored history redacts the credential link.

## 6. What to say in an interview

* Onboarding is a state machine plus a token, not a second employee table that payroll reads.
* The candidate is not a user until activation issues an invite and they accept it (doc 27).
* One bad token answer, then RLS from the server-written company id.
* Activation reuses employee services so seat limits, overlap constraints, and encryption AAD stay in one place.
* The invite-issue failure is the one side effect allowed to fail open after the employee exists. The welcome email is not: it is queued inside the transaction.
