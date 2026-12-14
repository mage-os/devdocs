---
description: Reference for di.xml in Mage-OS. Preferences, constructor arguments of every type, virtual types, plugins, shared instances and area files.
keywords: Mage-OS, di.xml, dependency injection, preference, virtualType, plugin, xsi:type arguments, shared, object manager
---

# di.xml

[TOC]

`etc/di.xml` configures the object manager: which class implements an interface (`<preference>`), which
values a class receives in its constructor (`<arguments>`), named variants of a class (`<virtualType>`) and
plugins that intercept public methods (`<plugin>`). The files are read by
`Magento\Framework\ObjectManager\Config\Reader\Dom`.
[Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice) explains factories, proxies and
lazy objects, which need no `di.xml` entry of their own.

## Apply a change

- In developer mode, `bin/magento cache:flush` applies changed preferences and arguments.
- After you add, change or remove a plugin, or change a constructor, also delete the generated classes with
  `rm -rf generated/code/* generated/metadata/*`, or run `bin/magento setup:upgrade`. Mage-OS compiles the plugin
  calls into the generated interceptors (`Creatuity_Interception`), and `cache:flush` doesn't update them. In
  Magento Open Source, a cache flush is enough.
- In production mode, run `bin/magento setup:di:compile`.

`bin/magento dev:di:info "<class>" [<area>]` shows the preference, the constructor arguments and the plugins that the
object manager uses for a class; see
[Inspect the configuration](/docs/{{version}}/dependency-injection-in-practice#content-inspect-the-configuration). If a
plugin doesn't run, check there that it's listed for the area of the request, then delete the generated code as
above. Plugins on a method that the interceptor can't override, listed at the end of this page, never run.

## Location and merging

| File | Applies to |
|------|------------|
| `app/etc/di.xml` | Framework defaults. Part of the core; don't edit it. |
| `<module>/etc/di.xml` | All areas. |
| `<module>/etc/<area>/di.xml` | One area, on top of the global configuration. Areas: `frontend`, `adminhtml`, `webapi_rest`, `webapi_soap`, `graphql`, `crontab`. |

REST requests load `webapi_rest`, SOAP requests `webapi_soap` and GraphQL requests `graphql`, each on top of the
global files; none of them loads `frontend`. Cron loads `crontab`. `bin/magento` commands load only the global files,
unless a command sets an area itself.

Files are merged in module load order (`<sequence>` in `module.xml`). Elements are matched by these keys:
`<preference>` by `for`; `<type>` and `<virtualType>` by `name`; `<plugin>` and `<argument>` by `name`;
array `<item>` by `name` at every level. A later value replaces an earlier one, and array items are merged,
so several modules can add items to the same array argument.

Schema: `urn:magento:framework:ObjectManager/etc/config.xsd`.

## Example

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\ItemRepositoryInterface" type="Vendor\Module\Model\ItemRepository"/>

    <type name="Vendor\Module\Model\Export\FeedExporter">
        <arguments>
            <argument name="logger" xsi:type="object">Vendor\Module\Logger\FeedLogger</argument>
            <argument name="scopeType" xsi:type="const">Magento\Store\Model\ScopeInterface::SCOPE_STORE</argument>
            <argument name="formatters" xsi:type="array">
                <item name="csv" xsi:type="object">Vendor\Module\Model\Export\CsvFormatter</item>
                <item name="xml" xsi:type="object">Vendor\Module\Model\Export\XmlFormatter</item>
            </argument>
            <argument name="batchSize" xsi:type="number">500</argument>
            <argument name="fileName" xsi:type="string">vendor_feed.csv</argument>
            <argument name="includeDisabled" xsi:type="boolean">false</argument>
        </arguments>
    </type>

    <virtualType name="Vendor\Module\Logger\FeedLogHandler" type="Magento\Framework\Logger\Handler\Base">
        <arguments>
            <argument name="fileName" xsi:type="string">/var/log/vendor_feed.log</argument>
        </arguments>
    </virtualType>
    <virtualType name="Vendor\Module\Logger\FeedLogger" type="Monolog\Logger">
        <arguments>
            <argument name="name" xsi:type="string">vendor_feed</argument>
            <argument name="handlers" xsi:type="array">
                <item name="file" xsi:type="object">Vendor\Module\Logger\FeedLogHandler</item>
            </argument>
        </arguments>
    </virtualType>

    <type name="Magento\Catalog\Api\ProductRepositoryInterface">
        <plugin name="vendor_module_trim_sku" type="Vendor\Module\Plugin\TrimSkuPlugin" sortOrder="10"/>
    </type>
</config>
```

`FeedLogger` writes only to `var/log/vendor_feed.log`. A virtual type of `Magento\Framework\Logger\Monolog`
would inherit the handlers that core configures for that class and also write to `var/log/debug.log`.

The `<argument>` names match the constructor parameters; their order doesn't matter, and parameters without
an `<argument>` are resolved from their type declaration:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Export;

use Psr\Log\LoggerInterface;

class FeedExporter
{
    /**
     * @param FormatterInterface[] $formatters
     */
    public function __construct(
        private readonly LoggerInterface $logger,
        private readonly string $scopeType,
        private readonly array $formatters = [],
        private readonly int $batchSize = 100,
        private readonly string $fileName = 'feed.csv',
        private readonly bool $includeDisabled = true
    ) {
    }
}
```

The plugin changes the arguments of `ProductRepositoryInterface::save()` before the repository runs:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Api\ProductRepositoryInterface;

class TrimSkuPlugin
{
    public function beforeSave(
        ProductRepositoryInterface $subject,
        ProductInterface $product,
        bool $saveOptions = false
    ): array {
        $product->setSku(trim((string) $product->getSku()));

        return [$product, $saveOptions];
    }
}
```

## Reference

### config

Root element. Contains any number of `<preference>`, `<type>` and `<virtualType>` elements, in any order.
Within one file each `for`, type `name` and virtual type `name` may appear only once.

### preference

| Attribute | Required | Description |
|-----------|----------|-------------|
| `for` | yes | Interface or class that is requested. |
| `type` | yes | Class the object manager creates instead. |

Only one preference per `for` takes effect: the one from the module that loads last. Declare preferences for
your own interfaces. To change core behavior, prefer a plugin or an argument: a preference for a core class
replaces it completely and conflicts with any other module that does the same.

### type

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Fully qualified class or interface name. Arguments and plugins configured for a class or interface also apply to the classes that extend or implement it. |
| `shared` | no | `false`: every constructor that requests this type gets a new instance. Default `true`: one shared instance. |

Contains at most one `<arguments>` and any number of `<plugin>` elements.

### virtualType

A configured variant of a class, under its own name. It's not a PHP class: use the name only in `di.xml`, as
an `object` argument or as the name of another `<type>` or `<virtualType>`, never in PHP code.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Name of the virtual type. Core uses class-like names, for example `Magento\Cron\Model\VirtualLogger`. |
| `type` | yes, after merging | Class or virtual type it's based on. |
| `shared` | no | As for `<type>`. |

A virtual type inherits the arguments configured for its `type`. Its own arguments are merged on top, array
items by `name`. Contains `<arguments>` and `<plugin>` like `<type>`.

### arguments and argument

`<arguments>` contains one or more `<argument>` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Name of the constructor parameter, without `$`. |
| `xsi:type` | yes | Value type, see below. |

| `xsi:type` | Content | The constructor receives |
|------------|---------|-------------------------|
| `string` | Text | The text. Optional `translate="true"` marks it for `bin/magento i18n:collect-phrases`; the class still receives the untranslated text. |
| `number` | Integer or decimal | The number, as a numeric string that the parameter's type declaration converts. |
| `boolean` | `true` or `false` | A boolean. |
| `null` | Nothing (empty element) | `null`. |
| `const` | `Class::CONSTANT` | The value of the constant. |
| `init_parameter` | `Class::CONSTANT` | The value of the application init parameter (a top-level `app/etc/env.php` key or a bootstrap parameter) named by the constant. Core example: `Magento\Store\Model\StoreManager::PARAM_RUN_CODE`. |
| `object` | Class or virtual type name | An instance, the shared one by default. Optional `shared="false"` creates a new instance for this argument only. The parameter needs a class or interface type: an untyped or `mixed` parameter receives the array `['instance' => '...']` instead. Items of an `array` argument are always instantiated. A generated proxy, such as `Vendor\Module\Model\Export\Proxy`, delays creating an expensive dependency until it's used. |
| `array` | `<item>` elements | An array keyed by the item names. |

### item

Appears in `<argument xsi:type="array">` and, for nested arrays, in `<item xsi:type="array">`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Array key. An item with the same name from a later module replaces this one. |
| `xsi:type` | yes | Any argument type from the table above. |
| `sortOrder` | no | On `string` and `object` items: sorts the items of the array. |

### plugin

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Plugin name, unique for the type. Other modules use it to change or disable the plugin. |
| `type` | yes, for a new plugin | Plugin class. Leave it out only when you change an existing plugin, for example to disable it. |
| `sortOrder` | no | Integer, default `0`. Plugins run in ascending `sortOrder`: without around methods, all `before` methods run, then the original method, then all `after` methods, each lowest value first. An `around` method wraps the plugins with a higher value; see [Plugins](/docs/{{version}}/plugins). |
| `disabled` | no | `true` switches off the plugin with this `name`. |

The plugin class decides which methods it intercepts; the declaration names none. For a public method
`save()` it can define:

- `beforeSave($subject, ...$arguments)`: returns `null` to keep the arguments, or an array of new arguments.
- `aroundSave($subject, callable $proceed, ...$arguments)`: calls `$proceed(...$arguments)` and returns the
  result.
- `afterSave($subject, $result, ...$arguments)`: returns the (changed) result.

Plugins can't intercept constructors, static, final or non-public methods, final classes, or objects created
with `new` instead of the object manager.

`shared="false"` gives each class that requests the type its own instance when that class is created. A class that
needs a new object every time, for example one per loop iteration, injects the generated factory (`ItemFactory`) and
calls `create()`; see [Factories](/docs/{{version}}/dependency-injection-in-practice#content-factories).

`Magento\Config\Model\Config\TypePool` takes configuration paths as `sensitive` and `environment` array arguments;
[Store secrets encrypted](/docs/{{version}}/best-practices-for-secure-development#content-store-secrets-encrypted)
shows the `sensitive` case.

## Errors of setup:di:compile

`bin/magento setup:di:compile` reads the constructor of every class and the merged `di.xml` of every area, and stops at
mistakes that developer mode only reports when the class is first created. The messages below come from test modules
on Mage-OS 4.0.0; Mage-OS 4.1.0 and 4.2.0 don't change the compiler.

A virtual type, or a class that doesn't exist, as the type of a constructor parameter:

```text
In ClassReader.php line 57:
  Impossible to process constructor argument Parameter #0 [ <required> Vendor\Module\Logger\FeedLogger $logger ] of
  Vendor\Module\Model\Feed class

In GetParameterClassTrait.php line 41:
  Class "Vendor\Module\Logger\FeedLogger" does not exist
```

Type the parameter with the class the virtual type is based on, or an interface of it, and pass the virtual type as an
`object` argument, as the [example](#content-example) does with `FeedLogger`.

A `<preference>` whose `type` doesn't exist, for example a typo in the class name. The compile fails even if no class
requests the interface:

```text
In Reader.php line 103:
  Preference declared for "Vendor\Module\Api\ItemRepositoryInterface" as "Vendor\Module\Model\ItemRepository", but
  the latter does not exist.
```

A constructor that passes the wrong arguments to `parent::__construct()`, here `parent::__construct($data, $context)`
in a block:

```text
Errors during compilation:
    Vendor\Module\Block\Broken
        Incompatible argument type: Required type: \Magento\Framework\View\Element\Template\Context. Actual type: array; File:
/var/www/html/app/code/Vendor/Module/Block/Broken.php
Total Errors Count: 1

In Log.php line 92:
  Error during compilation
```

Two mistakes pass the compile:

- **A wrong `<argument>` name.** An argument whose `name` matches no constructor parameter is ignored. A parameter with
  a default value keeps it, and `dev:di:info` shows that default instead of your value. A required parameter fails when
  the class is created: `Missing required argument $fileName of Vendor\Module\Model\Exporter.` in developer mode, and
  `TypeError: Vendor\Module\Model\Exporter::__construct(): Argument #1 ($fileName) must be of type string, null given`
  on a compiled store.
- **A circular dependency.** Two classes that require each other compile. Developer mode stops with
  `Circular dependency: Vendor\Module\Model\CircularA depends on Vendor\Module\Model\CircularB and vice versa.`; a
  compiled store on PHP 8.4 creates both as
  [lazy objects](/docs/{{version}}/dependency-injection-in-practice#content-lazy-objects) without an error. Break the
  cycle with a [proxy](/docs/{{version}}/dependency-injection-in-practice#content-proxies).

## Related pages

- [Plugins](/docs/{{version}}/plugins)
- [events.xml](/docs/{{version}}/events_xml)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [Logging](/docs/{{version}}/logging)
- [Module development](/docs/{{version}}/module-development)
