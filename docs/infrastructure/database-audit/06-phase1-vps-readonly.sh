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
sec "A live databases and the env-configured DB NAME ONLY (no URL, no credentials)"
PGC=$(docker ps --format '{{.Names}}' | grep -E 'hrms.*postgres' | grep -v compreface | head -1); echo "postgres container: $PGC"
docker exec "$PGC" sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname, pg_size_pretty(pg_database_size(datname)) from pg_database where not datistemplate order by 1"'
for f in /opt/hrms/apps/api/env/.env.production; do for k in DATABASE_URL MIGRATIONS_DATABASE_URL; do v=$(grep -E "^$k=" $f | head -1 | cut -d= -f2-); echo "$k -> db name: ${v##*/}"; done; done
grep -E '^(BACKUP_DATABASES|BACKUP_ROOT|COMPOSE_FILE|RCLONE_REMOTE|MINIO_VOLUME)=' /etc/hrms-backup/hrms-backup.env
sec "A2 who is connected right now (role, database, app name, count)"
docker exec "$PGC" sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname, usename, coalesce(nullif(application_name,'"''"'),'"'"'-'"'"'), state, count(*) from pg_stat_activity where datname is not null group by 1,2,3,4 order by 1,2"'
sec "B schedulers"
systemctl list-unit-files --no-pager | grep -iE 'backup|hrms|pgbackrest|restic|borg'
systemctl list-timers --all --no-pager | grep -iE 'backup|hrms|pgbackrest'
systemctl is-enabled hrms-backup.timer hrms-monitor.timer 2>&1; systemctl is-active hrms-backup.timer hrms-monitor.timer 2>&1
for u in /var/spool/cron/crontabs/*; do [ -f "$u" ] && { echo "-- crontab $u"; grep -v '^#' "$u"; }; done 2>/dev/null
grep -rHiE 'backup|pg_dump|pgbackrest|rclone|restic' /etc/cron* 2>/dev/null | grep -v '^Binary' | cut -c1-200
which pgbackrest restic borg 2>/dev/null; docker ps -a --format '{{.Names}}' | grep -iE 'backup|pgbackrest|wal-g'
sec "C history"
L=/var/backups/hrms/postgres/backup.log
echo "log lines: $(wc -l <$L) first: $(head -1 $L | cut -c1-30)"; echo "SUCCESS=$(grep -c SUCCESS $L) FAILED=$(grep -c FAILED $L) restore_tests_passed=$(grep -c 'Restore test passed' $L)"
echo "last 3 SUCCESS:"; grep SUCCESS $L | tail -3 | cut -c1-180; echo "last 5 FAILED:"; grep FAILED $L | tail -5 | cut -c1-180
echo "SUCCESS per day (last 21):"; grep SUCCESS $L | cut -c1-10 | sort | uniq -c | tail -21
journalctl -u hrms-backup --since '-3 days' --no-pager 2>&1 | grep -ciE 'fail|error' | sed 's/^/journal fail-or-error lines (3d): /'
sec "D files and integrity"
ls -l --time-style=long-iso /var/backups/hrms/postgres | awk '{print $5,$6,$7,$8}' | tail -12; du -sh /var/backups/hrms/postgres /var/backups/hrms/minio 2>&1
cd /var/backups/hrms/postgres && for f in $(ls -1 hrms_*_daily.tar.age 2>/dev/null | tail -2); do sha256sum -c "$f.sha256" 2>&1; done
timeout 90 rclone lsl hrms-gdrive:HRMS-Backups/daily/postgres/ 2>&1 | tail -4
sec "E disk"
df -hT / /var/lib/docker /var/backups/hrms 2>&1; free -m | sed -n 2p; docker system df 2>&1
for v in $(docker volume ls -q | grep -E 'postgres_data'); do echo "$v -> $(docker volume inspect -f '{{.Mountpoint}}' $v)"; done; du -sh /var/lib/docker/volumes/*postgres_data* 2>/dev/null
sec "F compreface"
docker ps -a --format '{{.Names}}\t{{.Status}}' | grep -i compreface || echo "no compreface containers"
sec "H schema/permission/RLS facts per database (read-only SELECTs)"
for db in $(docker exec "$PGC" sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname from pg_database where not datistemplate and datname<>'"'"'postgres'"'"' order by 1"'); do
echo "######## database: $db"
docker exec -i "$PGC" sh -c "psql -U \"\$POSTGRES_USER\" -d $db -X -At -F' | '" <<'SQL'
select 'alembic', coalesce((select version_num from alembic_version limit 1),'<none>');
select 'tables', count(*) from pg_tables where schemaname='public';
select 'indexes', count(*) from pg_indexes where schemaname='public';
select 'functions', count(*) from pg_proc where pronamespace='public'::regnamespace;
select 'triggers', count(*) from pg_trigger where not tgisinternal;
select 'policies', count(*) from pg_policies;
select 'constraints', count(*) from pg_constraint where connamespace='public'::regnamespace;
select 'rls_enabled', count(*) from pg_class where relrowsecurity and relkind='r';
select 'rls_forced', count(*) from pg_class where relforcerowsecurity and relkind='r';
select 'extensions', string_agg(extname,',' order by extname) from pg_extension;
select 'roles', rolname, 'super='||rolsuper, 'bypassrls='||rolbypassrls, 'login='||rolcanlogin from pg_roles where rolname !~ '^pg_' order by 2;
select 'hrms_app_exists', exists(select 1 from pg_roles where rolname='hrms_app');
select 'append_only(hrms_app UPD/DEL/TRUNC)', t, has_table_privilege('hrms_app','public.'||t,'UPDATE'), has_table_privilege('hrms_app','public.'||t,'DELETE'), has_table_privilege('hrms_app','public.'||t,'TRUNCATE')
  from unnest(array['audit_log','leave_ledger','leave_application_action','platform_audit_log','email_log','leave_year_end_run','idempotency_key']) t where to_regclass('public.'||t) is not null;
select 'hrms_app_create_in_public', has_schema_privilege('hrms_app','public','CREATE');
select 'ref_rows permission/plan/plan_feature/statutory_rate/statutory_leave_minimum', (select count(*) from permission), (select count(*) from plan), (select count(*) from plan_feature), (select count(*) from statutory_rate), (select count(*) from statutory_leave_minimum);
select 'row_counts company/user/employee/punch/audit_log', (select count(*) from company), (select count(*) from "user"), (select count(*) from employee), (select count(*) from punch), (select count(*) from audit_log);
select 'encryption_keys_rows', count(*) from encryption_keys;
SQL
done
echo "== end =="
