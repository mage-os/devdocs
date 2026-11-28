---
description: Learn how Mage-OS stores environment-specific settings in app/etc/env.php, including the database connection, admin URL, encryption key, downloadable domains, and installation date.
keywords: Mage-OS, Magento 2, env.php, app/etc/env.php, basic configuration, deployment configuration, database connection, admin URL, encryption key, crypt key, downloadable domains
---
# Basic Configuration

[TOC]

## Introduction

Magento 2, a versatile eCommerce platform, offers extensive configurability to meet the needs of developers. This
document covers `app/etc/env.php`, the file that holds the environment-specific settings of an installation.

## Environment Configuration in `app/etc/env.php`

The `app/etc/env.php` file is pivotal for environment-specific configurations. It stores settings such as database
connection information, backend front name, cryptographic key, and more.

### Database Connection

The `db` section in `app/etc/env.php` contains the database connection information. It is used by Magento to connect to
the database. The following snippet shows the default database connection settings:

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
                'initStatements' => 'SET NAMES utf8;',
                'active' => '1',
                'driver_options' => [
                    // Add your PDO driver options here. @see https://www.php.net/manual/en/ref.pdo-mysql.php
                ]
            ]
        ],
        'table_prefix' => '' // Add a table prefix here if you are sharing this database with other applications. Not recommended...
    ],
    // ...
];
```

### Backend Front Name

The `backend` section in `app/etc/env.php` contains the backend front name. It is used by Magento to access the backend
area. The following snippet shows an example:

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

The `crypt` section in `app/etc/env.php` contains the cryptographic key. It is used by Magento to encrypt sensitive data,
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
> The `key` value can hold several keys, separated by line breaks. Magento encrypts new data with the last key and can
> still decrypt data that was encrypted with an older one. This lets you change the key without losing access to
> existing encrypted data.

### Directories

The `directories` section in `app/etc/env.php` only has one child element, `document_root_is_pub`. It is used by Magento
to determine whether the document root is the `pub` directory. The following snippet shows the default value:

```php
// app/etc/env.php
return [
    // ...
    'directories' => [
        'document_root_is_pub' => true
    ],
    // ...
];
```

### Downloadable Domains

The `downloadable_domains` section in `app/etc/env.php` lists the domains that may host the files of downloadable
products when a link points to a URL instead of an uploaded file. Magento adds the domains of your store's base URLs
during installation. Manage the list with `bin/magento downloadable:domains:add`, `downloadable:domains:remove`, and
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

The `install` section in `app/etc/env.php` contains the installation date. Magento checks this value to determine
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
