---
description: The Mage-OS project root directory by directory, with what Composer and Mage-OS write, what must be writable in each mode and what belongs in Git.
keywords: Mage-OS, directory structure, project root, app/etc, env.php, config.php, pub, var, generated, vendor, file permissions, gitignore
---

# Directory structure

[TOC]

This page describes the project root that `composer create-project` installs for Mage-OS 4.1, what each directory
holds, who writes to it and whether it belongs in version control. For the files inside a module, theme or language
pack, see [Component types](/docs/{{version}}/component-types).

## The project root

```text
.
├── app/
│   ├── autoload.php
│   ├── bootstrap.php
│   └── etc/
│       ├── config.php
│       ├── db_schema.xml
│       ├── di.xml
│       ├── env.php
│       ├── NonComposerComponentRegistration.php
│       ├── registration_globlist.php
│       └── vendor_path.php
├── bin/
│   └── magento
├── dev/
│   ├── tests/
│   └── tools/
├── generated/
│   ├── code/
│   └── metadata/
├── lib/
│   ├── internal/
│   └── web/
├── phpserver/
├── pub/
│   ├── errors/
│   ├── media/
│   ├── static/
│   ├── cron.php
│   ├── get.php
│   ├── health_check.php
│   ├── index.php
│   └── static.php
├── setup/
├── var/
├── vendor/
├── .editorconfig
├── .gitignore.sample
├── .htaccess
├── .htaccess.sample
├── .php-cs-fixer.dist.php
├── .user.ini
├── auth.json.sample
├── CHANGELOG.md
├── composer.json
├── composer.lock
├── COPYING.txt
├── grunt-config.json.sample
├── Gruntfile.js.sample
├── LICENSE.txt
├── LICENSE_AFL.txt
├── nginx.conf.sample
├── package.json.sample
└── SECURITY.md
```

Most directories also contain an `.htaccess` file that denies or limits web access under Apache; the tree leaves them
out. A new installation has no `app/code`, `app/design` or `app/i18n` directory: create them for your first local
module, theme or language pack.

`composer.json` and `composer.lock` belong to your project. Almost everything else outside `app/etc/config.php`,
`app/etc/env.php`, `generated/`, `pub/media/`, `pub/static/`, `var/` and `vendor/` is copied from the
`mage-os/magento2-base` package. Composer copies these files again whenever it installs or updates that package, and
`"magento-force": "override"` in `composer.json` makes it overwrite local changes. Don't edit `pub/index.php`,
`.htaccess` or `nginx.conf.sample` in place: copy a sample to a new name and change the copy.

## What each directory is for

| Path | Contents | Written by | In `.gitignore.sample` |
|------|----------|------------|------------------------|
| `app/code/` | Local modules, `app/code/<Vendor>/<Module>` | You | Tracked |
| `app/design/` | Local themes, `app/design/<area>/<Vendor>/<theme>` | You | Tracked |
| `app/i18n/` | Language packs not installed with Composer, `app/i18n/<Vendor>/<package>` | You | Tracked |
| `app/etc/` | Installation configuration, see [app/etc](#content-appetc) | Installer, `bin/magento`, Composer | `env.php` ignored, the rest tracked |
| `bin/` | `bin/magento`, the command line tool | Composer | Tracked |
| `dev/` | Test configuration and frameworks (`dev/tests`), Grunt configuration and tools (`dev/tools`) | Composer | Ignored |
| `generated/` | Generated classes and compiled configuration | Mage-OS, `setup:di:compile` | Ignored (build output) |
| `lib/` | Front-end libraries used by Luma and the Admin (`lib/web`: jQuery, RequireJS, Knockout, the `mage` scripts) and fonts (`lib/internal`) | Composer | Tracked |
| `phpserver/` | Router script for PHP's built-in web server, for local development only | Composer | Tracked |
| `pub/` | The web server's document root, see [pub](#content-pub) | Composer, Mage-OS | Entry points tracked; `media/` and `static/` ignored |
| `setup/` | The `setup:*` commands (`setup/src/Magento/Setup`), the `bin/magento install` wizard (`setup/src/MageOS/Installer`) and the performance toolkit profiles | Composer | Tracked |
| `var/` | Runtime data: logs, reports, caches, sessions, temporary files, see [var](#content-var) | Mage-OS | Ignored |
| `vendor/` | Composer packages, see [vendor](#content-vendor) | Composer | Ignored |

Copy `.gitignore.sample` to `.gitignore` when you put the project under Git. Besides the paths in the table, it
ignores `auth.json`, the files you create from the Grunt samples (`Gruntfile.js`, `package.json`,
`grunt-config.json`), `node_modules/` and the sitemap and `robots.txt` files in `pub/`. Upgrades don't change your
`.gitignore`, so compare it with `.gitignore.sample` after an upgrade.

## Writable directories and build output

The user that runs PHP-FPM, cron and `bin/magento` needs write access to these directories. Which ones depends on the
deploy mode:

| Directory | Developer and default mode | Production mode |
|-----------|----------------------------|-----------------|
| `var/` | Writable | Writable |
| `pub/media/` | Writable | Writable |
| `app/etc/` | Writable while Mage-OS changes `config.php` or `env.php` | Same |
| `generated/` | Writable: Mage-OS generates a class when it is first needed | Build output of `bin/magento setup:di:compile` |
| `pub/static/` | Writable: Mage-OS creates a static file when it is first requested | Build output of `bin/magento setup:static-content:deploy` |

The installer checks `app/etc/`, `var/` and `pub/media/` in every mode, and `generated/` and `pub/static/` only outside
production mode. In production mode, build `generated/` and `pub/static/` once and deploy them, as described in
[Deploying to production](/docs/{{version}}/production-deployment). Mage-OS writes to `app/etc/` during installation,
for commands such as `setup:config:set`, `config:set --lock-env`, `app:config:dump`, `module:enable`, `cache:enable` and
`deploy:mode:set`, and when an Admin user enables or disables a cache type. To set the owner and permissions, see
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration). Mage-OS creates files with the
umask `002`, unless a `magento_umask` file in the project root sets another value.

Three directories hold build output that Mage-OS can always create again. Never edit files in them:

- `generated/code/` holds factories, proxies, interceptors and other generated classes. `generated/metadata/` holds
  the compiled dependency injection configuration from `setup:di:compile` and the compiled plugin lists. Mage-OS
  compiles plugin calls into the interceptors, so after you add, change or remove a plugin, delete
  `generated/code/*` and `generated/metadata/*` and flush the cache, as described in
  [Plugins](/docs/{{version}}/plugins).
- `pub/static/` holds the theme files, JavaScript and CSS that browsers load. In developer mode, many of them are
  symbolic links to the source files, so never copy a developer-mode `pub/static/` to another server.
- `var/view_preprocessed/` holds the sources that Mage-OS preprocesses before it writes them to `pub/static/`, such as
  the LESS files of Luma themes, and minified templates.

`bin/magento setup:upgrade` without `--keep-generated` empties `generated/code/`, `generated/metadata/`, `pub/static/`
and `var/view_preprocessed/`.

## app/etc

| File | Contents | Written by | In Git |
|------|----------|------------|--------|
| `env.php` | Database connection, encryption key (`crypt/key`), Admin URL path, cache, session and queue connections, `MAGE_MODE`, settings locked for this environment | `setup:install`, `setup:config:set`, `config:set --lock-env`, `cache:enable`, `cache:disable`, `deploy:mode:set` | No |
| `config.php` | Enabled and disabled modules, plus the scopes, themes and settings you export or lock for every environment | `setup:install`, `module:enable`, `module:disable`, `app:config:dump`, `config:set --lock-config` | Yes |
| `di.xml` | Global dependency injection configuration of the framework | Composer | Yes |
| `db_schema.xml` | The `patch_list` table, which records applied data and schema patches | Composer | Yes |
| `registration_globlist.php` | Glob patterns for the `registration.php` files of local components | Composer | Yes |
| `NonComposerComponentRegistration.php` | Includes every file that matches those patterns; `composer.json` loads it under `autoload.files` | Composer | Yes |
| `vendor_path.php` | The path of the `vendor/` directory, which `app/autoload.php` reads | Composer plugin `mage-os/magento-composer-installer` | Yes |

Configure behaviour in a module's own `etc/di.xml`, not in `app/etc/di.xml`, which Composer overwrites. To keep settings
in `config.php` and `env.php`, see [Deploying to production](/docs/{{version}}/production-deployment), and for
environment variables, see [Basic configuration](/docs/{{version}}/basic-configuration). When `bin/magento install`
replaces an existing `env.php`, it saves the old file as `app/etc/env.php.backup.<date>.php`. The backup holds the same
credentials and `.gitignore.sample` doesn't ignore it ([#496](https://github.com/mage-os/mageos-magento2/issues/496)),
so delete it or move it out of the project.

`app/bootstrap.php`, next to `app/etc/`, is loaded by every entry point. It checks the PHP version, registers the
autoloader from `app/autoload.php` and sets the umask.

## pub

Point the web server's document root to `pub/`, so the rest of the project can't be reached over HTTP.

| Path | Purpose |
|------|---------|
| `index.php` | Entry point for the storefront, the Admin, REST, SOAP and GraphQL. |
| `static.php` | Creates a missing file in `pub/static/` when a browser requests it. The web server rewrites requests for missing `/static/` files to it. In production mode, a file that wasn't deployed returns 404. |
| `get.php` | Serves media files that are missing in `pub/media/`: it copies them from database media storage, creates a missing resized product image, or returns a placeholder. |
| `health_check.php` | Returns HTTP 200 when the database and the cache storage respond, and 500 otherwise. Use it for load balancer checks. |
| `cron.php` | Runs cron over HTTP. `nginx.conf.sample` doesn't allow it; run `bin/magento cron:run` from the crontab instead, as described in [Cron jobs](/docs/{{version}}/cron-jobs). |
| `errors/` | The pages for 404, 503 (maintenance mode) and error reports, with `local.xml.sample` to configure them. |
| `media/` | Uploaded files: product and category images, CMS images, CAPTCHA images, import files. Keep it on the server and in your backups, not in Git. |
| `static/` | Build output, see above. |

## var

| Path | Contents |
|------|----------|
| `var/log/` | Log files such as `system.log`, `exception.log` and `debug.log`. See [Logging](/docs/{{version}}/logging). |
| `var/report/` | Error reports. In default and production mode, the error page shows a report number, which is the file name here. |
| `var/cache/`, `var/page_cache/` | Cache and full page cache, when they use the default file backend. With Valkey, Redis or Varnish they stay empty. See [Cache management](/docs/{{version}}/cache-management). |
| `var/session/` | Sessions, when they are saved in files (the default). |
| `var/view_preprocessed/` | Build output, see above. |
| `var/export/` | Files exported in **System > Data Transfer > Export**. |
| `var/importexport/`, `var/import_history/` | Uploaded import files and the history of imports. |
| `var/tmp/` | Temporary files. |
| `var/.maintenance.flag` | Exists while maintenance mode is on. `bin/magento maintenance:enable` creates it and `maintenance:disable` deletes it. |
| `var/.maintenance.ip` | IP addresses that can still use the store in maintenance mode. `maintenance:enable --ip=<address>` and `maintenance:allow-ips` write it; `maintenance:disable` keeps it, and `maintenance:allow-ips --none` deletes it. |

Mage-OS creates these paths when it first needs them. Everything in `var/` belongs to the server: don't commit it, and
in a release-based deployment, share it between releases so that maintenance mode and logs apply to the live store.

## vendor

Composer installs every package in `vendor/<vendor>/<package>`: the Mage-OS framework in `vendor/mage-os/framework`,
the core modules in `vendor/mage-os/module-*`, the default themes in `vendor/mage-os/theme-*`, and third-party
extensions under their own vendor name. Command line tools such as `phpunit`, `phpcs` and `n98-magerun2` are in
`vendor/bin/`. The production PHP settings that Mage-OS ships are in `vendor/mage-os/magento2-base/php-fpm.ini.dist` and
`php-cli.ini.dist`; see [System requirements](/docs/{{version}}/system-requirements).

Never edit files in `vendor/`: Composer replaces them on the next install or update. Change core behaviour from your
own module with a plugin, an observer, a preference or layout XML. Code you write for one project goes in `app/code`
or `app/design`; code you reuse across projects belongs in its own Composer package, which then lands in `vendor/`.
See [Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

## Frequently asked questions

### Can I edit pub/index.php, .htaccess or nginx.conf.sample?

Not in place. These files come from the `mage-os/magento2-base` package, and Composer overwrites them when it installs
or updates that package. Copy `nginx.conf.sample` or `.htaccess.sample` to a file of your own and include or change the
copy.

### Why is there no app/code directory after installation?

Mage-OS installs all its modules with Composer in `vendor/`, so a new project has no local modules. Create
`app/code/<Vendor>/<Module>` for your first module; `app/etc/NonComposerComponentRegistration.php` finds its
`registration.php` without further configuration.

### Which directories can I delete to fix a stale build?

`generated/code/`, `generated/metadata/`, `pub/static/` (keep its `.htaccess`) and `var/view_preprocessed/` hold build
output that Mage-OS creates again, in developer and default mode on the next request. In production mode, rebuild them
with `bin/magento setup:di:compile` and `bin/magento setup:static-content:deploy` instead of deleting them on a live
store.

### Should app/etc/config.php be in Git?

Yes. It lists the enabled modules and the settings shared by every environment, and a build without a database needs
it. Keep `app/etc/env.php` out of Git, because it holds the database password and the encryption key.

### Where does a Composer-installed extension end up?

In `vendor/<vendor>/<package>`, for example `vendor/mage-os/module-rma`. Its module name and namespace come from its
`registration.php`, not from the directory name, and `bin/magento module:status` lists it once Composer has installed
it.
