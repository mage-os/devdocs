---
description: Prepare a Linux server for Mage-OS 4.2 with PHP-FPM, MariaDB or MySQL, OpenSearch, nginx or Apache with HTTPS, mail, a firewall and file permissions.
keywords: Mage-OS, server setup, PHP-FPM, nginx, Apache, HTTPS, MariaDB, MySQL, OpenSearch, Debian, Ubuntu, firewall, file permissions
---

# Server setup and configuration

[TOC]

This page prepares a Linux server for Mage-OS 4.2: PHP-FPM, the database, OpenSearch, and a web server that passes PHP
requests to PHP-FPM. The commands are for Debian and Ubuntu with PHP 8.4; adjust package names and paths for other
distributions. The order is: prepare the server with this page, install Mage-OS into `/var/www/shop` with the
[Installation guide](/docs/{{version}}/installation-guide), then connect Valkey, Varnish and RabbitMQ, set up cron and
production mode, and deploy code with [Deploying to production](/docs/{{version}}/production-deployment).

The package versions, default settings and configuration samples on this page were checked in Debian 13 and Ubuntu
24.04 containers.

## Requirements

- A current Linux distribution with long-term support, such as Debian 13 or Ubuntu 24.04 LTS. CentOS Linux is
  end-of-life; don't use it for new servers.
- PHP-FPM for the web server and the PHP CLI for `bin/magento` and cron.
- MariaDB or MySQL, OpenSearch, nginx or Apache, and Composer 2.
- Recommended for production: Valkey or Redis and Varnish. RabbitMQ is optional.

[System requirements](/docs/{{version}}/system-requirements) lists the PHP versions and extensions and the service
versions Mage-OS 4.2 is tested with. The distributions ship these versions:

| Package | Debian 13 | Ubuntu 24.04 |
|---------|-----------|--------------|
| PHP | 8.4 | 8.3 |
| MariaDB | 11.8 | 10.11 |
| MySQL | not packaged | 8.0 |
| nginx | 1.26 | 1.24 |
| Composer | 2.8.8 | 2.7.1 |
| Valkey | 8.1 | 7.2 |
| Varnish | 7.7 | 7.1 |
| RabbitMQ | 4.0 | 3.12 |

OpenSearch isn't packaged by either distribution; install it from the OpenSearch repository as described below.

## System user

One system user owns the project, runs Composer, `bin/magento` and cron, and is the user of the PHP-FPM pool. Create
the user and the project directory, which the user owns:

```bash
sudo useradd --create-home --shell /bin/bash shop
sudo mkdir /var/www/shop
sudo chown shop:shop /var/www/shop
```

Don't use the user's home directory as the project directory. `useradd` creates home directories with mode `700` on
Debian 13 and `750` on Ubuntu 24.04, so the web server, which runs as `www-data`, couldn't read `pub/` there.
`/var/www/shop` gets mode `755`. Run every later Composer and `bin/magento` command as this user, for example after
`sudo -iu shop`.

## PHP

Mage-OS 4.2 needs these PHP extensions: `bcmath`, `ctype`, `curl`, `dom`, `fileinfo`, `gd`, `hash`, `iconv`, `intl`,
`mbstring`, `openssl`, `pdo_mysql`, `simplexml`, `soap`, `sockets`, `sodium`, `xsl`, `zip` and `zlib`. Debian 13 ships
PHP 8.4:

```bash
sudo apt update
sudo apt install php8.4-fpm php8.4-cli php8.4-bcmath php8.4-curl php8.4-gd php8.4-intl \
    php8.4-mbstring php8.4-mysql php8.4-opcache php8.4-soap php8.4-xml php8.4-zip
```

`php8.4-common`, which every other package pulls in, brings `ctype`, `fileinfo`, `iconv`, `sockets` and `sodium`, and
`php8.4-xml` brings `dom`, `simplexml` and `xsl`. This loop prints every required extension that PHP doesn't load, and
nothing when all of them are there:

```bash
for ext in bcmath ctype curl dom fileinfo gd hash iconv intl mbstring openssl pdo_mysql simplexml soap sockets sodium xsl zip zlib; do
    php -m | grep -qix "$ext" || echo "missing: $ext"
done
```

Ubuntu 24.04 ships PHP 8.3: use `php8.3-*` package names, or get newer PHP versions from
[Ondřej Surý's repository](https://deb.sury.org/). Once the project is installed, check that no extension is missing;
the command compares the loaded extensions with what the installed packages require:

```bash
cd /var/www/shop
composer check-platform-reqs --no-dev
```

The `redis` and `igbinary` extensions are optional. Mage-OS uses them for the cache when they're loaded. On `main`,
`igbinary` also speeds up GraphQL: Mage-OS then
[caches the merged GraphQL schema in igbinary format](https://github.com/mage-os/mageos-magento2/pull/577) instead of
JSON, which made a product search 14% faster in the measurements of the pull request. This change is unreleased.

The `gd` extension of Debian 13 reads and writes WebP and AVIF, the formats Mage-OS 4.2 accepts for product images
besides JPEG, PNG and GIF.

Mage-OS ships production PHP settings: `vendor/mage-os/magento2-base/php-fpm.ini.dist` for PHP-FPM and
`vendor/mage-os/magento2-base/php-cli.ini.dist` for the CLI. Copy them into PHP's configuration and reload PHP-FPM:

```bash
cd /var/www/shop
sudo cp vendor/mage-os/magento2-base/php-fpm.ini.dist /etc/php/8.4/fpm/conf.d/99-mage-os.ini
sudo cp vendor/mage-os/magento2-base/php-cli.ini.dist /etc/php/8.4/cli/conf.d/99-mage-os.ini
sudo systemctl reload php8.4-fpm
```

These settings turn off `opcache.validate_timestamps`, so PHP-FPM must be reloaded after every deployment.

Run PHP-FPM as the user that owns the project files; the same user runs `bin/magento` and cron. The default pool,
`/etc/php/8.4/fpm/pool.d/www.conf`, runs as `www-data`: set its `user` and `group` to `shop`, or add a pool for your
user. Keep `listen.owner` and `listen.group` at `www-data`: the socket `/run/php/php8.4-fpm.sock` then stays readable
for the web server (`srw-rw---- www-data:www-data`) while the PHP processes run as `shop`. `php-fpm8.4 -t` checks the
configuration before you reload.

Set `pm.max_children` to the number of PHP processes your memory can hold: the memory you give PHP-FPM divided by what
one process uses. The shipped `php-fpm.ini.dist` sets `memory_limit = 756M`, the most one process may take, and
`opcache.memory_consumption = 512`, which all processes share. The default pool allows 5 processes
(`pm.max_children = 5`).

### Composer

Composer 2.2 or later is required. The distribution packages are recent enough: Debian 13 ships Composer 2.8.8 and
Ubuntu 24.04 ships 2.7.1. For the latest release, follow [Download Composer](https://getcomposer.org/download/)
instead.

```bash
sudo apt install composer
composer --version
```

The packaged Composer is updated by `apt`; `composer self-update` isn't available in it. Credentials for private
package repositories go into `auth.json`, as described in
[Extensions from the Magento Marketplace](/docs/{{version}}/installation-guide#content-extensions-from-the-magento-marketplace).

## Database

Install MariaDB 11.4 or later, or MySQL 8.4. Debian 13 ships MariaDB 11.8 and no MySQL:

```bash
sudo apt install mariadb-server
```

Ubuntu 24.04 ships MariaDB 10.11 and MySQL 8.0, both older. Add the MariaDB repository with the vendor's setup script,
then install the server; this installed MariaDB 11.8.10:

```bash
curl -LsS https://r.mariadb.com/downloads/mariadb_repo_setup -o mariadb_repo_setup
sudo bash mariadb_repo_setup --mariadb-server-version="mariadb-11.8"
sudo apt install mariadb-server
```

For MySQL 8.4, use the [MySQL APT repository](https://dev.mysql.com/downloads/repo/apt/). Both MariaDB packages listen
on `127.0.0.1` only (`bind-address` in `/etc/mysql/mariadb.conf.d/50-server.cnf`). Secure the server with
`sudo mariadb-secure-installation` (MySQL: `sudo mysql_secure_installation`), then create a database and a user for
Mage-OS:

```bash
sudo mariadb <<'SQL'
CREATE DATABASE magento;
CREATE USER 'magento'@'localhost' IDENTIFIED BY 'CHANGE_ME';
GRANT ALL PRIVILEGES ON magento.* TO 'magento'@'localhost';
SQL
```

With MySQL, run `sudo mysql` instead of `sudo mariadb`.

### InnoDB buffer pool

The InnoDB buffer pool keeps table data and indexes in memory. Both MariaDB and MySQL start with 128 MB
(`innodb_buffer_pool_size = 134217728`), which is too small for a store. The MySQL manual says that on dedicated
database servers "up to 80% of physical memory is often assigned to the buffer pool". On a server that also runs
PHP-FPM, OpenSearch and Valkey, give the buffer pool what is left after them, as described under "Memory" below. It
doesn't need to be larger than the database. This query shows the size of the data and indexes in MB:

```sql
SELECT ROUND(SUM(data_length + index_length) / 1024 / 1024) AS size_mb
FROM information_schema.tables
WHERE table_schema = 'magento';
```

Set the size in a file of your own, for example `/etc/mysql/mariadb.conf.d/99-mage-os.cnf`, and restart the database:

```ini
[mariadbd]
innodb_buffer_pool_size = 4G
```

Replace `4G` with your value. For MySQL, put the setting under `[mysqld]` in its configuration.

### Binary logging

Mage-OS creates database triggers for the indexers in "Update by Schedule" mode, which is the mode of a new
installation. With binary logging on, MariaDB and MySQL refuse to create a trigger for a user without the `SUPER`
privilege, even with `ALL PRIVILEGES` on the database:

```text
ERROR 1419 (HY000): You do not have the SUPER privilege and binary logging is enabled (you *might* want to use the less safe log_bin_trust_function_creators variable)
```

MySQL 8.4 turns binary logging on by default, so installing Mage-OS on a stock MySQL 8.4 fails at this point. The
MariaDB packages leave it off; it's on when you enable `log_bin`, for example for replication. Either turn binary
logging off (MySQL: `disable_log_bin` under `[mysqld]`), or allow the triggers:

```ini
[mariadbd]
log_bin_trust_function_creators = 1
```

On MySQL, use `[mysqld]`, or run `SET PERSIST log_bin_trust_function_creators = 1;` as root. MySQL 8.4 accepts the
setting with a warning that it's deprecated.

## OpenSearch

Mage-OS 4.2 uses OpenSearch by default. Elasticsearch 8 still works but is deprecated, and Elasticsearch 7 is no longer
supported. Install OpenSearch 3 from its APT repository:

```bash
sudo apt install curl gnupg
curl -fsSL https://artifacts.opensearch.org/publickeys/opensearch-release.pgp \
    | sudo gpg --dearmor -o /usr/share/keyrings/opensearch-release-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/opensearch-release-keyring.gpg] https://artifacts.opensearch.org/releases/bundle/opensearch/3.x/apt stable main" \
    | sudo tee /etc/apt/sources.list.d/opensearch-3.x.list
sudo apt update
```

Before you install the package, decide how OpenSearch is secured. The package's installation script sets up the
security plugin with demo certificates and fails ("No custom admin password found") unless you pass an initial admin
password. With the demo configuration, OpenSearch only answers HTTPS with a login on port 9200: a plain
`http://127.0.0.1:9200` request gets an empty reply, and HTTPS without credentials gets 401. The installer itself warns
not to use the demo configuration on production or publicly reachable systems.

For OpenSearch on the same server as Mage-OS, install it without the demo configuration and turn the security plugin
off. OpenSearch then listens on the loopback addresses only and answers plain HTTP:

```bash
sudo env DISABLE_INSTALL_DEMO_CONFIG=true apt install opensearch
printf 'discovery.type: single-node\nplugins.security.disabled: true\n' | sudo tee -a /etc/opensearch/opensearch.yml
sudo systemctl enable --now opensearch
curl http://127.0.0.1:9200/
```

Without `plugins.security.disabled: true`, OpenSearch doesn't start in this case ("No SSL configuration found"). The
`curl` command prints the cluster name and the version, for example `"number" : "3.10.1"`.

If OpenSearch runs on another server, keep the security plugin on with your own certificates; see
[Configuring TLS certificates](https://docs.opensearch.org/latest/security/configuration/tls/) in the OpenSearch
documentation. Pass the host with `https://` and the login to Mage-OS: enter the credentials when the
`bin/magento install` wizard asks for HTTP authentication, or pass `--opensearch-host=https://<host>`,
`--opensearch-enable-auth=1`, `--opensearch-username` and `--opensearch-password` to `bin/magento setup:install`.
Don't expose port 9200 to the internet.

### JVM heap

OpenSearch starts with a 1 GB heap (`-Xms1g` and `-Xmx1g` in `/etc/opensearch/jvm.options`). The OpenSearch
documentation recommends half of the system RAM for the heap, with `-Xms` and `-Xmx` set to the same value; on a server
that also runs Mage-OS, count the heap in the memory you plan for the services (see "Memory" below). Set it in a file
of your own, which survives package updates, then restart OpenSearch:

```bash
printf -- '-Xms2g\n-Xmx2g\n' | sudo tee /etc/opensearch/jvm.options.d/heap.options
sudo systemctl restart opensearch
curl -s 'http://127.0.0.1:9200/_nodes/jvm?filter_path=nodes.*.jvm.mem.heap_max_in_bytes'
```

Replace `2g` with your value. The last command shows the heap in bytes, `2147483648` for 2 GB. The Debian package sets
`vm.max_map_count` to 262144, the minimum OpenSearch needs.

## Web server

Point the web server at the `pub/` directory of the project and pass PHP requests to PHP-FPM. The examples assume the
project is in `/var/www/shop` and PHP-FPM listens on the Debian and Ubuntu default socket for PHP 8.4,
`/run/php/php8.4-fpm.sock`. Serve the storefront and the Admin over HTTPS only; get a certificate from your provider or
from [Let's Encrypt](https://letsencrypt.org/), for example with [Certbot](https://certbot.eff.org/instructions), and
put its paths into the configuration below.

### nginx

```bash
sudo apt install nginx
```

Mage-OS ships `nginx.conf.sample` in the project root. It sets the document root to `$MAGE_ROOT/pub`, contains the
rewrite and access rules and the compression settings, and passes PHP requests to an upstream named `fastcgi_backend`.
Define both in your server configuration, for example in `/etc/nginx/sites-available/shop.conf`. The first server
redirects HTTP to HTTPS, the second serves the store:

```nginx
upstream fastcgi_backend {
    server unix:/run/php/php8.4-fpm.sock;
}

server {
    listen 80;
    listen [::]:80;
    server_name shop.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/ssl/certs/shop.example.com.pem;
    ssl_certificate_key /etc/ssl/private/shop.example.com.key;

    set $MAGE_ROOT /var/www/shop;
    include /var/www/shop/nginx.conf.sample;
}
```

Enable the site, remove the default site and reload nginx:

```bash
sudo ln -s /etc/nginx/sites-available/shop.conf /etc/nginx/sites-enabled/shop.conf
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

nginx passes `HTTPS=on` to PHP-FPM for these requests (`fastcgi_params`), so Mage-OS recognizes them as secure. For
HTTP/2, add `http2 on;` to the second server on Debian 13 (nginx 1.25.1 and later); Ubuntu's nginx 1.24 rejects that
directive and takes `listen 443 ssl http2;` instead. With Varnish, this server becomes the backend behind Varnish;
[TLS in front of Varnish](/docs/{{version}}/production-deployment#content-tls-in-front-of-varnish) shows the
configuration for that case.

### Apache

Install Apache, enable the modules Mage-OS needs, and enable the PHP-FPM configuration that the `php8.4-fpm` package
provides. Together with `proxy_fcgi` and `setenvif`, it passes `.php` requests to the PHP-FPM socket:

```bash
sudo apt install apache2
sudo a2enmod proxy_fcgi setenvif rewrite headers expires deflate ssl
sudo a2enconf php8.4-fpm
```

The rewrite and access rules are in Mage-OS's `.htaccess` files, so the virtual host must allow them with
`AllowOverride All`. Create `/etc/apache2/sites-available/shop.conf`:

```text
<VirtualHost *:80>
    ServerName shop.example.com
    Redirect permanent / https://shop.example.com/
</VirtualHost>

<VirtualHost *:443>
    ServerName shop.example.com
    DocumentRoot /var/www/shop/pub

    SSLEngine on
    SSLCertificateFile    /etc/ssl/certs/shop.example.com.pem
    SSLCertificateKeyFile /etc/ssl/private/shop.example.com.key

    <Directory /var/www/shop/pub>
        AllowOverride All
        Require all granted
    </Directory>
</VirtualHost>
```

Enable the site, disable the default site and reload Apache:

```bash
sudo a2ensite shop
sudo a2dissite 000-default
sudo apachectl configtest
sudo systemctl reload apache2
```

The compression rules in `pub/.htaccess` are commented out; responses are compressed by the configuration that Debian
and Ubuntu ship with `mod_deflate`.

## Mail

Mage-OS sends mail through PHP's `sendmail_path` by default, which is `/usr/sbin/sendmail -t -i` on Debian and Ubuntu.
A server without a mail transfer agent has no `/usr/sbin/sendmail`, and Mage-OS can't send order emails or password
resets. Either install a program that provides it and relays to your mail provider, such as Postfix or `msmtp-mta`, or
switch the transport to SMTP so that Mage-OS connects to the provider itself; see
[Mail transport](/docs/{{version}}/email-templates#content-mail-transport). A test message as the store user shows
whether the relay works:

```bash
printf 'To: you@example.com\nSubject: Test from the shop server\n\nHello\n' | /usr/sbin/sendmail -t -i
```

## Firewall

On a single server, only SSH, HTTP and HTTPS need to be reachable from outside. On Debian 13, the packages listen on
these addresses by default:

| Service | Port | Default listen address |
|---------|------|------------------------|
| MariaDB | 3306 | `127.0.0.1` |
| OpenSearch | 9200, 9300 | Loopback addresses |
| Valkey | 6379 | `127.0.0.1` and `::1`, protected mode on |
| PHP-FPM | - | Unix socket |
| Varnish | 6081, admin 6082 | All addresses; admin on `localhost` |
| RabbitMQ | 5672, 25672 | All addresses; the `guest` user only from loopback |

Block everything else with a firewall, for example with `ufw`:

```bash
sudo apt install ufw
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
sudo ufw status verbose
```

`ufw` denies all other incoming connections by default. For Apache, allow `'WWW Full'` instead of `'Nginx Full'`.
When the services run on separate servers, allow their ports only from the servers that use them.

## Memory

These services share the server's memory. The values are the defaults of the packages and of the PHP settings Mage-OS
ships; plan the memory as the sum of the right column plus the operating system:

| Service | Default | What it needs |
|---------|---------|---------------|
| PHP-FPM | 5 processes, `memory_limit = 756M` each | `pm.max_children` × the memory one process uses, plus 512 MB of OPcache |
| MariaDB or MySQL | 128 MB buffer pool | `innodb_buffer_pool_size`, see "InnoDB buffer pool" above |
| OpenSearch | 1 GB heap | The heap, see "JVM heap" above |
| Valkey | No memory limit | `maxmemory`, see [Valkey memory and persistence](/docs/{{version}}/production-deployment#content-valkey-memory-and-persistence) |
| Varnish | 256 MB (`-s malloc,256m`) | The cache size in `-s malloc,<size>` |

Watch the server after go-live, for example with `free -h`, and change one value at a time.

## File ownership and permissions

Composer and `setup:install` create the files as the user who runs them, with mode `775` for directories and `664` for
files, so the owner can already write everywhere. Two things remain: make `bin/magento` executable, and hide
`app/etc/env.php` from other users, because it holds the database password and the encryption key:

```bash
cd /var/www/shop
chmod u+x bin/magento
chmod o-rwx app/etc/env.php
```

Don't run `bin/magento` as root. Files it creates would belong to root, and PHP-FPM couldn't write to them.

In production mode, Mage-OS writes only to these places while the store runs:

| Path | Written by |
|------|------------|
| `var/` | Logs, reports, import and export files, the maintenance flag, and the cache and sessions when they aren't in Valkey |
| `pub/media/` | Uploads, resized product images, CAPTCHA images |
| `pub/static/_cache/` | Merged files, only with JavaScript or CSS merging on |
| `pub/` | Sitemap files, at the path set for each sitemap |
| `app/etc/env.php` | **Cache Management** in the Admin when you enable or disable a cache type, and `setup:config:set` or `config:set --lock-env` |
| `generated/` | Nothing after `setup:di:compile`, unless a class is missing from the compilation |

Everything else, such as `app/code/`, `vendor/`, `bin/` and the deployed `pub/static/`, changes only when you deploy.
With a single user, PHP can always change the files it owns. To make the code read-only for PHP, let a second user own
the code and keep write access for the PHP-FPM user to the places above.
[File ownership and the document root](/docs/{{version}}/security-features#content-file-ownership-and-the-document-root)
lists what matters for security.

## Check the server

Before you install Mage-OS, check that the services are configured. Each command prints an error if something is
wrong:

```bash
php-fpm8.4 -t
sudo nginx -t
sudo mariadb -e 'SELECT VERSION();'
curl -s http://127.0.0.1:9200/
```

`php-fpm8.4 -t` and `nginx -t` report "test is successful", the database prints its version and OpenSearch its
version information. With Apache, run `sudo apachectl configtest` instead of `nginx -t`; it prints `Syntax OK`.

After the installation, check the web server from outside:

```bash
curl -sI http://shop.example.com/ | grep -iE '^(HTTP|location)'
curl -sI https://shop.example.com/ | head -1
curl -s -o /dev/null -w '%{http_code}\n' https://shop.example.com/app/etc/env.php
```

The first request answers `301` with `Location: https://shop.example.com/`, the second `200`, and the third `404`. Two
mistakes show up here:

- **Missing rewrites:** the home page works, but every category and product page returns the web server's own 404 page,
  with Apache "Not Found. The requested URL was not found on this server." With Apache, `AllowOverride` isn't `All` or
  `mod_rewrite` isn't enabled; with nginx, `nginx.conf.sample` isn't included.
- **Wrong document root:** the document root is the project directory instead of `pub/`. With Apache and
  `AllowOverride None`, PHP then runs any PHP file in the project, and the request for `app/etc/env.php` answers `200`
  instead of `404`.

## Related pages

- [System requirements](/docs/{{version}}/system-requirements)
- [Installation guide](/docs/{{version}}/installation-guide): the next step after this page
- [Deploying to production](/docs/{{version}}/production-deployment): Valkey for the cache and sessions, Varnish,
  RabbitMQ, cron, production mode, and the build and deploy sequence
- [Security features](/docs/{{version}}/security-features)
