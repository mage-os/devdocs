---
description: Fix the errors people hit most when installing Mage-OS 4.2, from OpenSearch and database versions to permissions, memory and admin 2FA.
keywords: Mage-OS, installation, troubleshooting, composer create-project, repo.magento.com 401, OpenSearch, database version, Valkey, Redis, document root, redirect loop, mixed content, X-Forwarded-Proto, static files 404, file permissions, memory_limit, static content deploy, PHP extensions, admin path, admin password, two-factor authentication, cron
---

# Troubleshooting installation issues

[TOC]

Each section starts with the error or symptom you see, then shows the fix. Before you start, compare your server
with [System requirements](/docs/{{version}}/system-requirements) and
[server setup](/docs/{{version}}/server-setup-and-configuration). The known issues of the `bin/magento install` wizard
are listed in the [installation guide](/docs/{{version}}/installation-guide#content-known-issues). The messages on this
page come from Mage-OS 4.0.0; Mage-OS 4.1.0 and 4.2.0 print the same.

## OpenSearch connection fails

`bin/magento setup:install` stops at "Installing search configuration..." with:

```text
Could not validate a connection to the OpenSearch. No alive nodes found in your cluster
```

The text after the first sentence comes from the search client and depends on the problem. At this point,
`setup:install` has already created the database tables, and it leaves the store in maintenance mode. Fix the
connection, then run the same `setup:install` command again: it finishes the installation and turns maintenance mode
off. Mage-OS 4.2 needs a search engine; there is no fallback to MySQL search.

The `bin/magento install` wizard tests the connection before it installs anything. If the test fails, it shows
"Search engine connection failed" and lets you enter the values again.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the wizard offers Elasticsearch 7 when it finds no search engine, and `setup:install`
> rejects it ([mageos-magento2#437](https://github.com/mage-os/mageos-magento2/issues/437)). Choose OpenSearch. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/453) is unreleased.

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

On an installed store that still uses MySQL search or a search engine Mage-OS no longer has, such as `elasticsearch7`,
switch to OpenSearch before you upgrade; see
[Stores that don't use OpenSearch](/docs/{{version}}/versions-and-updates#content-stores-that-dont-use-opensearch).

## Database version is not supported

```text
Current version of RDBMS is not supported. Used Version: 9.1.0. Supported versions: MySQL-8, MySQL-8.4, MySQL-5.7, ...
```

Mage-OS 4.2 checks the database version when `setup:install` or `setup:upgrade` installs or updates the database
schema. Nothing else checks it: after a database server upgrade, the storefront keeps running, and the error appears at
the next `setup:upgrade`. Mage-OS 4.2 accepts MySQL 5.7 and 8.0 to 8.4, and MariaDB 10.2 to 12.x; MySQL 9 is rejected.
Use a version Mage-OS 4.2 is tested with; [System requirements](/docs/{{version}}/system-requirements#content-services)
lists them. The accepted patterns are the
`supportedVersionPatterns` of `Magento\Framework\DB\Adapter\SqlVersionProvider` in `app/etc/di.xml`.

If the error is about the connection instead (`SQLSTATE[HY000] [2002]` or `[1045] Access denied`), check
`--db-host`, `--db-name`, `--db-user` and `--db-password`. On an installed store, they are in the `db` section of
`app/etc/env.php`.

## Valkey or Redis isn't used

`setup:install` and `setup:config:set` test the connection to the cache server and stop if it fails:

```text
Invalid valkey configuration. Could not connect to valkey server.

In ConfigSetCommand.php line 153:
  Parameter validation failed
```

With `--cache-backend=redis`, the first line reads "Invalid redis configuration. Could not connect to redis server."
Check the host, port and password, and that the server accepts connections from the machine that runs PHP. The
session options (`--session-save-redis-*`) aren't tested: a wrong host is saved without a message.

On an installed store, nothing reports a failed connection. If Mage-OS can't reach the server, it keeps the cache in
files under `var/cache/` and the sessions in PHP's own session directory, and the storefront keeps working. With
several web servers, each one then has a cache and sessions of its own, and `bin/magento cache:flush` clears only the
cache of the server it runs on.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the cache falls back to files without an error or a log entry when it can't reach
> Valkey or Redis ([mageos-magento2#522](https://github.com/mage-os/mageos-magento2/issues/522)). Check the connection
> after every change to the cache configuration.

While Valkey or Redis works, `var/cache/` stays empty. A directory in it that is named after the `id_prefix` of the
cache in `app/etc/env.php`, such as `69d_/`, shows the fallback. To test the connection with the host and port from
`app/etc/env.php`, run this on the machine that runs PHP. It uses PHP's `redis` extension:

```bash
php -r '$r = new Redis(); $r->connect($argv[1], 6379, 2.5); var_dump($r->ping());' valkey.example.com
```

It prints `bool(true)` if the server answers. Otherwise PHP stops with the reason:

```text
Fatal error: Uncaught RedisException: php_network_getaddresses: getaddrinfo for valkey.example.com failed: Name or service not known
```

Correct the `cache` and `session` sections of `app/etc/env.php`, for example with `bin/magento setup:config:set`, run
`bin/magento cache:flush`, and delete the files the fallback left in `var/cache/`. Sessions also end up in files with
`--session-save=valkey`, for another reason; see the warning under
[Install with setup:install](/docs/{{version}}/installation-guide#content-install-with-setupinstall).

## Storefront returns 404 or 403

The web server's document root points to the project root instead of `pub/`. Mage-OS 4.2 has no `index.php` in the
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

## Redirect loop or mixed content behind a TLS proxy

A load balancer, CDN or proxy ends HTTPS and passes the requests to the web server over HTTP. The browser reports too
many redirects, or the pages load without CSS and JavaScript and the browser console reports mixed content.

Mage-OS learns that the browser used HTTPS only from the header `X-Forwarded-Proto: https`, which the proxy must send.
The setting `web/secure/offloader_header` holds the header name; the value must be `https`. Without the header, Mage-OS
redirects every request to the same URL with HTTPS, and the proxy passes the next request on as HTTP again. A request to
the web server that bypasses the proxy shows it:

```bash
curl -sI -H "Host: shop.example.com" http://127.0.0.1/customer/account/login/
```

```text
HTTP/1.1 302 Found
Location: https://shop.example.com/customer/account/login/
```

With `-H "X-Forwarded-Proto: https"` added, the same request returns `HTTP/1.1 200 OK`. If the unsecure base URL starts
with `http://` and `web/secure/use_in_frontend` is `0`, a request without the header isn't redirected, but the page
links its CSS and JavaScript with `http://` URLs, which the browser blocks on an HTTPS page.

Configure the proxy to send `X-Forwarded-Proto: https` with every request, and set both base URLs to HTTPS as shown in
[Set the store URL and locale](/docs/{{version}}/installation-guide#content-set-the-store-url-and-locale). Keep
`web/secure/use_in_frontend` and `web/secure/use_in_adminhtml` at `1`, then run `bin/magento cache:flush`.

## Storefront loads without CSS in production mode

In production mode, Mage-OS doesn't create missing static files when the browser requests them: the CSS and
JavaScript files return 404. Deploy them after every installation, update and theme change:

```bash
bin/magento setup:static-content:deploy
```

In developer and default mode, Mage-OS creates missing static files on the first request.

## Static files under /static/version.../ return 404

The browser's network tab shows 404 for the CSS and JavaScript files, such as
`/static/version1796899797/frontend/Magento/luma/en_US/css/styles-m.css`, although the file exists in `pub/static/`
without the `version<number>/` part. Mage-OS adds that part to the URLs, so that browsers load new files after a
deployment, and the web server must remove it again. `nginx.conf.sample` does it with this rule in its
`location /static/` block:

```nginx
location ~ ^/static/version\d*/ {
    rewrite ^/static/version\d*/(.*)$ /static/$1 last;
}
```

For Apache, the rule is in `pub/static/.htaccess` (`RewriteRule ^version.+?/(.+)$ $1 [L]`), which needs
`AllowOverride All`. On the test store, a `location /static/` block without these rules returned 404 for the URL with
`version<number>/` and 200 for the same file without it.

In developer mode, `nginx.conf.sample` passes a file that doesn't exist to `pub/static.php`, which removes the version
part and serves the file, so a missing version rule goes unnoticed. In production mode, `static.php` answers 404, and
every CSS and JavaScript file fails. Use the `location /static/` block of `nginx.conf.sample` unchanged, as in
[Storefront returns 404 or 403](#content-storefront-returns-404-or-403). `bin/magento config:set dev/static/sign 0`
removes the version part from the URLs instead, but then browsers can keep using cached files after a deployment.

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

## composer create-project fails

Create the project as shown in
[Create the project](/docs/{{version}}/installation-guide#content-create-the-project). These are the messages of the
common mistakes:

```text
Could not find package mage-os/project-community-edition with stability stable.
```

The option `--repository-url=https://repo.mage-os.org/` is missing. The project package isn't on Packagist, the
repository Composer uses by default.

```text
Project directory "/var/www/shop" is not empty.
```

The target directory contains files. A `.git` directory counts too. Pass a directory that doesn't exist yet or is
empty.

```text
Your requirements could not be resolved to an installable set of packages.
  Problem 1
    - Root composer.json requires mage-os/product-community-edition 4.1.0 -> satisfiable by mage-os/product-community-edition[4.1.0].
    - mage-os/product-community-edition 4.1.0 requires php ~8.3.0||~8.4.0||~8.5.0 -> your php version (8.2.35) does not satisfy that requirement.
```

Composer runs with a PHP version that Mage-OS 4.2 doesn't support. It needs PHP 8.3, 8.4 or 8.5, and
`composer --version` prints the PHP version Composer uses, such as `PHP version 8.4.27 (/usr/bin/php)`. The failed run
leaves a `composer.json` in the target directory, so delete the directory before you run `create-project` again with a
supported PHP version.

## Composer gets HTTP 401 from repo.magento.com

`composer require` of a Magento Marketplace extension stops with:

```text
Warning from repo.magento.com: You haven't provided your Magento authentication keys. For instructions, visit https://experienceleague.adobe.com/en/docs/commerce-operations/installation-guide/prerequisites/authentication-keys

In AuthHelper.php line 231:
  The 'https://repo.magento.com/packages.json' URL required authentication (HTTP 401).
  You must be using the interactive console to authenticate
```

With wrong keys, the warning reads "Your Magento authentication keys are invalid." instead. Mage-OS itself needs no
keys, but `repo.magento.com` does for every request. Store your Marketplace access keys for the project as shown in
[Extensions from the Magento Marketplace](/docs/{{version}}/installation-guide#content-extensions-from-the-magento-marketplace),
and limit the repository to the vendors you buy from with `only`.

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
extensions Mage-OS 4.2 needs.

## The Admin returns 404

`https://shop.example.com/admin` shows the storefront's "404 Not Found" page. The Admin isn't at `/admin`: its path is
set during the installation. `bin/magento install` asks for it, and `setup:install` without `--backend-frontname`
generates one such as `admin_1x9qk2a`. Print it:

```bash
bin/magento info:adminuri
```

```text
Admin URI: /backend
```

To change it, see
[Admin path and other connections](/docs/{{version}}/basic-configuration#content-admin-path-and-other-connections).

## The Admin rejects a password

`bin/magento setup:install` and `bin/magento admin:user:create` accept a password of 7 characters or more with letters
and digits. Shorter passwords fail with "Your password must be at least 7 characters.", passwords without a digit or a
letter with "Your password must include both numeric and alphabetic characters." The Admin requires 12 characters:
when it saves an admin user, for example a new user under **System > Permissions > All Users**, a shorter password
fails with:

```text
Your password must be at least 12 characters.
```

The rule comes from `Aligent_Pci4Compatibility`, which Mage-OS installs for PCI DSS 4.0; see
[Aligent_Pci4Compatibility](/docs/{{version}}/mage-os-bundled-third-party-modules#content-aligentpci4compatibility).
A shorter password set on the command line keeps working, also when the Admin saves the user
for another change; the rule applies whenever a password is set in the Admin.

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
> The `bin/magento install` wizard offers to turn 2FA off for development environments, but in Mage-OS 4.0.0 to 4.2.0
> this fails with "Could not disable 2FA automatically"
> ([mageos-magento2#437](https://github.com/mage-os/mageos-magento2/issues/437)), and the command it suggests fails for
> the reason above. Run the command above instead. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/453) is unreleased. Never turn 2FA off on a
> production store.

## Changes don't reach the storefront or the Admin grids

Without cron, Mage-OS doesn't run its scheduled work. A new installation sets every indexer to "Update by Schedule",
so changed prices, stock and products don't reach the storefront, and a new customer doesn't appear under
**Customers > All Customers**. `bin/magento indexer:status` shows the changes waiting:

```text
+-----------------------+---------------+--------+-----------+---------------------+---------------------+
| ID                    | Title         | Status | Update On | Schedule Status     | Schedule Updated    |
+-----------------------+---------------+--------+-----------+---------------------+---------------------+
| customer_grid         | Customer Grid | Ready  | Schedule  | idle (1 in backlog) | 2026-12-10 11:22:44 |
| catalog_product_price | Product Price | Ready  | Schedule  | idle (1 in backlog) | 2026-12-10 11:28:52 |
+-----------------------+---------------+--------+-----------+---------------------+---------------------+
```

On the test store, the category page kept the old price until the next `bin/magento cron:run`. Without cron, indexers
that need a full reindex also stay invalid, and the Admin shows "One or more indexers are invalid. Make sure your
Magento cron job is running." Exports under **System > Data Transfer > Export** wait in the message queue ("Make sure
your cron job is running to export the file"), and emails that are queued, such as order emails with
**Stores > Configuration > Sales > Sales Emails > General Settings > Asynchronous sending** turned on, aren't sent.

Check the crontab as the file owner:

```bash
crontab -l
```

`no crontab for shop` means that cron isn't installed. Install it with `bin/magento cron:install`, as shown in
[Set up cron](/docs/{{version}}/installation-guide#content-set-up-cron). The first `cron:run` processes the backlog.
[Check what ran](/docs/{{version}}/cron-jobs#content-check-what-ran) shows how to see the jobs in `cron_schedule`.

## bin/magento fails with "Exception during console commands initialization"

```text
Exception during console commands initialization: The store that was requested wasn't found. Verify the store and try again.
```

As soon as `app/etc/env.php` contains an installation date, `bin/magento` creates the console commands of all enabled
modules when it starts. Some of them, including commands that ship with Mage-OS 4.0.0 to 4.2.0, read the store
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
