#!/bin/bash
# Run as the owner of the virtual host, never as root.
set -euo pipefail
umask 077
cd "$HOME/food-app"
test "$UID" -ne 0
test -f upload.tar.gz
mkdir -p app backups
stamp=$(date +%Y%m%d-%H%M%S)
if [[ -f food.sqlite3 ]]; then
    venv/bin/python -c "import sqlite3; sqlite3.connect('food.sqlite3').backup(sqlite3.connect('backups/food-$stamp.sqlite3'))"
fi
tar -xzf upload.tar.gz -C app
test -s .secret || venv/bin/python -c "import secrets; print(secrets.token_urlsafe(64))" >.secret
export FOOD_PRODUCTION=1 FOOD_DB="$PWD/food.sqlite3"
export FOOD_SECRET="$(cat .secret)"
venv/bin/pip install -q -r app/requirements.txt
venv/bin/python app/manage.py migrate --noinput
venv/bin/python app/manage.py seed
venv/bin/python app/manage.py check --deploy
if [[ -f food.pid ]]; then
    pid=$(cat food.pid)
    if [[ $pid =~ ^[0-9]+$ ]] && [[ $(readlink "/proc/$pid/cwd") = "$PWD/app" ]]; then
        kill -TERM "$pid"
        for i in {1..20}; do [[ -f food.pid ]] || break; sleep .4; done
    fi
fi
nohup bash "$PWD/app/deploy/serve.sh" </dev/null >>"$PWD/launch.log" 2>&1 &
sleep 2
curl -fsS -H 'Host: food.web-line.ru' -H 'X-Forwarded-Proto: https' http://127.0.0.1:18764/api/catalog >/dev/null
# Keep existing cron entries unchanged.
crontab -l > "backups/crontab-$stamp" || exit 1
if ! grep -Fq 'food-app/app/deploy/serve.sh' "backups/crontab-$stamp"; then
    { cat "backups/crontab-$stamp"; echo; echo '* * * * * bash "$HOME/food-app/app/deploy/serve.sh" >>"$HOME/food-app/launch.log" 2>&1'; } | crontab -
fi
if [[ -e app/dist/index.html ]]; then
    dest="$HOME/www/food.web-line.ru"
    cp -p "$dest/index.html" "backups/index-$stamp.html"
    umask 022
    cp -R app/dist/. "$dest/"
    chmod -R u=rwX,go=rX "$dest/assets" "$dest/dishes"
    chmod 644 "$dest/index.html" "$dest"/*.webp "$dest"/*.svg
fi
