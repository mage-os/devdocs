---
description: Where Mage-OS 4.0.0 differs from stock Magento Open Source and from what tutorials and AI assistants assume, with known issues and workarounds.
keywords: Mage-OS, Magento Open Source, differences, compiled plugins, interceptors, OpenSearch, Valkey, two-factor authentication, Varnish, known issues
---

# Mage-OS for Magento developers

[TOC]

Mage-OS 4.0.0 is Magento Open Source 2.4.9 plus community fixes, extra modules and changed defaults. Most Magento
documentation, tutorials and AI assistants describe stock Magento, and a few of their instructions fail on Mage-OS or
behave differently. This page lists those differences. Read it before you follow a Magento guide, and give it to your
AI assistant. [Overview of Mage-OS](/docs/{{version}}/overview-of-magento-2) explains the project, and
[Core features](/docs/{{version}}/core-features) lists the modules Mage-OS adds.

## What stays the same

- PHP namespaces and module names (`Magento\Catalog`, `Magento_Catalog`), `bin/magento`, `app/code`, `di.xml`, layout
  XML, `db_schema.xml` and the web APIs work as in Magento 2.4.9.
- Every `mage-os/*` package replaces its `magento/*` counterpart, so a package that requires `magento/framework` or
  `magento/module-catalog` installs without changes.

## Install and requirements

- **PHP 8.3, 8.4 or 8.5.** The `mage-os/product-community-edition` package requires `~8.3.0||~8.4.0||~8.5.0`.
- **Packages come from `https://repo.mage-os.org/`** and are installed to `vendor/mage-os/`. Install a project with
  `composer create-project --repository-url=https://repo.mage-os.org/ mage-os/project-community-edition .`
- **The version command** prints both versions: `bin/magento --version` shows `Mage-OS CLI 4.0.0 (based on Magento 2.4.9)`.
- **An interactive installer** runs with `bin/magento install`. It asks for the environment, database, admin user,
  store, search engine, Redis, RabbitMQ and theme (Hyvä or Luma). `bin/magento setup:install` still works. See the
  [installation guide](/docs/{{version}}/installation-guide).
- **There are no Adobe modules.** `bin/magento module:status` lists no module with "Adobe" in its name, so extensions
  that need the Adobe IMS or Adobe Stock modules don't find them.

## Services

- **Search is OpenSearch.** `--search-engine` accepts `opensearch` and `elasticsearch8`. There is no MySQL search
  engine: `bin/magento setup:upgrade` stops on a store that still uses it.
- **Valkey works as cache and page cache.** `setup:config:set --cache-backend` and `--page-cache` accept `redis` and
  `valkey`. `cache:flush` removes only the keys of this installation, not the whole Valkey or Redis database.
- **Sessions in Valkey need the Redis handler.** `--session-save=valkey` is accepted but stores sessions in PHP's
  file storage (mage-os/mageos-magento2#435). Use `--session-save=redis` with the Valkey host instead.
- **Varnish configuration comes from a bundled module.** `bin/magento varnish:vcl:generate` belongs to
  `elgentos/magento2-varnish-extended`. Pass `--backend-host`, `--backend-port`, `--access-list` and `--grace-period`,
  keep the default `--export-version`, and fix the output with `sed`. See
  [Production deployment](/docs/{{version}}/production-deployment).
- **No database replicas.** An `slave_connection` section in `app/etc/env.php` is ignored. See
  [Basic configuration](/docs/{{version}}/basic-configuration).

## Code and caches

- **Plugins are compiled.** `creatuity/magento2-interceptors` generates the plugin calls into the interceptor
  classes, and the plugin list is kept in `generated/metadata/`. After you add, change or remove a plugin
  declaration, `bin/magento cache:flush` isn't enough:

  ```bash
  rm -rf generated/code/* generated/metadata/*
  bin/magento cache:flush
  ```

  `setup:upgrade` and `setup:di:compile` work as well. See [Plugins](/docs/{{version}}/plugins).
- **There are 16 cache types.** `compiled_plugins`, from the interceptor module, is the extra one.
- **Objects can be lazy.** On PHP 8.4 and later, after `setup:di:compile`, most objects are created when you first use
  them, so a constructor with side effects runs late. Mark such a class with
  `#[\Magento\Framework\ObjectManager\Attribute\NonLazy]`, or set `'lazy_object_loading_disabled' => true` in
  `app/etc/env.php`. See the
  [architectural overview](/docs/{{version}}/overview-of-the-architectural-components).
- **The storefront has eight routers.** Besides `standard` and `cms`, Mage-OS adds routers for `robots.txt`,
  `.well-known/security.txt` and `llms.txt`. CMS pages normally go through the URL rewrite router.
- **Language packages are empty.** The `mage-os/language-*` packages only contain `language.xml` and
  `registration.php`, no translations.
- **Developer mode shows the Ignition error page.** `swissup/module-ignition` renders uncaught exceptions in the
  browser, and developer mode doesn't write them to `var/log/exception.log`. In default and production mode, the error
  page shows a report number and the report is in `var/report/`.

## Admin and API security

- **Two-factor authentication is on by default.** `Magento_TwoFactorAuth` offers several providers, such as Google
  Authenticator, and with `MageOS_PasskeyAuth` passkeys. To turn it off on a development machine, disable both modules together:

  ```bash
  bin/magento module:disable MageOS_PasskeyAuth Magento_TwoFactorAuth
  ```

  On its own, `module:disable Magento_TwoFactorAuth` fails because `MageOS_PasskeyAuth` depends on it. Don't force a
  provider with `config:set --lock-env twofactorauth/general/force_providers`: see the known issues.
- **Admin passwords need 12 characters.** `Aligent_Pci4Compatibility` replaces the password rules with a minimum of 12
  characters. `setup:install` accepts a shorter password, but code that validates one, such as the fixture generator,
  doesn't.
- **API tokens expire after 60 minutes.** The settings are `webapi/jwtauth/admin_expiration` and
  `webapi/jwtauth/customer_expiration`.

## Tools

- **Tests and standards:** PHPUnit 12, `mage-os/magento-coding-standard` for `phpcs --standard=Magento2`, and
  `mage-os/magento2-functional-testing-framework` 4.0.0. See [Unit testing](/docs/{{version}}/unit-testing) and
  [Coding standards](/docs/{{version}}/magento-2-coding-standards).
- **magerun2** ships with Mage-OS: `vendor/bin/n98-magerun2`. It writes settings that `bin/magento config:set` rejects
  to `app/etc/env.php`, with `config:env:set`.
- **Other bundled packages:** `swissup/module-ignition`, `avstudnitz/scopehint2`, `element119/module-custom-admin-logo`
  and `mago-assistant/magento2-mago`, an AI assistant for the Admin.

## Known issues in 4.0.0

These are bugs in Mage-OS 4.0.0. The docs use the workarounds; remove them from your own code when the issue is
fixed. All issues are on [mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2/issues).

| Issue | What happens | Workaround |
|-------|--------------|------------|
| [#435](https://github.com/mage-os/mageos-magento2/issues/435) | `--session-save=valkey` stores sessions in files | Use `--session-save=redis` with the Valkey host. |
| [#437](https://github.com/mage-os/mageos-magento2/issues/437) | The installer offers Elasticsearch 7, and its option to disable 2FA fails | Choose OpenSearch. Disable both 2FA modules as shown above. |
| [#439](https://github.com/mage-os/mageos-magento2/issues/439) | `varnish:vcl:generate` fails or writes a VCL that Varnish rejects | See [Production deployment](/docs/{{version}}/production-deployment). |
| [#440](https://github.com/mage-os/mageos-magento2/issues/440) | `setup:performance:generate-fixtures` stops at "Generating admin users" | Set `<admin_users>0</admin_users>` in a copy of the profile. See [Performance testing](/docs/{{version}}/performance-testing). |
| [#441](https://github.com/mage-os/mageos-magento2/issues/441) | `config:set --lock-env ...force_providers` writes an array to `env.php` and breaks `bin/magento` and the Admin | Run `config:set` without `--lock-env`. |
| [#442](https://github.com/mage-os/mageos-magento2/issues/442) | `migrateDataFromAnotherTable` copies columns by position, and the old table is dropped | Declare the columns in the order of the old table. See [db_schema.xml](/docs/{{version}}/db_schema_xml). |
| [#443](https://github.com/mage-os/mageos-magento2/issues/443) | Async bulk routes with a path parameter return 400 | Send the changes one by one to the async endpoint. See [Web APIs](/docs/{{version}}/overview-of-magento-2-apis). |
| [#444](https://github.com/mage-os/mageos-magento2/issues/444) | `grunt spec` hangs | Install jasmine-core 5. See [JavaScript testing](/docs/{{version}}/javascript-testing). |
| [#445](https://github.com/mage-os/mageos-magento2/issues/445) | `dev:tests:run unit` exits with 1 even when every test passes | Run PHPUnit directly. See [Unit testing](/docs/{{version}}/unit-testing). |
| [#446](https://github.com/mage-os/mageos-magento2/issues/446) | `bin/magento` fails on an empty database when an old `env.php` is present | Move `app/etc/env.php` away before `setup:install`. See [Troubleshooting](/docs/{{version}}/troubleshooting-common-installation-issues). |
