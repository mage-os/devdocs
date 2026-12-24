---
description: The PHP versions and extensions, services, Composer and Node.js that Mage-OS 4 needs, which are optional, what isn't supported, and older releases.
keywords: Mage-OS system requirements, PHP 8.3, PHP 8.4, PHP 8.5, PHP extensions, MariaDB, MySQL, OpenSearch, Valkey, Redis, RabbitMQ, Varnish, nginx, Apache, Composer, Node.js
---

# System requirements

[TOC]

These requirements apply to Mage-OS 4.0.0 to 4.2.0. All three releases are based on Magento Open Source 2.4.9 and
require the same PHP versions and extensions. To install the software on a server, see
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration). To connect the optional services,
see [Deploying to production](/docs/{{version}}/production-deployment).

## Overview

| Component | Needed | Versions |
|-----------|--------|----------|
| PHP | Required | 8.3, 8.4 or 8.5 |
| Composer | Required | 2.2 or later |
| MariaDB or MySQL | Required | See [Services](#content-services) |
| OpenSearch | Required | 3 |
| nginx or Apache 2.4 | Required | See [Web server](#content-web-server) |
| Valkey or Redis | Optional, recommended for the cache and sessions | See [Services](#content-services) |
| Varnish | Optional, recommended as full page cache | See [Services](#content-services) |
| RabbitMQ | Optional; without it, message queues use the database | See [Services](#content-services) |
| Node.js | Only to build frontend assets | See [Node.js](#content-nodejs) |

## PHP

Mage-OS 4 requires PHP `~8.3.0||~8.4.0||~8.5.0`. Both `mage-os/framework` and `mage-os/product-community-edition`
declare this constraint, so Composer refuses to install Mage-OS 4 on any other PHP version. Use the same PHP version
for PHP-FPM and the command line.

### Required extensions

Mage-OS 4 needs these PHP extensions: `bcmath`, `ctype`, `curl`, `dom`, `fileinfo`, `gd`, `hash`, `iconv`, `intl`,
`mbstring`, `openssl`, `pdo_mysql`, `simplexml`, `soap`, `sockets`, `sodium`, `xsl`, `zip` and `zlib`. Most of them
are required by `mage-os/product-community-edition`; `fileinfo`, `sockets` and `zlib` are required by bundled
libraries. Composer also checks `date`, `filter`, `json`, `libxml`, `pcre`, `reflection` and `tokenizer`, which
standard PHP builds include.

In an installed project, check that nothing is missing:

```bash
composer check-platform-reqs --no-dev
```

Every line must say `success`. For `ctype` and `mbstring`, Composer also accepts the Symfony polyfills ("success
provided by symfony/polyfill-mbstring"), but the installation (`setup:install`, which the `bin/magento install` wizard
runs) checks the extensions PHP has loaded and stops when one of them is missing, so install both as real extensions.

Optional extensions: `opcache`, which every production server should run; `imagick`, which `mage-os/framework`
suggests as an alternative image adapter to `gd`; and `redis` and `igbinary`, described in
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration).

### PHP settings

Mage-OS ships the settings it expects in `vendor/mage-os/magento2-base/php-fpm.ini.dist` for PHP-FPM and
`vendor/mage-os/magento2-base/php-cli.ini.dist` for the command line. The most important ones:

| Setting | PHP-FPM | CLI | Why |
|---------|---------|-----|-----|
| `memory_limit` | `756M` | `2G` | The CLI compiles code, deploys static content and runs indexers and cron. |
| `max_execution_time` | `600` | PHP default (no limit) | A fallback for runaway requests. `nginx.conf.sample`, `pub/.htaccess` and `pub/.user.ini` raise it to `18000` for long Admin imports. |
| `max_input_vars` | `10000` | - | Admin forms such as **Stores > Configuration** post more than 1,000 fields. |
| `realpath_cache_size`, `realpath_cache_ttl` | `10M`, `7200` | `10M`, `7200` | Mage-OS resolves thousands of file paths per request. |
| `opcache.memory_consumption` | `512` | - | Room for the compiled scripts, generated code included. |
| `opcache.max_accelerated_files` | `130987` | - | Mage-OS and its dependencies have more than 40,000 PHP files. |
| `opcache.save_comments` | `1` | - | The web APIs read parameter and return types from docblocks. |
| `opcache.validate_timestamps` | `0` | - | PHP doesn't check files for changes; reload PHP-FPM after each deployment. |

The PHP-FPM file also sets limits for uploads and turns off error output and `expose_php`. Copy both files into PHP's
configuration as described in [Server setup and configuration](/docs/{{version}}/server-setup-and-configuration).
With `opcache.validate_timestamps=0`, edits to PHP files don't take effect until PHP-FPM is reloaded, so use it on
production servers only.

## Services

Two sources in the Mage-OS repositories name the service versions that Mage-OS 4 is tested with, and they don't agree
on four services. Until [mage-os/mageos-magento2#438](https://github.com/mage-os/mageos-magento2/issues/438) settles
which list is authoritative, both are given here:

| Service | Needed | `supported-services.json` | CI matrix |
|---------|--------|---------------------------|-----------|
| Database | Required | MariaDB 11.8 | MariaDB 11.4 |
| Search engine | Required | OpenSearch 3.4 | OpenSearch 3 |
| Cache | Optional | Redis 7.4 | Valkey 8 |
| Message queue | Optional | RabbitMQ 4.2 | RabbitMQ 4.1 |
| Full page cache | Optional | Varnish 8.0 | Varnish 7.7 |

- **`supported-services.json`** is in the root of
  [mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2/blob/4.1.0/supported-services.json) and in every
  installation as `vendor/mage-os/magento2-base/supported-services.json`. The Mage-OS integration tests run against
  these versions. The file is the same in 4.0.0, 4.1.0 and 4.2.0.
- **The CI matrix** is the `supported-version` action in
  [mage-os/github-actions](https://github.com/mage-os/github-actions/tree/main/supported-version), which extension
  pipelines use to install and test each Mage-OS release.

The [system requirements on mage-os.org](https://mage-os.org/get-started/system-requirements) list minimum and
recommended versions that differ from both lists; #438 covers that page as well.

### Database

MariaDB or MySQL is required. Neither list above names a MySQL version for Mage-OS 4. Mage-OS checks the server version
when it applies the database schema, during `setup:install` and `setup:upgrade`, and accepts MySQL 5.7 and 8.0 to 8.4,
and MariaDB 10.2 and later, including 11.x and 12.x. Any other server stops the command with "Current version of RDBMS
is not supported". Passing this check doesn't mean that a version is tested or still maintained (MySQL 5.7, for
example, reached its end of life in 2023), so use a version from the table above. MySQL 8.4 turns binary logging on by
default, which needs one more setting before the installation; see
[Binary logging](/docs/{{version}}/server-setup-and-configuration#content-binary-logging).

### Search engine

OpenSearch is required and is the default engine (`--search-engine=opensearch`). Elasticsearch 8 still works as
`elasticsearch8` and is labelled "Elasticsearch 8 (Deprecated)" in the Admin. See [Search](/docs/{{version}}/search).

### Cache, full page cache and message queues

Valkey or Redis, Varnish and RabbitMQ are optional. Without them, Mage-OS keeps the cache and the full page cache in
`var/cache/` and `var/page_cache/`, sessions in `var/session/`, and message queues in the database. In production,
use Valkey or Redis for the cache and sessions, and Varnish as the full page cache.

`--cache-backend` and `--page-cache` accept `valkey` and `redis`. For sessions in Valkey, use the `redis` session
handler, or `valkey` from Mage-OS 4.2.0: in 4.0.0 and 4.1.0, `--session-save=valkey` stores sessions in files
([mage-os/mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)). Generating the Varnish
configuration has a known issue,
[mage-os/mageos-magento2#439](https://github.com/mage-os/mageos-magento2/issues/439). Both are covered on
[Deploying to production](/docs/{{version}}/production-deployment).

## Web server

Mage-OS runs behind nginx or Apache 2.4 with PHP-FPM, with the document root set to the project's `pub/` directory.
It ships `nginx.conf.sample` for nginx and `.htaccess` files for Apache. Neither list above names an Apache version,
and `supported-services.json` names no web server; the CI matrix uses nginx 1.28. Terminate HTTPS in the web server
or in front of Varnish.

## Composer

Composer 2.2 or later is required: the packages Mage-OS installs require `composer-runtime-api ^2.2`. Use the latest
Composer 2 release. Mage-OS packages come from `https://repo.mage-os.org/`, as described in the
[installation guide](/docs/{{version}}/installation-guide).

## Node.js

Mage-OS doesn't need Node.js to run. You need it only to build frontend assets:

- **Hyvä themes** build their CSS with Tailwind CSS. The current Hyvä default theme requires Node.js 22 or newer; see
  [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started). Build the CSS on a development or build
  machine, not on the production server.
- **Luma themes** don't need Node.js on any server: `bin/magento setup:static-content:deploy` compiles their LESS files
  with PHP. Grunt, set up from `package.json.sample` and `Gruntfile.js.sample`, is an optional development tool for
  compiling LESS and running the JavaScript tests. Mage-OS names no Node.js version for it. See
  [Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less) and
  [JavaScript testing](/docs/{{version}}/javascript-testing).

## Not supported

- **PHP 8.2 and older.** Mage-OS 2.3.0 was the last release that installs on PHP 8.2.
- **Elasticsearch 7.** `--search-engine` accepts only `opensearch` and `elasticsearch8`. The `bin/magento install`
  wizard of 4.0.0 to 4.2.0 still offers Elasticsearch 7
  ([mage-os/mageos-magento2#437](https://github.com/mage-os/mageos-magento2/issues/437)); choose OpenSearch. The
  [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/453) is unreleased.
- **MySQL as search engine.** Mage-OS has no MySQL search engine. See
  [Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers).
- **Composer 1.**

## Older releases

Only the latest Mage-OS release receives fixes; see [Versions and updates](/docs/{{version}}/versions-and-updates).
For an upgrade from an older release, this table shows what each release was based on and what it ran on. The
Magento Open Source version is the `magento_version` that the release's `mage-os/product-community-edition` package
declares, and the PHP versions come from its PHP constraint. The services are those of the CI matrix.

To reproduce a CI failure on Mage-OS 3.0.0 to 3.6.0, check which version of the
[Mage-OS GitHub Action](/docs/{{version}}/check-an-extension-with-github-actions#content-choose-the-versions)
your workflow uses. The action selects PHP 8.5 from `v2.1.3` and on `main`, and PHP 8.4 at `v2.1.2` and earlier.

<details>
<summary>Mage-OS 1.0.0 to 3.6.0</summary>

| Mage-OS | Magento Open Source | PHP | Database and search engine in the CI matrix |
|---------|---------------------|-----|---------------------------------------------|
| 3.0.0 to 3.6.0 | 2.4.9 | 8.3, 8.4, 8.5 | MariaDB 11.4, OpenSearch 3 |
| 2.3.0 | 2.4.8-p5 | 8.2, 8.3, 8.4 | MySQL 8.4, OpenSearch 2.19 |
| 2.2.0 to 2.2.2 | 2.4.8-p4 | 8.2, 8.3, 8.4 | MySQL 8.4, OpenSearch 2.19 |
| 2.0.0, 2.1.0 | 2.4.8-p3 | 8.2, 8.3, 8.4 | MySQL 8.4, OpenSearch 2.19 |
| 1.3.0, 1.3.1 | 2.4.8-p2 | 8.2, 8.3, 8.4 | MySQL 8.4, OpenSearch 2.19 |
| 1.2.0 | 2.4.8-p1 | 8.2, 8.3, 8.4 | MySQL 8.4, OpenSearch 2.19 |
| 1.1.0, 1.1.1 | 2.4.8 | 8.2, 8.3, 8.4 | MySQL 8.4, OpenSearch 2.19 |
| 1.0.6 | 2.4.7-p4 | 8.1, 8.2, 8.3 | MariaDB 10.6, Elasticsearch 8.11 |
| 1.0.5 | 2.4.7-p3 | 8.1, 8.2, 8.3 | MariaDB 10.6, Elasticsearch 8.11 |
| 1.0.4 | 2.4.7-p2 | 8.1, 8.2, 8.3 | MariaDB 10.6, Elasticsearch 8.11 |
| 1.0.2, 1.0.3 | 2.4.7-p1 | 8.1, 8.2, 8.3 | MariaDB 10.6, Elasticsearch 8.11 |
| 1.0.1 | 2.4.6-p3 | 8.1, 8.2 | MySQL 8.0, Elasticsearch 8.5 |
| 1.0.0 | 2.4.6-p2 | 8.1, 8.2 | MySQL 8.0, Elasticsearch 8.5 |

</details>

## Frequently asked questions

### Can I run Mage-OS 4 on PHP 8.2?

No. Mage-OS 4 requires PHP 8.3, 8.4 or 8.5, and Composer refuses to install it on PHP 8.2. The last release for PHP 8.2
is Mage-OS 2.3.0, which no longer receives fixes, so upgrade PHP before you upgrade Mage-OS.

### Which MariaDB version should I use with Mage-OS 4, 11.4 or 11.8?

Both pass the version check Mage-OS runs during `setup:install` and `setup:upgrade`. The Mage-OS integration tests run
on MariaDB 11.8 (`supported-services.json`), and the CI matrix that extension pipelines use has 11.4. Which one the
project lists as supported is open in
[mage-os/mageos-magento2#438](https://github.com/mage-os/mageos-magento2/issues/438).

### Do I need Redis or Valkey?

Not to run Mage-OS: without them, the cache and sessions are stored in files under `var/`. In production, use one of
them for the cache, the page cache and sessions. Mage-OS 4 accepts both as cache backends; for sessions in Valkey, use
the `redis` session handler.

### Does Mage-OS 4 still work with Elasticsearch?

Elasticsearch 8 does, as the deprecated `elasticsearch8` engine. Elasticsearch 7 doesn't, and there is no MySQL search
engine. OpenSearch is the default and the engine both test matrices use.

### Do I need Node.js on the production server?

No. Luma themes are compiled by `bin/magento setup:static-content:deploy` in PHP. Hyvä themes need Node.js to build
their CSS, which you do on a development or build machine before you deploy.
