---
description: Every Mage-OS release with its Magento Open Source base and PHP versions, which release gets fixes, and an upgrade procedure tested on a store.
keywords: Mage-OS versions, Mage-OS releases, Magento Open Source base, supported versions, security releases, Mage-OS upgrade, composer require-commerce, rollback
---
# Versions and updates

[TOC]

Mage-OS fixes only its latest release, so you upgrade often. This page lists every release with its Magento Open Source
base and PHP versions, explains the version numbers, and gives an upgrade procedure that was run on a test store,
with the checks before and after it and the way back.

## Version numbers

Mage-OS releases use `MAJOR.MINOR.PATCH` version numbers. The part that changes tells you what to expect from a
release:

| Release type | Example | What it contains                                                  | Cadence                                       |
|--------------|---------|-------------------------------------------------------------------|-----------------------------------------------|
| Major        | `3.0.0` | New features, dependency changes, and system requirement updates | About twice a year (around April and October) |
| Minor        | `3.6.0` | Security patches and compatibility updates                       | After each upstream security release          |
| Patch        | `2.2.1` | Critical fixes that can't wait for the next minor release         | As needed                                     |

Check the package's own `composer.json` before choosing a version constraint.
For instance, `mage-os/framework` 4.2.0 declares that it replaces
`magento/framework` 103.0.9. An extension requiring `magento/framework` `^103.0`
can use that version.

Modules developed separately can have their own versions. In Mage-OS 4.2.0,
[`mage-os/product-community-edition`](https://repo.mage-os.org/p2/mage-os/product-community-edition.json)
requires `mage-os/module-rma` 2.6.2 and `mage-os/module-passkey-auth` 1.0.2.
Neither module declares a Magento replacement. Use
`composer show --locked mage-os/module-rma` to check the version in your
project.
[Migrate from Magento Open Source](/docs/{{version}}/migrate-magento-open-source-to-mage-os) explains what an extension
should require.

## Releases

| Mage-OS | Released | Magento Open Source base | PHP |
|---------|----------|--------------------------|-----|
| 4.2.0 | 2026-12-14 | 2.4.9 | 8.3, 8.4, 8.5 |
| 4.1.0 | 2026-12-01 | 2.4.9 | 8.3, 8.4, 8.5 |
| 4.0.0 | 2026-10-30 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.6.0 | 2026-10-14 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.5.0 | 2026-09-08 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.4.0 | 2026-08-11 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.3.0 | 2026-08-05 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.2.0 | 2026-07-14 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.1.0 | 2026-06-18 | 2.4.9 | 8.3, 8.4, 8.5 |
| 3.0.0 | 2026-05-19 | 2.4.9 | 8.3, 8.4, 8.5 |
| 2.3.0 | 2026-05-14 | 2.4.8-p5 | 8.2, 8.3, 8.4 |
| 2.2.2 | 2026-04-16 | 2.4.8-p4 | 8.2, 8.3, 8.4 |
| 2.2.1 | 2026-03-18 | 2.4.8-p4 | 8.2, 8.3, 8.4 |
| 2.2.0 | 2026-03-11 | 2.4.8-p4 | 8.2, 8.3, 8.4 |
| 2.1.0 | 2026-01-20 | 2.4.8-p3 | 8.2, 8.3, 8.4 |
| 2.0.0 | 2025-10-16 | 2.4.8-p3 | 8.2, 8.3, 8.4 |
| 1.3.1 | 2025-09-11 | 2.4.8-p2 | 8.2, 8.3, 8.4 |
| 1.3.0 | 2025-08-15 | 2.4.8-p2 | 8.2, 8.3, 8.4 |
| 1.2.0 | 2025-06-17 | 2.4.8-p1 | 8.2, 8.3, 8.4 |
| 1.1.1 | 2025-04-23 | 2.4.8 | 8.2, 8.3, 8.4 |
| 1.1.0 | 2025-04-15 | 2.4.8 | 8.2, 8.3, 8.4 |
| 1.0.6 | 2025-02-13 | 2.4.7-p4 | 8.1, 8.2, 8.3 |
| 1.0.5 | 2024-11-05 | 2.4.7-p3 | 8.1, 8.2, 8.3 |
| 1.0.4 | 2024-08-20 | 2.4.7-p2 | 8.1, 8.2, 8.3 |
| 1.0.3 | 2024-07-23 | 2.4.7-p1 | 8.1, 8.2, 8.3 |
| 1.0.2 | 2024-07-18 | 2.4.6-p3 | 8.1, 8.2, 8.3 |
| 1.0.1 | 2023-10-10 | 2.4.6-p3 | 8.1, 8.2 |
| 1.0.0 | 2023-10-09 | 2.4.6-p2 | 8.1, 8.2 |

Where the columns come from:

- **Released** is the date of the release tag in [mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2).
- **Magento Open Source base** comes from the `magento/*` versions that the release's packages replace, as on the
  migration page. The package metadata of 1.0.2 names 2.4.7-p1, but its packages replace the 2.4.6-p3 versions.
- **PHP** is the `php` requirement of `mage-os/product-community-edition` on `repo.mage-os.org`.

[System requirements](/docs/{{version}}/system-requirements) lists the database, search, cache and queue versions of
the current release.

## Supported versions

Mage-OS is maintained by a community-run nonprofit organization. It provides security patches and updates for the
**latest release only**, as stated under "Version Support" on the [releases page](https://mage-os.org/product/releases)
and in the README of [mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2). Older releases receive no
fixes, so upgrade promptly to keep your store secure.

A release stops receiving fixes as soon as the next one ships. This includes major versions: once a new major version
is out, the previous major version receives no more fixes. Plan for a major upgrade about twice a year.

The [releases page](https://mage-os.org/product/releases) lists the latest release and the release notes of every
version. The [roadmap](https://mage-os.org/product/roadmap) shows what's planned next.

## Security releases

Adobe publishes security patches for Magento Open Source on the second Tuesday of each month. Mage-OS usually publishes
a matching minor release within days. Critical vulnerabilities are fixed in an emergency patch release when needed.

To report a vulnerability, see [Reporting security issues](/docs/{{version}}/reporting-security-issues).

## Check your version

```bash
bin/magento --version
```

```text
Mage-OS CLI 4.2.0 (based on Magento 2.4.9)
```

The command prints the Mage-OS release and the Magento Open Source release it is based on.
`composer show mage-os/product-community-edition` prints the same release in its `versions` line.

## Before you upgrade

- **Back up** the database and the files, at least `composer.json`, `composer.lock`, `app/etc/config.php` and
  `app/etc/env.php`, and test the upgrade in a staging environment first.
- **Check the system requirements** of the target release. A major release can raise them: 3.0.0 dropped PHP 8.2, so a
  store on PHP 8.2 needs a PHP upgrade before it can move from 2.3.0 to 3.0.0 or later.
- **Read the [release notes](https://mage-os.org/product/releases/)** for the versions you are upgrading through.
- **Check Valkey sessions** before upgrading to [4.2.0](https://mage-os.org/releases/2026-12-14-mage-os-4-2-0-release/).
  If `session/save` in `app/etc/env.php` is `valkey`, check the host, port and database under `session/valkey`.
  In 4.0.0 and 4.1.0, setup could leave the defaults (`127.0.0.1:6379`, database `2`) in place and PHP stored
  sessions in files. From 4.2.0 the store connects to the configured Valkey server. File sessions don't carry over,
  so customers and admins must sign in again.
  Stores using the `redis` session handler with a Valkey server can keep that configuration.
- **Preview the Composer changes.** After the `require-commerce` step below, `composer update --dry-run` shows what
  would change and stops with a `Problem` section when an extension doesn't allow the new versions.
- **Switch to OpenSearch** if the store uses another search engine, as described below.
- **Upgrade to 4.2.0 or later.** Mage-OS 4.1.0 and older require `predis/predis` `^2.0`, and every 2.x release has a
  security advisory. Composer 2.9 and later refuse such versions, so `composer update` to one of these releases stops
  with "found predis/predis[v2.0.0, ..., v2.4.1] but these were not loaded, because they are affected by security
  advisories" ([mageos-magento2#528](https://github.com/mage-os/mageos-magento2/issues/528)). Mage-OS 4.2.0 requires
  `^3.8` and resolves without that error. To stay on an older release, ignore the two advisories in `composer.json`.
  That is only reasonable when the PHP extension `redis` is installed, so predis is never loaded:

  ```bash
  composer config --json --merge policy.advisories.ignore-id \
      '{"PKSA-f9j7-4qg7-xnh7": "predis unused: phpredis is installed",
        "PKSA-b567-hr8h-6y87": "predis unused: phpredis is installed"}'
  ```

  Remove the entries after the upgrade to 4.2.0.

### Stores that don't use OpenSearch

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

## Upgrade

Projects created from the Mage-OS project template pin exact versions in `composer.json`: the product package, the
plugins `mage-os/composer-root-update-plugin` and `mage-os/composer-dependency-version-audit-plugin`, and under
`require-dev` `mage-os/magento-coding-standard` and `mage-os/magento2-functional-testing-framework`.
`composer require-commerce`, a command of the root update plugin, sets all five to the new version. Replace `4.2.0`
with the version you're upgrading to:

```bash
bin/magento maintenance:enable
composer require-commerce mage-os/product-community-edition:4.2.0 --no-update
composer update
bin/magento setup:upgrade
bin/magento setup:di:compile
bin/magento setup:static-content:deploy -f
bin/magento cache:flush
bin/magento maintenance:disable
```

`setup:di:compile` and `setup:static-content:deploy` are needed in production mode. In developer mode the store builds
both on demand, so you can leave them out. To upgrade a production store without a long maintenance window, build the
code before you switch, as described in [Deploying to production](/docs/{{version}}/production-deployment).

This upgrade from 4.1.0 to 4.2.0 ran on a developer-mode store with Valkey, RabbitMQ and OpenSearch. Every command
succeeded: `composer update` updated 361 packages and installed or removed none, and afterwards `bin/magento --version`
printed `Mage-OS CLI 4.2.0 (based on Magento 2.4.9)` and `bin/magento setup:db:status` printed
`All modules are up to date.` The same upgrade from 4.0.0 to 4.1.0 ran on a store with 1,200 products. Before
`setup:upgrade` and `cache:flush`, the version still printed the old release. Two shortcuts failed on that store:

- `composer require mage-os/product-community-edition:4.1.0 --no-update` changes only the product line and prints an
  error recommending `require-commerce`. `composer update` then fails, because the product package requires the audit
  plugin in the same version, which is still pinned to the old one.
- `composer update mage-os/product-community-edition --with-all-dependencies` fails even after `require-commerce`,
  because the root update plugin and the two `require-dev` packages are root requirements of their own. Run the full
  `composer update`. It also updates the other packages within their constraints, which is why you test it first.

A separate test upgraded a fresh 3.6.0 store directly to 4.1.0 on PHP 8.4
with MariaDB 11.8, OpenSearch 3.4 and file sessions. `require-commerce`
updated all five pins and added `inchoo/magento-bricklayer`. Composer
reported 37 installs, 362 updates and two removals. After `setup:upgrade`
and `cache:flush`, the CLI reported 4.1.0, `setup:db:status` reported
`All modules are up to date.` and all indexers rebuilt successfully.
This historical test used the two project-specific Predis exceptions
above. The 4.2.0 target resolves without those exceptions.

`require-commerce` rewrites `composer.json` with four-space indentation. Apart from that it changes only the versions
and what the project template of the new release changed.

## After the upgrade

```bash
bin/magento --version
bin/magento setup:db:status
```

The first command prints the new release. The second prints `All modules are up to date.` when `setup:upgrade` has
applied every schema and data change. Then open the storefront and the Admin, and run your own tests.

## Roll back

To go back to the previous release, restore it in this order:

1. Put back `composer.json`, `composer.lock` and `app/etc/config.php` from the backup.
2. Run `composer install`, so that `vendor/` matches the restored lock file. Restoring the two Composer files doesn't
   change `vendor/`.
3. Import the database backup.
4. Run `bin/magento setup:upgrade` and `bin/magento cache:flush`.

Keep that order. A `setup:upgrade` that runs after the database import but before `composer install` applies the schema
and data patches of the newer release to the restored database again.

## Frequently asked questions

### Which Magento Open Source release is my Mage-OS release based on?

`bin/magento --version` prints both, for example `Mage-OS CLI 4.2.0 (based on Magento 2.4.9)`. The release table above
lists the base of every release.

### Can I skip releases when I upgrade?

Yes. `require-commerce` takes the target release. A fresh 3.6.0 store
upgraded directly to 4.1.0, including the database changes. Check the
system requirements of the target release first.

### Why does composer update fail after composer require mage-os/product-community-edition?

The project template pins the two Composer plugins and two `require-dev` packages to the same release as the product
package. `composer require` changes only the product line, so the old pins conflict with it. Use
`composer require-commerce`, which updates all of them.

### Does an older release still get security fixes?

No. Mage-OS fixes only the latest release, including across major versions. Upgrade to the latest release to get a fix.

### What can a minor release change for my extensions?

A minor release brings fixes and keeps the system requirements of its major release. 4.1.0, for example, has the same
packages, PHP versions and Magento Open Source base as 4.0.0. Bundled modules and libraries can still change: in 4.1.0,
RMA 2.6 gives its email sender a new constructor argument, and 4.2.0 moves `predis/predis` from 2.4 to 3.8 and Mago
from 1.1 to 1.2. Run your tests after every upgrade.
