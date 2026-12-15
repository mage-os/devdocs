---
description: Short definitions of the Mage-OS and Magento terms used in these docs, from area and block to service contract, mview and store view.
keywords: Mage-OS glossary, Magento terms, area, module, theme, layout handle, block, container, view model, plugin, observer, preference, virtual type, factory, proxy, repository, service contract, model, resource model, collection, search criteria, EAV, indexer, mview, scope, ACL, jsLayout, Knockout, Alpine.js, lazy ghost, NonLazy, metapackage, quote, order, salable quantity, env.php
---

# Glossary of terms

[TOC]

Short definitions of the terms used across these docs, in alphabetical order. Follow the links for details.

## A

**ACL resource**: A permission declared in `etc/acl.xml`, such as `Magento_Catalog::products`. Admin roles are granted
resources, and Admin controllers (`ADMIN_RESOURCE`), menu items, configuration sections and web API routes require
them. See [acl.xml](/docs/{{version}}/acl_xml).

**Action**: The class that a router runs for a request, `Controller/<Controller>/<Action>.php`. It implements
`Magento\Framework\App\ActionInterface`, and its `execute()` method returns a result. In
`<frontName>/<controller>/<action>`, the last segment names it. See
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing#content-write-an-action-class).

**Alpine.js**: The JavaScript framework of Hyvä themes. Templates declare components with `x-data` and bind them with
attributes such as `x-text` and `@click`. See [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).

**Area**: The part of the application that handles a request, with its own configuration: `frontend`, `adminhtml`,
`webapi_rest`, `webapi_soap`, `graphql` and `crontab`. Files in `etc/` apply to all areas, files in `etc/<area>/` to
one. Templates and layouts live in `view/frontend/`, `view/adminhtml/` or `view/base/` (both).

**Attribute**: A field of an EAV entity, such as `name` or `price` of a product, stored in `eav_attribute`. Its backend
type, `varchar`, `int`, `decimal`, `text`, `datetime` or `static` (a column of the entity table), decides the table that
holds its values. See [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches).

**Attribute set**: A named list of EAV attributes, sorted into attribute groups, that decides which fields a product
has. Every product belongs to one attribute set.

## B

**Block**: A PHP class that renders a piece of a page, usually with a `.phtml` template. Layout XML places blocks with
`<block>` and changes them with `<referenceBlock>`. See
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates).

## C

**Cache type**: A part of the cache, such as `config`, `layout` or `full_page`, that you can enable, disable and clean
on its own with the `bin/magento cache:*` commands. See [Cache management](/docs/{{version}}/cache-management).

**Category**: A node of the catalog's category tree, stored as an EAV entity in `catalog_category_entity`. Every store
has a root category, and its subcategories make up the storefront navigation.

**Collection**: A class that loads a filtered, sorted list of models from one table and extends
`Magento\Framework\Model\ResourceModel\Db\Collection\AbstractCollection`. Collections of EAV entities, such as the
product collection, extend `Magento\Eav\Model\Entity\Collection\AbstractCollection`. See
[Database access and ORM](/docs/{{version}}/database-access-and-orm#content-model-resource-model-and-collection).

**compiled_plugins**: The cache type that `Creatuity_Interception` adds. It holds the plugin configuration of each area
in `generated/metadata/staticcache/`. See **Interceptor** and
[Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers#content-code-and-caches).

**Component**: Anything registered with `Magento\Framework\Component\ComponentRegistrar`: a module, theme, language
package, library or setup component.

**config.php**: `app/etc/config.php`, the configuration that is the same on every environment of a project: the enabled
modules, and the websites, store views, themes and settings that `bin/magento app:config:dump` writes. It belongs in
Git. See [Basic configuration](/docs/{{version}}/basic-configuration#content-shared-configuration-in-configphp).

**Consumer**: A process that reads the messages of a queue and passes each one to a handler, declared in
`etc/queue_consumer.xml`. Cron starts the consumers, or you start one with `bin/magento queue:consumers:start <name>`.
See [Message queues](/docs/{{version}}/message-queues#content-handle-the-messages-in-a-consumer).

**Container**: A layout element that holds blocks and other containers and can wrap them in an HTML tag. It has no class
and no template. Layout XML changes it with `<referenceContainer>`.

**Content Security Policy (CSP)**: An HTTP header that tells the browser which scripts, styles and hosts a page may
load. `Magento_Csp` sends it, report-only on most pages and enforced on the checkout. See
[Content Security Policy](/docs/{{version}}/content-security-policy).

**Controller**: A class that handles one URL of the form `<frontName>/<controller>/<action>` and returns a result, such
as a page, a redirect or JSON. See
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing) and
[routes.xml](/docs/{{version}}/routes_xml).

**core_config_data**: The table with the settings saved under **Stores > Configuration** or with
`bin/magento config:set`, one row per path, scope and scope ID. Values in `config.php`, `env.php` and environment
variables take precedence. See [Basic configuration](/docs/{{version}}/basic-configuration#content-which-value-wins).

**Credit memo**: A refund for invoiced items of an order, stored in `sales_creditmemo`. The money is refunded online
through the payment method or offline.

**Cron group**: A set of cron jobs that share scheduling settings, such as how far ahead jobs are scheduled and
whether the group runs in a separate process. Declared in `etc/cron_groups.xml`; the core groups are `default`,
`index` and `consumers`. See [cron_groups.xml](/docs/{{version}}/cron_groups_xml) and
[Cron jobs](/docs/{{version}}/cron-jobs).

**Cron job**: A task declared in `etc/crontab.xml` with a schedule and a method to run. `bin/magento cron:run`, which
the system crontab starts every minute, schedules the jobs in the `cron_schedule` table and runs those that are due. See
[Cron jobs](/docs/{{version}}/cron-jobs).

**Customer group**: Groups customers for tax classes, catalog and cart price rules and tier prices. Every customer
belongs to one group, and visitors who aren't logged in belong to `NOT LOGGED IN` (ID 0). A new installation also has
General, Wholesale and Retailer.

**Customer sections**: The customer-specific data, such as the cart and the customer's name, that the storefront loads
from `customer/section/load` after the page, so that the page itself stays cacheable. Luma keeps the sections in local
storage; Hyvä passes them to Alpine.js components. See
[Private content and customer sections](/docs/{{version}}/private-content-on-luma).

## D

**Data interface**: An interface in a module's `Api/Data/` directory with a getter and a setter per field of an entity,
such as `Magento\Catalog\Api\Data\ProductInterface`. Service contracts and the web APIs use it instead of the model. See
[Data interfaces and models](/docs/{{version}}/data-interfaces-and-models#content-data-interface).

**Data patch**: A class in `Setup/Patch/Data/` that implements `Magento\Framework\Setup\Patch\DataPatchInterface` and
changes data once, for example to add a product attribute. `bin/magento setup:upgrade` runs new patches and records them
in the `patch_list` table. See
[Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches).

**db_schema_whitelist.json**: The file next to `etc/db_schema.xml` that lists the tables, columns, indexes and
constraints a module has declared. `setup:upgrade` drops an element that was removed from `db_schema.xml` only if a
whitelist names it. Generate it with `bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module`.
See [db_schema.xml](/docs/{{version}}/db_schema_xml#content-dbschemawhitelistjson).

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

**env.php**: `app/etc/env.php`, the configuration of one environment: the database, cache, session and queue
connections, the encryption key, the Admin path, the deploy mode and the settings locked with `config:set --lock-env`.
Keep it out of Git. See [Basic configuration](/docs/{{version}}/basic-configuration#content-settings-in-envphp).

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

**GraphQL**: The web API at `/graphql` for storefronts, headless frontends and apps. Modules declare their part of the
schema in `etc/schema.graphqls` and implement its resolvers. See [GraphQL APIs](/docs/{{version}}/graphql-apis) and
[schema.graphqls](/docs/{{version}}/schema_graphqls).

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

**Invoice**: Records that an order, or some of its items, was billed, stored in `sales_invoice`. With an online payment
method, creating the invoice can capture the payment online.

## J

**jsLayout**: The block argument in layout XML that lists the Knockout UI components of a Luma block, such as the
checkout, with their JavaScript files and settings. The template passes it to `Magento_Ui/js/core/app` in a
`text/x-magento-init` script. See
[UI components in Luma](/docs/{{version}}/ui-components#content-a-storefront-component-step-by-step) and
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout).

## K

**Key rotation** means adding a key for new writes while keeping existing keys available for reads.
Re-encrypting stored values is a separate step. See
[Encryption key management](/docs/{{version}}/encryption-key-management).

**Knockout**: The JavaScript library that Luma's UI components use to bind data to HTML. Its templates are `.html` files
in `view/<area>/web/template/`. Hyvä doesn't use it. See
[UI components in Luma](/docs/{{version}}/ui-components#content-knockout-templates).

## L

**Language package**: A component with the translations for one locale: `language.xml`, `registration.php`
(`ComponentRegistrar::LANGUAGE`) and CSV files with the translated strings. See
[Internationalization](/docs/{{version}}/i18n).

**Layout handle**: The name of a layout XML file, which says on which pages the file applies: `default` on every page,
`catalog_product_view` (route, controller and action) on product pages, and more specific handles such as
`catalog_product_view_type_configurable`. See [layout.xml](/docs/{{version}}/layout_xml).

**Lazy ghost**: An object whose constructor runs when the object is first used, not when it's injected. On PHP 8.4 and
later, after `bin/magento setup:di:compile`, the object manager creates the classes that the compiler found suitable as
lazy ghosts (`ReflectionClass::newLazyGhost()`). See **NonLazy** and
[Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice#content-lazy-objects).

**Library**: Code registered with `ComponentRegistrar::LIBRARY`, such as the framework in `mage-os/framework`.

**Luma**: The storefront theme of Magento Open Source, built on RequireJS, Knockout and LESS, with Blank as its parent.
Mage-OS ships both.

## M

**M137 Admin theme**: The default Admin theme of Mage-OS, `MageOS/m137-admin-theme` from the package
`mage-os/theme-adminhtml-m137`, a child of `Magento/backend`. `MageOS_ThemeAdminhtmlSwitcher` selects the Admin theme.
See [Admin theme switcher and the M137 Admin theme](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher).

**Mage-OS**: A community distribution of Magento Open Source. Mage-OS 4.2 is based on Magento Open Source 2.4.9. Its
packages are named `mage-os/*`, while PHP namespaces (`Magento\...`) and the `bin/magento` CLI are unchanged.

**Message queue**: Runs work asynchronously: publishers send messages to topics, and consumers process them, started
by cron or with `bin/magento queue:consumers:start`. Queues run on MySQL, RabbitMQ (AMQP) or a STOMP broker. See
[Message queues](/docs/{{version}}/message-queues).

**Metapackage**: A Composer package of the type `metapackage` that contains no files and only requires other packages.
`mage-os/product-community-edition` is the metapackage of a Mage-OS release: it requires the `mage-os/*` packages of the
release in exact versions. See [Versions and updates](/docs/{{version}}/versions-and-updates#content-upgrade).

**Mixin**: A RequireJS module, declared under `config.mixins` in `requirejs-config.js`, that receives a JavaScript
module of the core or of another module and returns a changed version of it, so that you don't replace the file. See
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes#content-mixins).

**Model**: A class that extends `Magento\Framework\Model\AbstractModel` and holds the data of one entity, such as one
table row. Its resource model loads and saves it. See
[Database access and ORM](/docs/{{version}}/database-access-and-orm#content-model-resource-model-and-collection).

**Module**: The basic unit of functionality, named `Vendor_Module`: a directory with `registration.php`,
`etc/module.xml` and the module's code and configuration. See
[Module development](/docs/{{version}}/module-development), and [Mage-OS modules](/docs/{{version}}/mage-os-modules) for
the modules Mage-OS adds.

**Mview**: The mechanism behind indexers in `schedule` mode. Subscriptions in `etc/mview.xml` add database triggers that
write the IDs of changed rows to changelog tables named `<view_id>_cl`, and cron reindexes only those IDs.

## N

**n98-magerun2**: A command-line tool for development and administration that ships with Mage-OS as
`vendor/bin/n98-magerun2`. It adds commands that `bin/magento` doesn't have, for example to read and write
`app/etc/env.php`. See
[Inspect a project before you change it](/docs/{{version}}/inspect-a-project#content-faster-answers-with-n98-magerun2).

**NonLazy**: The PHP attribute `#[\Magento\Framework\ObjectManager\Attribute\NonLazy]`. On a class, it makes the object
manager run the constructor at once instead of creating a lazy ghost. See **Lazy ghost**.

## O

**Object manager**: The DI container that creates objects and injects their dependencies. Your code shouldn't call it
directly; use constructor injection, factories and proxies.

**Observer**: A class that implements `Magento\Framework\Event\ObserverInterface`, registered for an event in
`etc/events.xml`. Its `execute()` method runs when the event is dispatched. See [Events](/docs/{{version}}/events).

**OpenSearch**: The search engine that Mage-OS uses for quick search, advanced search and layered navigation. The
`catalogsearch_fulltext` indexer copies the product data into it. See [Search](/docs/{{version}}/search).

**Order**: A placed purchase, stored in `sales_order` with its items in `sales_order_item`. Checkout creates it from the
quote. Customers see its `increment_id` as the order number. See
[REST APIs](/docs/{{version}}/rest-apis#content-orders).

## P

**Page layout**: The column structure of a page, such as `1column`, `2columns-left`, `2columns-right` or `3columns`.

**Plugin**: A class whose `before`, `after` or `around` methods run when a public method of another class is called,
declared with `<plugin>` in `di.xml`. A `before` method changes the arguments, an `after` method the result, and an
`around` method wraps the call. See [Plugins](/docs/{{version}}/plugins).

**Preference**: A `di.xml` rule, `<preference for="..." type="..."/>`, that tells the object manager which class to
create for an interface or class. The core uses preferences to choose interface implementations. Replacing a core class
with a preference is a last resort, because only one preference per type can win.

**Product type**: Decides how a product is sold and priced: `simple`, `virtual`, `configurable`, `grouped`, `bundle` or
`downloadable`, stored in `catalog_product_entity.type_id`. Modules declare types in `etc/product_types.xml`. See
[product_types.xml](/docs/{{version}}/product_types_xml).

**Proxy**: A generated class named `<ClassName>\Proxy` that creates the real object only when one of its methods is
first called. Inject it through `di.xml` for expensive dependencies that are not always needed.

## Q

**Quote**: The cart, stored in `quote` with its items in `quote_item`: the products, addresses and shipping and payment
methods before the order is placed. Placing the order converts the quote into an order. See
[REST APIs](/docs/{{version}}/rest-apis#content-carts-and-checkout).

## R

**RabbitMQ**: A message broker that message queues use through the `amqp` connection instead of the database, configured
in the `queue` section of `app/etc/env.php`. See [Message queues](/docs/{{version}}/message-queues#content-rabbitmq).

**Redis**: See **Valkey**. Mage-OS works with both.

**replace**: The section of a package's `composer.json` that declares that the package contains the code of other
packages. For example, `mage-os/module-catalog` 4.2.0 replaces
`magento/module-catalog` 104.0.9. Check the entry for each dependency. A module
such as `mage-os/module-rma` has no such entry. See
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension#content-require-magento-package-names).

**Repository**: A service that loads, saves, deletes and searches entities, such as
`Magento\Catalog\Api\ProductRepositoryInterface` with `get()`, `getById()`, `save()`, `delete()` and `getList()`.
`getList()` takes search criteria with filters, sort orders and paging.

**RequireJS**: The JavaScript module loader of Luma and the Admin. Modules are defined with `define()`, and
`requirejs-config.js` files declare paths, shims and mixins. See
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes) and
[requirejs-config.js](/docs/{{version}}/requirejs-config_js).

**Reservation**: A row in `inventory_reservation` that records a stock change of an order for one SKU and stock: a
negative quantity when the order is placed, a positive one when it ships or is cancelled. See **Salable quantity** and
[MageOS_InventoryReservationsGrid and MageOS_ExtensionDirectory](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory).

**Resource model**: A class that extends `Magento\Framework\Model\ResourceModel\Db\AbstractDb` and loads, saves and
deletes the rows of one table for a model. See
[Database access and ORM](/docs/{{version}}/database-access-and-orm#content-model-resource-model-and-collection).

**REST**: The web API under `/rest/<store_code>/V1/`. `etc/webapi.xml` maps each route to a service contract method and
an ACL resource. See [REST APIs](/docs/{{version}}/rest-apis) and [webapi.xml](/docs/{{version}}/webapi_xml).

**Result**: The object an action returns, created with `Magento\Framework\Controller\ResultFactory`: a page, JSON, a
redirect, a forward or raw output. See
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing#content-return-a-result).

**Router**: Matches a request to an action. The front controller asks the routers of `Magento\Framework\App\RouterList`
in the order of their `sortOrder`, and the first match wins: the standard router reads the front name, the URL rewrite
router the URL rewrites. See
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing#content-add-a-custom-router).

## S

**Salable quantity**: The quantity of a product that customers can still buy from a stock: the quantity of the stock's
sources minus the reservations of orders that haven't shipped yet. See
[REST APIs](/docs/{{version}}/rest-apis#content-stock-and-prices).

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

**Search criteria**: The filters, sort orders and page settings that the `getList()` method of a repository takes, as
`Magento\Framework\Api\SearchCriteriaInterface`. Build them with `SearchCriteriaBuilder`: filter groups are combined
with AND, the filters in one group with OR. See
[Database access and ORM](/docs/{{version}}/database-access-and-orm#content-search-criteria).

**Service contract**: The PHP interfaces in a module's `Api/` directory (services such as repositories) and `Api/Data/`
directory (data interfaces). Other modules and the web APIs use them, and they are usually marked `@api`. See
[Service contracts](/docs/{{version}}/service-contracts).

**Shipment**: Records which items of an order were shipped, with their tracking numbers, stored in `sales_shipment`.

**SKU**: The unique text identifier of a product (stock keeping unit), at most 64 characters, in
`catalog_product_entity.sku`. The REST API, the product import and the inventory identify products by SKU.

**SOAP**: The web API under `/soap/<store_code>`, with a WSDL, for integrations that require one. It exposes the same
services as REST. See [Web API overview](/docs/{{version}}/web-api-overview#content-soap).

**Source**: A place that holds stock, such as a warehouse, in Multi-Source Inventory. A source item holds the quantity
and stock status of one SKU in one source. A new installation has the source `default`. See
[REST APIs](/docs/{{version}}/rest-apis#content-stock-and-prices).

**Static content deployment**: `bin/magento setup:static-content:deploy` copies and compiles the CSS, JavaScript, fonts
and images of themes and modules to `pub/static/`, which production mode requires.

**Stock**: A group of sources that one or more websites sell from. A new installation has the stock `1`, **Default
Stock**, with the source `default`, for the main website, `base`. See
[REST APIs](/docs/{{version}}/rest-apis#content-stock-and-prices).

**Store**: A level between website and store view that groups store views and sets their root category. See
**Scope**.

**Store view**: The most specific scope, usually one language of a store; `stores` in code and in `core_config_data`.
See **Scope**.

## T

**Tailwind CSS**: The utility CSS framework of Hyvä themes. The theme's build looks for class names in templates, so a
module with Hyvä templates must be in the theme's Tailwind content paths. See
[Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility#content-add-your-templates-to-the-tailwind-build).

**Theme**: A component that defines the look of the storefront or the Admin: `theme.xml`, `registration.php`
(`ComponentRegistrar::THEME`, with a name such as `frontend/Vendor/theme`), layouts, templates and assets. A theme can
inherit from a parent theme. See [Theme development](/docs/{{version}}/theme-development).

**Topic**: The name that code publishes messages to, declared with its message type in `etc/communication.xml`.
`etc/queue_topology.xml` routes a topic to queues. See
[Message queues](/docs/{{version}}/message-queues#content-declare-the-topic-and-its-message-type).

## U

**UI component**: A part of a page that is declared in XML or in a `jsLayout` argument and rendered in the browser with
Knockout: Admin grids and forms in `view/adminhtml/ui_component/`, and Luma storefront parts such as the checkout and
the minicart. See [UI components in Luma](/docs/{{version}}/ui-components) and
[Admin grids and forms](/docs/{{version}}/admin-grids-and-forms).

**URN**: The `urn:magento:` notation that XML files use to point to their schema, for example
`urn:magento:framework:ObjectManager/etc/config.xsd` or `urn:magento:module:Magento_Store:etc/config.xsd`.

## V

**Valkey**: An in-memory key-value store, compatible with Redis, that Mage-OS uses for the cache, the full page cache
and sessions. Caches take the `valkey` or `redis` backend, sessions the `redis` handler. See
[Deploying to production](/docs/{{version}}/production-deployment#content-cache-and-page-cache-valkey).

**Varnish**: An HTTP cache in front of the web server that serves the full page cache in production, so that cached
pages don't reach PHP. `bin/magento varnish:vcl:generate` writes its configuration. See
[Deploying to production](/docs/{{version}}/production-deployment#content-full-page-cache-varnish).

**View model**: A class that implements `Magento\Framework\View\Element\Block\ArgumentInterface` and holds the logic a
template needs. Layout XML passes it to a block as an argument, and the template gets it with `$block->getData()`.

**Virtual type**: A `<virtualType>` in `di.xml` that defines a named variant of a class with other constructor
arguments, without writing a PHP class. See [di.xml](/docs/{{version}}/di_xml).

## W

**Website**: The top level below the global scope, with its own payment and shipping settings and, if configured, its
own customers and prices. See **Scope**.

**Web API**: The REST, SOAP and GraphQL endpoints of Mage-OS. See
[Web API overview](/docs/{{version}}/web-api-overview).

**Widget**: A block with parameters, declared in `etc/widget.xml`, that editors insert into CMS content or place with
widget instances. In Luma's JavaScript, the word also means a jQuery UI widget, created with `$.widget()`. See
[Widgets](/docs/{{version}}/widgets) and
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes#content-jquery-ui-widgets).
