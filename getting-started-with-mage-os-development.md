---
description: Start developing for Mage-OS with developer mode, the bin/magento commands to run after each change, and a first module and theme.
keywords: Mage-OS development, getting started, developer mode, bin/magento, cache, setup:upgrade, debugging, first module, controller, view model, observer, theme.xml
---

# Getting started with Mage-OS development

[TOC]

You customize Mage-OS with your own modules and themes. Never edit files in `vendor/`: your changes would be lost
with the next update. This page assumes an installed store (see the
[Installation guide](/docs/{{version}}/installation-guide)). The
[Architectural overview](/docs/{{version}}/overview-of-the-architectural-components) explains the concepts behind
the steps below.

## Where your code goes

| What | Path | Details |
|------|------|---------|
| Modules: PHP code, configuration, layouts, templates | `app/code/<Vendor>/<Module>/`, or a Composer package | [Module development](/docs/{{version}}/module-development) |
| Themes: the look of the storefront | `app/design/frontend/<Vendor>/<theme>/` | [Theme development](/docs/{{version}}/theme-development) |
| Language packs | `app/i18n/<Vendor>/<language>/` | [Component types](/docs/{{version}}/component-types) |

Run every `bin/magento` command from the project root. If your PHP runs in Docker, run them inside the PHP
container.

## Switch to developer mode

```bash
bin/magento deploy:mode:show
bin/magento deploy:mode:set developer
```

In developer mode, Mage-OS:

- shows exceptions with their stack trace in the browser, on the Ignition error page,
- creates static view files (CSS, JavaScript, images) on the first request instead of requiring
  `setup:static-content:deploy`,
- creates generated classes (factories, proxies, plugin interceptors) in `generated/code/` when they're first
  needed,
- writes debug messages to `var/log/debug.log`.

Switching to developer mode deletes `generated/code/`, `generated/metadata/`, `var/cache/`,
`var/view_preprocessed/pub/static/` and `pub/static/`. Don't run `bin/magento setup:di:compile` while you develop: as
long as the compiled configuration is in `generated/metadata/`, Mage-OS uses it and ignores your changes to `di.xml`,
even after `cache:flush`. To undo a compilation, run `rm -rf generated/metadata/*` and `bin/magento cache:flush`.

The caches stay on in developer mode. While you work on layouts and templates, you can turn off the three caches
that hide such changes. Clean the page cache first: while `full_page` is off, `cache:flush` no longer purges Varnish,
so pages that Varnish has already cached keep coming from Varnish:

```bash
bin/magento cache:clean full_page
bin/magento cache:disable layout block_html full_page
```

Turn them on again before you test performance: `bin/magento cache:enable layout block_html full_page`.

> **Note**
> Admin two-factor authentication is on by default. To turn it off on a local machine, see
> [Turn off 2FA on a development machine](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine).

## Commands after a change

| You changed | Run |
|-------------|-----|
| Added a module, or changed `module.xml`, `db_schema.xml`, a data patch or a schema patch | `bin/magento setup:upgrade` |
| XML configuration (`events.xml`, `routes.xml`, `config.xml`, `system.xml`, layout XML, preferences and arguments in `di.xml`), or added a controller | `bin/magento cache:flush` |
| Added, changed or removed a plugin | `rm -rf generated/code/* generated/metadata/*`, then `bin/magento cache:flush` |
| The constructor of a class that has plugins, or the public methods of a class that is injected as a proxy | `rm -rf generated/code/Vendor/Module`, then `bin/magento cache:flush` |
| A template (`.phtml`) | `bin/magento cache:clean block_html full_page`, if these caches are on |
| A translation CSV file | `bin/magento cache:clean translate layout block_html full_page` |
| Hyvä: Tailwind classes in a template or layout file | `npm run build` in the theme's `web/tailwind` directory, or keep `npm run watch` running there |
| Luma: a LESS file | `rm -rf pub/static/frontend/Vendor/theme var/view_preprocessed/pub/static/frontend/Vendor/theme` |
| Luma: a JavaScript file in `view/frontend/web/` | Nothing. Reload with the browser cache disabled |

[Plugins](/docs/{{version}}/plugins) explains why plugins need more than `cache:flush`. The full table, with the
narrower cache types and the frontend builds, is on
[Development workflows](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change).
The frontend itself is covered in [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started),
[Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less) and
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes).

Other commands you'll use often:

```bash
bin/magento module:status                # list enabled and disabled modules
bin/magento module:enable Vendor_Module  # enable a module, then run setup:upgrade
bin/magento cache:status                 # show which caches are on
bin/magento indexer:reindex              # rebuild all indexes
bin/magento cron:run                     # run due cron jobs once
bin/magento list                         # show every command
```

Mage-OS also ships n98-magerun2 as `vendor/bin/n98-magerun2`, with commands such as `sys:info`, `dev:console` and
`config:env:set`; see
[Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules#content-n98magerun2-dist).
[The project in Git](/docs/{{version}}/recommended-development-workflows#content-the-project-in-git) lists what to
commit and what to leave out.

## Debug

- **Logs** are in `var/log/`: `system.log` gets messages from `info` level up, `exception.log` the logged
  exceptions, and `debug.log` every message including the `debug` level. In developer mode, an uncaught exception
  is shown in the browser but not written to `exception.log`. In default and production mode, the error page shows
  a report number instead; the report is in `var/report/<number>` and the exception in `exception.log`. See
  [Logging](/docs/{{version}}/logging).
- **Template hints** show the template and block class of every block on the storefront. They appear after the
  configuration and page caches are cleaned:

  ```bash
  bin/magento dev:template-hints:enable
  bin/magento cache:clean config full_page
  ```

  Turn them off with `bin/magento dev:template-hints:disable` and clean the same caches.

- **Query log** writes every SQL query to `var/debug/db.log`:

  ```bash
  bin/magento dev:query-log:enable
  bin/magento dev:query-log:disable
  ```

- **DI configuration** of a class, including its preference, constructor arguments and plugins:

  ```bash
  bin/magento dev:di:info "Magento\Catalog\Api\ProductRepositoryInterface"
  ```

- **Xdebug** slows Mage-OS down a lot, so Docker setups such as Warden run it in a separate PHP container that only
  gets the requests you debug.
  [Development workflows](/docs/{{version}}/recommended-development-workflows#content-debug) shows the setup.
- **XSD validation in the IDE.** `bin/magento dev:urn-catalog:generate --ide=phpstorm .idea/misc.xml` maps the
  `urn:magento:` schema locations to the XSD files, so PhpStorm validates and completes XML files.

## Build a first module

This module adds a storefront page at `/hello` that greets the visitor with the store name. Create these files in
`app/code/Vendor/Module/`:

```text
app/code/Vendor/Module/
├── Controller/Index/Index.php
├── ViewModel/Greeting.php
├── etc/
│   ├── frontend/routes.xml
│   └── module.xml
├── view/frontend/
│   ├── layout/vendor_module_index_index.xml
│   └── templates/greeting.phtml
└── registration.php
```

`registration.php` registers the module:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Module', __DIR__);
```

`etc/module.xml` names it:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module"/>
</config>
```

`etc/frontend/routes.xml` assigns the front name `hello` to the module:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="standard">
        <route id="vendor_module" frontName="hello">
            <module name="Vendor_Module"/>
        </route>
    </router>
</config>
```

`Controller/Index/Index.php` handles `/hello`, which is short for `/hello/index/index`. It returns a page result:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Index;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\View\Result\Page;
use Magento\Framework\View\Result\PageFactory;

class Index implements HttpGetActionInterface
{
    public function __construct(
        private readonly PageFactory $pageFactory
    ) {
    }

    public function execute(): Page
    {
        $page = $this->pageFactory->create();
        $page->getConfig()->getTitle()->set(__('Hello'));

        return $page;
    }
}
```

`view/frontend/layout/vendor_module_index_index.xml` adds a block to the page. The file name is the layout handle:
route ID, controller and action. The block gets a view model, a class that gives the template its data:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block class="Magento\Framework\View\Element\Template" name="vendor.module.greeting"
                   template="Vendor_Module::greeting.phtml">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\Module\ViewModel\Greeting</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`ViewModel/Greeting.php`. View models implement `ArgumentInterface` and get their dependencies through the
constructor, so you don't need a block class of your own:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Framework\View\Element\Block\ArgumentInterface;
use Magento\Store\Model\StoreManagerInterface;

class Greeting implements ArgumentInterface
{
    public function __construct(
        private readonly StoreManagerInterface $storeManager
    ) {
    }

    public function getStoreName(): string
    {
        return (string)$this->storeManager->getStore()->getName();
    }
}
```

`view/frontend/templates/greeting.phtml` prints the data and escapes it:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\Escaper $escaper
 */

/** @var \Vendor\Module\ViewModel\Greeting $viewModel */
$viewModel = $block->getData('view_model');
?>
<p><?= $escaper->escapeHtml(__('Welcome to %1.', $viewModel->getStoreName())) ?></p>
```

Enable the module and open `https://<your store>/hello`:

```bash
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
```

The page shows "Welcome to Default Store View.", or the name of your store view if you renamed it. Check the module
against the coding standard as described in [Coding standards](/docs/{{version}}/coding-standards) and
[Static testing](/docs/{{version}}/static-testing).

[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates),
[routes.xml](/docs/{{version}}/routes_xml) and
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing) explain the details.

## React to an event

Observers run your code when core code dispatches an event. When a customer adds a product to the cart on the
storefront, `Magento\Checkout\Model\Cart::addProduct()` dispatches `checkout_cart_product_add_after` with the
data keys `quote_item` and `product`. Register an observer in `etc/frontend/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="checkout_cart_product_add_after">
        <observer name="vendor_module_log_added_product" instance="Vendor\Module\Observer\LogAddedProduct"/>
    </event>
</config>
```

`Observer/LogAddedProduct.php` reads the product from the event and logs its SKU to `var/log/system.log`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Psr\Log\LoggerInterface;

class LogAddedProduct implements ObserverInterface
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(Observer $observer): void
    {
        /** @var ProductInterface $product */
        $product = $observer->getEvent()->getData('product');
        $this->logger->info('Product added to cart', ['sku' => $product->getSku()]);
    }
}
```

Run `bin/magento cache:flush` and add a product to the cart. To change what a method does or returns instead, write
a plugin. See [Events and observers](/docs/{{version}}/events) and [Plugins](/docs/{{version}}/plugins).

## Create a first theme

A theme needs `registration.php` and `theme.xml`. Everything else it inherits from its parent:

```text
app/design/frontend/Vendor/theme/
├── registration.php
└── theme.xml
```

`theme.xml`:

```xml
<?xml version="1.0"?>
<theme xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/theme.xsd">
    <title>Vendor Theme</title>
    <parent>Magento/luma</parent>
</theme>
```

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::THEME, 'frontend/Vendor/theme', __DIR__);
```

Run `bin/magento setup:upgrade` to register the theme, then select it in the Admin under **Content > Design >
Configuration**. To build a theme on Hyvä instead of Luma, and to override templates and styles, see
[Theme development](/docs/{{version}}/theme-development).

## Related pages

- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [Module development](/docs/{{version}}/module-development)
- [Theme development](/docs/{{version}}/theme-development)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Service contracts](/docs/{{version}}/service-contracts)
- [Development workflows](/docs/{{version}}/recommended-development-workflows)
- [Unit testing](/docs/{{version}}/unit-testing)
- [Glossary of terms](/docs/{{version}}/glossary-of-terms)
