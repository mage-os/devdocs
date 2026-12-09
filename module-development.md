---
description: Build a Mage-OS module with registration.php, module.xml and composer.json, enable it, read store-scoped settings, add a controller, pick extension points.
keywords: Mage-OS module development, module.xml, sequence, composer.json, registration.php, app/code, module:enable, setup:upgrade, module:status, config.xml, system.xml, ScopeConfigInterface, isSetFlag, routes.xml, HttpGetActionInterface, plugin, observer, preference
---

# Module development

[TOC]

Everything you add to Mage-OS in PHP lives in a module: configuration, controllers, plugins, observers, database
tables and templates. This page explains the files of a module, how to enable it, and which extension point to use
for which job. It builds a module `Vendor_Module` with a setting under **Stores > Configuration** and a storefront
URL that returns the setting as JSON.

For a first module with a storefront page and a template, see
[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development). To ship a module
as a versioned Composer package, see
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

```text
app/code/Vendor/Module/
├── Controller/
│   └── Index/
│       └── Index.php
├── Model/
│   └── Config.php
├── etc/
│   ├── acl.xml
│   ├── adminhtml/
│   │   └── system.xml
│   ├── config.xml
│   ├── frontend/
│   │   └── routes.xml
│   └── module.xml
├── composer.json
└── registration.php
```

[Component types](/docs/{{version}}/component-types#content-module) lists the other directories that Mage-OS and
other developers expect, such as `Plugin/`, `Observer/`, `Setup/Patch/` and `view/`.

## What a module consists of

| File | Required | Purpose |
|------|----------|---------|
| `registration.php` | Yes | Registers the module name and its directory |
| `etc/module.xml` | Yes | Declares the module name and its load order (`<sequence>`) |
| `composer.json` | For a Composer package | Package name, dependencies (`require`) and autoloading |

The module name has the form `Vendor_Module`. It must be the same in `registration.php` and `etc/module.xml`, and the
PHP namespace is `Vendor\Module`.

### app/code or a Composer package

- **`app/code/Vendor/Module/`** is for code that belongs to one project. Mage-OS finds the `registration.php` files
  there through the patterns in `app/etc/registration_globlist.php`, and the project's `composer.json` autoloads
  classes from `app/code/`. You don't run `composer` to install the module.
- **A Composer package in `vendor/`** is for code that several projects use, or that you distribute. Its
  `composer.json` loads `registration.php` through `autoload.files`. See
  [Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

The files are the same in both cases. A module in `app/code` doesn't need a `composer.json`, but it's worth adding
one: Mage-OS reads its `require` when you disable modules (see below), and the module is ready to move into a package.

### registration.php

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Module', __DIR__);
```

### etc/module.xml

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Store"/>
        </sequence>
    </module>
</config>
```

Leave out the `setup_version` attribute. Modules that use declarative schema and patches don't need it.
[module.xml](/docs/{{version}}/module_xml) lists every element and how the load order is computed.

### composer.json

```json
{
    "name": "vendor/module-module",
    "description": "Shows a store notice on the storefront",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "magento/framework": "^103.0",
        "magento/module-backend": "^102.0",
        "magento/module-config": "^101.2",
        "magento/module-store": "^101.1"
    },
    "autoload": {
        "files": [
            "registration.php"
        ],
        "psr-4": {
            "Vendor\\Module\\": ""
        }
    }
}
```

The package name follows the pattern `<vendor>/module-<module-name>`, as `magento/module-catalog` does for
`Magento_Catalog`. Require the `magento/*` package names: Mage-OS packages replace them, so the module installs on
Mage-OS and on Magento Open Source.
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension#content-require-magento-package-names)
explains the version ranges.

### Sequence versus the Composer require

`<sequence>` and the Composer `require` do different jobs. Most modules need both.

`<sequence>` sets the load order. Mage-OS sorts the modules so that each one comes after the modules in its
`<sequence>`, and `setup:upgrade` writes that order to `app/etc/config.php`. Mage-OS then:

- merges configuration and layout files in this order, so a later module can change what an earlier one declares,
- applies schema and data patches module by module in this order.

Mage-OS starts from the alphabetical order, with all `Magento_*` modules first, and then moves each module behind the
modules in its `<sequence>`. Your module therefore loads after the core modules even without a `<sequence>`. You need
it when you change the files of a module that would otherwise load after yours. For example, a module `Acme_Notice`
that overrides a default value from the `config.xml` of `Vendor_Module` loads first, because `Acme` sorts before
`Vendor`, and its value loses. With `Vendor_Module` in its `<sequence>`, and after `setup:upgrade`, `Acme_Notice`
loads later and its value wins. `cache:flush` alone doesn't change the order.

`<sequence>` checks nothing. A module in the list that is missing or disabled is ignored without a message.

The Composer `require` declares the dependency. Composer installs the required packages, and Mage-OS reads the
`require` of enabled modules when you disable a module:

```text
$ bin/magento module:disable Magento_GoogleGtag
Unable to change status of modules because of the following constraints:
Cannot disable Magento_GoogleGtag because modules depend on it:
Magento_GoogleOptimizer: Magento_GoogleOptimizer->Magento_GoogleGtag
Vendor_Module: Vendor_Module->Magento_GoogleGtag
```

In Mage-OS 4.0.0 and 4.1.0, `module:enable` doesn't check the `require` of the module you enable, because it only reads
the `composer.json` files of modules that are already enabled
([#492](https://github.com/mage-os/mageos-magento2/issues/492)). Enable the modules that yours requires first.

As a rule:

- Require every package whose classes, configuration or layout handles your code uses.
- Add a module to `<sequence>` when your files must be merged after its files: you change its configuration,
  `di.xml` arguments or layout, or your patches build on the data that its patches create.

## Enable and check a module

```bash
bin/magento module:status Vendor_Module
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
bin/magento module:status Vendor_Module
```

The output of `module:status` and `module:enable`:

```text
Vendor_Module :  Module is disabled

The following modules have been enabled:
- Vendor_Module

To make sure that the enabled modules are properly registered, run 'setup:upgrade'.
Cache cleared successfully.
Generated classes cleared successfully. Please run the 'setup:di:compile' command to generate classes.
Info: Some modules might require static view files to be cleared. To do this, run 'module:enable' with the --clear-static-content option to clear them.

Vendor_Module : Module is enabled
```

- `module:enable` adds `'Vendor_Module' => 1` to `app/etc/config.php`, cleans the cache and deletes the generated
  classes. Commit `config.php`: it's the list of modules that every environment runs.
- `setup:upgrade` applies `db_schema.xml` and the schema and data patches of all modules, and writes the module order
  to `config.php`. It ends with `Upgrade completed successfully.` A module without database changes runs right after
  `module:enable`, but run `setup:upgrade` anyway, so the database and the module order are up to date.
- `module:status` without a module name lists all modules. `--enabled` and `--disabled` limit the list.
- `module:disable Vendor_Module` turns a module off. Its saved configuration values stay in the database.

[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-commands-after-a-change)
lists the command to run after each kind of change.

### In production mode

Don't run `module:enable` on a production server. Enable the module in development, commit `app/etc/config.php`, and
let the build and deployment apply it, as described in
[Deploying to production](/docs/{{version}}/production-deployment#content-build-and-deploy):

- The build runs `setup:di:compile` and `setup:static-content:deploy`. `setup:di:compile` writes the dependency
  injection configuration and, for production mode, the list of controllers to `generated/metadata/`, and Mage-OS
  reads them from there. A new controller, plugin or `di.xml` change needs a new build.
- The deployment runs `setup:upgrade --keep-generated`. Without `--keep-generated`, `setup:upgrade` deletes the
  generated classes and the deployed static files and prints `Please re-run Magento compile command`. Until you deploy
  them again, storefront pages fail with "Unable to retrieve deployment version of static files from the file system."
  `module:enable` deletes the generated classes as well.

## Choose an extension point

Never edit files in `vendor/`. Every change goes into your module, through one of these extension points:

| To | Use | Details |
|----|-----|---------|
| Change the arguments or the return value of a public method | A plugin | [Plugins](/docs/{{version}}/plugins) |
| Run code when something happens, such as an order being placed | An observer | [Events and observers](/docs/{{version}}/events) |
| Replace the implementation of an interface everywhere | A preference (last resort) | [di.xml](/docs/{{version}}/di_xml), [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice) |
| Change a constructor argument, or create a configured copy of a class | `<type>` arguments or a virtual type in `di.xml` | [di.xml](/docs/{{version}}/di_xml) |
| Add, move or remove blocks on a page | Layout XML | [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates), [Layout XML](/docs/{{version}}/layout_xml) |
| Give a template its data | A view model | [View models](/docs/{{version}}/layouts-blocks-and-templates#content-view-models) |
| Give other modules a stable PHP API | A service contract | [Service contracts](/docs/{{version}}/service-contracts) |
| Offer a REST endpoint | A service contract and `webapi.xml` | [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint) |
| Offer a GraphQL query | `schema.graphqls` and a resolver | [GraphQL APIs](/docs/{{version}}/graphql-apis#content-add-your-own-query) |
| Add a table or a column | Declarative schema | [db_schema.xml](/docs/{{version}}/db_schema_xml) |
| Read and write records | Models, collections and repositories | [Database access and ORM](/docs/{{version}}/database-access-and-orm) |
| Insert data or create attributes once | A data patch | [Data patches](/docs/{{version}}/database-access-and-orm#content-data-patches), [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches) |
| Add a setting to **Stores > Configuration** | `config.xml` and `system.xml` | [Add a configuration value](#content-add-a-configuration-value) |
| Answer a storefront URL | A controller and `routes.xml` | [Add a storefront controller](#content-add-a-storefront-controller) |
| Add an Admin page | An Admin route, controller and ACL resource | [Working with Adminhtml](/docs/{{version}}/working-with-adminhtml) |
| Run a task on a schedule | A cron job | [Cron jobs](/docs/{{version}}/cron-jobs) |
| Add a `bin/magento` command | A console command | [CLI commands](/docs/{{version}}/cli-commands) |
| Test your code | PHPUnit tests | [Unit testing](/docs/{{version}}/unit-testing), [Integration testing](/docs/{{version}}/integration-testing) |

[Plugin, observer or preference](/docs/{{version}}/plugins#content-plugin-observer-or-preference) helps when more
than one of the first three rows fits.

## Add a configuration value

A configuration value has a default in `etc/config.xml`, a field in the Admin from `etc/adminhtml/system.xml`, and a
class that reads it.

`etc/config.xml` sets the defaults:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <vendor_module>
            <general>
                <enabled>0</enabled>
                <message>Free shipping on orders over 50 EUR</message>
            </general>
        </vendor_module>
    </default>
</config>
```

`etc/adminhtml/system.xml` adds the section **Store Notice** to the **General** tab. The path of a value is
`<section>/<group>/<field>`, here `vendor_module/general/enabled` and `vendor_module/general/message`.
`showInStore="1"` makes the fields editable for each store view:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="vendor_module" translate="label" sortOrder="900"
                 showInDefault="1" showInWebsite="1" showInStore="1">
            <label>Store Notice</label>
            <tab>general</tab>
            <resource>Vendor_Module::config</resource>
            <group id="general" translate="label" sortOrder="10"
                   showInDefault="1" showInWebsite="1" showInStore="1">
                <label>General</label>
                <field id="enabled" translate="label" type="select" sortOrder="10"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Enabled</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
                <field id="message" translate="label" type="text" sortOrder="20"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Message</label>
                </field>
            </group>
        </section>
    </system>
</config>
```

Only admin users whose role allows the section's `<resource>` see it. Declare the resource in `etc/acl.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Acl/etc/acl.xsd">
    <acl>
        <resources>
            <resource id="Magento_Backend::admin">
                <resource id="Magento_Backend::stores">
                    <resource id="Magento_Backend::stores_settings">
                        <resource id="Magento_Config::config">
                            <resource id="Vendor_Module::config" title="Store Notice" translate="title"/>
                        </resource>
                    </resource>
                </resource>
            </resource>
        </resources>
    </acl>
</config>
```

`Model/Config.php` reads the values for a store view. Pass `ScopeInterface::SCOPE_STORE`: `getValue()` and
`isSetFlag()` without a scope read the default scope only and ignore the values of websites and store views. Without a
store ID, they use the current store view, which on the storefront is the store view of the request. `isSetFlag()`
returns a `bool` and fits Yes/No fields:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Store\Model\ScopeInterface;

class Config
{
    private const XML_PATH_ENABLED = 'vendor_module/general/enabled';
    private const XML_PATH_MESSAGE = 'vendor_module/general/message';

    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function isEnabled(int|string|null $storeId = null): bool
    {
        return $this->scopeConfig->isSetFlag(self::XML_PATH_ENABLED, ScopeInterface::SCOPE_STORE, $storeId);
    }

    public function getMessage(int|string|null $storeId = null): string
    {
        return (string)$this->scopeConfig->getValue(self::XML_PATH_MESSAGE, ScopeInterface::SCOPE_STORE, $storeId);
    }
}
```

Set the values in the Admin under **Stores > Configuration > General > Store Notice**, or on the command line. The
second command sets the message for the store view `default` only:

```bash
bin/magento config:set vendor_module/general/enabled 1
bin/magento config:set --scope=stores --scope-code=default vendor_module/general/message "Free shipping in Germany"
bin/magento config:show vendor_module/general/enabled
bin/magento config:show --scope=stores --scope-code=default vendor_module/general/message
```

```text
Value was saved.
Value was saved.
1
Free shipping in Germany
```

- `config:set` only accepts paths that a `system.xml` declares. For any other path it fails with
  `The "vendor_module/general/unknown" path doesn't exist. Verify and try again.`
- `config:show` shows saved values only. For a path that has only its `config.xml` default, it prints an empty
  line.
- Code that reads the value gets the new one right away: `config:set` cleans the cached configuration.

[system.xml](/docs/{{version}}/system_xml) describes field types, source and backend models and dependent fields,
[acl.xml](/docs/{{version}}/acl_xml) the ACL tree, and
[Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views#content-read-configuration-in-code)
how values are inherited from the default scope to websites and store views.

## Add a storefront controller

A controller answers a URL. `etc/frontend/routes.xml` assigns the front name `store-notice` to the module. The file
must be in `etc/frontend/`: in `etc/`, the storefront doesn't load it and the URL returns 404.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="standard">
        <route id="vendor_module" frontName="store-notice">
            <module name="Vendor_Module"/>
        </route>
    </router>
</config>
```

A storefront URL has three parts: front name, controller directory and action class. `/store-notice` is short for
`/store-notice/index/index` and runs `Controller/Index/Index.php`. A class `Controller/Notice/Show.php` would answer
`/store-notice/notice/show`.

The controller implements `HttpGetActionInterface`, so it answers GET and HEAD requests. It gets its dependencies
through the constructor. When the notice is off, it throws `NotFoundException`, and Mage-OS shows the 404 page:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Index;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;
use Magento\Framework\Exception\NotFoundException;
use Vendor\Module\Model\Config;

class Index implements HttpGetActionInterface
{
    public function __construct(
        private readonly JsonFactory $jsonFactory,
        private readonly Config $config
    ) {
    }

    /**
     * @throws NotFoundException
     */
    public function execute(): Json
    {
        if (!$this->config->isEnabled()) {
            throw new NotFoundException(__('Page not found.'));
        }

        return $this->jsonFactory->create()->setData([
            'message' => $this->config->getMessage(),
        ]);
    }
}
```

Flush the cache and call the URL with the values from the previous section. Then turn the notice off for the store
view `default`:

```bash
bin/magento cache:flush
curl -s https://example.com/store-notice
bin/magento config:set --scope=stores --scope-code=default vendor_module/general/enabled 0
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/store-notice
```

```text
{"message":"Free shipping in Germany"}
Value was saved.
404
```

The response has the store view's message, not the default from `config.xml`. The second call returns 404 although
`enabled` is still `1` in the default scope: the store view value wins.

- Controllers return a result object. `JsonFactory` creates JSON, `PageFactory` a page with layout and blocks,
  `RedirectFactory` a redirect. For a page, see the first module in
  [Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-build-a-first-module).
- A form that posts data needs a controller that implements `HttpPostActionInterface`. A POST request to this
  controller doesn't run it: without a valid form key, Mage-OS redirects it to the referring page or the home page.
- Don't extend `Magento\Framework\App\Action\Action`. It's deprecated since Magento 2.4.0 (framework 103.0.0) in
  favor of implementing the action interfaces.
- Mage-OS caches the list of controller classes in the `compiled_config` cache. After you add a controller class, run
  `bin/magento cache:flush`; until then, the new URL returns 404.
- A JSON controller works the same with Luma and Hyvä: call it with `fetch()` from an Alpine.js component or from a
  Luma JavaScript component. A page result renders with the active theme, and its templates need Hyvä support, as
  described in [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility).

[routes.xml](/docs/{{version}}/routes_xml) covers Admin routes and adding controllers to an existing route.
[Working with Adminhtml](/docs/{{version}}/working-with-adminhtml) covers Admin controllers.
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing) covers all result types, POST
requests and form keys, customer-only pages, URL rewrites, custom routers and the full page cache.

## Related pages

- [Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development)
- [Component types](/docs/{{version}}/component-types)
- [Create and package an extension](/docs/{{version}}/create-and-package-an-extension)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
- [Best practices for extension development](/docs/{{version}}/best-practices-for-extension-development)
- [Coding standards](/docs/{{version}}/coding-standards)

## Frequently asked questions

### Does a module in app/code need a composer.json?

No. Mage-OS finds the `registration.php` of a module in `app/code` through `app/etc/registration_globlist.php`, and
the project's `composer.json` autoloads its classes. Add one anyway when your module depends on other modules:
`module:disable` reads its `require` and refuses to disable a module that yours needs.

### Is the sequence in module.xml enough to declare a dependency?

No. `<sequence>` only sets the load order, which decides the merge order of configuration and layout files and the
order of patches. A module listed there that is missing or disabled is ignored without a message. Declare the
dependency in the `require` of your `composer.json`, and add the module to `<sequence>` as well when your files change
its files.

### Why does my new controller return a 404 page?

Check that the module is enabled (`bin/magento module:status Vendor_Module`), that `routes.xml` is in
`etc/frontend/` for a storefront route, and that the class path matches the URL: `/store-notice/notice/show` runs
`Controller/Notice/Show.php`. Then run `bin/magento cache:flush`, because Mage-OS caches the list of
controller classes.

### Should my controller extend Magento\Framework\App\Action\Action?

No. The class is deprecated since Magento 2.4.0. Implement `HttpGetActionInterface` or `HttpPostActionInterface`
and inject what you need, such as `JsonFactory` or `PageFactory`, through the constructor.

### Why does config:show print nothing for my setting?

`config:show` reads the values saved in the database, in `app/etc/config.php` and `app/etc/env.php`, and in
environment variables. It ignores the defaults in `config.xml`. Your code still gets the default through
`ScopeConfigInterface` as long as nobody saved another value.
