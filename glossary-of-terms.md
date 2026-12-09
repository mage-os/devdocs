---
description: Short definitions of the Mage-OS and Magento terms used in these docs, from area and block to service contract, mview and store view.
keywords: Mage-OS glossary, Magento terms, area, module, theme, layout handle, block, container, view model, plugin, observer, preference, virtual type, factory, proxy, repository, service contract, EAV, indexer, mview, scope, ACL
---

# Glossary of terms

[TOC]

Short definitions of the terms used across these docs, in alphabetical order. Follow the links for details.

## A

**ACL resource**: A permission declared in `etc/acl.xml`, such as `Magento_Catalog::products`. Admin roles are granted
resources, and Admin controllers (`ADMIN_RESOURCE`), menu items, configuration sections and web API routes require
them. See [acl.xml](/docs/{{version}}/acl_xml).

**Area**: The part of the application that handles a request, with its own configuration: `frontend`, `adminhtml`,
`webapi_rest`, `webapi_soap`, `graphql` and `crontab`. Files in `etc/` apply to all areas, files in `etc/<area>/` to
one. Templates and layouts live in `view/frontend/`, `view/adminhtml/` or `view/base/` (both).

**Attribute set**: A named list of EAV attributes, sorted into attribute groups, that decides which fields a product
has. Every product belongs to one attribute set.

## B

**Block**: A PHP class that renders a piece of a page, usually with a `.phtml` template. Layout XML places blocks with
`<block>` and changes them with `<referenceBlock>`. See
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates).

## C

**Cache type**: A part of the cache, such as `config`, `layout` or `full_page`, that you can enable, disable and clean
on its own with the `bin/magento cache:*` commands. See [Cache management](/docs/{{version}}/cache-management).

**Component**: Anything registered with `Magento\Framework\Component\ComponentRegistrar`: a module, theme, language
package, library or setup component.

**Container**: A layout element that holds blocks and other containers and can wrap them in an HTML tag. It has no class
and no template. Layout XML changes it with `<referenceContainer>`.

**Content Security Policy (CSP)**: An HTTP header that tells the browser which scripts, styles and hosts a page may
load. `Magento_Csp` sends it, report-only on most pages and enforced on the checkout. See
[Content Security Policy](/docs/{{version}}/content-security-policy).

**Controller**: A class that handles one URL of the form `<frontName>/<controller>/<action>` and returns a result, such
as a page, a redirect or JSON. See
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing) and
[routes.xml](/docs/{{version}}/routes_xml).

**Cron group**: A set of cron jobs that share scheduling settings, such as how far ahead jobs are scheduled and
whether the group runs in a separate process. Declared in `etc/cron_groups.xml`; the core groups are `default`,
`index` and `consumers`. See [cron_groups.xml](/docs/{{version}}/cron_groups_xml) and
[Cron jobs](/docs/{{version}}/cron-jobs).

## D

**Data patch**: A class in `Setup/Patch/Data/` that implements `Magento\Framework\Setup\Patch\DataPatchInterface` and
changes data once, for example to add a product attribute. `bin/magento setup:upgrade` runs new patches and records them
in the `patch_list` table. See
[Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches).

**Declarative schema**: Tables, columns, indexes and foreign keys declared in `etc/db_schema.xml`.
`bin/magento setup:upgrade` compares the declaration with the database and applies the difference. See
[db_schema.xml](/docs/{{version}}/db_schema_xml).

**Dependency injection (DI)**: The object manager creates objects and passes their dependencies to the constructor.
`di.xml` decides which class or argument it uses. See
[Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice) and
[di.xml](/docs/{{version}}/di_xml).

**Deploy mode**: `default`, `developer` or `production`, set with `bin/magento deploy:mode:set`. Production mode serves
compiled code from `generated/` and static files deployed to `pub/static/`.

## E

**EAV (entity-attribute-value)**: A storage model in which attribute values are stored in one table per data type, for
example `catalog_product_entity_varchar` and `catalog_product_entity_int`, so that attributes can be added without
schema changes. Products, categories, customers and customer addresses use EAV.

**Event**: A named point in the code, such as `sales_order_place_after`, at which Mage-OS runs the observers registered
for it. See [Events](/docs/{{version}}/events).

**Extension**: A module, theme or language package distributed as a Composer package. See
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

**Extension attributes**: Extra fields on a data interface, declared in `etc/extension_attributes.xml`, that the web
APIs include. See [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml).

## F

**Factory**: A generated class named `<ClassName>Factory` whose `create()` method returns a new instance of the class.
Inject it to create objects at runtime, such as models, instead of using the object manager.

**Front name**: The first URL segment that routes a request to a module's controllers, declared in
`etc/frontend/routes.xml` or `etc/adminhtml/routes.xml`.

**Full page cache**: Stores complete storefront pages in the built-in cache or in Varnish, so that they are served
without being rendered again. With Varnish, cached pages don't reach PHP at all.

## G

**Generated code**: Factories, proxies, interceptors and other classes that Mage-OS writes to `generated/code/`, on
demand in developer mode and with `bin/magento setup:di:compile` for production.

## H

**Hyvä**: A storefront theme built on Alpine.js and Tailwind CSS that replaces Luma's RequireJS and Knockout. The
Mage-OS installer offers it. Modules with Luma-only storefront code need a Hyvä compatibility module.

## I

**Indexer**: Copies data from the normalized tables into index tables, such as product prices or the search index, so
that storefront queries are fast. An indexer runs on save (`realtime`) or by cron (`schedule`), set with
`bin/magento indexer:set-mode`. See [Indexers](/docs/{{version}}/indexers).

**Integration**: An API client that you set up under **System > Extensions > Integrations**, with its own ACL resources
and OAuth credentials.

**Interceptor**: A generated subclass named `<ClassName>\Interceptor` that Mage-OS creates instead of a class with
plugins. It calls the plugins around the original methods. Mage-OS compiles the plugin calls into the interceptor
(module `Creatuity_Interception`), so a changed plugin needs the generated code deleted, not only a cache flush. See
[di.xml](/docs/{{version}}/di_xml).

## L

**Language package**: A component with the translations for one locale: `language.xml`, `registration.php`
(`ComponentRegistrar::LANGUAGE`) and CSV files with the translated strings. See
[Internationalization](/docs/{{version}}/i18n).

**Layout handle**: The name of a layout XML file, which says on which pages the file applies: `default` on every page,
`catalog_product_view` (route, controller and action) on product pages, and more specific handles such as
`catalog_product_view_type_configurable`. See [layout.xml](/docs/{{version}}/layout_xml).

**Library**: Code registered with `ComponentRegistrar::LIBRARY`, such as the framework in `mage-os/framework`.

**Luma**: The storefront theme of Magento Open Source, built on RequireJS, Knockout and LESS, with Blank as its parent.
Mage-OS ships both.

## M

**Mage-OS**: A community distribution of Magento Open Source. Mage-OS 4.1 is based on Magento Open Source 2.4.9. Its
packages are named `mage-os/*`, while PHP namespaces (`Magento\...`) and the `bin/magento` CLI are unchanged.

**Message queue**: Runs work asynchronously: publishers send messages to topics, and consumers process them, started
by cron or with `bin/magento queue:consumers:start`. Queues run on MySQL, RabbitMQ (AMQP) or a STOMP broker. See
[Message queues](/docs/{{version}}/message-queues).

**Module**: The basic unit of functionality, named `Vendor_Module`: a directory with `registration.php`,
`etc/module.xml` and the module's code and configuration. See
[Module development](/docs/{{version}}/module-development), and [Mage-OS modules](/docs/{{version}}/mage-os-modules) for
the modules Mage-OS adds.

**Mview**: The mechanism behind indexers in `schedule` mode. Subscriptions in `etc/mview.xml` add database triggers that
write the IDs of changed rows to changelog tables named `<view_id>_cl`, and cron reindexes only those IDs.

## O

**Object manager**: The DI container that creates objects and injects their dependencies. Your code shouldn't call it
directly; use constructor injection, factories and proxies.

**Observer**: A class that implements `Magento\Framework\Event\ObserverInterface`, registered for an event in
`etc/events.xml`. Its `execute()` method runs when the event is dispatched. See [Events](/docs/{{version}}/events).

## P

**Page layout**: The column structure of a page, such as `1column`, `2columns-left`, `2columns-right` or `3columns`.

**Plugin**: A class whose `before`, `after` or `around` methods run when a public method of another class is called,
declared with `<plugin>` in `di.xml`. A `before` method changes the arguments, an `after` method the result, and an
`around` method wraps the call. See [Plugins](/docs/{{version}}/plugins).

**Preference**: A `di.xml` rule, `<preference for="..." type="..."/>`, that tells the object manager which class to
create for an interface or class. The core uses preferences to choose interface implementations. Replacing a core class
with a preference is a last resort, because only one preference per type can win.

**Proxy**: A generated class named `<ClassName>\Proxy` that creates the real object only when one of its methods is
first called. Inject it through `di.xml` for expensive dependencies that are not always needed.

## R

**Repository**: A service that loads, saves, deletes and searches entities, such as
`Magento\Catalog\Api\ProductRepositoryInterface` with `get()`, `getById()`, `save()`, `delete()` and `getList()`.
`getList()` takes search criteria with filters, sort orders and paging.

## S

**Schema patch**: A class in `Setup/Patch/Schema/` that implements `Magento\Framework\Setup\Patch\SchemaPatchInterface`,
for schema changes that `db_schema.xml` can't express.

**Scope**: The level at which a configuration value or attribute value applies:

- **Global** (`default` in `core_config_data`): the whole installation.
- **Website**: a group of stores with, for example, its own payment and shipping settings and, if configured, its own
  customer accounts and prices.
- **Store**: groups store views under a website and sets their root category. It is not a configuration scope.
- **Store view**: usually one language of a store, and the most specific scope. In code and in `core_config_data` it is
  the `stores` scope, identified by the store view code or ID.

See [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views).

**Service contract**: The PHP interfaces in a module's `Api/` directory (services such as repositories) and `Api/Data/`
directory (data interfaces). Other modules and the web APIs use them, and they are usually marked `@api`. See
[Service contracts](/docs/{{version}}/service-contracts).

**Static content deployment**: `bin/magento setup:static-content:deploy` copies and compiles the CSS, JavaScript, fonts
and images of themes and modules to `pub/static/`, which production mode requires.

**Store**: A level between website and store view that groups store views and sets their root category. See
**Scope**.

**Store view**: The most specific scope, usually one language of a store; `stores` in code and in `core_config_data`.
See **Scope**.

## T

**Theme**: A component that defines the look of the storefront or the Admin: `theme.xml`, `registration.php`
(`ComponentRegistrar::THEME`, with a name such as `frontend/Vendor/theme`), layouts, templates and assets. A theme can
inherit from a parent theme. See [Theme development](/docs/{{version}}/theme-development).

## U

**URN**: The `urn:magento:` notation that XML files use to point to their schema, for example
`urn:magento:framework:ObjectManager/etc/config.xsd` or `urn:magento:module:Magento_Store:etc/config.xsd`.

## V

**View model**: A class that implements `Magento\Framework\View\Element\Block\ArgumentInterface` and holds the logic a
template needs. Layout XML passes it to a block as an argument, and the template gets it with `$block->getData()`.

**Virtual type**: A `<virtualType>` in `di.xml` that defines a named variant of a class with other constructor
arguments, without writing a PHP class. See [di.xml](/docs/{{version}}/di_xml).

## W

**Website**: The top level below the global scope, with its own payment and shipping settings and, if configured, its
own customers and prices. See **Scope**.

**Web API**: The REST, SOAP and GraphQL endpoints of Mage-OS. See
[Overview of the APIs](/docs/{{version}}/web-api-overview).
