---
description: Deploy Mage-OS 4.0 to production with the right services, config.php and env.php, and a repeatable build and deploy sequence.
keywords: Mage-OS, production deployment, production mode, setup:config:set, setup:di:compile, setup:static-content:deploy, setup:upgrade, Varnish, Valkey, OpenSearch, RabbitMQ, cron
---

# Deploying to production

[TOC]

This page takes an installed Mage-OS 4.0 store to production: connect the services, keep the configuration in files,
and ship new code with a repeatable build and deploy sequence. Install the store first with the
[installation guide](/docs/{{version}}/installation-guide). Run every `bin/magento` command from the project root as
the user that owns the files and runs PHP-FPM, never as root.

## Server stack

A production server for Mage-OS 4.0 runs these services:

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

For the supported and recommended version of each component, see the
[Mage-OS system requirements](https://mage-os.org/get-started/system-requirements). To install the packages and connect
the web server to PHP-FPM, see [Server setup and configuration](/docs/{{version}}/server-setup-and-configuration).

## Connect the services

`bin/magento setup:config:set` writes service connections to `app/etc/env.php`. `bin/magento setup:install` accepts
the same options, so you can also pass them during installation. When an option would change an existing value, the
command asks before overwriting it; `-n` (`--no-interaction`) answers yes, which is what you want in scripts. Reload
PHP-FPM after changing `env.php`, as described in the deploy steps below.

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

Mage-OS 4.0 accepts `valkey` as a cache backend, with its own `--cache-backend-valkey-*` and `--page-cache-valkey-*`
options. For a Redis server, use `redis` with the matching `--cache-backend-redis-*` and `--page-cache-redis-*`
options. Use a separate database number for the cache, the page cache and the sessions:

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
unchanged:

```bash
bin/magento setup:config:set -n \
    --session-save=redis \
    --session-save-redis-host=127.0.0.1 \
    --session-save-redis-port=6379 \
    --session-save-redis-db=2
```

> **Warning**
> Don't use `--session-save=valkey` in Mage-OS 4.0.0. The command accepts it, but there is no `valkey` session handler, so sessions silently end up in PHP's default file storage instead of Valkey.

### Message queues: RabbitMQ

```bash
bin/magento setup:config:set -n \
    --amqp-host=127.0.0.1 \
    --amqp-port=5672 \
    --amqp-user=magento \
    --amqp-password=RABBITMQ_PASSWORD \
    --amqp-virtualhost=/
bin/magento setup:upgrade --keep-generated
```

The command checks the connection before it saves anything. Once `queue/amqp` is set in `env.php`, RabbitMQ is the
default connection for message queues; without it, the queues use the database. `setup:upgrade` creates the
exchanges and queues in RabbitMQ.

By default, `bin/magento cron:run` starts the queue consumers. To run them under a process manager instead, start each
one with `bin/magento queue:consumers:start <consumer>` and set `cron_consumers_runner` > `cron_run` to `false` in
`env.php`.

### Full page cache: Varnish

Select Varnish as the caching application. In the Admin, go to **Stores > Configuration > Advanced > System > Full
Page Cache** and set **Caching Application** to **Varnish Cache**, or set it on the command line (`2` is Varnish, `1`
the built-in cache):

```bash
bin/magento config:set system/full_page_cache/caching_application 2
```

Tell Mage-OS where to send purge requests. Without `http_cache_hosts` in `env.php`, purges started from the command
line or from cron can't find Varnish:

```bash
bin/magento setup:config:set -n --http-cache-hosts=127.0.0.1:6081
```

Generate the VCL, then load it into Varnish:

```bash
bin/magento varnish:vcl:generate \
    --export-version=7 \
    --backend-host=127.0.0.1 \
    --backend-port=8080 \
    --access-list=127.0.0.1 \
    --grace-period=300 \
    --output-file=var/default.vcl
sudo cp var/default.vcl /etc/varnish/default.vcl
sudo systemctl restart varnish
```

| Option                             | Default            | Meaning                                                                    |
|------------------------------------|--------------------|----------------------------------------------------------------------------|
| `--export-version`                 | `6`                | VCL format, `6` or `7`. Use `7` for Varnish 7.x.                            |
| `--backend-host`, `--backend-port` | `localhost`, `8080` | Where Varnish reaches the web server that runs Mage-OS.                    |
| `--access-list`                    | `localhost`        | Hosts allowed to purge the cache. Repeat the option for more hosts.        |
| `--grace-period`                   | `300`              | Seconds Varnish may serve an expired page while the backend is slow or down. |
| `--input-file`                     | none               | Your own VCL template instead of the one Mage-OS ships.                    |
| `--output-file`                    | none               | Write the VCL to this file instead of printing it.                         |

In this example, Varnish listens on port 6081 and the web server serves Mage-OS on port 8080. Terminate TLS in front
of Varnish, for example with nginx on port 443, and set the `X-Forwarded-Proto` header there. Mage-OS and the generated
VCL read the header named in `web/secure/offloader_header` (default `X-Forwarded-Proto`) to recognize HTTPS requests.

### Cron

```bash
bin/magento cron:install
crontab -l
```

`cron:install` adds an entry to the current user's crontab that runs `bin/magento cron:run` every minute, with the PHP
binary you ran the command with, and logs to `var/log/magento.cron.log`. Run it as the user that owns the files. If
an entry already exists, the command stops with an error; `--force` (`-f`) replaces it, for example after you switch
PHP versions. To add your own jobs, see [Cron jobs](/docs/{{version}}/cron-jobs).

### Production mode

```bash
bin/magento deploy:mode:set production --skip-compilation
bin/magento deploy:mode:show
bin/magento indexer:set-mode schedule
```

With `--skip-compilation`, `deploy:mode:set` only writes `MAGE_MODE` to `env.php`. Without it, the command enables
maintenance mode and regenerates the compiled code and all static files for the locales it finds in the database,
which takes the store offline for minutes. Use `--skip-compilation` when your build step produces these files, as
described below. `indexer:set-mode schedule` lets cron keep the indexes up to date instead of reindexing on every
save.

## Configuration in files: config.php and env.php

| File                 | Contains                                                                                                                                          | In Git |
|----------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|--------|
| `app/etc/config.php` | Enabled and disabled modules, plus the settings you export or lock for every environment                                                         | Yes    |
| `app/etc/env.php`    | Database credentials, encryption key (`crypt/key`), Admin URL path, cache, session and queue connections, `MAGE_MODE`, settings for this environment | No     |

Copy `.gitignore.sample` from the project root to `.gitignore`: it tracks `config.php` and ignores `env.php`,
`vendor/`, `generated/`, `pub/static/` and `var/`. Back up each `env.php` separately. Without its encryption key,
encrypted values such as payment credentials can't be read.

Lock a setting in a file with `config:set`. Locked settings are read-only in the Admin:

```bash
# Same value in every environment, saved in app/etc/config.php
bin/magento config:set --lock-config dev/js/minify_files 1

# Value for this environment only, saved in app/etc/env.php
bin/magento config:set --lock-env web/secure/base_url https://shop.example.com/
```

Without a lock option, `config:set` saves to the database, as the Admin does.

`app:config:dump` exports configuration that already exists in the database:

```bash
bin/magento app:config:dump scopes themes
```

This writes your websites, stores and store views (`scopes`) and theme assignments (`themes`) to `config.php`. The
available types are `scopes`, `system`, `themes` and `i18n`. Without arguments, the command exports every setting:
shared ones to `config.php`, sensitive and environment-specific ones to `env.php`, and all of them become read-only in
the Admin.

When a deployment brings a changed `config.php`, `bin/magento app:config:import` writes its settings to the database.
`setup:upgrade` runs the import as well, and `bin/magento app:config:status` exits with `2` when an import is needed.

## Build and deploy

Build once, then deploy the result. The build needs the code, `composer.lock` and `app/etc/config.php` but no
database, so it can run on a CI server or in a new directory on the production server. Never build in the directory
that serves the live store.

### Build

```bash
composer install --no-dev --optimize-autoloader --no-interaction
bin/magento setup:di:compile
bin/magento setup:static-content:deploy -f --jobs=4 en_US de_DE
```

- `--no-dev` leaves out development packages such as PHPUnit and the coding standard.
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
before the switch, so the new code never runs against an old database:

```bash
#!/usr/bin/env bash
set -euo pipefail

RELEASE=/var/www/shop/releases/20261128-1200
CURRENT=/var/www/shop/current

switch_release() {
    ln -sfn "$RELEASE" "$CURRENT.next"
    mv -T "$CURRENT.next" "$CURRENT"
}

cd "$RELEASE"
status=0
bin/magento setup:db:status || status=$?

if [ "$status" -eq 2 ]; then
    bin/magento maintenance:enable
    bin/magento setup:upgrade --keep-generated
    switch_release
    bin/magento maintenance:disable
elif [ "$status" -eq 0 ]; then
    bin/magento app:config:import
    switch_release
else
    exit "$status"
fi

bin/magento cache:flush
sudo systemctl reload php8.4-fpm
```

- `setup:db:status` exits with `0` when the database is up to date, `2` when `setup:upgrade` is needed (for example
  for new modules or new schema and data patches), and `1` on errors such as a missing installation.
- Only when an upgrade is needed, `maintenance:enable` shows visitors a 503 page (`--ip=<address>` lets you in to check
  the store), and `setup:upgrade --keep-generated` updates the schema and data and imports `config.php`.
  `--keep-generated` keeps `generated/` and `pub/static/` from the build. Without it, `setup:upgrade` empties both
  directories.
- `cache:flush` empties the cache storage and, when Varnish is the caching application, purges Varnish as well.
- Reloading PHP-FPM clears OPcache. The production PHP settings that ship with Mage-OS
  (`vendor/mage-os/magento2-base/php-fpm.ini.dist`) turn off `opcache.validate_timestamps`, so PHP-FPM runs the old
  code until it's reloaded. The deploy user needs sudo rights for this command. The service name depends on the PHP
  version and the distribution.

To roll back a release that didn't change the database, point `current` back to the previous release and run the last
two commands again.

Deployment tools automate release directories, shared paths and the symlink switch; Deployer, for example, ships a
Magento 2 recipe. Whichever tool you use, check that it runs these steps in this order and passes `--keep-generated`
to `setup:upgrade`.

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
          extensions: bcmath, ctype, curl, dom, gd, iconv, intl, mbstring, openssl, pdo_mysql, simplexml, soap, sodium, xsl, zip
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

`COMPOSER_AUTH` is a repository secret with the content of your `auth.json`; you only need it for private package
repositories, such as Hyvä's. To deploy the result of this job, upload the workspace as an artifact and unpack it into
a new release directory.
