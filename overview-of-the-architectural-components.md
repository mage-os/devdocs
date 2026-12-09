---
description: The Mage-OS architecture in one page, covering layers, areas, modules, dependency injection, extension mechanisms and the request flow.
keywords: Mage-OS architecture, layers, areas, modules, dependency injection, di.xml, plugins, observers, preferences, layout XML, front controller, routers, request flow
---

# Architectural overview

[TOC]

Mage-OS is a modular PHP application. A small framework (`magento/framework`, installed in
`vendor/mage-os/framework`) provides routing, dependency injection, configuration, events, caching and database
access. Every feature on top of it, from the catalog to the checkout, is a module. Your own code is a module or a
theme too: it changes core behavior through configuration files instead of edits to `vendor/`, so it survives
updates. This page shows how the parts work together.
[Brief explanation of each component](/docs/{{version}}/component-types) describes the files of
each component type.

## Modules and components

Mage-OS knows five component types: modules, themes, language packs, libraries and the setup application. Each one
registers itself with `Magento\Framework\Component\ComponentRegistrar` in its `registration.php`.

A module, named `Vendor_Module`, bundles one feature: PHP classes, configuration in `etc/`, and layouts, templates
and assets in `view/`. Modules declare how they relate to each other:

- `composer.json` lists the packages the module needs.
- `<sequence>` in `etc/module.xml` makes Mage-OS load another module's configuration first, so that yours can
  change it.
- `app/etc/config.php` records which modules are enabled. `bin/magento module:enable` and `module:disable` change
  it.

Modules don't edit each other's files. They call each other's service contracts and use the extension mechanisms
described below.

## Layers

The code of a module falls into four layers. Each layer uses the one below it.

| Layer | What it does | Where it lives |
|-------|--------------|----------------|
| Presentation | Turns requests into responses: controllers, layout XML, blocks, view models, templates, UI components. The REST, SOAP and GraphQL APIs are entry points of this layer too. | `Controller/`, `Block/`, `ViewModel/`, `view/<area>/`, `etc/webapi.xml`, `etc/schema.graphqls` |
| Service contracts | The public PHP API of the module: repository, management and data interfaces, marked `@api`. | `Api/`, `Api/Data/` |
| Domain | Business logic: models and the classes that implement the service contracts. | `Model/` |
| Persistence | Reads and writes the database: resource models, collections and the table definitions. | `Model/ResourceModel/`, `etc/db_schema.xml` |

Code outside a module, including your own modules, should call the module's service contracts: for example
`Magento\Catalog\Api\ProductRepositoryInterface` instead of the product model or its resource model to load and save
a product. Interfaces marked `@api` are what other code may rely on; the classes behind them may change. For read-only
lists on the storefront, core blocks and view models use collections: `addStoreFilter()`, `setVisibility()` and
`addUrlRewrite()` have no equivalent in a repository's `getList()`. The view model on
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates) is an example. See
[Service contracts](/docs/{{version}}/service-contracts) and
[Database access and ORM](/docs/{{version}}/database-access-and-orm).

## Areas

Every request runs in one area. The area decides which configuration is loaded: the global files in `etc/` plus
the area's files in `etc/<area>/` (for example `etc/frontend/di.xml` or `etc/adminhtml/events.xml`), and for pages
the view files in `view/<area>/` plus `view/base/`.

| Area code | Serves | Chosen when |
|-----------|--------|-------------|
| `frontend` | Storefront | No other area claims the URL |
| `adminhtml` | Admin panel | The path starts with the admin front name (`backend/frontName` in `app/etc/env.php`, set during installation) |
| `webapi_rest` | REST API | The path starts with `/rest` |
| `webapi_soap` | SOAP API | The path starts with `/soap` |
| `graphql` | GraphQL API | The path starts with `/graphql` |
| `crontab` | Cron jobs | `bin/magento cron:run` runs the scheduled jobs |

The codes are constants of `Magento\Framework\App\Area`. Area-specific files keep code out of requests that don't
need it: an observer registered in `etc/frontend/events.xml` never runs in the Admin or in the REST API.

## Dependency injection

Classes don't create the objects they depend on. They declare them as constructor parameters, preferably as
interfaces, and the object manager creates and passes them:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Psr\Log\LoggerInterface;
use Vendor\Module\Api\ItemRepositoryInterface;

class ItemExport
{
    public function __construct(
        private readonly ItemRepositoryInterface $itemRepository,
        private readonly LoggerInterface $logger,
        private readonly string $fileName = 'items.csv'
    ) {
    }
}
```

The wiring lives in `di.xml` files: `app/etc/di.xml`, the `etc/di.xml` of every module, and the area-specific
`etc/<area>/di.xml`. There are no annotations or attributes that inject dependencies. A `di.xml` maps interfaces to
classes (preferences), sets constructor arguments and declares plugins:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\ItemRepositoryInterface" type="Vendor\Module\Model\ItemRepository"/>
    <type name="Vendor\Module\Model\ItemExport">
        <arguments>
            <argument name="fileName" xsi:type="string">export/items.csv</argument>
        </arguments>
    </type>
    <type name="Magento\Catalog\Api\ProductRepositoryInterface">
        <plugin name="vendor_module_product_repository" type="Vendor\Module\Plugin\ProductRepositoryPlugin"/>
    </type>
</config>
```

- Injected objects are shared: within one request, every class that asks for `LoggerInterface` gets the same
  instance. For new instances, inject a factory such as `ItemFactory`. A type declared with `shared="false"` is
  created anew for every class that asks for it.
- Mage-OS generates factories, proxies and the interceptors that run plugins in `generated/code/`: on demand in
  developer mode, and with `bin/magento setup:di:compile` for production. The plugin calls are compiled into the
  interceptors, so after you add, change or remove a plugin, delete `generated/code/*` and `generated/metadata/*` in
  developer mode; `cache:flush` alone isn't enough. See [Plugins](/docs/{{version}}/plugins).
- Don't use the object manager directly in your classes.
- On PHP 8.4 and later, after `bin/magento setup:di:compile`, the object manager creates most objects as lazy
  ghosts: the constructor runs when the object is first used. Core classes are lazy unless they opt out. Your own
  classes are lazy only if their constructor does nothing but assign its parameters; any other constructor runs
  right away. Mark a class with `#[\Magento\Framework\ObjectManager\Attribute\NonLazy]` to build it right away in
  any case, for example when it relies on what its dependencies do in their constructors.
  `'lazy_object_loading_disabled' => true` in `app/etc/env.php` turns lazy ghosts off. This is a Mage-OS feature;
  upstream Magento ignores the attribute.

See [di.xml](/docs/{{version}}/di_xml) for all elements.

## Extension mechanisms

You change what core modules do without editing them:

| Mechanism | Declared in | Use it to |
|-----------|-------------|-----------|
| Plugin | `<plugin>` in `di.xml` | Run code before, after or around a public method of a class or interface. |
| Event observer | `events.xml` | React to an event that core code dispatches, such as `sales_order_place_after`. |
| Preference | `<preference>` in `di.xml` | Replace the class that implements an interface, or a whole class. |
| Constructor arguments | `<type>` or `<virtualType>` with `<arguments>` in `di.xml` | Change the values and objects a class receives, for example add an entry to a list. |
| Layout XML | `view/<area>/layout/<handle>.xml` | Add, move or remove blocks on a page, and change their templates. |
| Extension attributes | `extension_attributes.xml` | Add fields to the data interfaces of other modules. |

Prefer plugins and observers. Any number of modules can plug into the same method or observe the same event, but
only one preference per type wins, so a preference breaks every other module that replaces the same class. See
[Plugins](/docs/{{version}}/plugins), [Events and observers](/docs/{{version}}/events),
[layout.xml](/docs/{{version}}/layout_xml) and
[extension_attributes.xml](/docs/{{version}}/extension_attributes_xml).

## How a request is handled

```text
pub/index.php
 └─ Bootstrap::run(Http)
     ├─ Http::launch()
     │   ├─ AreaList: front name → area, load the area configuration
     │   ├─ FrontController::dispatch()
     │   │   ├─ routers in sortOrder: the first match() returns an action
     │   │   └─ action execute(): returns a result (page, JSON, redirect, ...)
     │   └─ result renderResult(): writes the result into the response
     └─ response sendResponse()
```

1. **Entry point.** The web server passes requests for pages and APIs to `pub/index.php`. It loads
   `app/bootstrap.php` (Composer autoloader, environment checks), creates `Magento\Framework\App\Bootstrap` and runs
   the `Magento\Framework\App\Http` application.
2. **Area.** `Http::launch()` takes the first path segment of the URL, the front name, asks
   `Magento\Framework\App\AreaList` for the area code, sets it, and loads the area's DI configuration.
3. **Front controller.** It then gets `Magento\Framework\App\FrontControllerInterface`. That's
   `Magento\Framework\App\FrontController` in `frontend` and `adminhtml`; the API areas use
   `Magento\Webapi\Controller\Rest`, `Magento\Webapi\Controller\Soap` and `Magento\GraphQl\Controller\GraphQl`. With
   the built-in full page cache, the plugin `Magento\PageCache\Model\App\FrontController\BuiltinPlugin` returns a
   cached storefront page before any router runs. With Varnish, cached pages don't reach Mage-OS at all.
4. **Routers.** `FrontController::dispatch()` asks each router of `Magento\Framework\App\RouterListInterface`,
   ordered by `sortOrder`, to `match()` the request. The first router that returns an action wins. The storefront
   routers are listed in the table below the steps.
5. **Action.** The standard router maps `/<frontName>/<controller>/<action>` to the class
   `<Vendor>\<Module>\Controller\<Controller>\<Action>`. The front name comes from the module's
   `etc/frontend/routes.xml`, and missing segments default to `index`. Admin actions live in
   `Controller\Adminhtml\`. An action implements `Magento\Framework\App\Action\HttpGetActionInterface`,
   `HttpPostActionInterface` or both. See [routes.xml](/docs/{{version}}/routes_xml).
6. **Result.** `execute()` returns a `Magento\Framework\Controller\ResultInterface`: a page, JSON, raw output, a
   redirect or a forward to another action. `Magento\Framework\Controller\ResultFactory` creates each of them
   (`TYPE_PAGE`, `TYPE_JSON`, `TYPE_RAW`, `TYPE_REDIRECT`, `TYPE_FORWARD`).
7. **Layout.** For a page, Mage-OS loads the layout handles `default` and the full action name
   (`<route id>_<controller>_<action>`, for example `catalog_product_view`), plus the handles that the action adds,
   such as `catalog_product_view_type_simple`. It merges the layout XML of all modules
   and the theme for these handles, creates the blocks and renders their templates. See
   [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates).
8. **Response.** `Http::launch()` renders the result into the response and dispatches the
   `controller_front_send_response_before` event. `Bootstrap::run()` sends the response.

| Router | Class | sortOrder | Matches |
|--------|-------|-----------|---------|
| `robots` | `Magento\Robots\Controller\Router` | 10 | `robots.txt` |
| `securitytxt` | `Magento\Securitytxt\Controller\Router` | 10 | `.well-known/security.txt` |
| `mageos_aeo_llms` | `MageOS\Aeo\Model\Router\LlmsTxtRouter` | 15 | `llms.txt` and `llms-full.txt`, if they're enabled |
| `urlrewrite` | `Magento\UrlRewrite\Controller\Router` | 20 | Search engine friendly URLs from the `url_rewrite` table: products, categories and CMS pages. It rewrites the request to the target path, for example `catalog/product/view/id/42`, which the standard router then matches. |
| `standard` | `Magento\Framework\App\Router\Base` | 30 | `/<frontName>/<controller>/<action>` of the modules |
| `cms` | `Magento\Cms\Controller\Router` | 60 | URL keys of CMS pages that have no URL rewrite |
| `swissup_ignition` | `Swissup\Ignition\Controller\Router` | 75 | `_ignition/update-config` of the Ignition error page |
| `default` | `Magento\Framework\App\Router\DefaultRouter` | 100 | Everything else: the 404 page |

A module adds a router with an item in the `routerList` argument of `Magento\Framework\App\RouterList` in its
`etc/frontend/di.xml`. The admin uses `Magento\Backend\App\Router` and the default router.
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing) builds an action for each
result type and a custom router.

The API areas skip routers and layouts. For a REST request, `Magento\Webapi\Controller\Rest` finds the route in the
`etc/webapi.xml` files, checks its ACL resource, converts the request into method arguments, calls the service
contract method and returns the result as JSON, or as XML if the request asks for `application/xml`.
`Magento\GraphQl\Controller\GraphQl` runs the query against the schema merged from the `etc/schema.graphqls` files
of all modules and calls their resolvers. Cron requests don't
come through `pub/index.php`: `bin/magento cron:run` starts the `Magento\Framework\App\Cron` application in the
`crontab` area, which runs the jobs that modules declare in `etc/crontab.xml`.

## Related pages

- [Component types](/docs/{{version}}/component-types)
- [Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development)
- [Service contracts](/docs/{{version}}/service-contracts)
- [di.xml](/docs/{{version}}/di_xml)
- [webapi.xml](/docs/{{version}}/webapi_xml)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [Directory structure](/docs/{{version}}/directory-structure)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
- [Deploying to production](/docs/{{version}}/production-deployment)
