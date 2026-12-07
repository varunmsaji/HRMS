#!/usr/bin/env bash
# READ-ONLY production inventory for the HRMS VPS. Run it yourself on the VPS:
#   ssh -i ~/.ssh/hostinger_hrms root@<vps> 'bash -s' < 03-vps-readonly-check.sh > vps-inventory.txt
# It only reads. It does not start, stop, restart or write to anything, and prints no secrets:
# env files are checked for existence/permissions only, and `docker inspect` is never used.
# Review the output for anything sensitive before sharing it.
set -u
sec() { printf '\n==== %s ====\n' "$1"; }
PG='docker exec -i hrms-prod-postgres-1 sh -c'   # adjust if `docker ps` shows a different name

sec "1 host";        hostnamectl 2>/dev/null | grep -E 'Operating|Kernel|Virtualization'; date; timedatectl 2>/dev/null | grep 'Time zone'; uptime; nproc; free -m
sec "2 disks";       df -hT -x tmpfs -x devtmpfs -x overlay; lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
sec "3 docker";      docker --version; docker compose version; docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'; docker system df; docker volume ls
sec "3b volume mount points / size"; for v in $(docker volume ls -q | grep -E 'postgres|minio|redis'); do echo "$v $(docker volume inspect -f '{{.Mountpoint}}' "$v")"; done; du -sh /var/lib/docker/volumes/*postgres* 2>/dev/null
sec "4 listening";   ss -tlnp | awk '{print $1,$4,$6}'
sec "5 firewall";    ufw status verbose 2>&1 | head -30; iptables -S 2>/dev/null | grep -iE 'DOCKER-USER|5432|5433' | head
sec "6 postgres";    $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select version()"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname, pg_size_pretty(pg_database_size(datname)) from pg_database where not datistemplate"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select rolname,rolsuper,rolbypassrls,rolcanlogin from pg_roles where rolname !~ '"'"'^pg_'"'"'"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select name,setting,unit from pg_settings where name in ('"'"'max_connections'"'"','"'"'shared_buffers'"'"','"'"'effective_cache_size'"'"','"'"'work_mem'"'"','"'"'max_wal_size'"'"','"'"'archive_mode'"'"','"'"'ssl'"'"','"'"'data_checksums'"'"','"'"'statement_timeout'"'"','"'"'idle_in_transaction_session_timeout'"'"')"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select count(*), state from pg_stat_activity group by 2"'
sec "6b per-database size/top tables (edit DB names to match 6)"
for db in hrms_prod hrms_demo; do echo "-- $db"; $PG "psql -U \"\$POSTGRES_USER\" -d $db -Atc \"select relname, pg_size_pretty(pg_total_relation_size(c.oid)) from pg_class c join pg_namespace n on n.oid=relnamespace where relkind='r' and nspname='public' order by pg_total_relation_size(c.oid) desc limit 8\"" 2>&1; $PG "psql -U \"\$POSTGRES_USER\" -d $db -Atc 'select version_num from alembic_version'" 2>&1; done
sec "7 backup config (names only, no values)"; ls -la /etc/hrms-backup/ 2>&1; sed -E 's/(KEY|TOKEN|PASSWORD|SECRET)=.*/\1=<redacted>/I' /etc/hrms-backup/hrms-backup.env 2>&1 | grep -E '^(BACKUP_DATABASES|BACKUP_ROOT|COMPOSE_FILE|RCLONE_REMOTE)='
sec "8 timers/cron"; systemctl list-timers --all --no-pager | head -25; systemctl status hrms-backup.timer hrms-monitor.timer --no-pager 2>&1 | head -30; crontab -l 2>&1 | grep -v '^#'; ls /etc/cron.d
sec "9 backup results"; ls -la /var/backups/hrms /var/backups/hrms/postgres 2>&1 | tail -40; du -sh /var/backups/hrms 2>&1; tail -20 /var/backups/hrms/postgres/backup.log 2>&1
grep -c SUCCESS /var/backups/hrms/postgres/backup.log 2>&1; grep FAILED /var/backups/hrms/postgres/backup.log 2>&1 | tail -5; grep -m3 'Restore test passed' /var/backups/hrms/postgres/backup.log 2>&1
journalctl -u hrms-backup --since '-3 days' --no-pager 2>&1 | tail -15
sec "10 legacy script still scheduled?"; grep -rl pg_backup.sh /etc/cron* /var/spool/cron /etc/systemd/system 2>/dev/null
sec "11 env files (existence + mode only)"; ls -l /opt/hrms/.env /opt/hrms/apps/api/env/.env.production 2>&1
sec "12 nginx";      nginx -T 2>/dev/null | grep -E 'server_name|proxy_pass|listen' | head -30
sec "13 monitoring"; docker ps --format '{{.Names}}' | grep -Ei 'prom|node|grafana|exporter'; journalctl -u hrms-monitor --since '-1 day' --no-pager 2>&1 | tail -5
sec "14 security";   systemctl is-active fail2ban 2>&1; grep -E '^(PermitRootLogin|PasswordAuthentication)' /etc/ssh/sshd_config 2>&1; apt list --upgradable 2>/dev/null | wc -l
