#!/bin/bash

if [ -d "/home/frappe/frappe-bench/apps/frappe" ]; then
    echo "Bench already exists, skipping init"
    cd frappe-bench
    bench start
    while true; do sleep 3600; done
    exit 0
else
    echo "Creating new bench..."
fi

export PATH="${NVM_DIR}/versions/node/v${NODE_VERSION_DEVELOP}/bin/:${PATH}"

bench init --skip-redis-config-generation frappe-bench

cd frappe-bench

# Trust the mounted repository so local clones work
git config --global --add safe.directory /workspace/.git

# Use containers instead of localhost
bench set-mariadb-host mariadb
bench set-redis-cache-host redis://redis:6379
bench set-redis-queue-host redis://redis:6379
bench set-redis-socketio-host redis://redis:6379

# Remove redis, watch from Procfile
sed -i '/redis/d' ./Procfile
sed -i '/watch/d' ./Procfile
sed -i 's|bench serve  --port 8000|bench serve --host 0.0.0.0 --port 8000|' ./Procfile

bench get-app payments
bench get-app lms /workspace

bench new-site lms.localhost \
--force \
--mariadb-root-password 123 \
--admin-password admin \
--no-mariadb-socket

bench --site lms.localhost install-app payments
bench --site lms.localhost install-app lms
bench --site lms.localhost set-config developer_mode 1
bench --site lms.localhost execute frappe.client.set_value --args "['LMS Settings', 'LMS Settings', 'allow_guest_access', 0]"
bench --site lms.localhost execute frappe.client.set_value --args "['Website Settings', 'Website Settings', 'home_page', 'login']"
bench --site lms.localhost execute frappe.client.set_value --args "['System Settings', 'System Settings', 'default_app', 'lms']"
bench --site lms.localhost clear-cache
bench use lms.localhost

bench start
while true; do sleep 3600; done
