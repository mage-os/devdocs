---
description: Fix the errors people hit most when installing Mage-OS 4.0, from OpenSearch and database versions to permissions, memory and admin 2FA.
keywords: Mage-OS, installation, troubleshooting, OpenSearch, database version, document root, file permissions, memory_limit, static content deploy, PHP extensions, two-factor authentication
---

# Troubleshooting Common Installation Issues

[TOC]

Each section starts with the error or symptom you see, then shows the fix. Before you start, compare your server
with the requirements in the [installation guide](/docs/{{version}}/installation-guide) and
[server setup](/docs/{{version}}/server-setup-and-configuration).

## OpenSearch connection fails

`bin/magento setup:install` (or the `bin/magento install` wizard) stops with:

```text
Could not validate a connection to the OpenSearch.
```

followed by the error from the search client. Mage-OS 4.0 needs a search engine; there is no fallback to MySQL search.
Check these points:

- **Engine name.** Pass `--search-engine=opensearch`. `elasticsearch8` is still accepted, `elasticsearch7` is rejected.
- **Host and port.** Pass `--opensearch-host` and `--opensearch-port` (default `9200`). In Docker, the host is the
  name of the OpenSearch service, not `localhost`. Test the connection from the machine or container that runs PHP:

  ```bash
  curl -s http://127.0.0.1:9200
  ```

  OpenSearch answers with a JSON document that contains its version number.
- **Login and HTTPS.** If the OpenSearch security plugin is active, the server only accepts HTTPS with a login. Pass
  the scheme in the host (`--opensearch-host=https://opensearch.example.com`), plus `--opensearch-enable-auth=1`,
  `--opensearch-username` and `--opensearch-password`.

The connection is stored in the configuration, not in `app/etc/env.php`. To change it on an installed store, save the
new values with `bin/magento config:set --lock-env catalog/search/opensearch_server_hostname <host>` (and
`..._port`, `..._index_prefix`), then run `bin/magento indexer:reindex catalogsearch_fulltext`.

When you upgrade a store that still uses a search engine Mage-OS no longer supports, `bin/magento setup:upgrade`
stops with "Your current search engine, '...', is not supported." Set up OpenSearch first, then upgrade.

## Database version is not supported

```text
Current version of RDBMS is not supported. Used Version: 9.1.0. Supported versions: ...
```

Mage-OS 4.0 checks the database version when it installs or updates the database schema (`setup:install`,
`setup:upgrade`). It accepts MySQL 5.7 and 8.0 to 8.4, and MariaDB 10.2 to 12.x; MySQL 9 is rejected. Use one of the versions Mage-OS 4.0 was tested with: **MariaDB 11.4** or
**MySQL 8.4**. The accepted patterns are the `supportedVersionPatterns` of
`Magento\Framework\DB\Adapter\SqlVersionProvider` in `app/etc/di.xml`.

If the error is about the connection instead (`SQLSTATE[HY000] [2002]` or `[1045] Access denied`), check
`--db-host`, `--db-name`, `--db-user` and `--db-password`. On an installed store, they are in the `db` section of
`app/etc/env.php`.

## Storefront returns 404 or 403, or loads without CSS

The web server's document root points to the project root instead of `pub/`. Mage-OS 4.0 has no `index.php` in the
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

## Permission denied

Errors such as `Permission denied` or "cannot be created" for files in `var/`, `generated/`, `pub/static/`,
`pub/media/` or `app/etc/` mean that the user running PHP can't write there. Don't fix this with `chmod 777`: it lets
every user on the server change your code and configuration.

The simplest setup is one user that owns the files, runs `bin/magento` and cron, and runs the PHP-FPM pool; see
"File ownership and permissions" in
[server setup](/docs/{{version}}/server-setup-and-configuration). If the web server runs
as a different user, put it in the owner's group and make the writable directories group-writable. Run this as the
file owner, with `www-data` replaced by the web server's group:

```bash
cd /var/www/shop
chgrp -R www-data .
find var generated pub/static pub/media app/etc -type f -exec chmod g+w {} +
find var generated pub/static pub/media app/etc -type d -exec chmod g+ws {} +
chmod u+x bin/magento
```

The `s` bit makes new files inherit the group. Mage-OS creates files with umask `002` (group-writable); a
`magento_umask` file in the project root overrides it. Don't run `bin/magento` as root: files it creates belong to
root, and PHP-FPM can't write to them afterwards.

## PHP runs out of memory

```text
PHP Fatal error:  Allowed memory size of 134217728 bytes exhausted
```

`setup:install`, `setup:di:compile` and `setup:static-content:deploy` need far more than PHP's default `128M`.
Mage-OS ships the settings it expects in `vendor/mage-os/magento2-base/`: `php-cli.ini.dist` sets
`memory_limit = 2G` for the command line, `php-fpm.ini.dist` sets `memory_limit = 756M` for PHP-FPM. Check the value
the CLI uses:

```bash
php -r 'echo ini_get("memory_limit"), PHP_EOL;'
```

Copy the two files into PHP's configuration as shown in the PHP section of
[server setup](/docs/{{version}}/server-setup-and-configuration), or raise the limit for a single command:

```bash
php -d memory_limit=2G bin/magento setup:di:compile
```

## setup:static-content:deploy refuses to run

In `developer` and `default` mode, `bin/magento setup:static-content:deploy` stops and tells you:

```text
If you still want to deploy in these modes, use -f option: 'bin/magento setup:static-content:deploy -f'
```

In these modes, Mage-OS creates static files on demand, so you normally don't need to deploy them. If you want to
anyway, for example to test a theme build, add `-f`:

```bash
bin/magento setup:static-content:deploy -f
```

In production mode the command runs without `-f`.

## A PHP extension is missing

Composer stops with a message such as:

```text
mage-os/framework 4.0.0 requires ext-intl * -> it is missing from your system.
```

Install the extension for the PHP version you run, for example `php8.4-intl` on Debian or Ubuntu, then reload
PHP-FPM. The CLI and PHP-FPM read separate configuration directories, so check both: `php -m` lists the CLI
extensions, `php-fpm8.4 -m` the PHP-FPM ones. Once the project is installed, list everything that is missing:

```bash
composer check-platform-reqs --no-dev
```

[Server setup](/docs/{{version}}/server-setup-and-configuration) lists the extensions Mage-OS 4.0 needs.

## Admin login waits for a 2FA email that never arrives

Two-factor authentication (`Magento_TwoFactorAuth`) is on by default. At the first admin login, Mage-OS emails a
link to set it up. On a local installation without mail delivery, that email never arrives. You have two options:

- Catch the email with a local mail catcher and configure 2FA as you would in production.
- On a local installation only, turn 2FA off. `MageOS_PasskeyAuth` depends on `Magento_TwoFactorAuth`, so disable
  both in one command:

  ```bash
  bin/magento module:disable MageOS_PasskeyAuth Magento_TwoFactorAuth
  ```

The `bin/magento install` wizard offers to turn 2FA off for development environments. If it reports that it couldn't,
run the command above. Never turn 2FA off on a production store.

## Third-party CLI commands break the installation

`setup:install` or `setup:upgrade` fails with a database error such as
`Base table or view not found: 1146 Table 'magento.flag' doesn't exist`, even though no table should be read yet.
`bin/magento` creates every registered command when it starts, so a command that queries the database or calls an
API in its constructor breaks every `bin/magento` call while the database is still empty.

If you maintain the command, move that work from the constructor to `execute()`. If you don't, inject the
dependency as a proxy, which creates the real object only when it's first used:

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

For projects with many commands, [run-as-root/magento-cli-auto-proxy](https://github.com/run-as-root/magento-cli-auto-proxy)
injects proxies into all console commands automatically, which also makes `bin/magento` start faster.
