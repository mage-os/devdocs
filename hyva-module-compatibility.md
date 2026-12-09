---
description: Make a module's storefront work on Hyvä with hyva_ layout handles or a compatibility module, and add its templates to the Tailwind build.
keywords: Hyvä compatibility module, Luma-only module, hyva_ layout handles, CompatModuleRegistry, hyva-themes.json, hyva:config:generate, module.css, Tailwind
---

# Hyvä compatibility modules

[TOC]

A module works on a Hyvä storefront only if its frontend templates, JavaScript and styles fit Hyvä's stack. This page
shows how to recognize a Luma-only module, how to add Hyvä support to a module you maintain, how a separate
compatibility module replaces the templates of a module you don't maintain, and how module templates get into a Hyvä
theme's Tailwind build.

## What makes a module Luma-only

The storefront part of a module is Luma-only when it depends on something that Hyvä pages don't load or build:

- RequireJS: `data-mage-init` attributes, `<script type="text/x-magento-init">` blocks, `require()` calls and
  `requirejs-config.js`.
- jQuery and jQuery UI widgets, including the `mage/*` libraries.
- KnockoutJS templates and UI components, such as checkout `jsLayout` components. They keep working when the store uses
  the Luma checkout through the theme fallback; see
  [Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-the-checkout-on-hyvä).
- LESS files in `view/frontend/web/css/source/`, which are only compiled into Luma's stylesheets.

On a Hyvä page this shows up as JavaScript errors in the browser console, such as `require is not defined`, and as
missing or unstyled output. Modules without storefront output, such as admin pages, cron jobs or APIs, need no changes.

To find the Luma-only files of an installed module before you open a page, search its frontend directory. Every file
the command prints needs a Hyvä replacement:

```bash
grep -rlE "data-mage-init|x-magento-init|requirejs-config|uiComponent" vendor/<vendor>/<module>/view/frontend
```

## Add Hyvä support to your own module

If you maintain the module, ship Hyvä support in the module itself. One installation can then serve Luma and Hyvä
store views side by side. Mage-OS 4's `MageOS_RMA` (`vendor/mage-os/module-rma`) is a complete example.

1. Keep the Luma layout files and templates as they are.
2. For every layout handle that needs changes on Hyvä, add a layout file with the `hyva_` prefix, for example
   `hyva_customer_account.xml` next to `customer_account.xml`. On store views with a Hyvä theme, Hyvä adds a
   `hyva_<handle>` handle for every handle of the page and applies it after the original one, so these files can
   replace blocks and templates. Luma store views ignore them.
3. Put the Hyvä templates in their own directory, for example `view/frontend/templates/hyva/`, and write them as
   described in [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).
4. Register the module for the Tailwind build, as shown in the next section.

`view/frontend/layout/hyva_catalog_product_view.xml` that switches a block of the module to its Hyvä template:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="vendor.module.product.widget" template="Vendor_Module::hyva/product/widget.phtml"/>
    </body>
</page>
```

PHP code that must know whether the current store view uses Hyvä can inject `Hyva\Theme\Service\CurrentTheme` and
call `isHyva()`. That adds a dependency on the `Hyva_Theme` module, so prefer `hyva_*` layout handles where they are
enough.

## Add your templates to the Tailwind build

A Hyvä theme's stylesheet only contains the Tailwind classes found in the files that the build scans. The build
(`npm run build` or `npm run watch` in the theme's `web/tailwind` directory) runs `hyva-sources`, which reads the
module list in `app/etc/hyva-themes.json` and writes the matching `@source` and `@import` rules to
`web/tailwind/generated/hyva-source.css`.

`app/etc/hyva-themes.json` is generated; don't edit it. `bin/magento setup:install` and `setup:upgrade` regenerate
it, and `bin/magento hyva:config:generate` does so on demand (`--dump` prints it instead of writing it). It looks like
this:

```json
{
    "extensions": [
        {
            "src": "vendor/hyva-themes/magento2-theme-module/src"
        },
        {
            "src": "app/code/Vendor/Module"
        }
    ]
}
```

A module gets into the list by observing the `hyva_config_generate_before` event in `etc/frontend/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="hyva_config_generate_before">
        <observer name="vendor_module_register_hyva_config"
                  instance="Vendor\Module\Observer\RegisterModuleForHyvaConfig"/>
    </event>
</config>
```

The observer adds the module directory, relative to the Mage-OS root, to the
`extensions` list. Hyvä dispatches the event in the `frontend` area, which is why the file lives in
`etc/frontend/`. `Observer/RegisterModuleForHyvaConfig.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Framework\Component\ComponentRegistrar;
use Magento\Framework\Component\ComponentRegistrarInterface;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;

class RegisterModuleForHyvaConfig implements ObserverInterface
{
    public function __construct(
        private readonly ComponentRegistrarInterface $componentRegistrar
    ) {
    }

    public function execute(Observer $observer): void
    {
        $config = $observer->getData('config');
        $extensions = $config->hasData('extensions') ? $config->getData('extensions') : [];

        $path = $this->componentRegistrar->getPath(ComponentRegistrar::MODULE, 'Vendor_Module');
        $extensions[] = ['src' => substr($path, strlen(BP) + 1)];

        $config->setData('extensions', $extensions);
    }
}
```

For every module in the list, `hyva-sources` imports `view/frontend/tailwind/module.css` if the module has one.
Otherwise it scans the whole module directory and imports `view/frontend/tailwind/tailwind-source.css` if that file
exists. Hyvä recommends a `module.css`, which limits the scan to the files that contain Tailwind classes. The paths
are relative to the file, so `view/frontend/tailwind/module.css` of a module looks like this:

```css
@source "../templates";
@source "../layout";
```

Add `@import "./<file>.css";` lines below the `@source` rules for CSS files of the module; Tailwind 4 needs explicit
relative paths there.

After you add or change the registration, run `bin/magento setup:upgrade`, or `bin/magento cache:clean` followed by
`bin/magento hyva:config:generate`, and rebuild the theme's CSS with `npm run build`. `hyva:config:generate` reads the
cached configuration, so without `cache:clean` it can miss a new observer or keep a removed one. The same applies after
`module:enable` and `module:disable`: they update `hyva-themes.json` before they clean the caches, so a module you
just enabled can be missing from it until you run the two commands.

A theme can add a module that doesn't register itself with an `include` entry in `web/tailwind/hyva.config.json`, as
[Getting started with Hyvä](/docs/{{version}}/hyva-getting-started#content-create-a-child-theme) does for the parent
theme. It can leave a registered module out of its build with an `exclude` entry; add `"keepSource": true` to still
scan its templates but skip its CSS:

```json
{
    "tailwind": {
        "exclude": [
            { "src": "app/code/Vendor/Module", "keepSource": true }
        ]
    }
}
```

## Write a compatibility module for another module

When you can't change the original module, for example a third-party extension, a separate compatibility module
re-implements the parts that don't work on Hyvä. With `hyva-themes/magento2-compat-module-fallback`, it overrides the
original module's templates without any layout XML. In this example the original module is `Vendor_Module` and the
compatibility module is `Vendor_ModuleHyva`. If converting the module isn't worth it, its pages can instead be served
with a Luma theme through Hyvä's theme fallback, as described at the end of
[Checkout options with Hyvä](/docs/{{version}}/choosing-a-frontend-stack#content-checkout-options-with-hyvä).

Require `hyva-themes/magento2-compat-module-fallback` in the compatibility module's `composer.json`, and load the
module after the original module and after `Hyva_CompatModuleFallback`. `etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_ModuleHyva">
        <sequence>
            <module name="Vendor_Module"/>
            <module name="Hyva_CompatModuleFallback"/>
        </sequence>
    </module>
</config>
```

Register it as the compatibility module of `Vendor_Module` in `etc/frontend/di.xml`. The item key
(`vendor_module_map`) only has to be unique:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Hyva\CompatModuleFallback\Model\CompatModuleRegistry">
        <arguments>
            <argument name="compatModules" xsi:type="array">
                <item name="vendor_module_map" xsi:type="array">
                    <item name="original_module" xsi:type="string">Vendor_Module</item>
                    <item name="compat_module" xsi:type="string">Vendor_ModuleHyva</item>
                </item>
            </argument>
        </arguments>
    </type>
</config>
```

Then copy each template that fails on Hyvä to the same relative path under the compatibility module's
`view/frontend/templates/` directory and rewrite it with Alpine.js and Tailwind CSS.

On store views with a Hyvä theme, the fallback inserts the compatibility module's template directories into the
template fallback of the original module. `Vendor_Module::product/widget.phtml` is then looked up in this order:

1. `app/design/frontend/<Vendor>/<theme>/Vendor_Module/templates/product/widget.phtml` in the theme
2. `view/frontend/templates/Vendor_Module/product/widget.phtml` in `Vendor_ModuleHyva`
3. `view/frontend/templates/product/widget.phtml` in `Vendor_ModuleHyva`
4. the original module's template

The second location is for compatibility modules that cover several original modules with templates of the same
name. Themes still override the template under the original module's name. Luma store views are not affected.

Notes:

- Price renderer templates are not covered by the automatic override; replace them with layout XML in a `hyva_*`
  handle.
- Layout changes, such as removing a block that only makes sense on Luma, go into `hyva_*` layout files of the
  compatibility module.
- Modules registered with the `CompatModuleRegistry` are added to `app/etc/hyva-themes.json` automatically; they don't
  need the observer from the previous section.
- Hyvä's own compatibility modules are named `Hyva_<OriginalVendor><OriginalModule>` (package
  `hyva-themes/magento2-<original-package>`). For packages published elsewhere, Hyvä recommends `hyva` in the
  package name, for example `vendor/module-hyva`.

To check a converted module, open its pages on a Hyvä store view with the browser console open: no
`require is not defined` errors should appear. `bin/magento hyva:config:generate --dump` should list the module, and
after `npm run build`, the theme's `web/css/styles.css` should contain the Tailwind classes of its templates.

Hyvä's guides walk through the conversion itself:
[development guidelines](https://docs.hyva.io/hyva-themes/compatibility-modules/development-guidelines.html),
[migrating Luma JavaScript and templates](https://docs.hyva.io/hyva-themes/compatibility-modules/from-luma-to-hyva/migrating-js-and-templates.html)
and
[converting Luma CSS to Tailwind](https://docs.hyva.io/hyva-themes/compatibility-modules/from-luma-to-hyva/converting-luma-css-to-tailwind.html).

## Find existing compatibility modules

- Hyvä's [compatibility module tracker](https://gitlab.hyva.io/hyva-public/module-tracker/-/boards) lists
  compatibility modules for third-party extensions and their status, including checkouts.
- Compatibility modules hosted by Hyvä are installed from Hyvä's Packagist repository with the same free key as the
  theme; see [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started).
- Many extension vendors ship Hyvä support in the extension itself or as a separate package with `hyva` in its name.
  Check the vendor's documentation before you write your own.
- Some of Mage-OS 4's own modules, such as `MageOS_RMA` and `MageOS_PasskeyAuth`, ship `hyva_*` layout files and
  Hyvä templates in the module itself.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, `MageOS_PasskeyAuth` doesn't register itself for the Tailwind build
> ([module-passkey-auth#24](https://github.com/mage-os/module-passkey-auth/issues/24)), so its Tailwind classes reach
> the theme's CSS only if the theme uses them elsewhere. Until it does, register it from a module of your own with a
> `hyva_config_generate_before` observer like the one above that adds `vendor/mage-os/module-passkey-auth`.
