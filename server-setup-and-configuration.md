---
description: Prepare a Linux server for Mage-OS 4.1 with PHP-FPM, MariaDB or MySQL, OpenSearch, and nginx or Apache connected to PHP-FPM.
keywords: Mage-OS, server setup, PHP-FPM, nginx, Apache, MariaDB, MySQL, OpenSearch, Debian, Ubuntu, file permissions
---

# Server setup and configuration

[TOC]

This page prepares a Linux server for Mage-OS 4.1: PHP-FPM, the database, OpenSearch, and a web server that passes PHP
requests to PHP-FPM. The commands are for Debian and Ubuntu with PHP 8.4; adjust package names and paths for other
distributions. The order is: prepare the server with this page, install Mage-OS into `/var/www/shop` with the
[Installation guide](/docs/{{version}}/installation-guide), then connect Valkey, Varnish and RabbitMQ, set up cron and
production mode, and deploy code with [Deploying to production](/docs/{{version}}/production-deployment).

## Requirements

- A current Linux distribution with long-term support, such as Debian 13 or Ubuntu 24.04 LTS. CentOS Linux is
  end-of-life; don't use it for new servers.
- PHP-FPM for the web server and the PHP CLI for `bin/magento` and cron.
- MariaDB or MySQL, OpenSearch, nginx or Apache, and [Composer 2](https://getcomposer.org/download/).
- Recommended for production: Valkey or Redis and Varnish. RabbitMQ is optional.

[System requirements](/docs/{{version}}/system-requirements) lists the PHP versions and extensions and the service
versions Mage-OS 4.1 is tested with.

## PHP

Mage-OS 4.1 needs these PHP extensions: `bcmath`, `ctype`, `curl`, `dom`, `fileinfo`, `gd`, `hash`, `iconv`, `intl`,
`mbstring`, `openssl`, `pdo_mysql`, `simplexml`, `soap`, `sockets`, `sodium`, `xsl`, `zip` and `zlib`. Debian 13 ships
PHP 8.4:

```bash
sudo apt update
sudo apt install php8.4-fpm php8.4-cli php8.4-bcmath php8.4-curl php8.4-gd php8.4-intl \
    php8.4-mbstring php8.4-mysql php8.4-opcache php8.4-soap php8.4-xml php8.4-zip
```

Ubuntu 24.04 ships PHP 8.3: use `php8.3-*` package names, or get newer PHP versions from
[Ondřej Surý's repository](https://deb.sury.org/). Once the project is installed, check that no extension is missing;
the command compares the loaded extensions with what the installed packages require:

```bash
cd /var/www/shop
composer check-platform-reqs --no-dev
```

The `redis` and `igbinary` extensions are optional. Mage-OS uses them for the cache when they're loaded.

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
`/etc/php/8.4/fpm/pool.d/www.conf`, runs as `www-data`: change its `user` and `group`, or add a pool for your user.
Set `pm.max_children` to the number of PHP processes your memory can hold: the memory you give PHP-FPM divided by what
one process uses. The shipped `php-fpm.ini.dist` sets `memory_limit = 756M`, the most one process may take, and
`opcache.memory_consumption = 512`, which all processes share.

## Database

Install MariaDB 11.4 or later, or MySQL 8.4. If your distribution ships an older version, use the vendor's repository
([MariaDB](https://mariadb.org/download/), [MySQL](https://dev.mysql.com/downloads/repo/apt/)). Secure the server with
`sudo mariadb-secure-installation` (MySQL: `sudo mysql_secure_installation`), then create a database and a user for
Mage-OS:

```bash
sudo mariadb <<'SQL'
CREATE DATABASE magento;
CREATE USER 'magento'@'localhost' IDENTIFIED BY 'CHANGE_ME';
GRANT ALL PRIVILEGES ON magento.* TO 'magento'@'localhost';
SQL
```

With MySQL, run `sudo mysql` instead of `sudo mariadb`. On a production server, make `innodb_buffer_pool_size` as large
as your memory allows, ideally larger than the database.

## OpenSearch

Install OpenSearch 3 from the [OpenSearch downloads](https://opensearch.org/downloads.html) and enable the service.
Mage-OS 4.1 uses OpenSearch by default. Elasticsearch 8 still works but is deprecated, and Elasticsearch 7 is no longer
supported. If OpenSearch requires a login, enter the credentials when the `bin/magento install` wizard asks for HTTP
authentication, or pass `--opensearch-enable-auth=1`, `--opensearch-username` and `--opensearch-password` to
`bin/magento setup:install`. Don't expose port 9200 to the internet.

## Web server

Point the web server at the `pub/` directory of the project and pass PHP requests to PHP-FPM. The examples assume the
project is in `/var/www/shop` and PHP-FPM listens on the Debian and Ubuntu default socket for PHP 8.4,
`/run/php/php8.4-fpm.sock`.

### nginx

```bash
sudo apt install nginx
```

Mage-OS ships `nginx.conf.sample` in the project root. It sets the document root to `$MAGE_ROOT/pub`, contains the
rewrite and access rules, and passes PHP requests to an upstream named `fastcgi_backend`. Define both in your server
configuration, for example in `/etc/nginx/sites-available/shop.conf`:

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

Enable the site and reload nginx:

```bash
sudo ln -s /etc/nginx/sites-available/shop.conf /etc/nginx/sites-enabled/shop.conf
sudo nginx -t
sudo systemctl reload nginx
```

Add HTTPS with a certificate, for example from [Let's Encrypt](https://letsencrypt.org/). With Varnish, this server
becomes the backend behind Varnish; [Deploying to production](/docs/{{version}}/production-deployment) shows the ports.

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
    DocumentRoot /var/www/shop/pub

    <Directory /var/www/shop/pub>
        AllowOverride All
        Require all granted
    </Directory>
</VirtualHost>
```

Enable the site and reload Apache:

```bash
sudo a2ensite shop
sudo apachectl configtest
sudo systemctl reload apache2
```

Add HTTPS with a certificate, for example from [Let's Encrypt](https://letsencrypt.org/).

## File ownership and permissions

One user owns the project, runs `bin/magento` and cron, and is the user of the PHP-FPM pool. As that user, make the
directories Mage-OS writes to writable, make `bin/magento` executable, and hide `app/etc/env.php` from other users,
because it holds the database password and the encryption key:

```bash
cd /var/www/shop
find var generated vendor pub/static pub/media app/etc -type f -exec chmod u+w {} +
find var generated vendor pub/static pub/media app/etc -type d -exec chmod u+w {} +
chmod u+x bin/magento
chmod o-rwx app/etc/env.php
```

Don't run `bin/magento` as root. Files it creates would belong to root, and PHP-FPM couldn't write to them.
[File ownership and the document root](/docs/{{version}}/security-features#content-file-ownership-and-the-document-root)
lists what matters for security.

## Related pages

- [System requirements](/docs/{{version}}/system-requirements)
- [Installation guide](/docs/{{version}}/installation-guide): the next step after this page
- [Deploying to production](/docs/{{version}}/production-deployment): Valkey for the cache and sessions, Varnish,
  RabbitMQ, cron, production mode, and the build and deploy sequence
- [Security features](/docs/{{version}}/security-features)
