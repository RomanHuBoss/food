#!/usr/bin/env bash
# Applies only to food.web-line.ru on this ISPmanager server.
set -Eeuo pipefail
[[ $EUID = 0 ]] || { echo "Run as root"; exit 1; }
d=food.web-line.ru
site=/etc/nginx/vhosts/www-root/$d.conf
inc=/etc/nginx/vhosts-resources/$d/food-api.conf
bak=/root/food-nginx-$(date +%Y%m%d-%H%M%S)
acme=/var/lib/food-webroot
target=/usr/local/mgr5/www/letsencrypt
test -f "$site" && test -d "$target"
nginx -t
mkdir -m 700 "$bak"
cp -a "$site" "$bak/site.conf"
if [[ -f $inc ]]; then cp -a "$inc" "$bak/food-api.conf"; fi
cat > "$bak/rollback.sh" <<'ROLLBACK'
#!/bin/bash
set -eu
cd "$(dirname "$0")"
cp -a site.conf /etc/nginx/vhosts/www-root/food.web-line.ru.conf
inc=/etc/nginx/vhosts-resources/food.web-line.ru/food-api.conf
if [[ -f food-api.conf ]]; then cp -a food-api.conf "$inc"; else rm -f "$inc"; fi
nginx -t && systemctl reload nginx
ROLLBACK
echo "Rollback: bash $bak/rollback.sh"
mkdir -p "$acme/.well-known" "$(dirname "$inc")"
challenge=$acme/.well-known/acme-challenge
if [[ ! -e $challenge ]]; then ln -s "$target" "$challenge"; fi
[[ "$(readlink -f "$challenge")" = "$target" ]]
probe=food-check-$(openssl rand -hex 12)
echo "$probe" > "$challenge/$probe"
trap 'rm -f "$challenge/$probe"' EXIT
[[ "$(curl -fsSL --max-time 10 "http://$d/.well-known/acme-challenge/$probe")" = "$probe" ]] || { echo "ACME challenge path unavailable"; exit 1; }
certbot certonly --webroot -w "$acme" -d "$d" --cert-name "$d" --keep-until-expiring --non-interactive --deploy-hook "nginx -t && systemctl reload nginx"
cert=/etc/letsencrypt/live/$d
test -s "$cert/fullchain.pem"
test -s "$cert/privkey.pem"
trap 'bash "$bak/rollback.sh"' ERR
sed -i -E "s|^(\s*ssl_certificate\s+).*;|\1$cert/fullchain.pem;|;s|^(\s*ssl_certificate_key\s+).*;|\1$cert/privkey.pem;|;s|^(\s*ssl_protocols\s+).*;|\1TLSv1.2 TLSv1.3;|" "$site"
cat > "$inc" <<'NGINX'
# Static Vue assets are served by nginx. Preserve ISPmanager ACME challenges.
set $food_redirect $scheme;
if ($uri ~ "^/\.well-known/acme-challenge/") { set $food_redirect ""; }
if ($food_redirect = http) { return 301 https://food.web-line.ru$request_uri; }
location ^~ /api/ {
    client_max_body_size 7m;
    proxy_pass http://127.0.0.1:18764;
    proxy_set_header Host food.web-line.ru;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_read_timeout 30s;
}
NGINX
nginx -t
systemctl reload nginx
sleep 1
curl -fsSI --max-time 10 "https://$d/" | head -n 1
trap - ERR
echo "OK. Rollback: bash $bak/rollback.sh"
systemctl is-active certbot.timer || echo "Check certbot renewal schedule"
