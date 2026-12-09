---
description: Fix the errors people hit most when installing Mage-OS 4.1, from OpenSearch and database versions to permissions, memory and admin 2FA.
keywords: Mage-OS, installation, troubleshooting, OpenSearch, database version, document root, file permissions, memory_limit, static content deploy, PHP extensions, two-factor authentication
---

# Troubleshooting installation issues

[TOC]

Each section starts with the error or symptom you see, then shows the fix. Before you start, compare your server
with [System requirements](/docs/{{version}}/system-requirements) and
[server setup](/docs/{{version}}/server-setup-and-configuration). The known issues of the `bin/magento install` wizard
are listed in the [installation guide](/docs/{{version}}/installation-guide#content-known-issues).

## OpenSearch connection fails

`bin/magento setup:install` stops at "Installing search configuration..." with:

```text
Could not validate a connection to the OpenSearch. No alive nodes found in your cluster
```

The text after the first sentence comes from the search client and depends on the problem. At this point,
`setup:install` has already created the database tables, and it leaves the store in maintenance mode. Fix the
connection, then run the same `setup:install` command again: it finishes the installation and turns maintenance mode
off. Mage-OS 4.1 needs a search engine; there is no fallback to MySQL search.

The `bin/magento install` wizard tests the connection before it installs anything. If the test fails, it shows
"Search engine connection failed" and lets you enter the values again.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the wizard offers Elasticsearch 7 when it finds no search engine, and `setup:install`
> rejects it ([mageos-magento2#437](https://github.com/mage-os/mageos-magento2/issues/437)). Choose OpenSearch.

Check these points:

- **Engine name.** Pass `--search-engine=opensearch`. `elasticsearch8` is still accepted but deprecated,
  `elasticsearch7` is rejected.
- **Host and port.** Pass `--opensearch-host` and `--opensearch-port` (defaults: `localhost` and `9200`). In Docker,
  the host is the name of the OpenSearch service, not `localhost`. Test the connection from the machine or container
  that runs PHP, with the host and port you pass to `setup:install`:

  ```bash
  curl -s http://localhost:9200
  ```

  OpenSearch answers with a JSON document that contains its version number. If `curl` prints nothing, PHP can't reach
  OpenSearch either.
- **Login and HTTPS.** If the OpenSearch security plugin is active, the server only accepts HTTPS with a login. Pass
  the scheme in the host (`--opensearch-host=https://opensearch.example.com`), plus `--opensearch-enable-auth=1`,
  `--opensearch-username` and `--opensearch-password`.

`setup:install` saves the connection in the database (`core_config_data`), not in `app/etc/env.php`. To change it on
an installed store, run `bin/magento config:set --lock-env catalog/search/opensearch_server_hostname <host>` (and
`..._port`, `..._index_prefix`), then `bin/magento indexer:reindex catalogsearch_fulltext`. `--lock-env` writes the
value to `app/etc/env.php`, where it overrides the database and can no longer be changed in the Admin.

On an installed store, `bin/magento setup:upgrade` stops with the same message while OpenSearch is unreachable, and
the storefront's search and category pages fail with "No alive nodes found in your cluster".

### Upgrading a store that uses another search engine

A store that still uses MySQL search can't be upgraded: `bin/magento setup:upgrade` stops with "Your current search
engine, 'MySQL', is not supported. You must install a supported search engine before upgrading." A store that uses an
engine Mage-OS no longer has, such as `elasticsearch7`, upgrades without an error, but then falls back to OpenSearch
and logs "elasticsearch7 search engine doesn't exist. Falling back to opensearch" in `var/log/system.log`. In both
cases, set up OpenSearch, switch the store to it, and upgrade:

```bash
bin/magento config:set catalog/search/engine opensearch
bin/magento config:set catalog/search/opensearch_server_hostname opensearch.example.com
bin/magento config:set catalog/search/opensearch_server_port 9200
bin/magento setup:upgrade
bin/magento indexer:reindex catalogsearch_fulltext
```

## Database version is not supported

```text
Current version of RDBMS is not supported. Used Version: 9.1.0. Supported versions: MySQL-8, MySQL-8.4, MySQL-5.7, ...
```

Mage-OS 4.1 checks the database version when `setup:install` or `setup:upgrade` installs or updates the database
schema. Nothing else checks it: after a database server upgrade, the storefront keeps running, and the error appears at
the next `setup:upgrade`. Mage-OS 4.1 accepts MySQL 5.7 and 8.0 to 8.4, and MariaDB 10.2 to 12.x; MySQL 9 is rejected.
Use a version Mage-OS 4.1 is tested with; [System requirements](/docs/{{version}}/system-requirements#content-services)
lists them. The accepted patterns are the
`supportedVersionPatterns` of `Magento\Framework\DB\Adapter\SqlVersionProvider` in `app/etc/di.xml`.

If the error is about the connection instead (`SQLSTATE[HY000] [2002]` or `[1045] Access denied`), check
`--db-host`, `--db-name`, `--db-user` and `--db-password`. On an installed store, they are in the `db` section of
`app/etc/env.php`.

## Storefront returns 404 or 403

The web server's document root points to the project root instead of `pub/`. Mage-OS 4.1 has no `index.php` in the
project root: the entry point is `pub/index.php`, and the browser loads static files and media from `pub/static/` and
`pub/media/`.

- **nginx:** include the `nginx.conf.sample` from the project root. It sets `root $MAGE_ROOT/pub;` and expects an
  upstream named `fastcgi_backend`:

  ```nginx
  upstream fastcgi_backend {
      server unix:/run/php/php8.4-fpm.sock;
  }

  server {
      listen 80;
      server_name shop.example.com;
      set $MAGE_ROOT /var/www/shop;
      include /var/www/shop/nginx.conf.sample;
  }
  ```

- **Apache:** set `DocumentRoot /var/www/shop/pub` and allow `.htaccess` files there (`AllowOverride All`).

## Storefront loads without CSS in production mode

In production mode, Mage-OS doesn't create missing static files when the browser requests them: the CSS and
JavaScript files return 404. Deploy them after every installation, update and theme change:

```bash
bin/magento setup:static-content:deploy
```

In developer and default mode, Mage-OS creates missing static files on the first request.

## Permission denied

PHP can't write to `var/`, `generated/`, `pub/static/`, `pub/media/` or `app/etc/`. You see `Permission denied` in the
logs, or messages such as these:

```text
Class Magento\Framework\App\Http\Interceptor generation error: The requested class did not generate properly, because the 'generated' directory permission is read-only.
```

The storefront then fails with errors such as `Class "Magento\Framework\App\Http\Interceptor" does not exist`. Don't
fix this with `chmod 777`: it lets every user on the server change your code and configuration.

The simplest setup is one user that owns the files, runs `bin/magento` and cron, and runs the PHP-FPM pool; see
"File ownership and permissions" in [server setup](/docs/{{version}}/server-setup-and-configuration). If the web server
runs as a different user, add the file owner to the web server's group (as root: `usermod -aG www-data shop`, where
`shop` is the file owner; it takes effect at the owner's next login). Then make the writable directories group-writable.
Run this as the file owner, with `www-data` replaced by the web server's group:

```bash
cd /var/www/shop
chgrp -R www-data .
find var generated pub/static pub/media app/etc -type f -exec chmod g+w {} +
find var generated pub/static pub/media app/etc -type d -exec chmod g+ws {} +
chmod u+x bin/magento
```

`chgrp` fails with "Operation not permitted" if the owner isn't a member of the group. The `s` bit makes new files
inherit the group. Mage-OS creates files with umask `002` (group-writable); a `magento_umask` file in the project root
overrides it.

At the end, `setup:install` advises: "For security, remove write permissions from these directories: '.../app/etc'".
If you do, the Admin can no longer enable or disable cache types (**System > Cache Management** writes
`app/etc/env.php`); use `bin/magento cache:enable` and `cache:disable` as the file owner instead.

Don't run `bin/magento` as root: files it creates, for example the classes in `generated/`, belong to root, and
PHP-FPM can't write next to them afterwards. If it happened, give the files back to the owner:

```bash
sudo chown -R shop:www-data var generated pub/static pub/media
```

## PHP runs out of memory

```text
Fatal error: Allowed memory size of 134217728 bytes exhausted (tried to allocate 2097152 bytes)
```

`setup:di:compile` and `setup:static-content:deploy` stop with this error at PHP's default limit of `128M`
(134217728 bytes); `setup:di:compile` alone uses about 600 MB. Mage-OS ships the settings it expects in
`vendor/mage-os/magento2-base/`: `php-cli.ini.dist` sets `memory_limit = 2G` for the command line, `php-fpm.ini.dist`
sets `memory_limit = 756M` for PHP-FPM. Check the value the CLI uses (`-1` means no limit):

```bash
php -r 'echo ini_get("memory_limit"), PHP_EOL;'
```

Copy the two files into PHP's configuration as shown in the PHP section of
[server setup](/docs/{{version}}/server-setup-and-configuration), or raise the limit for a single command:

```bash
php -d memory_limit=2G bin/magento setup:di:compile
```

## setup:static-content:deploy refuses to run

In `developer` and `default` mode, `bin/magento setup:static-content:deploy` stops with:

```text
NOTE: Manual static content deployment is not required in "default" and "developer" modes.
In "default" and "developer" modes static contents are being deployed automatically on demand.
If you still want to deploy in these modes, use -f option: 'bin/magento setup:static-content:deploy -f'
```

In these modes, Mage-OS creates static files when the browser first requests them, so you normally don't need to deploy
them. If you want to anyway, for example to test a theme build, add `-f`:

```bash
bin/magento setup:static-content:deploy -f
```

In production mode the command runs without `-f`.

## A PHP extension is missing

`composer create-project` or `composer install` stops with a message such as:

```text
- mage-os/framework 4.1.0 requires ext-intl * -> it is missing from your system. Install or enable PHP's intl extension.
```

`composer install` adds "Your lock file does not contain a compatible set of packages. Please run composer update."
Don't run `composer update`: install the extension for the PHP version you run, for example `php8.4-intl` on Debian or
Ubuntu, then reload PHP-FPM. If an extension is missing only at runtime, Mage-OS fails with errors such as
`Class "DOMDocument" not found` (from the missing `dom` extension). The CLI and PHP-FPM read separate configuration
directories, so check both: `php -m` lists the CLI extensions, `php-fpm8.4 -m` the PHP-FPM ones. Once the project is
installed, list everything that is missing:

```bash
composer check-platform-reqs --no-dev
```

Each missing extension is marked `missing`. [Server setup](/docs/{{version}}/server-setup-and-configuration) lists the
extensions Mage-OS 4.1 needs.

## Admin login waits for a 2FA email that never arrives

Two-factor authentication (`Magento_TwoFactorAuth`) is on by default. At the first admin login, Mage-OS shows "You need
to configure Two-Factor Authorization in order to proceed to your store's admin area" and emails the admin user a link,
with the subject "2FA configuration required for" and the store name. The link opens a page where you choose the
providers: Google Authenticator, U2F (YubiKey and others) or Passkey. Duo Security and Authy appear only once their
API credentials are configured. On a local installation without mail delivery, that email never arrives. You have two
options:

- Catch the email with a local mail catcher such as Mailpit and configure 2FA as you would in production.
- On a local installation only, turn 2FA off as described in
  [Turn off 2FA on a development machine](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine).

> **Warning**
> The `bin/magento install` wizard offers to turn 2FA off for development environments, but in Mage-OS 4.0.0 and 4.1.0
> this fails with "Could not disable 2FA automatically"
> ([mageos-magento2#437](https://github.com/mage-os/mageos-magento2/issues/437)), and the command it suggests fails for
> the reason above. Run the command above instead. Never turn 2FA off on a production store.

## bin/magento fails with "Exception during console commands initialization"

```text
Exception during console commands initialization: The store that was requested wasn't found. Verify the store and try again.
```

As soon as `app/etc/env.php` contains an installation date, `bin/magento` creates the console commands of all enabled
modules when it starts. Some of them, including commands that ship with Mage-OS 4.0.0 and 4.1.0, read the store
configuration while they're created, which fails while the database is empty
([mageos-magento2#446](https://github.com/mage-os/mageos-magento2/issues/446)). This happens when you install into a
new, empty database and the `app/etc/env.php` of an earlier installation is still there: every command fails,
`bin/magento install` and `setup:install` included. Back up the old configuration outside the checkout before the new
installation. Run these commands as the file owner, with a home directory outside the project. The backup contains
credentials and the encryption key.

```bash
backup_dir=$(mktemp -d "$HOME/mage-os-config.XXXXXXXX") &&
    install -m 600 app/etc/env.php "$backup_dir/env.php" &&
    rm app/etc/env.php
```

Keep the backup path for recovery. Install against the new, empty database with `bin/magento install` or
`setup:install`; either creates its own `app/etc/env.php`. If you return to the previous installation and its database,
restore its configuration with `install -m 600 "$backup_dir/env.php" app/etc/env.php`.

In developer mode, the error stops every command. In default and production mode, `bin/magento` logs it to
`var/log/system.log` and runs without the module commands, so the command you call may be missing.

The same happens with your own commands if they, or the classes they depend on, read the database or call an API while
they're created. If you maintain the command, move that work from the constructor to `execute()`. If the work happens
in a dependency, inject the dependency as a proxy, which creates the real object only when it's first used. In the
`etc/di.xml` of the module that has the command:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Vendor\Module\Console\Command\ExportCommand">
        <arguments>
            <argument name="productRepository" xsi:type="object">Magento\Catalog\Api\ProductRepositoryInterface\Proxy</argument>
        </arguments>
    </type>
</config>
```

A proxy only helps if the command's constructor doesn't call the dependency itself. For projects with many commands,
[run-as-root/magento-cli-auto-proxy](https://github.com/run-as-root/magento-cli-auto-proxy) injects proxies into all
console commands automatically, which also makes `bin/magento` start faster.
