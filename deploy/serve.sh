#!/bin/bash
set -eu
umask 077
cd "$HOME/food-app"
exec 9>.server.lock
flock -n 9 || exit 0
export FOOD_PRODUCTION=1 FOOD_DB="$PWD/food.sqlite3"
export FOOD_SECRET="$(cat .secret)"
cd app
exec ../venv/bin/gunicorn --bind 127.0.0.1:18764 --workers 1 --threads 4 --timeout 45 --pid ../food.pid --error-logfile ../server.log --capture-output kitchen.wsgi:application
