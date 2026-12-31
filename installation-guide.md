---
description: Install Mage-OS 4 with Composer and the bin/magento install wizard, or setup:install in scripts, then set up cron, 2FA and a local Warden store.
keywords: Mage-OS installation, install Mage-OS, composer create-project, repo.mage-os.org, setup:install, bin/magento install, OpenSearch, Valkey, Redis, cron, two-factor authentication, Warden, sample data
---

# Installation guide

[TOC]

This page installs Mage-OS 4 on a server or a development machine: create a database, create the project with
Composer, install it, then set up file permissions and cron, check the result and sign in to the Admin. The last
sections set up the same store locally with [Warden](https://warden.dev/). The commands were run on Mage-OS 4.0.0 and
4.1.0, and the Composer and configuration steps again on 4.2.0.

To move an existing Magento Open Source project to Mage-OS instead, see
[Migrate from Magento Open Source](/docs/{{version}}/migrate-magento-open-source-to-mage-os).

## Before you start

- Check the [system requirements](/docs/{{version}}/system-requirements) of the release you install.
- Install PHP with its extensions, Composer, MariaDB or MySQL, OpenSearch and a web server as described in
  [Server setup and configuration](/docs/{{version}}/server-setup-and-configuration). Valkey or Redis is optional but
  recommended for the cache and the sessions; RabbitMQ is optional.
- Use one system user for everything: it owns the files, runs Composer, `bin/magento` and cron, and is the user of the
  PHP-FPM pool. Never run these commands as root.

The examples install into `/var/www/shop` with services on the same host. Replace the passwords, host names and
`shop.example.com` with your own values.

## Create the database

Create an empty database and a user that may change it. With MariaDB, as root:

```bash
sudo mariadb <<'SQL'
CREATE DATABASE mageos;
CREATE USER 'mageos'@'localhost' IDENTIFIED BY 'CHANGE_ME';
GRANT ALL PRIVILEGES ON mageos.* TO 'mageos'@'localhost';
SQL
```

With MySQL, run `sudo mysql` instead. If PHP runs on another host or in another container, replace `localhost` with
that host's address, or with `%` to allow any host. On MySQL 8.4, and on any server with binary logging on, the
installation fails with `ERROR 1419` when it creates the indexer triggers, unless you allow them first; see
[Binary logging](/docs/{{version}}/server-setup-and-configuration#content-binary-logging).

## Create the project

Create the project from the Mage-OS package repository, which needs no access keys:

```bash
composer create-project --repository-url=https://repo.mage-os.org/ mage-os/project-community-edition /var/www/shop
cd /var/www/shop
```

Composer installs the latest release and prints it in the second line, for example
`Installing mage-os/project-community-edition (4.2.0)`. To install a specific release, add it to the package name:
`mage-os/project-community-edition=4.0.0`. With Composer 2.9 and later, releases before 4.2.0 need the `predis/predis`
advisories ignored, as described in
[Versions and updates](/docs/{{version}}/versions-and-updates#content-before-you-upgrade). The target directory must
be empty or not exist yet. If the command fails, see
[composer create-project fails](/docs/{{version}}/troubleshooting-common-installation-issues#content-composer-create-project-fails).

### Extensions from the Magento Marketplace

Mage-OS packages come from `repo.mage-os.org`. To install extensions you bought on the Magento Marketplace, add
`repo.magento.com` for those vendors only, and store your Marketplace access keys in `auth.json`:

```bash
composer config repositories.magento-marketplace '{"type": "composer", "url": "https://repo.magento.com/", "only": ["vendorname/*"]}'
composer config --auth http-basic.repo.magento.com PUBLIC_KEY PRIVATE_KEY
```

Replace `vendorname` with the vendor of the extension, and list one entry per vendor. With `only`, Composer takes
nothing but these packages from `repo.magento.com`, so the Magento packages that Mage-OS replaces can't come from
there. Keep `auth.json` out of version control.

## Install Mage-OS

Install Mage-OS with `bin/magento install`, the interactive installer of Mage-OS. It asks the questions one by one,
detects local services, runs `setup:install` for you, and then sets up cron, the deploy mode, the theme and the
indexers.

The wizard has no command-line options and needs a terminal. For scripts, CI pipelines, container builds and AI agents,
call `bin/magento setup:install` directly: it takes every setting as an option and asks nothing. See
[Install with setup:install](#content-install-with-setupinstall).

### Install with the wizard

```bash
bin/magento install
```

Run it in a terminal, for example in `warden shell`. Without a terminal, as in a script or with `warden env exec -T`, it
takes the default answers, fails to connect to a database on `localhost`, and keeps asking again
([#493](https://github.com/mage-os/mageos-magento2/issues/493)). On `main`, it exits with "The interactive installer
requires an interactive terminal." instead ([#621](https://github.com/mage-os/mageos-magento2/pull/621), unreleased).
The wizard shows its progress as "[Step 3/21] Database Configuration" and asks for:

1. **Environment**: development or production. Development sets developer mode and offers to turn off 2FA at the end.
2. **Database**: host, name, user, password and table prefix. If it can't connect, it tries to create the database.
3. **Admin account**: name, email, user name and password.
4. **Store**: store URL, language, time zone, currency and URL rewrites.
5. **Admin path**: the Admin URL path. It warns if you keep `admin`.
6. **Search engine**: it looks for OpenSearch or Elasticsearch on port 9200 of `localhost`, `127.0.0.1`,
   `opensearch` and `elasticsearch` and offers what it finds, then asks for an index prefix and HTTP authentication.
7. **Redis**: if it finds Redis on port 6379 of `localhost`, `127.0.0.1` or `redis`, it offers Redis for the sessions,
   the cache and the page cache (databases 0, 1 and 2). There is no Valkey option; use `setup:install` for Valkey.
8. **RabbitMQ**: it looks on port 5672 of `localhost`, `127.0.0.1` and `rabbitmq` and offers the `guest` account, or
   asks for host, port, user, password and virtual host.
9. **Logging**, **sample data** and **theme**: Hyvä, which asks for your Hyvä credentials, or Luma.

After a summary, it checks that it can write to the project, installs the theme with Composer, asks once more, and
runs `setup:install`. Then it connects Redis and RabbitMQ, offers to install the cron jobs and to configure SMTP, sets
the deploy mode, applies the theme, switches the indexers to "Update by Schedule" and, in development, extends the
Admin session to 7 days. At the end, it prints the storefront and Admin URLs.

> **Warning**
> The wizard runs `setup:install` with `--cleanup-database`: it drops all tables in the database you enter.

If you cancel or the installation fails, the wizard saves your answers without the passwords in
`var/.mageos-install-config.json`. The next `bin/magento install` offers to resume. Add `-vvv` to see the
`setup:install` command it runs.

Known issues of the wizard in Mage-OS 4.0.0 to 4.2.0:

- **Hyvä** ([mage-os/mageos-magento2#436](https://github.com/mage-os/mageos-magento2/issues/436)): the wizard writes the
  Hyvä project key as the Composer user name in `auth.json`, so `composer require hyva-themes/magento2-default-theme`
  fails with "Authentication Error". The wizard then asks "Hyva installation failed. Continue without Hyva theme?" and
  installs with Luma. Install Hyvä afterwards with the
  [Composer instructions from Hyvä](https://docs.hyva.io/hyva-themes/getting-started/index.html#installing-hyva-theme-with-composer):
  their `composer config` commands replace the entries the wizard wrote. The
  [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/452) is unreleased.
- **Search engine and 2FA** ([mage-os/mageos-magento2#437](https://github.com/mage-os/mageos-magento2/issues/437)):
  if it finds no search engine, the wizard offers Elasticsearch 7, which `setup:install` rejects; choose OpenSearch.
  Its step that turns off 2FA prints "Could not disable 2FA automatically" and suggests a command that fails as well.
  2FA stays on; turn it off as shown in "Turn off 2FA on a development machine" below. The
  [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/453) is unreleased.
- **Theme message** ([mage-os/mageos-magento2#494](https://github.com/mage-os/mageos-magento2/issues/494)): when the
  theme installation fails, the last screen still says "Hyva theme has been installed". Check the theme under **Content
  > Design > Configuration**. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/811), which says that
  the theme was not installed and the store uses Luma, is unreleased.
- **Document root** ([mage-os/mageos-magento2#495](https://github.com/mage-os/mageos-magento2/issues/495)): the wizard
  always reports the project root as the document root, also when the web server serves `pub/`.
- **`env.php` backup** ([mage-os/mageos-magento2#496](https://github.com/mage-os/mageos-magento2/issues/496)): the
  backup of an existing `env.php` holds the same credentials and isn't in `.gitignore.sample`. Delete it or move it out
  of the project.

### Install with setup:install

`setup:install` installs without questions, so it works in scripts and without a terminal. Use it as well when you need
Valkey, which the wizard doesn't offer. This command connects the database, OpenSearch and Valkey, and creates the
first Admin user. It stores the cache in
Valkey database 0, the page cache in database 1 and the sessions in database 2:

```bash
bin/magento setup:install \
    --db-host=localhost \
    --db-name=mageos \
    --db-user=mageos \
    --db-password=CHANGE_ME \
    --search-engine=opensearch \
    --opensearch-host=localhost \
    --opensearch-port=9200 \
    --opensearch-index-prefix=shop \
    --cache-backend=valkey \
    --cache-backend-valkey-server=127.0.0.1 \
    --cache-backend-valkey-port=6379 \
    --cache-backend-valkey-db=0 \
    --page-cache=valkey \
    --page-cache-valkey-server=127.0.0.1 \
    --page-cache-valkey-port=6379 \
    --page-cache-valkey-db=1 \
    --session-save=redis \
    --session-save-redis-host=127.0.0.1 \
    --session-save-redis-port=6379 \
    --session-save-redis-db=2 \
    --backend-frontname=shopadmin \
    --admin-firstname=Store \
    --admin-lastname=Owner \
    --admin-email=owner@example.com \
    --admin-user=owner \
    --admin-password='CHANGE_ME_TOO'
```

It ends with:

```text
[SUCCESS]: Magento installation complete.
[SUCCESS]: Magento Admin URI: /shopadmin
```

What the options do:

| Options | Purpose |
|---------|---------|
| `--db-*` | The database and user you created. |
| `--search-engine`, `--opensearch-*` | The OpenSearch connection. The installation stops if OpenSearch can't be reached. Add `--opensearch-enable-auth=1`, `--opensearch-username` and `--opensearch-password` if OpenSearch requires a login. Use a different `--opensearch-index-prefix` for each store that shares an OpenSearch server. |
| `--cache-backend`, `--page-cache` | `valkey` or `redis`, with the matching `--cache-backend-valkey-*` and `--page-cache-valkey-*` (or `-redis-*`) options. Leave them out to keep the cache in files. |
| `--session-save=redis` | Sessions in Valkey or Redis. Leave it out to store sessions in files. |
| `--backend-frontname` | The Admin path. Without it, `setup:install` generates a random one. |
| `--admin-*` | The first Admin user. Without these options, no Admin user is created; add one later with `bin/magento admin:user:create`. |

> **Note**
> From Mage-OS 4.2.0, `--session-save=valkey` with the `--session-save-valkey-*` options stores sessions in Valkey as
> well. Mage-OS 4.0.0 and 4.1.0 ignore these options and store sessions in PHP's file storage instead
> ([mage-os/mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)); use `--session-save=redis`
> with the Valkey host there, as above.

For a Redis server, use `--cache-backend=redis` with `--cache-backend-redis-server`, `--cache-backend-redis-port` and
`--cache-backend-redis-db`, and `--page-cache=redis` with the matching `--page-cache-redis-*` options. To use RabbitMQ
for the message queues, add `--amqp-host`, `--amqp-port`, `--amqp-user`, `--amqp-password` and, if you don't use the
default virtual host `/`, `--amqp-virtualhost`. Run `bin/magento setup:install --help` for all options.
[Deploying to production](/docs/{{version}}/production-deployment) shows how to change these connections later and
how to add Varnish.

If `app/etc/env.php` from an earlier installation is still in the project, every `bin/magento` command fails on the
new, empty database ([mage-os/mageos-magento2#446](https://github.com/mage-os/mageos-magento2/issues/446)). Move the
file out of the project before you install;
[Troubleshooting](/docs/{{version}}/troubleshooting-common-installation-issues) shows how.

### Set the store URL and locale

`setup:install --help` marks `--base-url`, `--base-url-secure`, `--use-secure`, `--use-secure-admin`,
`--use-rewrites`, `--language`, `--currency` and `--timezone` as deprecated. Set these values with
`bin/magento config:set` after the installation instead. Until the base URL is set, the storefront redirects to
`http://localhost/`.

```bash
bin/magento config:set web/unsecure/base_url https://shop.example.com/
bin/magento config:set web/secure/base_url https://shop.example.com/
bin/magento config:set web/seo/use_rewrites 1
bin/magento config:set general/locale/code en_US
bin/magento config:set general/locale/timezone Europe/Berlin
bin/magento config:set currency/options/base EUR
bin/magento config:set currency/options/default EUR
bin/magento config:set currency/options/allow EUR
bin/magento cache:flush
```

Mage-OS uses HTTPS for the storefront and the Admin by default. `web/seo/use_rewrites` removes `index.php` from the
URLs; the web server must then use the rewrite rules from `nginx.conf.sample` or `.htaccess`. Without the locale
settings, the store uses `en_US`, `America/Los_Angeles` and US dollars.

## Set file ownership and permissions

Composer and `setup:install` create the files as the user who ran them. Mage-OS creates new directories with mode 775
and files with mode 664. Keep this user as the owner, and remove the access of other users to `app/etc/env.php`, which
holds the database password and the encryption key:

```bash
chmod o-rwx app/etc/env.php
```

Point the web server's document root to `pub/`. [Server setup](/docs/{{version}}/server-setup-and-configuration)
shows the nginx and Apache configuration and the permissions for a web server that runs as a different user. Fix
"Permission denied" errors with [Troubleshooting](/docs/{{version}}/troubleshooting-common-installation-issues), not
with `chmod 777`.

## Set up cron

Mage-OS needs cron for indexing, emails, cache cleaning and message queues. As the file owner, run:

```bash
bin/magento cron:install
crontab -l
```

`crontab -l` shows the entry `cron:install` added:

```text
#~ MAGENTO START 1512c70a3359c2b49c9c362581c8aa331316a139d601e99a9a18c78d62867d0d
* * * * * /usr/bin/php /var/www/shop/bin/magento cron:run >> /var/www/shop/var/log/magento.cron.log 2>&1
#~ MAGENTO END 1512c70a3359c2b49c9c362581c8aa331316a139d601e99a9a18c78d62867d0d
```

The hash is the SHA-256 of the installation path. [Cron jobs](/docs/{{version}}/cron-jobs) explains how to check
the jobs and how to run cron by hand.

## Check the installation

```bash
bin/magento --version
bin/magento setup:db:status
bin/magento info:adminuri
```

The output shows the Mage-OS release and the Magento release it's based on, that the database is up to date, and the
Admin path:

```text
Mage-OS CLI 4.2.0 (based on Magento 2.4.9)
...
All modules are up to date.

Admin URI: /shopadmin
```

Open the storefront, `https://shop.example.com/`, and the Admin, `https://shop.example.com/shopadmin`. A new store runs
in default mode; `bin/magento deploy:mode:show` prints the mode.
[Inspect a project before you change it](/docs/{{version}}/inspect-a-project) lists the commands that show the rest of
the setup, such as the theme, the services and the indexer modes.

## Sign in to the Admin

Two-factor authentication (2FA) is on. At the first sign-in, the Admin shows "You need to configure Two-Factor
Authorization in order to proceed to your store's admin area" and emails the Admin user a link with the subject
"2FA configuration required for Main Website Store". The link opens a page where you choose the providers: Google
Authenticator, U2F (YubiKey and others) or Passkey. From then on, every sign-in asks for the second factor. With
Warden, the email arrives in Mailpit at `https://webmail.warden.test/`.

Without working email, set the authenticator secret on the command line. Use a random Base32 secret and add it to
your authenticator app as a time-based key:

```bash
SECRET=$(python3 -c 'import base64, os; print(base64.b32encode(os.urandom(20)).decode())')
bin/magento config:set twofactorauth/general/force_providers google
bin/magento security:tfa:google:set-secret owner "$SECRET"
echo "$SECRET"
```

The next sign-in asks for the code from the app.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, don't add `--lock-env` or `--lock-config` to the first `config:set`: it writes an array
> to `app/etc/env.php` or `app/etc/config.php` and breaks `bin/magento` and the Admin
> ([mage-os/mageos-magento2#441](https://github.com/mage-os/mageos-magento2/issues/441)). Mage-OS 4.2.0 writes the
> list as a comma-separated string.

### Turn off 2FA on a development machine

On a local installation, you can turn 2FA off. `MageOS_PasskeyAuth` depends on `Magento_TwoFactorAuth`, so disable
both in one command:

```bash
bin/magento module:disable MageOS_PasskeyAuth Magento_TwoFactorAuth
```

On its own, `module:disable Magento_TwoFactorAuth` fails with "Cannot disable Magento_TwoFactorAuth because modules
depend on it". For development, also switch to developer mode with `bin/magento deploy:mode:set developer`.

> **Warning**
> Never turn off 2FA on a store that can be reached from the internet.

## Install sample data

The Luma sample data (products, categories, CMS pages and customers) comes from `repo.mage-os.org` as well. Install it
on a development store:

```bash
bin/magento sampledata:deploy
bin/magento setup:upgrade
```

`sampledata:deploy` adds the `mage-os/module-*-sample-data` packages and `mage-os/sample-data-media` to
`composer.json` and installs them; `setup:upgrade` imports the data. The sample data is made for Luma.

## Set up a local store with Warden

[Warden](https://docs.warden.dev/) runs Mage-OS in Docker containers on Linux and macOS, with MariaDB, OpenSearch,
Valkey or Redis, RabbitMQ, Varnish and a trusted HTTPS certificate.
[Install Warden](https://docs.warden.dev/installing.html) and start its global services with `warden svc up`. The
commands below use `warden env exec -T php-fpm`, so they also work in scripts and for AI agents; `warden shell` opens
an interactive shell in the same container.

Create the environment in an empty project directory:

```bash
mkdir -p ~/Projects/shop && cd ~/Projects/shop
warden env-init shop magento2
```

`warden env-init` writes a `.env` file. Its defaults match the requirements of Mage-OS 4.0.0 to 4.2.0:
`PHP_VERSION=8.4`, `MYSQL_DISTRIBUTION=mariadb` with `MYSQL_DISTRIBUTION_VERSION=11.4`, `OPENSEARCH_VERSION=3.3`,
`RABBITMQ_VERSION=4.1` and `VARNISH_VERSION=7.7`. To use Valkey instead of Redis, change these lines in `.env`:

```text
WARDEN_REDIS=0
WARDEN_VALKEY=1
VALKEY_VERSION=8.1
```

Create the certificate and start the environment:

```bash
warden sign-certificate shop.test
warden env up
```

Composer only creates a project in an empty directory, and the project directory already contains `.env`. Create the
project in a temporary directory inside the container and copy it into place:

```bash
warden env exec -T php-fpm composer create-project --repository-url=https://repo.mage-os.org/ mage-os/project-community-edition /tmp/mageos
warden env exec -T php-fpm rsync -a /tmp/mageos/ /var/www/html/
warden env exec -T php-fpm rm -rf /tmp/mageos
```

To install with the wizard, open `warden shell` and run `bin/magento install`. Enter `db` as the database host and
`magento` as the database name, user and password; the wizard finds OpenSearch, Redis and RabbitMQ under their Warden
service names. It doesn't find Valkey, which Warden runs as the service `valkey`, and has no Valkey option.

For Valkey, and in scripts or AI agents, install with `setup:install` and the Warden service names as hosts. The
database `magento` and the user `magento` with the password `magento` already exist:

```bash
warden env exec -T php-fpm bin/magento setup:install \
    --db-host=db \
    --db-name=magento \
    --db-user=magento \
    --db-password=magento \
    --search-engine=opensearch \
    --opensearch-host=opensearch \
    --opensearch-port=9200 \
    --opensearch-index-prefix=magento2 \
    --cache-backend=valkey \
    --cache-backend-valkey-server=valkey \
    --cache-backend-valkey-port=6379 \
    --cache-backend-valkey-db=0 \
    --page-cache=valkey \
    --page-cache-valkey-server=valkey \
    --page-cache-valkey-port=6379 \
    --page-cache-valkey-db=1 \
    --session-save=redis \
    --session-save-redis-host=valkey \
    --session-save-redis-port=6379 \
    --session-save-redis-db=2 \
    --amqp-host=rabbitmq \
    --amqp-port=5672 \
    --amqp-user=guest \
    --amqp-password=guest \
    --http-cache-hosts=varnish:80 \
    --backend-frontname=shopadmin
```

This command has no `--admin-*` options. Create the Admin user afterwards; the same command adds more users later:

```bash
warden env exec -T php-fpm bin/magento admin:user:create \
    --admin-user=localadmin \
    --admin-password='CHANGE_ME_TOO' \
    --admin-email=admin@example.com \
    --admin-firstname=Local \
    --admin-lastname=Admin
```

With Redis instead of Valkey, use `redis` as the host and the `--cache-backend=redis` options described in "Install
with setup:install" above.

Set the store URL, use Varnish as the full page cache, and prepare the store for development. Several commands run
in one container call with `bash -c`:

```bash
warden env exec -T php-fpm bash -c '
bin/magento config:set web/unsecure/base_url https://app.shop.test/
bin/magento config:set web/secure/base_url https://app.shop.test/
bin/magento config:set web/seo/use_rewrites 1
bin/magento config:set system/full_page_cache/caching_application 2
bin/magento deploy:mode:set developer
bin/magento module:disable MageOS_PasskeyAuth Magento_TwoFactorAuth
bin/magento cache:flush
'
```

The store is at `https://app.shop.test/`, the Admin at `https://app.shop.test/shopadmin`. Warden runs cron in the
`php-fpm` container, so `warden env exec -T php-fpm bin/magento cron:install` sets up cron as described above. For the
database, use `warden db connect -e "SELECT ..."`; for Xdebug, Warden starts a separate `php-debug` container.

## Known issues

These bugs affect the installation in Mage-OS 4.0.0 to 4.2.0. The list of all known issues is on
[Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers).

| Issue | What happens | Workaround |
|-------|--------------|------------|
| [#436](https://github.com/mage-os/mageos-magento2/issues/436) | The wizard's Hyvä step writes the project key as the Composer user name | Choose Luma and install Hyvä afterwards. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/452) is unreleased. |
| [#437](https://github.com/mage-os/mageos-magento2/issues/437) | The wizard offers Elasticsearch 7, and its step that turns off 2FA fails | Choose OpenSearch. Disable both 2FA modules yourself. The fix on `main` is unreleased. |
| [#446](https://github.com/mage-os/mageos-magento2/issues/446) | `bin/magento` fails on an empty database when an old `env.php` is present | Move `app/etc/env.php` away before `setup:install`. |
| [#493](https://github.com/mage-os/mageos-magento2/issues/493) | `bin/magento install` loops forever without a terminal | Run it in a terminal. Use `setup:install` in scripts. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/621), which exits with an error, is unreleased. |
| [#494](https://github.com/mage-os/mageos-magento2/issues/494) | The wizard says the theme was installed when its installation failed | Check the theme under **Content > Design > Configuration**. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/811) is unreleased. |
| [#496](https://github.com/mage-os/mageos-magento2/issues/496) | The wizard's `env.php` backup isn't in `.gitignore.sample` | Add `/app/etc/env.php.backup.*` to `.gitignore`. |

## Related pages

- [Basic configuration](/docs/{{version}}/basic-configuration): `env.php`, `config.php`, `config:set` and which value
  wins.
- [Deploying to production](/docs/{{version}}/production-deployment): Varnish, RabbitMQ, production mode and the
  deploy sequence.
- [Troubleshooting installation issues](/docs/{{version}}/troubleshooting-common-installation-issues):
  OpenSearch, permissions, memory and missing PHP extensions.
- [Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development): your first
  module.

## Frequently asked questions

### Should I install with bin/magento install or setup:install?

Use `bin/magento install` when you install in a terminal: it asks for each setting, finds local services, and also sets
up cron, the deploy mode, the theme and the indexers. Use `bin/magento setup:install` in scripts, CI pipelines and
container builds, and for Valkey: the wizard has no options, needs a terminal, and doesn't offer Valkey.

### Do I need Adobe or Magento Marketplace access keys to install Mage-OS?

No. `repo.mage-os.org` serves all Mage-OS packages without keys. You need Marketplace keys only to install extensions
you bought on the Magento Marketplace, from `repo.magento.com`.

### Why does the storefront redirect to http://localhost/ after setup:install?

The base URL isn't set. The `--base-url` options of `setup:install` are deprecated, so set
`web/unsecure/base_url` and `web/secure/base_url` with `bin/magento config:set` and flush the cache.

### Can I store sessions in Valkey with --session-save=valkey?

Yes, from Mage-OS 4.2.0. In 4.0.0 and 4.1.0, the option is accepted, but sessions end up in PHP's file storage
([mage-os/mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)). On these releases, use
`--session-save=redis` with the Valkey host and port: Valkey speaks the Redis protocol.

### Does the sample data work with Mage-OS?

Yes. `bin/magento sampledata:deploy` installs the `mage-os/*-sample-data` packages from `repo.mage-os.org`, and
`bin/magento setup:upgrade` imports the products, categories and CMS pages. The sample data is made for the Luma theme.
