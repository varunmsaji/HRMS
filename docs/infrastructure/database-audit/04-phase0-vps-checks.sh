#!/usr/bin/env bash
# READ-ONLY Phase 0 checks for the HRMS VPS. Run on the VPS (as root) AFTER 03-vps-readonly-check.sh:
#   ssh -i ~/.ssh/hostinger_hrms root@<vps> 'bash -s' < 04-phase0-vps-checks.sh > phase0-extra.txt
# Prints no secrets: env values are never printed, only DB names, counts, sizes, names, hashes of PUBLIC files.
# Writes nothing, restarts nothing. `sha256sum -c` only reads archives.
set -u
sec() { printf '\n==== %s ====\n' "$1"; }
PGC=$(docker ps --format '{{.Names}}' | grep -E 'postgres' | grep -v compreface | head -1)
echo "postgres container: $PGC"
sec "A live databases (compare with BACKUP_DATABASES)"
docker exec "$PGC" sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname, pg_size_pretty(pg_database_size(datname)) from pg_database where not datistemplate order by 1"'
grep -E '^(BACKUP_DATABASES|BACKUP_ROOT|COMPOSE_FILE|RCLONE_REMOTE|MINIO_VOLUME)=' /etc/hrms-backup/hrms-backup.env
sec "A2 which DB the app uses (host+db name only, password stripped)"
grep -hE '^(DATABASE_URL|MIGRATIONS_DATABASE_URL)=' /opt/hrms/apps/api/env/.env.production | sed -E 's#^([A-Z_]+)=[a-z+]+://([^:@/]+)(:[^@]*)?@#\1=\2:<pw>@#'
sec "B every scheduler that could run a backup"
systemctl list-unit-files --no-pager | grep -iE 'backup|hrms|pgbackrest|restic|borg|wal'
systemctl list-timers --all --no-pager | grep -iE 'backup|hrms|pgbackrest'
for u in /var/spool/cron/crontabs/*; do [ -f "$u" ] && { echo "-- crontab $u"; grep -v '^#' "$u"; }; done 2>/dev/null
grep -rHiE 'backup|pg_dump|pgbackrest|rclone|restic' /etc/cron* 2>/dev/null | grep -v '^Binary'
which pgbackrest restic borg 2>&1 | grep -v 'no '
docker ps -a --format '{{.Names}}' | grep -iE 'backup|pgbackrest|wal-g'
sec "B2 backup/monitor units enabled and active?"
systemctl is-enabled hrms-backup.timer hrms-monitor.timer 2>&1; systemctl is-active hrms-backup.timer hrms-monitor.timer 2>&1
sec "C execution history"
L=/var/backups/hrms/postgres/backup.log
echo "log lines: $(wc -l <$L)  first: $(head -1 $L | cut -c1-40)"
echo "SUCCESS count: $(grep -c SUCCESS $L)   FAILED count: $(grep -c FAILED $L)"
echo "last 5 SUCCESS:"; grep SUCCESS $L | tail -5 | cut -c1-200
echo "last 5 FAILED:";  grep FAILED  $L | tail -5 | cut -c1-200
echo "daily restore tests passed: $(grep -c 'Restore test passed' $L); last:"; grep 'Restore test passed' $L | tail -2
echo "per-day SUCCESS counts (last 20 days):"; grep SUCCESS $L | cut -c1-10 | sort | uniq -c | tail -20
journalctl -u hrms-backup --since '-7 days' --no-pager 2>/dev/null | grep -ciE 'fail|error' | sed 's/^/journal fail/error lines (7d): /'
sec "D files, sizes, integrity (read-only sha256 verification of local archives)"
ls -l --time-style=long-iso /var/backups/hrms/postgres | awk '{print $5,$6,$7,$8}' | tail -30
du -sh /var/backups/hrms /var/backups/hrms/postgres /var/backups/hrms/minio 2>&1
cd /var/backups/hrms/postgres && for f in $(ls -1 hrms_*_daily.tar.age 2>/dev/null | tail -3); do sha256sum -c "$f.sha256" 2>&1; done
rclone lsl hrms-gdrive:HRMS-Backups/daily/postgres/ 2>&1 | tail -5
sec "E disk and storage location"
df -hT / /var/lib/docker /var/backups/hrms 2>&1; free -m | sed -n 2p; nproc
docker volume ls --format '{{.Name}}' | grep -E 'postgres|minio'
for v in $(docker volume ls -q | grep -E 'postgres_data'); do echo "$v -> $(docker volume inspect -f '{{.Mountpoint}}' $v)"; done
du -sh /var/lib/docker/volumes/*postgres_data* 2>/dev/null
sec "F CompreFace running? data size?"
docker ps -a --format '{{.Names}}\t{{.Status}}' | grep -i compreface
docker volume ls --format '{{.Name}}' | grep -i compreface
du -sh /var/lib/docker/volumes/*compreface_data* 2>/dev/null
for c in $(docker ps --format '{{.Names}}' | grep compreface-postgres); do docker exec "$c" sh -c 'psql -U compreface -d frs -Atc "select count(*) from subject" 2>/dev/null; psql -U compreface -d frs -Atc "select count(*) from embedding" 2>/dev/null'; done
sec "G key custody - public side only"
ls -l /etc/hrms-backup/age-recipients.txt; grep -c '^age1' /etc/hrms-backup/age-recipients.txt | sed 's/^/recipients: /'; sha256sum /etc/hrms-backup/age-recipients.txt | cut -c1-16
echo "PII_MASTER_KEY present in prod env file? $(grep -c '^PII_MASTER_KEY=.\+' /opt/hrms/apps/api/env/.env.production)"
echo "fingerprint of the key in use (non-secret, first 16 hex of sha256):"
grep '^PII_MASTER_KEY=' /opt/hrms/apps/api/env/.env.production | head -1 | cut -d= -f2- | tr -d '\n"'"'" | sha256sum | cut -c1-16
for db in $(docker exec "$PGC" sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname from pg_database where not datistemplate and datname not in ('"'"'postgres'"'"')"'); do echo "-- $db wrapping_key_id values:"; docker exec "$PGC" sh -c "psql -U \"\$POSTGRES_USER\" -d $db -Atc 'select wrapping_key_id, count(*) from encryption_keys group by 1' 2>&1"; done
