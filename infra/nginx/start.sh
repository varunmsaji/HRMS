#!/bin/sh
# Entry point of docker-compose.prod.yml's `nginx` service.
#
# 1. Renders hrms-http.conf.template (port 80: ACME challenge + redirect) always, and
#    hrms.conf.template (the HTTPS servers) only once the Let's Encrypt certificate exists. Nginx
#    will not start with an `ssl_certificate` it cannot read, so on a first deployment, before
#    the certificate is issued, it serves port 80 alone and the HTTP-01 challenge can complete.
# 2. Watches the certificate. When it appears or changes (first issuance, or a renewal by the
#    `certbot` service), re-renders and reloads Nginx gracefully, so new connections get the new
#    certificate without anyone restarting the container. A config that fails `nginx -t` is not
#    loaded; the running one stays and the next check tries again.
#
# WEB_REDIRECT_DOMAINS (optional, space-separated, e.g. "www.example.com") are extra names that
# redirect permanently to https://${WEB_DOMAIN}. They must also be on the certificate (§11 of
# docs/deployment/PRODUCTION_DEPLOYMENT.md). Empty means no redirect server is rendered.
set -eu

WEB_REDIRECT_DOMAINS="${WEB_REDIRECT_DOMAINS:-}"
export WEB_REDIRECT_DOMAINS

templates=/etc/nginx/templates
live="/etc/letsencrypt/live/${WEB_DOMAIN}"
vars='$API_DOMAIN $WEB_DOMAIN $STORAGE_DOMAIN $WEB_REDIRECT_DOMAINS'
interval="${CERT_CHECK_INTERVAL_SECONDS:-300}"

have_cert() { [ -s "$live/fullchain.pem" ] && [ -s "$live/privkey.pem" ]; }

cert_fingerprint() { cat "$live/fullchain.pem" "$live/privkey.pem" 2>/dev/null | sha256sum | cut -d' ' -f1; }

render() {
    # The nginx image's stock default.conf would otherwise be the default server on port 80 and
    # answer (with its welcome page) any name not listed in hrms-http.conf, which breaks the ACME
    # challenge for such a name.
    rm -f /etc/nginx/conf.d/default.conf
    envsubst "$vars" < "$templates/hrms-http.conf.template" > /etc/nginx/conf.d/hrms-http.conf
    if have_cert; then
        envsubst "$vars" < "$templates/hrms.conf.template" > /etc/nginx/conf.d/hrms.conf
        if [ -n "$WEB_REDIRECT_DOMAINS" ]; then
            envsubst "$vars" < "$templates/hrms-redirect.conf.template" > /etc/nginx/conf.d/hrms-redirect.conf
        else
            rm -f /etc/nginx/conf.d/hrms-redirect.conf
        fi
    else
        rm -f /etc/nginx/conf.d/hrms.conf /etc/nginx/conf.d/hrms-redirect.conf
        echo "nginx start: no certificate at $live yet. Serving HTTP only (ACME challenge and redirect); HTTPS turns on by itself once the certificate is issued." >&2
    fi
}

watch_cert() {
    last=$(cert_fingerprint)
    while :; do
        sleep "$interval"
        current=$(cert_fingerprint)
        [ "$current" = "$last" ] && continue
        render
        if nginx -t -q; then
            nginx -s reload
            last=$current
            echo "nginx start: certificate changed, configuration reloaded." >&2
        else
            echo "nginx start: the new configuration failed nginx -t; keeping the running one." >&2
        fi
    done
}

render
watch_cert &
exec nginx -g 'daemon off;'
