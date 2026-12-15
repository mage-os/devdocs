---
description: Move a Magento Open Source 2.4.8 or 2.4.9 project to Mage-OS 4.2.0 with Composer, check it, undo it, and write extension requirements that install on both.
keywords: migrate Magento to Mage-OS, Magento Open Source, Mage-OS 4.2.0, composer, product-community-edition, replace, magento/*, mage-os/*, extension requirements, rollback, Adobe IMS, Adobe Stock, Braintree, Magento_Analytics
---

# Migrate a Magento Open Source project to Mage-OS

[TOC]

Mage-OS 4.2.0 is Magento Open Source 2.4.9 plus community fixes, extra modules
and changed defaults. Composer can satisfy requirements on shared Magento
packages through the `replace` entries of Mage-OS packages. To migrate, change
the project's Composer requirements and run `setup:upgrade` against the existing
database. Keep your modules and `env.php`. This page covers the prerequisites,
the migration commands, verification, rollback and the dependencies to declare
in extensions and themes that support both products.

## What was tested

The procedure was run on two Magento Open Source stores with Composer 2.11.1 and PHP 8.4.27, and the checks below are
from those runs:

- Magento Open Source 2.4.9 with Redis for the cache, the page cache and sessions, and OpenSearch 3.4. It was migrated
  twice from the same state. The first run produced the numbers in the tables. Before the second run, a module in
  `app/code` and a module from a Composer path repository were added. Both were still enabled afterwards, and the steps
  on this page are the ones of that second run.
- Magento Open Source 2.4.8-p5 with file cache and file sessions, and OpenSearch 3.4.

Both stores had MariaDB 11.8 and the sample data of the `small.xml` performance profile: 1200 products, 32 categories,
200 customers and 80 orders. The Magento packages came from `https://mirror.mage-os.org/`, a mirror of the Magento
package repository that needs no Adobe keys. The commands were not run against `repo.magento.com`. Not tried: stores
older than 2.4.8, PHP 8.2, a Hyvä theme, Varnish, RabbitMQ, multiple websites, and a full production-mode deployment
(only `setup:di:compile` ran, on the first 2.4.9 run).

Both runs migrated to Mage-OS 4.0.0. For 4.1.0, the Composer steps were repeated as dry runs on a fresh 2.4.9 and a
fresh 2.4.8-p5 project: the 2.4.8-p5 project stopped with the same `symfony/finder` conflict, and both printed the same
numbers of installs, updates and removals as below. Mage-OS 4.1.0 installs the same packages and modules as 4.0.0;
only the core packages and four bundled modules have newer versions. For 4.2.0, the Composer steps were repeated as a
dry run on a fresh 2.4.9 project, see [Preview the change](#content-2-preview-the-change). The commands on this page
use 4.2.0. The `setup:upgrade` and the checks after it weren't repeated with 4.1.0 or 4.2.0.

## Which Mage-OS release matches which Magento release

For packages shared with Magento Open Source, check which version the Mage-OS
package replaces. For example, `mage-os/framework` 4.2.0 replaces
`magento/framework` 103.0.9, the framework of Magento 2.4.9. Comparing these
versions with the Magento product packages gives the following mapping.

| Magento Open Source | Mage-OS releases |
|---------------------|------------------|
| 2.4.6-p2            | 1.0.0            |
| 2.4.6-p3            | 1.0.1, 1.0.2     |
| 2.4.7-p1            | 1.0.3            |
| 2.4.7-p2            | 1.0.4            |
| 2.4.7-p3            | 1.0.5            |
| 2.4.7-p4            | 1.0.6            |
| 2.4.8               | 1.1.0, 1.1.1     |
| 2.4.8-p1            | 1.2.0            |
| 2.4.8-p2            | 1.3.0, 1.3.1     |
| 2.4.8-p3            | 2.0.0, 2.1.0     |
| 2.4.8-p4            | 2.2.0, 2.2.1, 2.2.2 |
| 2.4.8-p5            | 2.3.0            |
| 2.4.9               | 3.0.0 to 3.6.0, 4.0.0 to 4.2.0 |

Mage-OS releases 3.0.0 to 4.2.0 all sit on Magento 2.4.9, because there was no 2.4.9 patch release when this page was
written. Mage-OS only fixes the latest release (see [Versions and updates](/docs/{{version}}/versions-and-updates)),
so migrate to the latest release. A 2.4.8-p5 store can go straight to 4.2.0, which includes the step up to the 2.4.9
code base. Moving to the Mage-OS release in the table that matches your current Magento release was not tried.

The PHP requirement comes from the package metadata: `mage-os/product-community-edition` 4.2.0 requires
`~8.3.0||~8.4.0||~8.5.0`, while Magento 2.4.8 also allows 8.2. A store on PHP 8.2 needs a PHP upgrade first. The
database, cache and search versions used here are listed under [What was tested](#content-what-was-tested).

## Check before you migrate

### What Mage-OS does not install

Mage-OS 4.2.0 installs 342 modules on a migrated 2.4.9 store, against 366 on Magento Open Source 2.4.9. 47 modules are
gone and 23 are new. These are the 47 that go away:

| Group | Modules |
|-------|---------|
| Adobe IMS | `Magento_AdobeIms`, `Magento_AdobeImsApi`, `Magento_AdminAdobeIms`, `Magento_AdminAdobeImsTwoFactorAuth` |
| Adobe Stock | the eight `Magento_AdobeStock*` modules |
| Advanced Reporting | `Magento_Analytics` and the nine `Magento_*Analytics` modules that depend on it (`Catalog`, `CatalogPageBuilder`, `CmsPageBuilder`, `Customer`, `PageBuilder`, `Quote`, `Review`, `Sales`, `Wishlist`) |
| Marketplace | `Magento_Marketplace` |
| Commerce services | `Magento_DataExporter`, `Magento_QueryXml`, `Magento_ServiceProxy`, `Magento_ServicesConnector`, `Magento_ServicesId`, `Magento_ServicesIdGraphQlServer`, `Magento_ServicesIdLayout`, `Magento_SaaSCommon`, `Magento_SalesDataExporter`, `Magento_StoreDataExporter`, `Magento_GraphQlServer`, `Magento_AdminGraphQlServer` |
| Payment Services | `Magento_PaymentServicesBase`, `Magento_PaymentServicesDashboard`, `Magento_PaymentServicesPaypal`, `Magento_PaymentServicesPaypalGraphQl`, `Magento_PaymentServicesSaaSExport` |
| PayPal Braintree | `PayPal_Braintree` and its six add-on modules (`CustomerBalance`, `GiftCard`, `GiftCardAccount`, `GiftWrapping`, `GraphQl`, `Reward`) |

The last two groups matter most for a live shop. A store that takes payments through Braintree or Payment Services loses
that payment method. Braintree can be added back, see
[Packages Mage-OS does not install](#content-packages-mage-os-does-not-install). `Magento_AdminAnalytics`,
`Magento_GoogleAnalytics` and `Magento_PageBuilderAdminAnalytics` stay.

The 23 new modules are the 15 `MageOS_` modules and eight
bundled modules: `Magento_InventoryStockVisualizer`, `Aligent_Pci4Compatibility`, `AvS_ScopeHint`,
`Creatuity_Interception`, `Element119_CustomAdminLogo`, `Elgentos_VarnishExtended`, `MagoAssistant_Mago` and
`Swissup_Ignition`.

### Which of your packages need them

Ask Composer who requires the packages that go away. Anything other than a `magento/*`, `adobe-commerce/*` or
`paypal/*` package in the output is an extension of yours that needs one of them:

```bash
for p in magento/module-adobe-ims-api magento/module-analytics magento/module-marketplace paypal/module-braintree; do
    composer depends "$p"
done
```

On the 2.4.9 store, only Magento's own packages showed up, for example:

```text
magento/module-catalog-analytics      100.4.6 requires magento/module-analytics (100.4.*)
magento/module-customer-analytics     100.4.6 requires magento/module-analytics (100.4.*)
magento/module-page-builder-analytics 1.6.6   requires magento/module-analytics (*)
...
magento/product-community-edition     2.4.9   requires magento/module-analytics (100.4.9)
```

### Record the baseline

Write down what you compare against later. On the stock 2.4.9 store:

```bash
bin/magento --version
php -r '$c = include "app/etc/config.php"; echo count($c["modules"]), " modules in config.php\n";'
bin/magento cache:status | grep -c ': '
bin/magento indexer:status | grep -c Ready
bin/magento config:show catalog/search/engine
composer show magento/product-community-edition | grep versions
```

```text
Magento CLI 2.4.9
366 modules in config.php
15
14
opensearch
versions : * 2.4.9
```

Also count the rows you care about, for example in `catalog_product_entity`, `customer_entity`, `sales_order` and
`url_rewrite`, and the rows of `setup_module` and `patch_list`. The 2.4.9 store had these totals before the switch:

```text
products  categories  customers  orders  url_rewrites  setup_modules  patches
1200      32          200        80      1234          8              188
```

## Back up

Rehearse the migration and a full restore on a copy first. For the live cutover, enable maintenance mode on every
web node. Pause cron, queue consumers, imports and any integrations that write to the database. Drain in-flight
requests and jobs before taking the snapshot. Keep writers paused until you finish validation or roll back.

```bash
bin/magento maintenance:enable
```

Once writes have stopped, take the backup in Bash. Use a fresh directory outside the web root on protected storage.
The example uses `../backup` and stops if that directory already exists. The dump account must have the privileges
needed to export the database, including its triggers. Use `mysqldump` on MySQL.

```bash
(
    set -euo pipefail
    umask 077
    mkdir ../backup
    cp composer.json composer.lock app/etc/config.php app/etc/env.php ../backup/
    mariadb-dump --single-transaction -h db -u magento -p shop | gzip > ../backup/db.sql.gz.partial
    gzip -t ../backup/db.sql.gz.partial
    mv ../backup/db.sql.gz.partial ../backup/db.sql.gz
)
```

Continue only after the block succeeds. Restore the dump to an empty database on an isolated instance and check its
schema and baseline row counts. Keep that verified backup and the matching configuration files for rollback.

## Switch to Mage-OS

### 1. Change composer.json

Four things change in the root `composer.json`: the repository, the plugin allow list, the product requirement and two
autoload lines. Replace the Magento repository with `https://repo.mage-os.org/` by hand. The 2.4.9 project template
stores `repositories` as a list, and `composer config --unset` can't remove an entry from a list:

```json
"repositories": [
    {
        "type": "composer",
        "url": "https://repo.mage-os.org/"
    }
]
```

Then let Composer change the requirements. Run these in the project root, with `magento/composer` removed only if your
project requires it (the 2.4.9 project did, the 2.4.8-p5 one did not):

```bash
composer config 'allow-plugins.mage-os/*' true
composer remove magento/product-community-edition magento/composer-root-update-plugin \
    magento/composer-dependency-version-audit-plugin magento/composer --no-update
composer remove --dev magento/magento-coding-standard magento/magento2-functional-testing-framework --no-update
composer require mage-os/product-community-edition:4.2.0 mage-os/composer-root-update-plugin:4.2.0 \
    mage-os/composer-dependency-version-audit-plugin:4.2.0 --no-update
composer require --dev mage-os/magento-coding-standard:4.2.0 mage-os/magento2-functional-testing-framework:4.2.0 \
    --no-update
```

Mage-OS ships its own `MageOS\Installer` classes for `bin/magento install`, and the root `composer.json` has to
autoload them. Nothing adds these lines for you: in the 4.0.0 run on the Magento project,
`composer require-commerce mage-os/product-community-edition:4.0.0 --no-update` only added the requirement line to the
root file. Without them every `bin/magento` call stops with
`Class "MageOS\Installer\Console\Command\InstallCommand" not found`. Add one line each to `autoload` and `autoload-dev`:

```json
"autoload": {
    "psr-4": {
        "Magento\\": "app/code/Magento/",
        "Magento\\Framework\\": "lib/internal/Magento/Framework/",
        "Magento\\Setup\\": "setup/src/Magento/Setup/",
        "MageOS\\Installer\\": "setup/src/MageOS/Installer/"
    }
},
"autoload-dev": {
    "psr-4": {
        "MageOS\\Installer\\Test\\": "setup/tests/"
    }
}
```

Keep the other entries of both blocks. The `autoload-dev` block above shows only the new line.

A project from Magento 2.4.8 or older has older `require-dev` pins, such as `phpunit/phpunit` `^10.5` and
`symfony/finder` `^6.4`, that conflict with Mage-OS 4.x. The 2.4.8-p5 project stopped with
`mage-os/magento2-base 4.1.0 requires symfony/finder ^7.4 -> ... conflicts with your root composer.json require (^6.4)`.
Copy the `require-dev` block from the Mage-OS project template into your `composer.json`:

```bash
composer create-project --repository-url=https://repo.mage-os.org/ mage-os/project-community-edition:4.2.0 \
    /tmp/mageos-template --no-install
```

The 2.4.9 store already had the right pins.

### 2. Preview the change

A dry run shows what Composer would do and fails early if an extension can't be resolved. Use the full update, not
`composer update mage-os/product-community-edition --with-all-dependencies`: on the 2.4.8-p5 store the narrow command
failed because the locked `magento/magento-allure-phpunit` required `phpunit/phpunit ^10`.

Magento Open Source 2.4.9 and Mage-OS 4.1.0 and older require `predis/predis` `^2.0`, and Composer 2.9 and later refuse
every 2.x release because of two security advisories
([mageos-magento2#528](https://github.com/mage-os/mageos-magento2/issues/528)). On such a project, `composer update`
stops with "found predis/predis[v2.0.0, ..., v2.4.1] but these were not loaded, because they are affected by security
advisories". The dry run below to Mage-OS 4.2.0, which requires `^3.8`, resolves without ignoring them.

```bash
composer update --with-all-dependencies --dry-run
```

```text
Lock file operations: 429 installs, 3 updates, 412 removals
```

That was a fresh 2.4.9 project and Mage-OS 4.2.0. With 4.0.0 and 4.1.0, the 2.4.9 store printed
`428 installs, 2 updates, 412 removals`, and the 2.4.8-p5 store `438 installs, 47 updates, 419 removals`. The removals
are the `magento/*` packages, which `mage-os/*` replaces, and the packages from the table above. If an extension needs a
package that Mage-OS doesn't have, the dry run stops here with a `Problem` section. See
[Packages Mage-OS does not install](#content-packages-mage-os-does-not-install).

### 3. Install

Delete `vendor/` before you update. On the first run of the 2.4.9 store I ran
`composer update mage-os/product-community-edition --with-all-dependencies` without doing that, and Composer stopped
half-way with this error, after it had already removed the Magento packages:

```text
Plugin initialization failed (Library 'magento/framework' from '.../vendor/mage-os/framework' has been already defined
in '.../vendor/magento/framework'.), uninstalling plugin
    Install of mage-os/inventory-composer-installer failed
```

`composer install` finished the job on a second run. With `vendor/` deleted first, the update finished in one run, in
22 seconds on the 2.4.8-p5 store and in 14 seconds on the second run of the 2.4.9 store:

```bash
rm -rf vendor
composer update --with-all-dependencies
```

```text
Lock file operations: 438 installs, 47 updates, 419 removals
Writing lock file
Installing dependencies from lock file (including require-dev)
Package operations: 643 installs, 0 updates, 0 removals
```

That output is from the 2.4.8-p5 store.

The Composer warnings about abandoned packages are normal. After the update, `composer show magento/framework` finds
nothing, and `composer show mage-os/framework` lists `names : mage-os/framework, magento/framework`.

### 4. Clear the old caches and generated code

The caches still describe the Magento modules. On the 2.4.9 store with Redis, the first `bin/magento` call after the
update stopped with this error, and so did `cache:flush`, because the cache lives in Redis and `cache:flush` itself
needs a working `bin/magento`:

```text
Failed to load core Magento commands: Class "Magento\AdminAdobeIms\Console\Command\AdminAdobeImsEnableCommand" does not
exist in .../vendor/mage-os/framework/Code/Reader/ClassReader.php:34
```

Delete the generated code and the file caches, and flush the Redis or Valkey databases listed under `cache` in
`app/etc/env.php`. Deleting the files alone didn't help. For the database numbers 10 (cache) and 11 (page cache) of that
store:

```bash
rm -rf generated/code/* generated/metadata/* var/cache/* var/page_cache/* var/view_preprocessed/*
redis-cli -h redis -n 10 flushdb
redis-cli -h redis -n 11 flushdb
```

The 2.4.8-p5 store, which has file caches only, had nothing to flush. Check that the command line works:

```bash
bin/magento --version
```

```text
Mage-OS CLI 4.2.0 (based on Magento 2.4.9)
```

### 5. Upgrade the database and rebuild

`app/etc/config.php` still lists the Magento modules at this point. `setup:upgrade` rewrites it, runs the new schema and
data patches, and deletes `generated/code` and `generated/metadata` itself. It took between 4.5 and 5.6 seconds on the
three runs:

```bash
bin/magento setup:upgrade
bin/magento setup:db:status
bin/magento cache:enable compiled_plugins
bin/magento indexer:reindex
```

```text
Upgrade completed successfully.
...
All modules are up to date.
```

Don't run `setup:upgrade --dry-run=true` as a preview. It still rewrites `app/etc/config.php`. That is how Magento
Open Source 2.4.9 behaves as well: it added a new module to `config.php` in a test. `bin/magento setup:db:status` lists
the pending changes without touching anything.

`compiled_plugins` is the cache type of the interceptor module Mage-OS adds. It is disabled after a migration because
`env.php` lists only the 15 cache types of Magento. A new Mage-OS installation enables it.

For a production store, then run `bin/magento setup:di:compile` (9 seconds on the test store) and
`bin/magento setup:static-content:deploy`. See
[Adobe’s single-machine deployment guide](https://experienceleague.adobe.com/en/docs/commerce-operations/configuration-guide/deployment/single-machine).

## Check the result

Compare against the baseline. These are the numbers from the 2.4.9 store, migrated to 4.0.0. With 4.2.0, the version
reads `Mage-OS CLI 4.2.0 (based on Magento 2.4.9)`, and you can expect one more patch, because Automatic Translation
2.4.1 and later add the data patch `DeleteLegacyConfigPaths`:

| Check | Before | After |
|-------|--------|-------|
| `bin/magento --version` | `Magento CLI 2.4.9` | `Mage-OS CLI 4.0.0 (based on Magento 2.4.9)` |
| Modules in `config.php` | 366 | 342, none disabled |
| Installed Composer packages | 622, of which 397 `magento/*` | 638, of which 0 `magento/*` and 371 `mage-os/*` |
| Cache types | 15 | 16, `compiled_plugins` disabled until you enable it |
| Indexers | 14 | 11 |
| `setup_module` rows / patches | 8 / 188 | 9 / 210 |
| Products, categories, customers, orders, URL rewrites | 1200, 32, 200, 80, 1234 | unchanged |
| Search engine | `opensearch` | `opensearch`, same host and index prefix |

What these numbers mean:

- **Version.** On Mage-OS 4.2.0, `composer show mage-os/product-community-edition`
  prints `versions : * 4.2.0`. In PHP, inject
  `Magento\Framework\App\ProductMetadataInterface`. Its `getName()` and
  `getVersion()` return `Magento` and `2.4.9`. To identify the distribution,
  check whether the same object implements
  `Magento\Framework\App\DistributionMetadataInterface`, as the
  [CLI does](https://github.com/mage-os/mageos-magento2/blob/4.2.0/lib/internal/Magento/Framework/Console/Cli.php#L419).
  Then `getDistributionName()` and `getDistributionVersion()` return
  `Mage-OS` and `4.2.0`. Mage-OS 4.2.0 has no default DI preference for the
  distribution interface.
- **Modules.** `bin/magento module:status` lists 342 enabled modules and
  none disabled. The 47 removed modules are gone from `config.php` and the
  23 new ones are enabled. The 2.4.8-p5 store went from 365 to 342 modules.
  On the second run of the 2.4.9 store, the two custom modules were still
  enabled and the count was 344.
- **Indexers.** The three feeds of the removed commerce services are gone: `sales_order_data_exporter`,
  `sales_order_status_data_exporter` and `store_data_exporter`.
- **`env.php`.** `setup:upgrade` doesn't touch it. Database, Redis cache, page cache and session settings stay, and so
  does the search configuration in the database. Only `cache:enable compiled_plugins` adds a line.
- **Search.** `indexer:reindex` created a new index with the same prefix (`migtest_product_1_v3` became
  `migtest_product_1_v4`), and the storefront search found 816 products as before.
- **Leftovers.** `setup_module` keeps the rows of the removed modules, and 26 tables of the removed modules stay in the
  database, for example `adobe_stock_asset`, `braintree_transaction_details`, `data_exporter_uuid`,
  `payment_services_store_data_production_submitted_hash` and `sales_data_exporter_orders`. They did no harm in the
  tests: `setup:db:status` stayed up to date. Drop them only when you are sure that you won't go back.

Then test the store itself. The storefront home page, a search result page, `/admin` and the GraphQL endpoint answered
on both stores, and a GraphQL product search returned `total_count` 816. Place a test order and run the cron jobs, and
test each payment method that you use on the rehearsal store. During cutover, run the read-only checks with maintenance
access for the operator. When the checks pass, disable maintenance on every web node and resume the paused writers.
Record the time writes resume so you can identify later orders and other changes if a rollback is needed.

## The way back

Enable maintenance on every web node, pause background and integration writers and drain in-flight work as before.
Choose the database rollback before changing it. The stock 2.4.9 test store ran on the migrated database with the old
code. Rehearse that option against your own extensions and data. For an exact rollback to the snapshot, confirm that
the restored copy passed the baseline checks. If writes resumed after the snapshot, preserve the current database
and reconcile subsequent orders, payments, stock changes and other writes before switching databases.

Restore the project files and clear the caches. The Redis commands below use the test store’s cache databases.

```bash
bin/magento maintenance:enable
cp ../backup/composer.json ../backup/composer.lock .
composer config 'allow-plugins.mage-os/*' true
rm -rf vendor generated/code/* generated/metadata/* var/cache/* var/page_cache/* var/view_preprocessed/*
composer install
cp ../backup/config.php ../backup/env.php app/etc/
redis-cli -h redis -n 10 flushdb
redis-cli -h redis -n 11 flushdb
bin/magento --version
```

```text
Magento CLI 2.4.9
```

Three details cost time during the test:

- The old `composer.json` doesn't list `mage-os/*` under `allow-plugins`, so Composer refuses to run while the Mage-OS
  plugins are still in `vendor/`: `mage-os/composer-dependency-version-audit-plugin contains a Composer plugin which is
  blocked by your allow-plugins config`.
- Delete `vendor/` here as well. A plain `composer install` on top of the Mage-OS `vendor/` stopped with the same
  `Library 'magento/framework' ... has been already defined` error as the way forward. After a second run it failed with
  `Higher matching version 0.5.0 of magento/magento-composer-installer was found in public repository packagist.org than
  0.4.0 in private https://mirror.mage-os.org`, because the audit plugin was by then installed. With a clean `vendor/`
  the same message is only a warning.
- Restore `env.php` as well as `config.php`, otherwise it still lists `compiled_plugins`.

Choose the procedure you rehearsed while all writers are paused.

- **Keep the migrated database.** On the 2.4.9 test store, `bin/magento setup:upgrade` completed and
  `bin/magento setup:db:status` reported all modules up to date. The extra Mage-OS tables and patch rows remained.
- **Restore the snapshot.** Provision a fresh, empty database on the production database service, for example
  `shop_rollback`. Restore the verified dump into that database with the database credentials for the new target:

  ```bash
  (set -o pipefail; gzip -dc ../backup/db.sql.gz | mariadb -h db -u magento -p shop_rollback)
  ```

  After a successful import, point the restored project’s database connection at that database. Keep the migrated
  database available until you have validated the switch. On the test store, the restored database contained the
  original 8 `setup_module` rows and 188 patches, and `bin/magento setup:db:status` reported all modules up to date.

Verify the database connection, baseline row counts and storefront, Admin and search checks with the old code.
Only after those checks pass and any subsequent writes have been reconciled, run `bin/magento maintenance:disable`
on every web node and resume the paused writers.

## What an extension or theme should require

Look at the `replace` section of the package you use. For example,
`mage-os/framework` 4.2.0 replaces `magento/framework` 103.0.9. The
[alias metapackage](https://repo.mage-os.org/p2/magento/framework.json)
`magento/framework` 103.0.9 on `repo.mage-os.org` also requires
`mage-os/framework` 4.2.0. Modules added by Mage-OS can have
[their own versions](/docs/{{version}}/versions-and-updates#content-version-numbers)
and no Magento counterpart. Also check
[which upstream packages Mage-OS leaves out](#content-packages-mage-os-does-not-install).

```text diagram=composer-replace
mage-os/module-catalog 4.2.0  replaces  magento/module-catalog 104.0.9
                                        ├─ ^104.0     accepts 104.0.9
                                        └─ ^104.0.10  requires a newer patch
```

Throwaway modules and a theme were required against a real Mage-OS 4.0.0 project and against the Magento 2.4.9 project.
The framework, catalog and Luma replacements are the same in 4.1.0 and 4.2.0. The
product metapackage changed as described below the table.

| Extension requires | Mage-OS 4.0.0 project | Magento 2.4.9 project |
|--------------------|-----------------------|-----------------------|
| `magento/framework: ^103.0`, `magento/module-catalog: ^104.0` | installed, module enabled by `setup:upgrade` | installed, module enabled by `setup:upgrade` |
| `magento/theme-frontend-luma: ^100.4`, `magento/framework: ^103.0` (a child theme) | resolves | resolves |
| `mage-os/framework: ^4.0`, `mage-os/module-catalog: ^4.0` | resolves | fails: `mage-os/framework ^4.0 -> could not be found in any version` |
| `magento/product-community-edition: >=2.4.7 <2.4.10` | resolves | resolves |
| `magento/module-catalog: ^104.0.10` | fails: `found magento/module-catalog[104.0.6-p2, ..., 104.0.9] but it does not match the constraint` | fails: no stable version |

The rule that follows:

- **Require `magento/*` packages.** Use the module and framework packages you use, with ranges that contain the versions
  of the Magento releases you support, for example `"magento/framework": "^103.0"` and
  `"magento/module-catalog": "^104.0"`. That installs on both. Require `mage-os/*` packages only for the modules that
  exist only in Mage-OS, such as `mage-os/module-rma`, and then the extension is for Mage-OS only.
- **For a theme, require `magento/theme-frontend-luma: ^100.4`** and not `mage-os/theme-frontend-luma: ^4.0`. A child
  theme with that requirement resolved on both projects.
- **Don't rely on a newer patch version than the one Mage-OS replaces.** The `replace` entry names an exact version,
  not the Mage-OS version: `mage-os/module-catalog` 4.2.0 replaces `magento/module-catalog` 104.0.9, so
  `^104.0.10` can't be satisfied until Mage-OS publishes a release that replaces a newer one.
- **Avoid `magento/product-community-edition` as a requirement.** The product
  packages in Mage-OS 4.1.0 and 4.2.0 replace version 2.4.9. Earlier releases,
  including 4.0.0, have no such `replace` entry. On those releases Composer uses
  the alias metapackage `magento/product-community-edition` 2.4.9, which
  requires the latest Mage-OS release. On a
  project pinned to `mage-os/product-community-edition` `3.6.0`, Composer reported `magento/product-community-edition
  2.4.9 requires mage-os/product-community-edition 4.1.0 -> found mage-os/product-community-edition[4.1.0] but it
  conflicts with your root composer.json require (3.6.0)`. Require the modules you need instead.
- **Keep packages that Mage-OS doesn't install optional.** Put them under `suggest` instead of `require`, and let the
  code check for them at runtime. See the next section. That is a recommendation. It was not run.

## Packages Mage-OS does not install

The product packages of Mage-OS 4.1.0 and 4.2.0 omit
`adobe-commerce/adobe-ims-metapackage` and
`adobe-commerce/os-extensions-metapackage`. They also omit eight modules
that Magento 2.4.9 requires directly (`module-analytics`, `module-marketplace`
and six `*-analytics` modules). What happens when an extension requires one of
those depends on the package. On a Mage-OS 4.0.0 project, with only `repo.mage-os.org` configured (the
`composer require` results were checked again on a 4.1.0 project, where they install the 4.1.0 packages):

| Package | `composer require` result |
|---------|---------------------------|
| `magento/module-analytics`, `magento/module-marketplace` and the other `magento/*-analytics` modules | Installs `mage-os/module-analytics` or `mage-os/module-marketplace`. The modules work: after `setup:upgrade`, `Magento_Analytics` and `Magento_Marketplace` were enabled and `setup:db:status` was up to date. |
| `magento/module-adobe-stock-image-api` | Installs `mage-os/module-adobe-stock-image-api`. |
| `magento/adobe-stock-integration` | Fails. `mage-os/module-adobe-stock-admin-ui` requires `mage-os/module-admin-adobe-ims`, which is not published. |
| `magento/module-adobe-ims-api`, `magento/module-admin-adobe-ims`, `magento/module-adobe-ims` | Fails: `Could not find a matching version of package magento/module-adobe-ims-api`. |
| `magento/services-connector` | Fails with the same message. `magento/module-services-id`, `magento/payment-services`, `magento/module-data-exporter` and the other commerce services packages are not in the package list of `repo.mage-os.org` either. |
| `paypal/module-braintree` | Fails: `Could not find package paypal/module-braintree`. |
| `magento/magento2-base` | Fails. `mage-os/magento2-base` exists but doesn't replace it. |

In a full migration, an extension that requires `magento/module-adobe-ims-api` makes the dry run of the update fail:

```text
Root composer.json requires acme/module-needs-adobe-ims @dev -> satisfiable by acme/module-needs-adobe-ims[1.0.0].
acme/module-needs-adobe-ims 1.0.0 requires magento/module-adobe-ims-api ^2.2 -> found
magento/module-adobe-ims-api[2.2.3] in the lock file but not in remote repositories, make sure you avoid updating this
package to keep the one from the lock file.
```

You have three options:

- **Drop the extension**, or the part of it that needs Adobe IMS, Adobe Stock, Payment Services or the commerce
  services. Mage-OS neither installs those modules nor publishes packages for most of them.
- **Keep the Magento repository for those packages only.** Add it after the Mage-OS repository in `repositories`.
  Composer takes a package from the first repository that has it, so the Mage-OS repository should still win for
  everything it publishes, including the `magento/*` aliases. In a test, with `https://mirror.mage-os.org/` standing in
  for the Magento repository, the dry run of the full update resolved with the extension kept, and
  `composer require magento/module-adobe-ims-api` installed `magento/module-adobe-ims-api` 2.2.3 on a migrated store.
  After `setup:upgrade`, `Magento_AdobeImsApi` was enabled and the database was up to date. The real Magento repository
  needs your Adobe keys in `auth.json`, which was not tested.
- **Install Braintree the same way.** With the Magento repository added, `composer require paypal/module-braintree`
  installed version 4.8.0 and its dependencies, `setup:upgrade` ran, and the seven `PayPal_Braintree*` modules were
  enabled on the Mage-OS store. I didn't test a payment.

## Problems found while testing

These are the places where the procedure didn't go the way the Magento or Mage-OS documentation suggests. The page's
steps contain the workaround for each:

- `composer update` from a project with Magento packages in `vendor/` stops with
  `Library 'magento/framework' ... has been already defined`, and the way back does too. Deleting `vendor/` first avoids
  it.
- The root `composer.json` isn't updated for the `MageOS\Installer` autoload lines, and `composer require-commerce` for
  `mage-os/product-community-edition` leaves the file alone.
- A migrated store with the cache in Redis can't run `bin/magento cache:flush`. Flush Redis directly.
- `compiled_plugins` stays disabled after the migration.
- `composer require magento/adobe-stock-integration` can't be resolved on Mage-OS 4.0.0 and 4.1.0, because a required
  Mage-OS package, `mage-os/module-admin-adobe-ims`, doesn't exist.
- A 2.4.8 project needs the `require-dev` block of the Mage-OS template, and the narrow
  `composer update mage-os/product-community-edition --with-all-dependencies` fails there.
