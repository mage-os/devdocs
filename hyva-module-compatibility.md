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

```text diagram=hyva-compatibility
Does the module render on a Hyvä page?
  No  → No storefront change
  Yes → Does it depend on Luma assets?
          No  → Check the existing output
          Yes → Do you maintain the module?
                  Yes → Ship a Hyvä view with the module
                  No  → Use a compatibility module
```

To find potential dependencies in an installed module, search its frontend directory. Check which of the matching
files the Hyvä layout actually uses. The module may already provide an alternative.

```bash
grep -rlE "data-mage-init|x-magento-init|requirejs-config|uiComponent" vendor/<vendor>/<module>/view/frontend
```

## Add Hyvä support to your own module

If you maintain the module, you can ship Hyvä support in the module itself. One installation can then serve Luma
and Hyvä store views side by side. For an example, see the layouts in `vendor/mage-os/module-rma` and the
[limits of its guest return form under strict CSP](/docs/{{version}}/mage-os-module-rma#content-luma-and-hyvä-support).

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
call `isHyva()`. A store can have Hyvä installed while the current request uses Luma. Checking for the PHP class
alone doesn't tell you which template to render.

If the base package must install without Hyvä, keep its PHP classes and DI configuration independent of
`Hyva_Theme`. A Composer `suggest` entry can tell users about the optional integration. It doesn't install the
package or make a missing constructor dependency safe. Put PHP classes that inject `CurrentTheme` and the plugins
that use them in a [separate package](#content-write-a-compatibility-module-for-another-module) that requires
`hyva-themes/magento2-theme-module`. A Hyvä-only template selected by a `hyva_*` handle can stay in the base module.

## Add your templates to the Tailwind build

A Hyvä theme's stylesheet only contains the Tailwind classes found in the files that the build scans. The build
(`npm run build` or `npm run watch` in the theme's `web/tailwind` directory) runs `hyva-sources`, which reads the
module list in `app/etc/hyva-themes.json` and writes the matching `@source` and `@import` rules to
`web/tailwind/generated/hyva-source.css`. The paths and settings below were checked with Hyvä 1.5.7,
`@hyva-themes/hyva-modules` 1.6.0 and Tailwind CSS 4.3.5.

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

On Hyvä 1.5.7, `module:disable Vendor_Module` left the test module in the generated list, and after regenerating
the list, `module:enable Vendor_Module` left it out. Compare `app/etc/hyva-themes.json` with the output of
`bin/magento hyva:config:generate --dump`. If the list is stale, clean the configuration cache before generating
the file again. The generator reads the registered observers from the cached configuration.

```bash
bin/magento cache:clean
bin/magento hyva:config:generate
npm --prefix app/design/frontend/Vendor/theme/web/tailwind run build
```

Look in `web/tailwind/generated/hyva-source.css` for an `@import` of the module's `module.css` or an `@source`
for its directory. Then check the compiled `web/css/styles.css` for a class used only in the new template.

For a module that doesn't register itself, add its path to `tailwind.include` in the child theme's
`web/tailwind/hyva.config.json`. Keep the
[parent theme](/docs/{{version}}/hyva-getting-started#content-create-a-child-theme)
and the other keys. For example, a child of `Hyva/default` can include version 1.0.2 of the passkey module. In the same
file, `exclude` removes a registered module from the build. With `keepSource` the build still scans its directory for
classes but skips the CSS import.

```json
{
    "tailwind": {
        "include": [
            { "src": "vendor/hyva-themes/magento2-default-theme" },
            { "src": "vendor/mage-os/module-passkey-auth" }
        ],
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

Package the compatibility module separately. This `composer.json` assumes that `vendor/module` 1.x is the
original package. Use the versions you tested and register `Vendor_ModuleHyva` in `registration.php` as in
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

```json
{
    "name": "vendor/module-hyva",
    "description": "Hyvä templates for Vendor_Module",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "magento/framework": "^103.0",
        "vendor/module": "^1.0",
        "hyva-themes/magento2-theme-module": "^1.5.7",
        "hyva-themes/magento2-compat-module-fallback": "^1.1.4"
    },
    "autoload": {
        "files": ["registration.php"],
        "psr-4": { "Vendor\\ModuleHyva\\": "" }
    }
}
```

Load the module after the original module and after `Hyva_CompatModuleFallback` in `etc/module.xml`.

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
- See [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack#content-extension-compatibility)
  for the storefront checks on bundled modules, including guest returns under strict CSP.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `MageOS_PasskeyAuth` 1.0.2 doesn't register itself for the Tailwind build
> ([module-passkey-auth#24](https://github.com/mage-os/module-passkey-auth/issues/24)), so its Tailwind classes reach
> the theme's CSS only if the build finds them elsewhere. Include the module in
> [the theme's build configuration](#content-add-your-templates-to-the-tailwind-build), or
> [install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110),
> which registers itself.
