---
description: Websites, stores and store views in Mage-OS 4 code and configuration. Inheritance, ScopeConfigInterface, StoreManager, emulation, CLI, cron, REST, GraphQL.
keywords: Mage-OS, scope, website, store, store view, ScopeConfigInterface, isSetFlag, StoreManagerInterface, store emulation, config:set, CONFIG__, MAGE_RUN_CODE, price scope
---

# Scopes: websites, stores and store views

[TOC]

A Mage-OS installation can serve several shops. Websites, stores and store views divide it, and nearly everything that
varies between shops is a value in a scope: configuration, product and category attributes, prices and customer
accounts. This page is about the code side: what the levels are called in PHP and in the database, how a configuration
value is inherited and read, which scope a request, a CLI command or a cron job runs in, and how to run code for
another store view. For what the levels mean for a shop owner, see
[Overview of Mage-OS](/docs/{{version}}/overview-of-mage-os).

Everything on this page was run on Mage-OS 4.0.0 in developer mode with this setup, which the examples refer to. Mage-OS
4.1.0 and 4.2.0 don't change the code this page covers.

| Level | Website `base` (ID 1) | Website `docs_b2b` (ID 2) |
|-------|-----------------------|---------------------------|
| Store | `main_website_store` (ID 1) | `docs_b2b_store` (ID 2) |
| Store views | `default` (ID 1), `docs_fr` (ID 3) | `docs_b2b_en` (ID 2) |

```bash
bin/magento store:list
```

```text
+----+------------+----------+--------------------+-------------+------------+-----------+
| ID | Website ID | Group ID | Name               | Code        | Sort Order | Is Active |
+----+------------+----------+--------------------+-------------+------------+-----------+
| 0  | 0          | 0        | Admin              | admin       | 0          | 1         |
| 1  | 1          | 1        | Default Store View | default     | 0          | 1         |
| 2  | 2          | 2        | Docs B2B English   | docs_b2b_en | 0          | 1         |
| 3  | 1          | 1        | French             | docs_fr     | 0          | 1         |
+----+------------+----------+--------------------+-------------+------------+-----------+
```

`bin/magento store:website:list` lists the websites. A new installation has only `base` and `default`.

## Names in the Admin, in code and in the database

The Admin calls the three levels website, store and store view. The code calls them website, group and store, so a
"store" in code is a store view:

| Admin | Data interface | Table | Repository | `StoreManagerInterface` |
|-------|----------------|-------|------------|-------------------------|
| Website | `Magento\Store\Api\Data\WebsiteInterface` | `store_website` | `WebsiteRepositoryInterface` | `getWebsite()`, `getWebsites()` |
| Store | `Magento\Store\Api\Data\GroupInterface` | `store_group` | `GroupRepositoryInterface` | `getGroup()`, `getGroups()` |
| Store view | `Magento\Store\Api\Data\StoreInterface` | `store` | `StoreRepositoryInterface` | `getStore()`, `getStores()` |

The repositories are in `Magento\Store\Api`. The columns that tie the levels together:

```sql
SELECT website_id, code, default_group_id FROM store_website;
SELECT group_id, website_id, code, root_category_id, default_store_id FROM store_group;
SELECT store_id, website_id, group_id, code, is_active FROM store;
```

- A store view belongs to a store (`group_id`) and a website (`website_id`). A store has a root category
  (`root_category_id`) and a default store view. A website has a default store (`default_group_id`).
- ID 0 in each table is the **Admin**: the website `admin`, the group `default` and the store view `admin`. The ID 0
  of the store view is also where default values of attributes live (`store_id` 0 in the EAV value tables).
- The same data is available over REST: `GET /rest/V1/store/websites`, `/store/storeGroups`, `/store/storeViews` and
  `/store/storeConfigs`.

## Configuration scopes and inheritance

Configuration has three scopes, and `core_config_data` stores a value for one of them:

| `scope` column | `scope_id` | Meaning |
|----------------|------------|---------|
| `default` | 0 | All websites and store views |
| `websites` | `store_website.website_id` | One website, and all its store views |
| `stores` | `store.store_id` | One store view |

Stores (groups) are not a configuration scope. `ScopeConfigInterface::getValue()` with the scope `group` or `groups`
returns `null` without an error.

A value is looked up from the most specific scope up: the store view, then its website, then the default scope, then
the default in the module's `etc/config.xml`. The first one that exists wins. Values from environment variables,
`app/etc/env.php` and `app/etc/config.php` come before the database at every scope (see
[Environment variables](#content-environment-variables-and-locked-values)).

```text diagram=config-scopes
Shop hierarchy     base → main_website_store → docs_fr
Configuration      docs_fr → base → default → etc/config.xml
                   Stop at the first defined value.
```

`bin/magento config:set` takes `--scope` (`default`, `websites` or `stores`) and `--scope-code` (the code, not the ID):

```bash
bin/magento config:set general/store_information/name "Default shop"
bin/magento config:set general/store_information/name "Base website shop" --scope=websites --scope-code=base
bin/magento config:set general/store_information/name "Boutique" --scope=stores --scope-code=docs_fr
```

```sql
SELECT scope, scope_id, path, value FROM core_config_data WHERE path = 'general/store_information/name';
```

```text
scope     scope_id  path                            value
default   0         general/store_information/name  Default shop
websites  1         general/store_information/name  Base website shop
stores    3         general/store_information/name  Boutique
```

The value that applies to each store view:

| Store view | Applies | Why |
|------------|---------|-----|
| `docs_fr` | Boutique | Saved for the store view |
| `default` | Base website shop | Not saved for the store view, so the website value applies |
| `docs_b2b_en` | Default shop | Neither the store view nor the website `docs_b2b` has a value |

`config:set` fails with `A scope code is missing. Enter a code and try again.` when `--scope` is `websites` or `stores`
and `--scope-code` is missing, and with `The "nope" value doesn't exist. Enter another value and try again.` for an
unknown code. It doesn't check the `showInDefault`, `showInWebsite` and `showInStore` flags of the field in
`system.xml`: `catalog/price/scope` is only shown in the default scope, and `config:set catalog/price/scope 1
--scope=websites --scope-code=base` still saved a `websites` row, which nothing reads. See
[system.xml](/docs/{{version}}/system_xml).

> **Warning**
> `bin/magento config:show` doesn't resolve inheritance. With `--scope` and `--scope-code` it prints only the value that
> is saved at that scope, and nothing if there is none: for `--scope=stores --scope-code=default` it printed an empty
> line, although the store view `default` uses "Base website shop". Without a scope it prints the default scope, but
> not the defaults from `config.xml`. To see the effective value, read it in code as shown below.

In the Admin, **Stores > Configuration** has a scope switcher. A page for a scope has the URL
`/<backend>/admin/system_config/edit/section/<section>/website/<website id>/` or `.../store/<store view id>/`. A field
at a lower scope has a **Use Website** or **Use Default** checkbox to inherit the value, which is unchecked when the
scope has its own saved value (the French name above, `Boutique`, at `.../store/3/`).

## Read configuration in code

The classes on this page belong to a module `Vendor_Module` with the usual `registration.php` and `etc/module.xml`,
as in [Module development](/docs/{{version}}/module-development).

Inject `Magento\Framework\App\Config\ScopeConfigInterface` and pass the scope type and code.
`Magento\Store\Model\ScopeInterface` has the constants `SCOPE_STORE` (`store`), `SCOPE_WEBSITE` (`website`) and
`SCOPE_STORES`, `SCOPE_WEBSITES`. `Model/ShopInfo.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Store\Model\ScopeInterface;

class ShopInfo
{
    private const XML_PATH_NAME = 'general/store_information/name';
    private const XML_PATH_USE_REWRITES = 'web/seo/use_rewrites';

    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    /**
     * The shop name as it applies to a store view (store view value, else website, else default)
     */
    public function getName(int|string|null $storeId = null): string
    {
        return (string)$this->scopeConfig->getValue(self::XML_PATH_NAME, ScopeInterface::SCOPE_STORE, $storeId);
    }

    /**
     * The shop name saved in the default scope, whatever store view is current
     */
    public function getDefaultName(): string
    {
        return (string)$this->scopeConfig->getValue(self::XML_PATH_NAME);
    }

    public function isRewritesEnabled(int|string|null $storeId = null): bool
    {
        return $this->scopeConfig->isSetFlag(self::XML_PATH_USE_REWRITES, ScopeInterface::SCOPE_STORE, $storeId);
    }

    /**
     * The website value, falling back to the default scope
     */
    public function getNameOfWebsite(int|string $websiteId): string
    {
        return (string)$this->scopeConfig->getValue(self::XML_PATH_NAME, ScopeInterface::SCOPE_WEBSITE, $websiteId);
    }
}
```

What the calls returned with the values above, in a CLI script whose current store view is `default`:

```text
getValue(path)                                        'Default shop'
getValue(path, 'default')                             'Default shop'
getValue(path, SCOPE_WEBSITE, 'base')                 'Base website shop'
getValue(path, SCOPE_WEBSITE, 'docs_b2b')             'Default shop'
getValue(path, SCOPE_STORE, 'default')                'Base website shop'
getValue(path, SCOPE_STORE, 'docs_fr')                'Boutique'
getValue(path, SCOPE_STORE, 3)                        'Boutique'
getValue(path, SCOPE_STORES, 'docs_fr')               'Boutique'
getValue(path, SCOPE_STORE)                           'Base website shop'
```

- **`getValue($path)` without a scope reads the default scope only.** It ignores website and store view values. This is
  the most common scope bug: code that is correct on a store with one store view and wrong on the second one. Pass
  `ScopeInterface::SCOPE_STORE` and the store view.
- **The scope code can be an ID or a code.** `Magento\Framework\App\Config::getValue()` also accepts a scope object.
  `store` and `stores`, `website` and `websites` are the same.
- **`SCOPE_STORE` without a code uses the current store view.** What that is depends on the entry point: see
  [Which scope code runs in](#content-which-scope-code-runs-in).
- **Values are strings.** A number or a flag comes back as `'1'`. A missing value is `null`.
- **A wrong scope type fails silently.** `group` and `bogus` returned `null`.

`isSetFlag()` returns `(bool)$this->getValue(...)`, so only an empty or "0" value is false:

| Saved value | `getValue()` | `isSetFlag()` |
|-------------|--------------|---------------|
| `1` | `'1'` | `true` |
| `0` | `'0'` | `false` |
| empty string | `''` | `false` |
| `NULL` or no row | `null` | `false` |
| `false` | `'false'` | **`true`** |
| `no` | `'no'` | **`true`** |

Yes/No fields in the Admin save `1` and `0`, so `isSetFlag()` is right for them. Use it for exactly those, and
`getValue()` for everything else, including select fields whose options are strings.

## StoreManagerInterface

`Magento\Store\Model\StoreManagerInterface` gives access to the three levels and to the current store view:

| Method | Returns |
|--------|---------|
| `getStore()` | The current store view |
| `getStore($idOrCode)` | A store view by ID or code. Throws `NoSuchEntityException` ("The store that was requested wasn't found. Verify the store and try again.") for an unknown one. |
| `getStores($withDefault = false, $codeKey = false)` | All store views, keyed by ID, or by code with `$codeKey`. The Admin store view (0) is only included with `$withDefault`. |
| `getWebsite($idOrCode = null)` | A website by ID or code, or the website of the current store view |
| `getWebsites($withDefault = false, $codeKey = false)` | All websites |
| `getGroup($id = null)`, `getGroups($withDefault = false)` | Stores (groups) |
| `getDefaultStoreView()` | The default store view of the default website, or `null` |
| `setCurrentStore($storeOrIdOrCode)` | Changes the current store view for the rest of the process |
| `hasSingleStore()` | `true` when the installation has only one store view (according to the source, when `getStores(true)` has fewer than three entries) |
| `isSingleStoreMode()` | `true` when `hasSingleStore()` is true and **Enable Single-Store Mode** (`general/single_store_mode/enabled`, in **Stores > Configuration > General > Single-Store Mode**) is on |

The objects are `Magento\Store\Model\Store`, `Website` and `Group`. A store view has `getId()`, `getCode()`,
`getWebsiteId()`, `getStoreGroupId()` and `getWebsite()`; a website has `getStoreIds()`. On the
test installation `getStores()` returned the IDs 1, 3 and 2, and `getStores(true)` added 0.

Don't use `setCurrentStore()` to run code for another store view. It changes only the store manager, not the locale,
the design or the translations, and nothing restores it. Pass the store view ID to the calls that take one, or use
emulation.

## Which scope code runs in

The current store view is decided when the application starts. This is what `getStore()` returned in each entry point
of the test store (`bin/magento config:set` values as above):

| Entry point | Current store view | How it is chosen |
|-------------|--------------------|------------------|
| Storefront page | `default` (ID 1) | The default store view of the default website |
| Storefront with `?___store=docs_fr` | `docs_fr` (ID 3) | The `___store` parameter |
| Storefront with `/docs_fr/` in the URL | `docs_fr` (ID 3) | **Add Store Code to Urls** (`web/url/use_store` = 1). The code can belong to a store view of another website, such as `/docs_b2b_en/`. An unknown code is a 404 page. |
| Admin page | `default` (ID 1) | The same default, seen by an observer on `controller_action_predispatch`. The Admin pages that have a scope take it from the `website` or `store` request parameter. |
| `bin/magento` command | `default` (ID 1), and no area code | The default store view. `State::getAreaCode()` throws until a command sets an area. |
| `bin/magento` with `MAGE_RUN_CODE=docs_fr MAGE_RUN_TYPE=store` | `docs_fr` (ID 3) | `MAGE_RUN_TYPE` is `store` or `website`. With `website` and `MAGE_RUN_CODE=docs_b2b`, the current store view was `docs_b2b_en`. `MAGE_RUN_CODE=admin` selected store view 0. |
| `bin/magento cron:run` jobs | **`admin` (ID 0)**, area `crontab` | `CronCommand` sets `MAGE_RUN_CODE` to `admin` |
| REST `/rest/V1/...` | `default` (ID 1) | No store code in the URL |
| REST `/rest/<code>/V1/...` | That store view | `/rest/docs_fr/V1/products/SKU` returned the French name |
| REST `/rest/all/V1/...` | `admin` (ID 0) | `all` is the Admin store view: it reads and writes the default values |
| REST `/rest/nope/V1/...` | none | HTTP 400, `{"message":"Specified request cannot be processed.","trace":null}` |
| GraphQL | `default` (ID 1) | No `Store` header |
| GraphQL with `Store: docs_fr` | `docs_fr` (ID 3) | The `Store` header. An unknown code returns `Requested store is not found (nope)`. |

`MAGE_RUN_CODE` and `MAGE_RUN_TYPE` are read from `$_SERVER`. In the web server they are the usual way to give each
website its own domain: `fastcgi_param MAGE_RUN_CODE docs_b2b;` and `fastcgi_param MAGE_RUN_TYPE website;` in the
nginx location of that domain. Only the CLI use was run for this page.

To see it yourself, put one class into the code path. `Model/ScopeProbe.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Store\Model\ScopeInterface;
use Magento\Store\Model\StoreManagerInterface;

class ScopeProbe
{
    public function __construct(
        private readonly StoreManagerInterface $storeManager,
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function describe(): string
    {
        $store = $this->storeManager->getStore();
        $path = 'general/store_information/name';

        return sprintf(
            'store=%d/%s website=%s name(store)=%s name(default)=%s',
            $store->getId(),
            $store->getCode(),
            $this->storeManager->getWebsite()->getCode(),
            var_export($this->scopeConfig->getValue($path, ScopeInterface::SCOPE_STORE), true),
            var_export($this->scopeConfig->getValue($path), true)
        );
    }
}
```

A console command prints it. `Console/Command/ProbeCommand.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console\Command;

use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;
use Vendor\Module\Model\ScopeProbe;

class ProbeCommand extends Command
{
    public function __construct(
        private readonly ScopeProbe $probe,
        ?string $name = null
    ) {
        parent::__construct($name);
    }

    protected function configure(): void
    {
        $this->setName('vendor:scope:probe')->setDescription('Print the current scope');
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $output->writeln($this->probe->describe());

        return Command::SUCCESS;
    }
}
```

A cron job logs it. `Cron/Probe.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Cron;

use Psr\Log\LoggerInterface;
use Vendor\Module\Model\ScopeProbe;

class Probe
{
    public function __construct(
        private readonly ScopeProbe $probe,
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(): void
    {
        $this->logger->info('cron: ' . $this->probe->describe());
    }
}
```

`etc/crontab.xml` runs the job every minute in the `default` group:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/crontab.xsd">
    <group id="default">
        <job name="vendor_scope_probe" instance="Vendor\Module\Cron\Probe" method="execute">
            <schedule>* * * * *</schedule>
        </job>
    </group>
</config>
```

`etc/di.xml` registers the command and the second command of the next section:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Console\CommandListInterface">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="vendor_scope_probe" xsi:type="object">Vendor\Module\Console\Command\ProbeCommand</item>
                <item name="vendor_shop_info" xsi:type="object">Vendor\Module\Console\Command\ShopInfoCommand</item>
            </argument>
        </arguments>
    </type>
</config>
```

```bash
bin/magento vendor:scope:probe
MAGE_RUN_CODE=docs_fr MAGE_RUN_TYPE=store bin/magento vendor:scope:probe
MAGE_RUN_CODE=docs_b2b MAGE_RUN_TYPE=website bin/magento vendor:scope:probe
MAGE_RUN_CODE=admin MAGE_RUN_TYPE=store bin/magento vendor:scope:probe
```

```text
store=1/default website=base name(store)='Base website shop' name(default)='Default shop'
store=3/docs_fr website=base name(store)='Boutique' name(default)='Default shop'
store=2/docs_b2b_en website=docs_b2b name(store)='Default shop' name(default)='Default shop'
store=0/admin website=admin name(store)='Default shop' name(default)='Default shop'
```

Cron wrote the same with `store=0/admin website=admin` and `name(store)='Default shop'`: in a cron job,
`getValue($path, SCOPE_STORE)` without a store view reads the default scope, and `getStore()` is not a shop. A job that
works per shop has to loop over `getStores()` and pass each ID, as in the next section.

To check an HTTP entry point, log `$this->probe->describe()` from an observer on `controller_action_predispatch`. For
the REST API, the same line from a plugin on `Magento\Catalog\Api\ProductRepositoryInterface::get()` showed the store
views in the table above.

## Run code for another store view

Most calls take a store view ID, and that's the simplest way: `ShopInfo::getName($storeId)` above, or
`ProductRepositoryInterface::get($sku, false, $storeId)` for a product in a store view. When the code reads many things
that depend on the current store view, or renders something such as an email or a block, use store emulation.
`Magento\Store\Model\App\Emulation` switches the current store view, the design theme, the locale and the
translations, and restores them in `stopEnvironmentEmulation()`.

`Console/Command/ShopInfoCommand.php` loops over all store views of the installation:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console\Command;

use Magento\Framework\App\Area;
use Magento\Framework\App\State;
use Magento\Framework\Locale\ResolverInterface;
use Magento\Store\Model\App\Emulation;
use Magento\Store\Model\StoreManagerInterface;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;
use Vendor\Module\Model\ShopInfo;

class ShopInfoCommand extends Command
{
    public function __construct(
        private readonly State $appState,
        private readonly StoreManagerInterface $storeManager,
        private readonly Emulation $emulation,
        private readonly ResolverInterface $localeResolver,
        private readonly ShopInfo $shopInfo,
        ?string $name = null
    ) {
        parent::__construct($name);
    }

    protected function configure(): void
    {
        $this->setName('vendor:shop:info')->setDescription('Print the shop name of every store view');
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $this->appState->emulateAreaCode(Area::AREA_FRONTEND, function () use ($output): void {
            foreach ($this->storeManager->getStores() as $store) {
                $this->emulation->startEnvironmentEmulation((int)$store->getId(), Area::AREA_FRONTEND, true);
                try {
                    $output->writeln(sprintf(
                        '%-12s website=%-9s locale=%s current store=%s name=%s rewrites=%s',
                        $store->getCode(),
                        $store->getWebsite()->getCode(),
                        $this->localeResolver->getLocale(),
                        $this->storeManager->getStore()->getCode(),
                        $this->shopInfo->getName($store->getId()),
                        $this->shopInfo->isRewritesEnabled($store->getId()) ? 'yes' : 'no'
                    ));
                } finally {
                    $this->emulation->stopEnvironmentEmulation();
                }
            }
        });

        return Command::SUCCESS;
    }
}
```

With `general/locale/code` set to `fr_FR` and `web/seo/use_rewrites` set to `0` for `docs_fr`, the command printed:

```text
default      website=base      locale=en_US current store=default name=Base website shop rewrites=yes
docs_b2b_en  website=docs_b2b  locale=en_US current store=docs_b2b_en name=Default shop rewrites=yes
docs_fr      website=base      locale=fr_FR current store=docs_fr name=Boutique rewrites=no
```

Rules for emulation, all of which were run:

- `startEnvironmentEmulation($storeId, $area, $force)` needs an area code. In a console command without one it
  failed with `Area code is not set`. `State::emulateAreaCode()` sets it for the closure.
- Always call `stopEnvironmentEmulation()` in a `finally` block. After an exception without it, the current store view
  was still `docs_fr`.
- **Emulation doesn't nest.** A second `startEnvironmentEmulation()` while one is active returns without doing
  anything: with an emulation of store view 3 active, a start for store view 2 left the current store view at `docs_fr`,
  and a single stop restored `default`. Don't call code that starts its own emulation from inside yours and expect
  your store view to be replaced.
- Without `$force`, a start for the current store view and the current area does nothing. Pass `true` when you want
  the locale and design to be loaded.
- The `$area` argument is the area whose design theme and translations are loaded for the emulation.

## Attribute scope

An EAV attribute of a product or category has a scope, which decides in which rows its values are saved
(`ScopedAttributeInterface`: `SCOPE_STORE` = 0, `SCOPE_GLOBAL` = 1, `SCOPE_WEBSITE` = 2). The Admin shows it next to the
field name, for example `name [store view]`, `sku [global]` and `status [website]`. See
[Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches) for setting it.

The value of a store view attribute falls back to the default value (`store_id` 0). Reading a value for a store view:

```php
$product = $this->productRepository->get('product_dynamic_1', false, 3, true);
$name = $product->getName();
```

| Call | `name` with a French name for store view 3 |
|------|-------------------------------------------|
| `get($sku, false, null, true)`, `get($sku, false, 0, true)`, `get($sku, false, 1, true)` | `Simple Product 1` |
| `get($sku, false, 3, true)` | `Produit simple 1` |
| `$productResource->getAttributeRawValue(1, 'name', 3)` | `Produit simple 1` |
| Product collection after `setStoreId(3)` and `addAttributeToSelect('name')` | `Produit simple 1` |
| The same collection without `setStoreId()` | `Simple Product 1` |

The fourth argument of `get()` is `$forceReload`: it loads the product from the database instead of the
repository's in-memory cache.

Writing through REST follows the URL's store code. A `PUT` to `/rest/docs_fr/V1/products/product_dynamic_1` with a new
`name` wrote a row with `store_id` 3 and left the default row (`store_id` 0) as it was; a `GET` on `/rest/all/V1/...`
and `/rest/docs_b2b_en/V1/...` still returned `Simple Product 1`, and `/rest/docs_fr/V1/...` returned the French name.

## Price scope

The price attributes (`price`, `special_price` and so on) are global by default. **Catalog Price Scope**
(`catalog/price/scope`, 0 = global, 1 = website) changes that. It's a default-scope setting. Changing it with
`bin/magento config:set catalog/price/scope 1` changed `catalog_eav_attribute.is_global` of `price` from 1 to 2, and the
product price indexer was marked **Reindex required** (run `bin/magento indexer:reindex catalog_product_price`).

What a REST `PUT` with a price saved, for the product `product_dynamic_1` and the two store views of the website `base`
(store views 1 and 3), from a price of 9.99:

| Step | `store_id` rows of `price` |
|------|----------------------------|
| Global scope, `PUT /rest/docs_fr/...` with 12 | 0 = 12 |
| `config:set catalog/price/scope 1`, `PUT /rest/docs_fr/...` with 11 | 0 = 12, 1 = 11, 3 = 11 |
| Website scope, `PUT /rest/all/...` with 10 | 0 = 10, 1 = 11, 3 = 11 |

In website scope, a save through one store view code wrote the value for every store view of its website. The default
row (`store_id` 0) is only the fallback, and a later save for `all` left the store view rows at 11. The field comment in
`system.xml` says that the setting also defines the scope of the **Base Currency**.

Customer accounts have a scope of their own: **Share Customer Accounts** (`customer/account_share/scope`, 0 = global,
1 = per website, which is the default). With the default, `POST /rest/V1/customers` for `docs1@example.com` with
`website_id` 2 created a second customer next to the one on website 1. With the value 0, the same request failed with
`A customer with the same email address already exists in an associated website.`

## Environment variables and locked values

The `CONFIG__` environment variables set configuration values without a database row. The name is `CONFIG__`, the
scope, and the path with every `/` replaced by `__`:

| Scope | Variable |
|-------|----------|
| Default | `CONFIG__DEFAULT__GENERAL__STORE_INFORMATION__NAME` |
| Website | `CONFIG__WEBSITES__BASE__GENERAL__STORE_INFORMATION__NAME` |
| Store view | `CONFIG__STORES__DOCS_FR__GENERAL__STORE_INFORMATION__NAME` |

The scope code is the code of the website or store view, not the ID. Upper and lower case both worked (`DOCS_FR` and
`docs_fr`), and `CONFIG__STORES__3__...` was ignored. Single underscores of the path stay (`STORE_INFORMATION`).

```bash
export CONFIG__DEFAULT__GENERAL__STORE_INFORMATION__NAME="Name from env"
export CONFIG__WEBSITES__BASE__GENERAL__STORE_INFORMATION__NAME="Website env"
export CONFIG__STORES__DOCS_FR__GENERAL__STORE_INFORMATION__NAME="Store view env"
bin/magento cache:clean config
bin/magento vendor:shop:info
```

```text
default      website=base      locale=en_US current store=default name=Website env rewrites=yes
docs_b2b_en  website=docs_b2b  locale=en_US current store=docs_b2b_en name=Name from env rewrites=yes
docs_fr      website=base      locale=fr_FR current store=docs_fr name=Store view env rewrites=no
```

The variables beat the database at each scope, and inheritance works as before. Two things to know:

- **The value enters the configuration cache.** With the cache from before the variables existed, the same command still
  printed the old names: the variables take effect when the `config` cache is rebuilt, and after unsetting them the
  cached values stayed until `bin/magento cache:clean config`. Set the variables before the cache warms up, for example
  at the start of a deploy.
- `config:show` reads the variables without the cache, so it shows them at once.

`bin/magento config:set --lock-env` writes a value to `app/etc/env.php`, and `--lock-config` to `app/etc/config.php`.
Both use the `system` array, keyed by scope and code:

```php
'system' => [
    'default' => ['general' => ['store_information' => ['name' => 'Locked default']]],
    'websites' => ['base' => ['general' => ['store_information' => ['name' => 'Locked in config.php']]]],
    'stores' => ['docs_fr' => ['general' => ['store_information' => ['name' => 'Locked in env.php']]]],
],
```

These values beat the database as well: with a saved "Boutique" for `docs_fr`, the command printed "Locked in env.php".
`config:set` without a lock option then refuses to change the value with `The value you set has already been locked. To
change the value, use the --lock-env option.` Lock options are the way to keep environment-specific values, such as the
OpenSearch host, out of the database. See [CLI commands](/docs/{{version}}/cli-commands).

## Pitfalls

- **Reading without a scope.** `getValue($path)` is the default scope. Pass `ScopeInterface::SCOPE_STORE` and the store
  view for anything a merchant can set per store view.
- **Assuming the current store view.** In cron jobs it is the Admin store view, in the CLI it's the default store
  view. Pass the store view ID explicitly, or loop over `getStores()` with emulation.
- **`isSetFlag()` on strings.** `'false'` and `'no'` are true.
- **`config:show` for a scope** prints only what is saved at that scope. Resolve in code.
- **`config:set` doesn't check which scopes a field supports.** It saved a website value for `catalog/price/scope`,
  which is a default-scope field. Whether anything reads such a row depends on the code.
- **Config cache.** `config:set` cleans the config cache itself. Direct database changes and `CONFIG__` variables
  need `bin/magento cache:clean config`.
- **Nested emulation** is silently ignored.
- **`setCurrentStore()`** doesn't change locale, design or translations, and isn't restored.
- **Price scope** switches the rows that are written, and leftover website rows hide later global writes.

## Related pages

- [Overview of Mage-OS](/docs/{{version}}/overview-of-mage-os)
- [Glossary of terms](/docs/{{version}}/glossary-of-terms)
- [system.xml](/docs/{{version}}/system_xml)
- [Basic configuration](/docs/{{version}}/basic-configuration)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [REST APIs](/docs/{{version}}/rest-apis)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
