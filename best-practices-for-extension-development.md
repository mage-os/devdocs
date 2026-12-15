---
description: A checklist for Mage-OS extensions - registration, constructor injection, declarative schema and patches, plugins before preferences, @api, security and tests.
keywords: Mage-OS extension best practices, ComponentRegistrar, dependency injection, declarative schema, data patch, schema patch, db_schema_whitelist.json, plugins, preferences, @api, backward compatibility
---

# Best practices for extension development

[TOC]

Go through this checklist before you release a module or hand it over to a client project. Each section links to the
page with the details. [Create and package an extension](/docs/{{version}}/create-and-package-an-extension) shows
the files a module needs.

## Structure and registration

- Register the module in `registration.php` with
  `ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Module', __DIR__)`, and load that file through
  `autoload.files` in `composer.json`.
  [Create and package an extension](/docs/{{version}}/create-and-package-an-extension) shows both files.
- Name the module `Vendor_Module`, the namespace `Vendor\Module` and the Composer package `vendor/module-name`. Don't
  use the `Magento_` or `MageOS_` prefixes, which belong to the core.
- List every module you extend in the `<sequence>` of `etc/module.xml`, and require its package in `composer.json`.
  Require `magento/*` package names, which Mage-OS packages replace, so the module installs on Mage-OS and on Magento
  Open Source.
- Put configuration that applies to one area into that area's directory: `etc/frontend/`, `etc/adminhtml/`,
  `etc/webapi_rest/`, `etc/webapi_soap/` or `etc/graphql/`. A plugin or observer in `etc/di.xml` or `etc/events.xml`
  runs everywhere, including cron and the CLI. One in `etc/frontend/` doesn't run for REST or GraphQL requests, which
  load the `webapi_rest` and `graphql` areas instead.
- Give every configuration value a default in `etc/config.xml`. See
  [Module development](/docs/{{version}}/module-development#content-add-a-configuration-value).
- Prefix your tables, configuration paths, event names and layout block names with your vendor and module, for example
  `vendor_module_item`, so they can't collide with other extensions.

## Dependency injection

- Get every dependency through the constructor. Mage-OS has no setter or property injection.
- Don't use the object manager in your classes or templates. Inject a generated factory, such as `ItemFactory`, for
  objects you create at runtime, and a generated proxy, such as `ItemRepository\Proxy`, for expensive dependencies you
  don't always need. You configure proxies in [di.xml](/docs/{{version}}/di_xml).
- Type-hint interfaces, such as `ProductRepositoryInterface`, not their implementations. Use repositories instead of
  the deprecated `load()` and `save()` methods of models.
- Keep constructors cheap: assign the dependencies and nothing else.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Store\Model\ScopeInterface;

class FreeShippingChecker
{
    private const XML_PATH_THRESHOLD = 'vendor_module/general/free_shipping_threshold';

    public function __construct(
        private readonly ProductRepositoryInterface $productRepository,
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function isFreeShipping(string $sku, ?int $storeId = null): bool
    {
        $product = $this->productRepository->get($sku, false, $storeId);
        $threshold = (float)$this->scopeConfig->getValue(
            self::XML_PATH_THRESHOLD,
            ScopeInterface::SCOPE_STORE,
            $storeId
        );

        return (float)$product->getPrice() >= $threshold;
    }
}
```

`getPrice()` returns the product's own `price` attribute, which fits simple products. Configurable products and bundles
with a dynamic price take their price from their child products; read those through the product's price info instead.

## Database changes

- Declare tables, columns, indexes and foreign keys in `etc/db_schema.xml`. Don't write `InstallSchema`,
  `UpgradeSchema`, `InstallData` or `UpgradeData` classes: the coding standard reports them as obsolete
  (`Magento2.Legacy.InstallUpgrade`). Details are on the [db_schema.xml](/docs/{{version}}/db_schema_xml) page.
- After every schema change, regenerate `etc/db_schema_whitelist.json` with
  `bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module` and commit it. Mage-OS only drops
  tables and columns that are listed in the whitelist, so without it, removing a column from `db_schema.xml` has no
  effect.
- Put data changes into data patches in `Setup/Patch/Data/`, and schema changes that `db_schema.xml` can't express into
  schema patches in `Setup/Patch/Schema/`. `setup:upgrade` runs each patch once and records it in the `patch_list`
  table. Never change a patch you have released; add a new one. Return the patches that must run first from
  `getDependencies()`.
- Decide what happens to your data when the module is removed. `bin/magento module:uninstall` calls `revert()` of the
  data patches that implement `PatchRevertableInterface`; see
  [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches#content-remove-an-attribute)
  and [Remove an extension](/docs/{{version}}/create-and-package-an-extension#content-remove-an-extension).

`etc/db_schema.xml`:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="vendor_module_reason" resource="default" engine="innodb" comment="Return reasons">
        <column xsi:type="int" name="reason_id" unsigned="true" nullable="false" identity="true" comment="Reason ID"/>
        <column xsi:type="varchar" name="code" length="32" nullable="false" comment="Code"/>
        <column xsi:type="varchar" name="label" length="255" nullable="false" comment="Label"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="reason_id"/>
        </constraint>
        <constraint xsi:type="unique" referenceId="VENDOR_MODULE_REASON_CODE">
            <column name="code"/>
        </constraint>
    </table>
</schema>
```

`Setup/Patch/Data/AddDefaultReasons.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;

class AddDefaultReasons implements DataPatchInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup
    ) {
    }

    public function apply(): self
    {
        $this->moduleDataSetup->getConnection()->insertMultiple(
            $this->moduleDataSetup->getTable('vendor_module_reason'),
            [
                ['code' => 'damaged', 'label' => 'Damaged'],
                ['code' => 'wrong_item', 'label' => 'Wrong item'],
            ]
        );

        return $this;
    }

    public static function getDependencies(): array
    {
        return [];
    }

    public function getAliases(): array
    {
        return [];
    }
}
```

## Extend, don't override

- Change behavior with a plugin or an observer before you consider a preference. A preference replaces a class for the
  whole application, and only one preference per class can win, so two extensions that replace the same class break
  each other. [Plugins](/docs/{{version}}/plugins) compares the three.
- Use `before` and `after` plugins where they are enough. `around` plugins make every call slower and stack traces
  longer.
- Observers run synchronously in the request that dispatches the event. Keep them short and move slow work, such as
  calls to external APIs, to cron jobs or message queues. See [Events](/docs/{{version}}/events).
- Change pages with layout XML in your module. Don't copy core templates or classes into your module to change a few
  lines.
- Never edit files in `vendor/`.

## Public API and backward compatibility

- Depend on Mage-OS code marked `@api`, such as the service contracts in the `Api/` directories of modules
  (`Magento\Catalog\Api\ProductRepositoryInterface`) and `Magento\Framework\App\Config\ScopeConfigInterface`. Classes
  without `@api` can change in any release.
- Mark the interfaces that other developers should use with `@api`, and keep them backward compatible within a major
  version of your package. Mark what you plan to remove with `@deprecated`, name the replacement, and remove it in the
  next major version.
- Treat configuration paths, event names, table names, layout block names and CLI command names as public API as well.
- Test against every Mage-OS and Magento Open Source version that the constraints in your `composer.json` allow.

## Security

- Escape all output in templates with `$escaper`: `escapeHtml()`, `escapeHtmlAttr()`, `escapeUrl()` or `escapeJs()`.
- Protect every Admin controller with an `ADMIN_RESOURCE` constant that names a resource from your `etc/acl.xml`, and
  every web API route with a `<resource>` in `etc/webapi.xml`. See [acl.xml](/docs/{{version}}/acl_xml).
- Let controllers that change data accept only POST (`HttpPostActionInterface`), and keep the form key check.
- Store API keys and passwords from the Admin encrypted, with the `Magento\Config\Model\Config\Backend\Encrypted`
  backend model.
- Render scripts with `SecureHtmlRenderer` instead of inline `<script>` tags and `onclick` attributes, and allow the
  external hosts your module uses in `etc/csp_whitelist.xml`. The Content Security Policy is enforced on the checkout
  and in every shop that switches it to restrict mode.
- Log through `Psr\Log\LoggerInterface`, and keep passwords, tokens and personal data out of the logs.

[Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development) explains each point.

## Performance

- Load the items for one page together. Keep queries and network calls
  out of plugins and observers that run for each item.
- Select only the columns you need with `addAttributeToSelect()` or `addFieldToSelect()`.
- Never set `cacheable="false"` on a block that appears on storefront pages: it turns off the full page cache for every
  page that contains the block. Show customer-specific data with
  [customer sections](/docs/{{version}}/private-content-on-luma) instead.
- Vary cache keys by the inputs that affect the result. When the data
  changes, remove the affected key or invalidate a group by tag.

[Performance best practices](/docs/{{version}}/performance-best-practices#content-write-fast-custom-code)
shows how to batch a lookup and cache a result per store view.
[Check for regressions](/docs/{{version}}/performance-testing#content-check-a-change-for-regressions)
with one item and with a full page.

## Code quality and tests

- Run the Magento2 coding standard and fix what it reports. See
  [Coding standards](/docs/{{version}}/coding-standards) and [Static testing](/docs/{{version}}/static-testing).
- Write [unit tests](/docs/{{version}}/unit-testing) for your logic, in `Test/Unit/`, and
  [integration tests](/docs/{{version}}/integration-testing) for code that uses the database or configuration, in
  `Test/Integration/`. Mage-OS 4.2 uses PHPUnit 12.
- Run `bin/magento setup:di:compile` in CI. Production mode uses compiled code, and the compiler fails on DI errors
  that developer mode may not show.
- Wrap texts in `__()` and ship `i18n/en_US.csv`. See [Internationalization](/docs/{{version}}/i18n).
- If the module has storefront templates or JavaScript, check them in the theme your clients run. The Mage-OS
  installation wizard offers both Hyvä and Luma, so expect shops on either. Luma uses RequireJS and Knockout, Hyvä uses
  Alpine.js and Tailwind CSS, so Hyvä shops need a [compatibility module](/docs/{{version}}/hyva-module-compatibility)
  for Luma-only storefront code.
- Before you tag a release, run `composer validate` and the checks in
  [Create and package an extension](/docs/{{version}}/create-and-package-an-extension#content-before-you-tag-a-release).

The checks for a module in `app/code/Vendor/Module`, run from the project root:

```bash
vendor/bin/phpcs --standard=Magento2 app/code/Vendor/Module
vendor/bin/phpstan analyse --level 1 --memory-limit=4G \
    --configuration dev/tests/static/testsuite/Magento/Test/Php/_files/phpstan/phpstan.neon \
    app/code/Vendor/Module
bin/magento setup:di:compile
(cd dev/tests/unit && ../../../vendor/bin/phpunit ../../../app/code/Vendor/Module/Test/Unit)
```

## Related pages

- [Create and package an extension](/docs/{{version}}/create-and-package-an-extension)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
