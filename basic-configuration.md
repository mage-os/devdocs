---
description: The main sections of app/etc/env.php, such as the database connection and encryption key, and how to override values with environment variables.
keywords: Mage-OS, env.php, app/etc/env.php, basic configuration, deployment configuration, database connection, environment variables, admin URL, encryption key, crypt key, downloadable domains
---
# Basic configuration

[TOC]

Mage-OS keeps the settings that depend on the environment, such as the database connection, the Admin URL and the
encryption key, in `app/etc/env.php`. This page describes its main sections and how to override values with
[environment variables](#content-environment-variables). Settings you can also change in the Admin live in the database and in
`app/etc/config.php`.

## Environment Configuration in `app/etc/env.php`

The `app/etc/env.php` file is written by the installer and by commands such as `bin/magento setup:config:set`. It's
specific to one environment, so don't commit it.

### Database Connection

The `db` section in `app/etc/env.php` contains the database connection information. Mage-OS uses it to connect to the
database. The following snippet shows the settings that the installer writes:

```php
// app/etc/env.php
return [
    // ...
    'db' => [
        'connection' => [
            'default' => [
                'host' => 'YOUR_DATABASE_HOST',
                'dbname' => 'YOUR_DATABASE_NAME',
                'username' => 'YOUR_DATABASE_USER',
                'password' => 'YOUR_DATABASE_PASSWORD',
                'model' => 'mysql4',
                'engine' => 'innodb',
                'active' => '1',
                'driver_options' => [
                    1014 => false // PDO::MYSQL_ATTR_SSL_VERIFY_SERVER_CERT. @see https://www.php.net/manual/en/ref.pdo-mysql.php
                ]
            ]
        ],
        'table_prefix' => '' // Add a table prefix here if you share this database with other applications. Not recommended.
    ],
    // ...
];
```

> **Note**
> Mage-OS 4.0.0 and 4.1.0 have no read replica support: it reads and writes through the `default` connection. A
> `slave_connection` section under `db` is ignored, even when its host can't be reached. To scale the database, see
> [Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations).

### Backend Front Name

The `backend` section in `app/etc/env.php` contains the backend front name. Mage-OS uses it to build the URL of the Admin. The following snippet shows an example:

```php
// app/etc/env.php
return [
    // ...
    'backend' => [
        'frontName' => 'admin' // To lower the risk of brute-force attacks, change this to something unique.
    ],
    // ...
];
```

### Cryptographic Key

The `crypt` section in `app/etc/env.php` contains the cryptographic key. Mage-OS uses it to encrypt sensitive data,
such as API credentials and other encrypted configuration values. The following snippet shows an example:

```php
// app/etc/env.php
return [
    // ...
    'crypt' => [
        'key' => 'YOUR_CRYPT_KEY'
    ],
    // ...
];
```

> **Note**  
> The `key` value can hold several keys, separated by line breaks. Mage-OS encrypts new data with the last key and can
> still decrypt data that was encrypted with an older one. This lets you change the key without losing access to
> existing encrypted data.

### Directories

Point the document root in your web server configuration to the installation's `pub/` directory.
Mage-OS 4 always uses `pub/`. The installer can still write the deprecated
`directories/document_root_is_pub` flag to `env.php`, but changing it has no effect on the web server.

### Downloadable Domains

The `downloadable_domains` section in `app/etc/env.php` lists the domains that may host the files of downloadable
products when a link points to a URL instead of an uploaded file. The installer adds the domains of your store's base URLs. Manage the list with `bin/magento downloadable:domains:add`, `downloadable:domains:remove`, and
`downloadable:domains:show`. The following snippet shows an example:

```php
// app/etc/env.php
return [
    // ...
    'downloadable_domains' => [
        'localhost'
    ],
    // ...
];
```

### Install Date

The `install` section in `app/etc/env.php` contains the installation date. Mage-OS checks this value to determine
whether the application is installed, so don't remove it. The following snippet shows an example:

```php
// app/etc/env.php
return [
    // ...
    'install' => [
        'date' => 'Thu, 01 Jan 1970 00:00:00 +0000'
    ],
    // ...
];
```

## Environment Variables

Four mechanisms let you set values from the environment, for example in a container or a deployment pipeline. They
differ in what they can change:

| Mechanism | What it changes |
|-----------|-----------------|
| `CONFIG__<SCOPE>__<PATH>` | A system configuration value (**Stores > Configuration**), not `env.php`. |
| `MAGENTO_DC__OVERRIDE` | Whole top-level sections of `env.php`, given as JSON. |
| `#env(NAME, "default")` in `env.php` | A single value, if Mage-OS reads it by its own key. |
| `MAGENTO_DC_<PATH>` | A single value, with the same limit and some more. |

### System configuration

Set `CONFIG__DEFAULT__<PATH>` for the default scope, with the path in upper case and `/` written as `__`. The value
overrides the one in the database. For websites and store views, use `CONFIG__WEBSITES__<WEBSITE CODE>__<PATH>` and
`CONFIG__STORES__<STORE VIEW CODE>__<PATH>`:

```bash
bin/magento config:show general/store_information/name
CONFIG__DEFAULT__GENERAL__STORE_INFORMATION__NAME="Example Shop" bin/magento config:show general/store_information/name
```

If the database holds `Old Name`, the first command prints `Old Name` and the second `Example Shop`.

### Sections of env.php

`MAGENTO_DC__OVERRIDE` holds a JSON object. Each top-level key replaces the whole section of the same name in
`env.php`, so repeat every setting of that section:

```bash
MAGENTO_DC__OVERRIDE='{"backend":{"frontName":"admin-test"}}' bin/magento info:adminuri
```

This prints `Admin URI: /admin-test`. The same works for the `db` section, so you can set the whole connection from the
environment.

### Single values

A string value in `env.php` can name an environment variable, with an optional default for when the variable is empty
or missing:

```php
'backend' => [
    'frontName' => '#env(ADMIN_PATH, "admin")'
],
```

Mage-OS resolves the placeholder where it reads a setting by its own key, such as `backend/frontName`. With
`ADMIN_PATH=shop-admin` the Admin URI is `/shop-admin`, and without the variable it's `/admin`.

A variable named `MAGENTO_DC_<PATH>` does the same without touching `env.php`: write the path in upper case with `/`
as `__`, for example `MAGENTO_DC_INSTALL__DATE`. Mage-OS lowercases the name, so it can't address a key with capital
letters, such as `backend/frontName`.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, neither mechanism reaches the database connection
> ([mageos-magento2#450](https://github.com/mage-os/mageos-magento2/issues/450)). Mage-OS reads `db/connection` as a
> whole, so `#env(DB_HOST, "db")` stays a literal host name and the connection fails with "getaddrinfo for #env(DB_HOST,
> "db") failed", and `MAGENTO_DC_DB__CONNECTION__DEFAULT__HOST` is ignored. Use `MAGENTO_DC__OVERRIDE` with the whole
> `db` section instead.
