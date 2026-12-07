#!/usr/bin/env bash
# READ-ONLY, run on the machine that holds the age PRIVATE key (your laptop). Never prints key material,
# never extracts file contents to disk. Usage: ./05-key-recovery-check-laptop.sh <downloaded hrms_*_daily.tar.age> [key-path]
set -eu
ARCH="${1:?path to a downloaded daily .tar.age (and its .sha256 next to it)}"; KEY="${2:-$HOME/hrms-backup-age.key}"
echo "key file: $(stat -c '%A %U %s bytes' "$KEY")   (expect -rw------- and your user)"
echo "public key derived from private, sha256 prefix: $(age-keygen -y "$KEY" | sha256sum | cut -c1-16)"
echo "  -> compare with 'sha256sum age-recipients.txt' prefix in 04's section G ONLY if the file holds exactly that one line; else compare the age1... string by eye."
( cd "$(dirname "$ARCH")" && sha256sum -c "$(basename "$ARCH").sha256" )
echo "decrypt test (listing names only, nothing written to disk):"
age -d -i "$KEY" "$ARCH" | tar -tf - | sed 's#^\./##' | sort
echo "PII master key fingerprint inside the archive (non-secret, 16 hex):"
age -d -i "$KEY" "$ARCH" | tar -xOf - ./config/opt__hrms__apps__api__env__.env.production 2>/dev/null \
  | grep '^PII_MASTER_KEY=' | head -1 | cut -d= -f2- | tr -d '\n"'"'" | sha256sum | cut -c1-16
echo "  -> must equal the fingerprint printed by 04 section G, and the wrapping_key_id in the database."
echo "Also confirm by hand (cannot be scripted): a SECOND copy of the private key exists offline, and PII_MASTER_KEY is stored in a vault that is NOT this VPS and NOT only inside these backups."
