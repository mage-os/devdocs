---
description: Deploy Mage-OS 4.2 to production with the right services, config.php and env.php, and a repeatable build and deploy sequence.
keywords: Mage-OS, production deployment, production mode, setup:config:set, setup:di:compile, setup:static-content:deploy, setup:upgrade, Varnish, Valkey, OpenSearch, RabbitMQ, cron
---

# Deploying to production

[TOC]

This page takes an installed Mage-OS 4.2 store to production: connect the services, keep the configuration in files,
and ship new code with a repeatable build and deploy sequence. Install the store first with the
[installation guide](/docs/{{version}}/installation-guide). Run every `bin/magento` command from the project root as
the user that owns the files and runs PHP-FPM, never as root.

## Server stack

A production server for Mage-OS 4.2 runs these services:

| Component                              | Needed                                                |
|----------------------------------------|-------------------------------------------------------|
| PHP 8.3, 8.4 or 8.5 (FPM and CLI)      | Required                                              |
| Composer 2                             | Required                                              |
| MariaDB or MySQL                       | Required                                              |
| OpenSearch                             | Required                                              |
| nginx or Apache 2.4                    | Required                                              |
| Valkey or Redis                        | Recommended for cache and sessions                    |
| Varnish                                | Recommended as full page cache                        |
| RabbitMQ                               | Optional; without it, message queues use the database |

For the tested version of each component, see [System requirements](/docs/{{version}}/system-requirements). To install
the packages and connect the web server to PHP-FPM, see
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration).

## Connect the services

`bin/magento setup:config:set` writes service connections to `app/etc/env.php`. `bin/magento setup:install` accepts
the same options, so you can also pass them during installation. When an option would change an existing value, the
command asks before overwriting it. `-n` (`--no-interaction`) answers yes; use it in scripts, where the question would
otherwise wait for input. Reload PHP-FPM after changing `env.php`, as described in the deploy steps below.

### Search engine: OpenSearch

OpenSearch is the default search engine (`catalog/search/engine` is `opensearch`). Its connection is stored as
configuration, not as a service in `env.php`, so `setup:config:set` has no search options. During installation, pass
`--search-engine=opensearch`, `--opensearch-host`, `--opensearch-port`, `--opensearch-index-prefix` and
`--opensearch-timeout` to `setup:install`, plus `--opensearch-enable-auth=1`, `--opensearch-username` and
`--opensearch-password` if OpenSearch requires a login. `elasticsearch8` is still accepted but deprecated;
`elasticsearch7` is rejected.

To change the connection of an installed store, save the values for this environment with `config:set --lock-env`,
then rebuild the search index:

```bash
bin/magento config:set --lock-env catalog/search/opensearch_server_hostname 127.0.0.1
bin/magento config:set --lock-env catalog/search/opensearch_server_port 9200
bin/magento config:set --lock-env catalog/search/opensearch_index_prefix shop
bin/magento indexer:reindex catalogsearch_fulltext
```

### Cache and page cache: Valkey

Mage-OS 4.2 accepts `valkey` as a cache backend, with its own `--cache-backend-valkey-*` and `--page-cache-valkey-*`
options. For a Redis server, use `redis` with the matching `--cache-backend-redis-*` and `--page-cache-redis-*`
options. Use a separate database number for the cache, the page cache and the sessions. The numbers share the
server's memory limit and eviction policy, so sessions belong in a second Valkey instance in production, as described
under "Valkey memory and persistence" below:

```bash
bin/magento setup:config:set -n \
    --cache-backend=valkey \
    --cache-backend-valkey-server=127.0.0.1 \
    --cache-backend-valkey-port=6379 \
    --cache-backend-valkey-db=0 \
    --page-cache=valkey \
    --page-cache-valkey-server=127.0.0.1 \
    --page-cache-valkey-port=6379 \
    --page-cache-valkey-db=1
```

The command checks the connection before it saves anything. Add `--cache-backend-valkey-password` and
`--page-cache-valkey-password` if the server requires a password. The page cache backend only stores pages when
Mage-OS serves the full page cache itself; if you use Varnish, you can leave out the `--page-cache` options.

### Sessions

Store sessions in Valkey through the `redis` session handler. Valkey speaks the Redis protocol, so the handler works
unchanged, on every Mage-OS 4 release:

```bash
bin/magento setup:config:set -n \
    --session-save=redis \
    --session-save-redis-host=127.0.0.1 \
    --session-save-redis-port=6379 \
    --session-save-redis-db=2
```

Unlike the cache options, the session options are saved without a connection check.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, don't use `--session-save=valkey`
> ([mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)). The command accepts it, but there is
> no `valkey` session handler, so sessions silently end up in PHP's default file storage instead of Valkey. Mage-OS
> 4.2.0 adds the handler and its `--session-save-valkey-*` options.

### Valkey memory and persistence

A Valkey server from the Debian 13 package has no memory limit (`maxmemory 0`), the eviction policy `noeviction`, RDB
snapshots on and the append-only file off. The cache and the sessions need different settings:

- **Cache:** Mage-OS 4.2 gives every cache entry an expiry, its lifetime or 7,200 seconds by default, but keeps its tag
  index (`cache:all_ids` and one set per tag) in sets without one. With `volatile-lru`, Valkey evicts only keys that
  expire, so it drops old cache entries and keeps the index. With `allkeys-lru`, it can evict index sets as well, and
  `cache:clean` then misses the entries they listed. In a test with a full instance, a set without an expiry was
  evicted under `allkeys-lru` and kept under `volatile-lru`. The cache can be rebuilt, so it needs no snapshots.
- **Sessions:** an evicted session logs the customer out and empties the cart. Keep the sessions in a second instance
  with `noeviction` and persistence. When that instance is full, Valkey rejects writes with "OOM command not allowed
  when used memory > 'maxmemory'", so give it room.

For the cache, add these lines to `/etc/valkey/valkey.conf` and restart Valkey with
`sudo systemctl restart valkey-server`:

```text
maxmemory <cache-memory>
maxmemory-policy volatile-lru
save ""
```

For the sessions, create `/etc/valkey/valkey-sessions.conf` for a second instance on port 6380. It includes the main
file and overrides what must differ; `save 3600 1 300 100 60 10000` restores Valkey's default snapshots, which the
`save ""` of the main file would otherwise turn off, and `appendonly yes` adds the append-only file:

```text
include /etc/valkey/valkey.conf
port 6380
pidfile /run/valkey-sessions/valkey-server.pid
logfile /var/log/valkey/valkey-server-sessions.log
dbfilename dump-sessions.rdb
save 3600 1 300 100 60 10000
appendonly yes
appenddirname appendonlydir-sessions
maxmemory <session-memory>
maxmemory-policy noeviction
```

The package's `valkey-server@.service` unit starts an instance for each `/etc/valkey/valkey-<name>.conf`:

```bash
sudo systemctl enable --now valkey-server@sessions
valkey-cli -p 6380 CONFIG GET maxmemory-policy
```

The second command prints `maxmemory-policy` and `noeviction`. Then run the session command above with
`--session-save-redis-port=6380`.

Valkey has no default for `<cache-memory>` and `<session-memory>` that fits a store. Let the store run with normal
traffic, read the peak, and set `maxmemory` above it:

```bash
valkey-cli -p 6379 INFO memory | grep -E '^(used_memory_peak_human|maxmemory_human|maxmemory_policy)'
```

Check it again after catalog imports and sales, when the cache and the number of sessions grow.

### Message queues: RabbitMQ

```bash
bin/magento setup:config:set -n \
    --amqp-host=127.0.0.1 \
    --amqp-port=5672 \
    --amqp-user=magento \
    --amqp-password=RABBITMQ_PASSWORD \
    --amqp-virtualhost=/
bin/magento setup:upgrade --keep-generated -n
```

The command checks the connection before it saves anything. Once `queue/amqp` is set in `env.php`, RabbitMQ is the
default connection for message queues; without it, the queues use the database. `setup:upgrade` creates the exchanges
and queues in RabbitMQ. [Message queue XML](/docs/{{version}}/message_queue_xml) describes how modules declare their
queues and consumers, and [Message queues](/docs/{{version}}/message-queues) how a module publishes and consumes
messages.

By default, `bin/magento cron:run` starts the queue consumers. To run them under a process manager instead, start each
one with `bin/magento queue:consumers:start <consumer>` and set `cron_consumers_runner` > `cron_run` to `false` in
`env.php`.
[Keep message queue consumers running](/docs/{{version}}/performance-best-practices#content-keep-message-queue-consumers-running)
describes the settings.

With systemd, one template unit runs every consumer. Create `/etc/systemd/system/mageos-consumer@.service`:

```ini
[Unit]
Description=Mage-OS queue consumer %i
After=network-online.target mariadb.service rabbitmq-server.service
Wants=network-online.target

[Service]
User=shop
Group=shop
WorkingDirectory=/var/www/shop/current
ExecStart=/usr/bin/php bin/magento queue:consumers:start %i --single-thread --max-messages=10000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Check the file with `systemd-analyze verify`, then start one instance per consumer; the part after `@` is the consumer
name from `bin/magento queue:consumers:list`:

```bash
sudo systemd-analyze verify /etc/systemd/system/mageos-consumer@product_action_attribute.update.service
sudo systemctl daemon-reload
sudo systemctl enable --now mageos-consumer@product_action_attribute.update
```

The options are the ones cron passes. With `--max-messages`, a consumer exits after 10,000 messages, the limit cron
uses, or at its next message after `bin/magento queue:consumers:restart`, `setup:upgrade` or a configuration save in
the Admin; systemd then starts it again (`Restart=always`). `WorkingDirectory` follows the `current` symlink when the
process starts, so a restarted consumer runs the new release. The deploy script below stops the consumers before a
database upgrade and restarts them after the switch.

### Full page cache: Varnish

Select Varnish as the caching application. In the Admin, go to **Stores > Configuration > Advanced > System > Full
Page Cache** and set **Caching Application** to **Varnish Cache**, or set it on the command line (`2` is Varnish, `1`
the built-in cache):

```bash
bin/magento config:set system/full_page_cache/caching_application 2
```

Tell Mage-OS where to send purge requests. Without `http_cache_hosts` in `env.php`, Mage-OS sends them to port 80 of
the store's own host name, which isn't Varnish in this setup:

```bash
bin/magento setup:config:set -n --http-cache-hosts=127.0.0.1:6081
```

Generate the VCL, repair it, check it, then load it into Varnish:

```bash
bin/magento varnish:vcl:generate \
    --backend-host=127.0.0.1 \
    --backend-port=8080 \
    --access-list=127.0.0.1 \
    --grace-period=300 \
    --output-file=var/default.vcl
sed -i 's/&#123;/{/g' var/default.vcl
sudo cp var/default.vcl /etc/varnish/default.vcl
sudo varnishd -C -f /etc/varnish/default.vcl > /dev/null
sudo systemctl restart varnish
```

| Option                             | Meaning                                                                      |
|------------------------------------|------------------------------------------------------------------------------|
| `--backend-host`, `--backend-port` | Where Varnish reaches the web server that runs Mage-OS.                      |
| `--access-list`                    | Hosts allowed to purge the cache. Repeat the option for more hosts.          |
| `--grace-period`                   | Seconds Varnish may serve an expired page while the backend is slow or down. |
| `--export-version`                 | Template version, `6` by default. Keep the default.                          |
| `--input-file`                     | Your own VCL template instead of the one Mage-OS ships.                      |
| `--output-file`                    | Write the VCL to this file instead of printing it.                           |

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the bundled `Elgentos_VarnishExtended` module generates the VCL, with three pitfalls
> ([mageos-magento2#439](https://github.com/mage-os/mageos-magento2/issues/439)). Pass all four of `--backend-host`,
> `--backend-port`, `--access-list` and `--grace-period`: the command ignores the defaults that `--help` shows and fails
> when an option is missing and the matching field under **Full Page Cache > Varnish Configuration** in the Admin is
> empty. Keep `--export-version` at `6`, which selects the module's own template (VCL 4.1); with `7`, the file keeps
> unfilled `{{ ... }}` placeholders. The generated file contains `&#123;` in place of one `{`, which the `sed` command
> repairs; `varnishd -C` then confirms that Varnish can compile the file before you restart it.

In this example, Varnish listens on port 6081 and the web server serves Mage-OS on port 8080.

### TLS in front of Varnish

Varnish doesn't speak HTTPS, so nginx terminates TLS on port 443 and passes the requests to Varnish on port 6081.
Varnish passes what it can't answer from its cache to nginx on port 8080, which runs Mage-OS. Port 80 only redirects
to HTTPS. With the release layout below, this replaces the server configuration from
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration#content-nginx):

```nginx
upstream fastcgi_backend {
    server unix:/run/php/php8.4-fpm.sock;
}

server {
    listen 80;
    server_name shop.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.com;
    ssl_certificate     /etc/ssl/certs/shop.example.com.pem;
    ssl_certificate_key /etc/ssl/private/shop.example.com.key;

    location / {
        proxy_pass http://127.0.0.1:6081;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 600s;
    }
}

server {
    listen 127.0.0.1:8080;
    server_name shop.example.com;
    set $MAGE_ROOT /var/www/shop/current;
    include /var/www/shop/current/nginx.conf.sample;
}
```

- Mage-OS and the generated VCL read the header named in `web/secure/offloader_header` (default `X-Forwarded-Proto`)
  to recognize HTTPS requests; without it, Mage-OS treats every request as plain HTTP. nginx replaces a header that
  the client sends itself: in a test of this chain, a request with `X-Forwarded-Proto: http` still reached PHP with
  `https`.
- The generated VCL checks the backend by requesting `/health_check.php` every 5 seconds. `nginx.conf.sample` passes
  that file to PHP, so the server on port 8080 needs no extra rule.
- `proxy_read_timeout 600s` matches the `first_byte_timeout` of the generated VCL and the `fastcgi_read_timeout` of
  `nginx.conf.sample`. nginx's default, 60 seconds, would end slow Admin requests earlier.
- Debian's `varnish.service` listens on all addresses (`-a :6081`). Keep port 6081 closed to the outside, as in
  [Firewall](/docs/{{version}}/server-setup-and-configuration#content-firewall), so that nobody can reach Varnish
  without TLS.

### Cron

For the release layout below, use `crontab -e` as the file owner. Replace any previous Mage-OS entry for this
store with one that follows the `current` symlink. Adjust the PHP CLI path to your installation.

```cron
* * * * * /usr/bin/php /var/www/shop/current/bin/magento cron:run >> /var/www/shop/current/var/log/magento.cron.log 2>&1
```

`bin/magento cron:install` writes the absolute directory of the release that runs it. Check with `crontab -l` after
switching releases that the entry still uses `current/bin/magento`. To add jobs, see
[Cron jobs](/docs/{{version}}/cron-jobs).

### Production mode

```bash
bin/magento deploy:mode:set production --skip-compilation
bin/magento deploy:mode:show
bin/magento indexer:set-mode schedule
```

With `--skip-compilation`, `deploy:mode:set` only writes `MAGE_MODE` to `env.php`. Without it, the command enables
maintenance mode and regenerates the compiled code and all static files for the locales it finds in the database, and
the store stays offline until both steps are done. Use `--skip-compilation` when your build step produces these files,
as described below. In production mode, Mage-OS no longer creates missing static files on request: a file that wasn't
deployed returns 404. `indexer:set-mode schedule` lets cron keep the indexes up to date instead of reindexing on every
save.

## Configuration in files: config.php and env.php

| File                 | Contains                                                                                                                                          | In Git |
|----------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|--------|
| `app/etc/config.php` | Enabled and disabled modules, plus the settings you export or lock for every environment                                                         | Yes    |
| `app/etc/env.php`    | Database credentials, encryption key (`crypt/key`), Admin URL path, cache, session and queue connections, `MAGE_MODE`, settings for this environment | No     |

Commit `config.php` and keep `env.php` out of Git;
[The project in Git](/docs/{{version}}/recommended-development-workflows#content-the-project-in-git) lists what
`.gitignore.sample` covers and what to add. Back up each `env.php` separately. Without its encryption key, encrypted
values such as payment credentials can't be read.

Lock a setting in a file with `config:set`. Locked settings are read-only in the Admin:

```bash
# Same value in every environment, saved in app/etc/config.php
bin/magento config:set --lock-config dev/js/minify_files 1

# Value for this environment only, saved in app/etc/env.php
bin/magento config:set --lock-env web/secure/base_url https://shop.example.com/
```

Without a lock option, `config:set` saves to the database, as the Admin does. To change a locked value, run
`config:set` again with the same lock option. [Basic configuration](/docs/{{version}}/basic-configuration) describes
every section of `env.php` and which value wins when a setting is in several places.

`app:config:dump` writes the current configuration to the files:

```bash
bin/magento app:config:dump scopes themes
```

This writes your websites, stores and store views (`scopes`) and theme assignments (`themes`) to `config.php`; the
build below needs `scopes`. The available types are `scopes`, `system` (the settings), `themes` and `i18n`
(translations saved in the database). Without arguments, the command exports every type, including the default value of
every module setting: shared settings go to `config.php`, sensitive and environment-specific ones to `env.php`, and all
of them become read-only in the Admin. It also lists the `CONFIG__...` environment variables you can use for sensitive
values instead.

When a deployment brings a changed `config.php`, `bin/magento app:config:import` writes its settings to the database.
If the import changes websites, stores or store views, it asks for confirmation and, without an answer, stops with
"Import failed: Aborted."; add `-n` (`--no-interaction`) in scripts. `setup:upgrade` runs the import as well and fails
the same way without `-n`. `bin/magento app:config:status` exits with `2` when an import is needed.

## Build and deploy

Build once, then deploy the result. The build needs the code, `composer.lock` and `app/etc/config.php` but no
database, so it can run on a CI server or in a new directory on the production server. Never build in the directory
that serves the live store. Without a database, `config.php` must contain your websites and stores: dump `scopes` once
on an installed store, as shown above, and commit `config.php`. Otherwise `setup:static-content:deploy` fails with "The
default website isn't defined."

### Build

```bash
composer install --no-dev --optimize-autoloader --no-interaction
bin/magento setup:di:compile
bin/magento setup:static-content:deploy -f --jobs=4 en_US de_DE
```

- `--no-dev` leaves out development packages such as PHPUnit and the coding standard.
- Start from a clean checkout and run `composer install` before any `bin/magento` command. Classes that `bin/magento`
  generates in `generated/code` before that end up in Composer's optimized class map, and `setup:di:compile`, which
  empties `generated/` first, then fails.
- `setup:di:compile` generates the classes and the dependency injection configuration in `generated/`.
- `setup:static-content:deploy` writes `pub/static/`. List every locale your store views and Admin users use: without
  a database, the command can't look them up and deploys only `en_US`. `-f` is required unless the environment is
  already in production mode. `--jobs` (`-j`) sets the number of parallel processes; `--theme` (`-t`) and `--area`
  (`-a`) limit what is deployed.
- If the store uses a Hyvä theme, build the theme's CSS before you deploy static content: run `npm ci` and
  `npm run build` in the theme's `web/tailwind` directory, as described in
  [Generating CSS](https://docs.hyva.io/hyva-themes/working-with-tailwindcss/generating-css.html) in the Hyvä docs.

The result is the project directory, including `vendor/`, `generated/` and `pub/static/`. Leave out
`app/etc/env.php`, `pub/media/` and `var/`: they belong to the server and stay in place between deployments.

### Deploy

The script below assumes that each build is unpacked into its own release directory and that the web server serves a
`current` symlink. In every release, `app/etc/env.php`, `pub/media` and `var` are symlinks to a shared directory, so
the maintenance flag (`var/.maintenance.flag`) applies to the live store. The database steps run from the new release
before the switch, so the new code never runs against an old database.

```text diagram=release-switch
Before     current → releases/old  ─┐
                                    ├─ shared/app/etc/env.php, shared/pub/media, shared/var
After      current → releases/new  ─┘
Database   Back up → upgrade from new release → switch current
```

The web server's document root is then `/var/www/shop/current/pub`, not `/var/www/shop/pub` as in
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration). For the first release, move
`app/etc/env.php`, `pub/media` and `var` of the installed store to `/var/www/shop/shared`. After unpacking each build,
link them into the release:

```bash
RELEASE=/var/www/shop/releases/20261128-1200
SHARED=/var/www/shop/shared
ln -sfn "$SHARED/app/etc/env.php" "$RELEASE/app/etc/env.php"
ln -sfn "$SHARED/pub/media" "$RELEASE/pub/media"
ln -sfn "$SHARED/var" "$RELEASE/var"
```

The script pauses cron and stops the queue consumers before a database upgrade, and dumps the database. Before the
first run, create the backup directory, put the database credentials of the deploy user into `~/.my.cnf` (mode
`600`), and allow the deploy user to run the `systemctl` commands of the script with sudo:

```bash
mkdir /var/www/shop/backups
printf '[client]\nuser = magento\npassword = CHANGE_ME\n' > ~/.my.cnf
chmod 600 ~/.my.cnf
```

The deploy script:

```bash
#!/usr/bin/env bash
set -euo pipefail

RELEASE=/var/www/shop/releases/20261128-1200
CURRENT=/var/www/shop/current
BACKUPS=/var/www/shop/backups
CONSUMERS=(product_action_attribute.update media.storage.catalog.image.resize)

cd "$RELEASE"
exec 9>var/.deploy.lock
flock -n 9 || { echo "Another deployment is running" >&2; exit 1; }
maintenance_marker="var/.deploy-maintenance-${RELEASE##*/}"
crontab_backup="var/.deploy-crontab-${RELEASE##*/}"
db_backup="$BACKUPS/before-${RELEASE##*/}.sql.gz"

status=0
db_status=$(bin/magento setup:db:status) || status=$?
printf '%s\n' "$db_status"
if grep -Fq 'Treating as upgrade required due to validation error.' <<<"$db_status"; then
    exit 1
fi

if [ "$status" -eq 2 ]; then
    if [ ! -e "$crontab_backup" ] && crontab -l > "$crontab_backup.tmp"; then
        mv "$crontab_backup.tmp" "$crontab_backup"
        crontab -r
    fi
    rm -f "$crontab_backup.tmp"
    while pgrep -u "$(id -u)" -f 'bin/magento cron:run' > /dev/null; do
        sleep 10
    done
    for consumer in "${CONSUMERS[@]}"; do
        sudo systemctl stop "mageos-consumer@$consumer"
    done
    if [ ! -e var/.maintenance.flag ]; then
        touch "$maintenance_marker"
        bin/magento maintenance:enable
    fi
    if [ ! -e "$db_backup" ]; then
        (umask 077; mariadb-dump --single-transaction --no-tablespaces --routines --triggers magento \
            | gzip > "$db_backup.tmp")
        mv "$db_backup.tmp" "$db_backup"
    fi
    bin/magento setup:upgrade --keep-generated --no-interaction
elif [ "$status" -eq 0 ]; then
    bin/magento app:config:import --no-interaction
else
    exit "$status"
fi

ln -sfn "$RELEASE" "$CURRENT.next"
mv -T "$CURRENT.next" "$CURRENT"
sudo systemctl reload php8.4-fpm
for consumer in "${CONSUMERS[@]}"; do
    sudo systemctl restart "mageos-consumer@$consumer"
done
bin/magento cache:flush

if [ -e "$crontab_backup" ]; then
    crontab "$crontab_backup"
    rm "$crontab_backup"
fi

if [ -e "$maintenance_marker" ]; then
    bin/magento maintenance:disable
    rm "$maintenance_marker"
fi
```

- `setup:db:status` exits with `0` when the database is up to date and `2` when `setup:upgrade` is needed: for new or
  changed `db_schema.xml` files and for new schema or data patches. A new module without database changes keeps it at
  `0`. In 4.0.0 to 4.2.0 a validator that throws an exception also returns status `2`. The script checks the command's
  diagnostic and stops before enabling maintenance in that case. Any other nonzero status also stops the deploy.
- `cron:run` doesn't check the maintenance flag, so cron would keep running jobs of the old code during the upgrade.
  Before an upgrade, the script saves the deploy user's crontab, removes it, and waits until no `cron:run` process of
  the user is left; a long indexer run makes it wait. It restores the crontab after the switch. In a test with a cron
  job that ran 12 more seconds, the script waited for it before enabling maintenance mode.
- `CONSUMERS` lists the consumers that run under the systemd unit from "Message queues: RabbitMQ" above. The script
  stops them before the upgrade and restarts them after the switch, so they run the new release. Leave the list empty,
  `CONSUMERS=()`, if cron starts the consumers: `setup:upgrade` stops those itself.
- Only when an upgrade is needed, `maintenance:enable` shows visitors a 503 page (`--ip=<address>` lets you in to check
  the store); Varnish keeps serving the pages it has cached. `setup:upgrade --keep-generated` updates the schema and
  data and imports `config.php`. `--keep-generated` keeps `generated/` and `pub/static/` from the build. Without it,
  `setup:upgrade` empties both directories.
- In maintenance mode, before `setup:upgrade`, `mariadb-dump` writes the database to the backup directory, readable
  only by the deploy user. `--single-transaction` dumps the tables in one consistent snapshot without locking them,
  and `--triggers` includes the indexer triggers. With MySQL, use `mysqldump` with the same options; without
  `--no-tablespaces`, it fails for a user without the `PROCESS` privilege.
- `--no-interaction` lets the configuration import run without asking, as described above.
- If a command fails, fix the cause and rerun the same release. The markers in shared `var/` record that this
  deployment enabled maintenance and removed the crontab, and an existing dump isn't overwritten. A successful retry
  removes the maintenance flag and restores the crontab even if the database upgrade already finished. A store that
  was already in maintenance stays there. The shared lock serializes deployments from this script.
- `ln` and `mv -T` replace the `current` symlink in one step, so the web server never sees a missing directory.
- Reloading PHP-FPM clears OPcache. The production PHP settings that ship with Mage-OS
  (`vendor/mage-os/magento2-base/php-fpm.ini.dist`) turn off `opcache.validate_timestamps`, so PHP-FPM runs the old
  code until it's reloaded. The deploy user needs sudo rights for this command. The service name depends on the PHP
  version and the distribution.
- `cache:flush` empties the cache storage and, when Varnish is the caching application, purges Varnish as well.
- After the switch, `https://shop.example.com/health_check.php` answers 200 when the database and the cache storage
  respond, and 500 otherwise.
- The order of the last steps matters. PHP-FPM is reloaded right after the switch, so no request runs the old code
  against the upgraded database. The cache is flushed after the reload, so the old code can't fill it again.
  Maintenance mode ends last, when the new code and an empty cache are in place.

To roll back a release that didn't change the database, run the script again with the previous release as `RELEASE`:
`setup:db:status` returns `0`, so the script imports that release's `config.php`, switches back, reloads PHP-FPM and
flushes the cache.

### Roll back after a database change

`setup:upgrade` can't be undone. MariaDB and MySQL commit schema changes immediately. Each data patch runs in its own
transaction and is recorded in the `patch_list` table, and Mage-OS reverts data patches only when a module is
uninstalled. The previous release expects the old database, so a rollback needs the dump:

1. Enable maintenance mode: `bin/magento maintenance:enable`.
2. Replace the database with the dump that the script wrote before the upgrade:

   ```bash
   mariadb -e 'DROP DATABASE magento; CREATE DATABASE magento;'
   gunzip < /var/www/shop/backups/before-20261128-1200.sql.gz | mariadb magento
   ```

3. Run the deploy script with the previous release as `RELEASE`. `setup:db:status` returns `0` against the restored
   database, so the script switches back without an upgrade.
4. Disable maintenance mode: `bin/magento maintenance:disable`.

Orders, customers and other changes saved after the dump are lost. When `setup:upgrade` fails halfway, the data
patches that ran stay applied and the failing one is rolled back. You can fix the cause and run the script again:
`setup:upgrade` compares the declared schema with the database and skips the patches in `patch_list`. Restore the dump
only if you go back to the previous release.

Deployment tools automate release directories, shared paths and the symlink switch; Deployer, for example, ships a
Magento 2 recipe. Whichever tool you use, check that it runs these steps in this order and passes `--keep-generated`
and `--no-interaction` to `setup:upgrade`.

### Build check in CI

This GitHub Actions workflow runs the build on every pull request, so code that doesn't compile never reaches a
server:

```yaml
name: Build

on:
  pull_request:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v5
      - uses: shivammathur/setup-php@v2
        with:
          php-version: '8.4'
          extensions: bcmath, ctype, curl, dom, fileinfo, gd, iconv, intl, mbstring, openssl, pdo_mysql, simplexml, soap, sockets, sodium, xsl, zip
          ini-values: memory_limit=2G
          tools: composer:v2
      - name: Install dependencies
        run: composer install --no-dev --optimize-autoloader --no-interaction --no-progress
        env:
          COMPOSER_AUTH: ${{ secrets.COMPOSER_AUTH }}
      - name: Compile dependency injection
        run: bin/magento setup:di:compile
      - name: Deploy static content
        run: bin/magento setup:static-content:deploy -f --jobs=4 en_US de_DE
```

The job has no database, so the committed `app/etc/config.php` must contain the `scopes` section, as described above.
`COMPOSER_AUTH` is a repository secret with the content of your `auth.json`; you only need it for private package
repositories, such as Hyvä's. To deploy the result of this job, upload the workspace as an artifact and unpack it into
a new release directory.

## Production checklist

Check these points before a store goes live. Each links to the place with the details:

- **Production mode:** `bin/magento deploy:mode:show` prints `production`; see "Production mode" above.
- **HTTPS:** the storefront and the Admin use `https://` base URLs, HTTP redirects to HTTPS, and HSTS is on; see
  [HTTPS](/docs/{{version}}/security-features#content-https).
- **Admin:** the Admin path isn't `admin` and is reachable only from known addresses
  ([Admin URL path](/docs/{{version}}/security-features#content-admin-url-path)), and two-factor authentication and
  passkeys stay on
  ([Admin two-factor authentication](/docs/{{version}}/security-features#content-admin-two-factor-authentication)).
- **Review access** under **System > Permissions > All Users** and
  **System > Extensions > Integrations**. Disable test accounts, revoke unused
  integrations and check that each role and integration has only the
  permissions it needs.
- **Check for Mage-OS and extension updates.** Run `composer audit` on the
  release build and review any advisories before deployment. See
  [Other checks](/docs/{{version}}/static-testing#content-other-checks).
- **Content Security Policy:** after installation, the policy only reports violations. Switch the storefront and the
  Admin to restrict mode once the reports are clean; see
  [Report-only and restrict mode](/docs/{{version}}/content-security-policy#content-report-only-and-restrict-mode).
- **Files:** the document root is `pub/`, other users can't read `app/etc/env.php`, and a request for it returns 404;
  see
  [File ownership and the document root](/docs/{{version}}/security-features#content-file-ownership-and-the-document-root).
  To keep the code read-only for PHP, see
  [File ownership and permissions](/docs/{{version}}/server-setup-and-configuration#content-file-ownership-and-permissions).
- **Firewall:** only SSH, HTTP and HTTPS are reachable from outside; see
  [Firewall](/docs/{{version}}/server-setup-and-configuration#content-firewall).
- **Services:** the cache and the sessions are in Valkey with memory limits ("Valkey memory and persistence" above),
  and Varnish is the caching application.
- **Background work:** the crontab runs `current/bin/magento cron:run`, `bin/magento indexer:show-mode` shows "Update
  by Schedule", and the queue consumers run.
- **Back up the database, `pub/media/` and `app/etc/env.php`**, which holds the
  encryption key. Protect the key separately from the database. Keep encrypted
  backups off site and test a restore in an isolated environment.
- **OPcache:** large enough for the code; see
  [Use the PHP settings Mage-OS ships](/docs/{{version}}/performance-best-practices#content-use-the-php-settings-mage-os-ships).

## Related pages

- [Server setup and configuration](/docs/{{version}}/server-setup-and-configuration)
- [Security features](/docs/{{version}}/security-features): HTTPS, the Admin path, 2FA and other settings to check
  before going live
- [Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations): more than one
  web server
- [Performance best practices](/docs/{{version}}/performance-best-practices)
- [Message queues](/docs/{{version}}/message-queues)
