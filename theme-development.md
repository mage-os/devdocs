---
description: Create a Mage-OS storefront theme - theme.xml, registration.php, composer.json, parent themes, per-module overrides, logo, applying and deploying.
keywords: Mage-OS theme, theme.xml, registration.php, theme inheritance, template override, layout override, logo, static content deploy, Luma, Hyvä
---

# Theme development

[TOC]

A theme is a directory of layout files, templates, styles, scripts and images that changes how the storefront looks. You
almost never build one from scratch: you create a child theme of an existing one and override only what you need. This
page covers what is the same for every Mage-OS storefront. Styling and JavaScript depend on the frontend stack you
choose, Luma or Hyvä; see [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack). The examples use
`Magento/luma` as the parent and Luma's block names, such as `form.subscribe` and `copyright`. A Hyvä child theme
works the same way, but check the block names in its parent's layout files.

Admin themes live in `app/design/adminhtml/<Vendor>/<theme>`. Mage-OS selects its own `MageOS/m137-admin-theme`;
[Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher) shows how to build a child of it.

## Theme directory structure

Storefront themes live in `app/design/frontend/<Vendor>/<theme>`. A typical child theme looks like this; every
file is optional except `theme.xml` and `registration.php`:

```text
app/design/frontend/Vendor/theme/
├── composer.json                  # only needed if you ship the theme as a package
├── etc/
│   └── view.xml                   # image sizes and theme variables
├── i18n/
│   └── en_US.csv                  # theme translations
├── media/
│   └── preview.jpg                # preview shown in the Admin
├── Magento_Theme/                 # overrides for the Magento_Theme module
│   ├── layout/
│   │   └── default.xml
│   └── templates/
│       └── html/header/logo.phtml
├── Magento_Catalog/               # overrides for the Magento_Catalog module
│   └── layout/
│       └── catalog_product_view.xml
├── registration.php
├── theme.xml
└── web/                           # static files: css, fonts, images, js
    └── images/
        └── logo.svg
```

Module-specific files go into a directory named after the module (`<Vendor_Module>/`), with the same `layout/`,
`templates/` and `web/` subdirectories the module has under `view/frontend/`.

## Create the theme

### theme.xml

`theme.xml` names the theme and its parent:

```xml
<?xml version="1.0"?>
<theme xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/theme.xsd">
    <title>Vendor Theme</title>
    <parent>Magento/luma</parent>
    <media>
        <preview_image>media/preview.jpg</preview_image>
    </media>
</theme>
```

`<title>` is required. `<parent>` takes the parent's `<Vendor>/<theme>` code. `<media>` is optional, but if you
declare a preview image, the file must exist: otherwise `bin/magento setup:upgrade` stops with
`File ".../media/preview.jpg" does not exist.` A changed title or parent of a registered theme needs an update of the
`theme` table; see [theme.xml](/docs/{{version}}/theme_xml).

### registration.php

`registration.php` registers the theme under `frontend/<Vendor>/<theme>`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::THEME, 'frontend/Vendor/theme', __DIR__);
```

Mage-OS picks up every `app/design/*/*/*/registration.php` on its own (`app/etc/registration_globlist.php`).

### composer.json

You need `composer.json` only when you distribute the theme as a Composer package. The package type is
`magento2-theme`, and `autoload.files` loads `registration.php`, the same way the Luma package does:

```json
{
    "name": "vendor/theme-frontend-theme",
    "description": "Vendor storefront theme",
    "type": "magento2-theme",
    "license": "proprietary",
    "require": {
        "magento/theme-frontend-luma": "^100.4"
    },
    "autoload": {
        "files": [
            "registration.php"
        ]
    }
}
```

Require `magento/theme-frontend-luma` rather than `mage-os/theme-frontend-luma`. Mage-OS's Luma package replaces
`magento/theme-frontend-luma` 100.4.9, so the theme installs on Mage-OS and on Magento Open Source. See
[Migrate from Magento Open Source](/docs/{{version}}/migrate-magento-open-source-to-mage-os) for the rule that
applies to modules too.

## Choose a parent theme

Mage-OS ships two storefront themes:

- `Magento/blank`: a minimal, neutral design meant as a starting point.
- `Magento/luma`: the demo design, itself a child of `Magento/blank`.

Hyvä themes inherit from Hyvä's own base theme instead; see
[Getting started with Hyvä](/docs/{{version}}/hyva-getting-started).

A child theme inherits everything from its parent chain. When Mage-OS looks for a file, it checks your theme
first, then each parent, then the module:

| File | Lookup order |
|------|--------------|
| Template `Magento_Catalog::product/list.phtml` | `<theme>/Magento_Catalog/templates/` → parent themes → `<module>/view/frontend/templates/` → `<module>/view/base/templates/` |
| Module static file `Magento_Catalog::js/list.js` | `<theme>/Magento_Catalog/web/` → parent themes → `<module>/view/frontend/web/` → `<module>/view/base/web/` |
| Theme static file `images/logo.svg` | `<theme>/web/` → parent themes → `lib/web/` |

The first match wins, so a file in your theme replaces the parent's or module's file with the same path. Layout
files are the exception: they are merged (see below).

```text diagram=theme-fallback
list.phtml   Child → parent themes → module    Stop at the first match
default.xml  Module → parent → child           Merge the updates in order
             Luma moves copyright to before.body.end
             The child moves it back into footer
```

## Override templates and layouts

### Templates

To change a template, copy it into your theme under the module's directory, keeping the path below
`templates/`. For example, to change the header logo markup, copy

```text
vendor/mage-os/module-theme/view/frontend/templates/html/header/logo.phtml
```

to

```text
app/design/frontend/Vendor/theme/Magento_Theme/templates/html/header/logo.phtml
```

A copied template no longer receives fixes from Mage-OS upgrades. Override only templates whose markup you
really change, and compare them with the original after each upgrade. For data, prefer a view model (see
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)).

### Layouts

A layout file in your theme does not replace the original. `Magento_Theme/layout/default.xml` in your theme is
merged with every other `default.xml` (from modules and parent themes), so it only contains your changes. This
one removes the newsletter form from the footer and moves the copyright notice into the footer:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="form.subscribe" remove="true"/>
        <move element="copyright" destination="footer" after="-"/>
    </body>
</page>
```

Your theme's files are merged after the parent's, so they can also undo the parent's changes: Luma moves
`copyright` to `before.body.end`, and the `move` above takes it back into the footer.

In the rare case that you must replace a layout file completely, put it in
`<Vendor_Module>/layout/override/base/<handle>.xml` (replaces the module's file) or
`<Vendor_Module>/layout/override/theme/<ParentVendor>/<parent>/<handle>.xml` (replaces a parent theme's file).
Replaced files miss every later change to the original, so use `referenceBlock`, `referenceContainer`, `move`
and `remove="true"` wherever you can. The [Layout XML](/docs/{{version}}/layout_xml) page lists all
instructions.

## Set the logo

There are two ways to set the logo, and the Admin settings win:

- **Admin:** **Content > Design > Configuration**, edit the scope, then **Other Settings > Header**. Upload
  **Logo Image** and set **Logo Attribute Width**, **Logo Attribute Height** and **Logo Image Alt**. Use this for
  per-store logos. An uploaded image replaces the theme's logo file, and the width, height and alt text set
  here replace the layout arguments below. The values are stored in `core_config_data` as `design/header/logo_src`,
  `logo_width`, `logo_height` and `logo_alt`.
- **Theme:** without an uploaded logo, the `logo` block (`Magento\Theme\Block\Html\Header\Logo`) shows
  `web/images/logo.svg` from your theme. Put your logo there, or point the block to another file with
  layout arguments in `Magento_Theme/layout/default.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="logo">
            <arguments>
                <argument name="logo_file" xsi:type="string">images/logo.png</argument>
                <argument name="logo_width" xsi:type="number">180</argument>
                <argument name="logo_height" xsi:type="number">48</argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

`logo_file` is relative to your theme's `web/` directory.

## Configure images and theme variables

`etc/view.xml` sets the sizes of catalog images (by image ID, such as `category_page_grid`), theme variables
(`<vars>`) and files excluded from JS bundling (`<exclude>`). Your theme's file is merged over its parents'
files, so it only needs the values you change:

```xml
<?xml version="1.0"?>
<view xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/view.xsd">
    <media>
        <images module="Magento_Catalog">
            <image id="category_page_grid" type="small_image">
                <width>300</width>
                <height>375</height>
            </image>
        </images>
    </media>
</view>
```

Mage-OS creates a resized image the first time a page requests it in the new size. To create all of them ahead
of time, for example after a deployment, run `bin/magento catalog:images:resize`. The
[view.xml reference](/docs/{{version}}/view_xml) describes every element.

## Other files a theme can change

These paths are relative to `app/design/frontend/Vendor/theme/`.

| File in the theme | Effect |
|---|---|
| `Magento_Sales/email/order_new.html` | Replaces the file for a registered customer's order confirmation. Guest orders use `order_new_guest.html`. |
| `i18n/de_DE.csv` | Translates phrases for the German locale, including phrases from modules and parent themes. |
| `requirejs-config.js` | Adds a mapping or mixin to the merged RequireJS configuration on Luma. |
| `Magento_Catalog/web/js/catalog-add-to-cart.js` | Replaces the whole `Magento_Catalog/js/catalog-add-to-cart` script on Luma. |

For a small change to a JavaScript method, use a [mixin](/docs/{{version}}/javascript-in-luma-themes) so you still
get updates to the original script. See
[Email templates](/docs/{{version}}/email-templates#content-override-a-core-template-in-a-theme)
and [Internationalization (i18n)](/docs/{{version}}/i18n#content-which-translation-wins) for the override rules.

## Styles and JavaScript

Styling and JavaScript depend on the stack:

- **Luma-based themes** compile LESS from `web/css/source/` and load JavaScript with RequireJS. See
  [Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less),
  [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes) and
  [UI components and Knockout](/docs/{{version}}/ui-components).
- **Hyvä themes** use Tailwind CSS and Alpine.js. See
  [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started) and
  [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).

## Register, apply and deploy the theme

1. Register the theme. `setup:upgrade` adds every theme it finds to the `theme` table:

   ```bash
   bin/magento setup:upgrade
   ```

   In developer and default mode, opening any admin page registers new themes as well. To check, run:

   ```bash
   bin/magento theme:registration:status
   ```

   It prints `All themes are registered.`, or lists the themes on disk that aren't registered yet.

2. Apply it in the Admin: **Content > Design > Configuration**, edit the global, website or store view row,
   select your theme in **Applied Theme** and save. To apply it for the default scope from the command line, as the
   `bin/magento install` wizard does, look up the theme ID and set it:

   ```bash
   vendor/bin/n98-magerun2 db:query "SELECT theme_id, theme_path FROM theme WHERE area = 'frontend'"
   bin/magento config:set design/theme/theme_id <theme-id>
   ```

   To change just one website or store view, use its code from `bin/magento store:website:list` or
   `bin/magento store:list`. Here the website is `base` and the store view is `default`. Run only the pair for the
   scope you want.

   ```bash
   bin/magento config:set --scope=websites --scope-code=base design/theme/theme_id <theme-id>
   bin/magento config:show --scope=websites --scope-code=base design/theme/theme_id

   bin/magento config:set --scope=stores --scope-code=default design/theme/theme_id <theme-id>
   bin/magento config:show --scope=stores --scope-code=default design/theme/theme_id
   ```

   The second command should print the ID you set. An explicit store view value still wins after you change the
   website. Check the store view's **Applied Theme** setting if it still shows the old theme.

3. Clear the caches. Until you do, the full page cache keeps serving pages with the old theme:

   ```bash
   bin/magento cache:flush
   ```

   The page source of the storefront then loads its stylesheets from
   `/static/version<number>/frontend/Vendor/theme/<locale>/`.

In developer mode, Mage-OS publishes static files (CSS, JS, images) to `pub/static` on demand, so you don't run a
deployment. If you add a file that overrides one that was already published, delete your theme's published and
preprocessed files so they are generated again:

```bash
rm -rf pub/static/frontend/Vendor/theme var/view_preprocessed/pub/static/frontend/Vendor/theme
```

In production mode, deploy static content as part of every deployment. Outside production mode the command
refuses to run unless you add `-f`:

```bash
# production mode
bin/magento setup:static-content:deploy en_US de_DE

# developer or default mode, for example to test a production build locally
bin/magento setup:static-content:deploy -f --area frontend --theme Vendor/theme en_US
```

Pass the locales of all your store views as arguments. `--area` and `--theme` limit the deployment to your theme
and its parent themes; add `--no-parent` to skip the parents when no store view uses them.

## Retire a storefront theme

Switch every scope that uses the theme to a replacement first. Check for child themes, scheduled design changes
and widget instances tied to the old theme. A theme ID belongs to one database, so check the assignments on each
installation. This query lists explicit assignments, including website values hidden by store view overrides.

```sql
SELECT c.scope, c.scope_id, c.value AS theme_id, t.theme_path
FROM core_config_data AS c
LEFT JOIN theme AS t ON t.theme_id = c.value
WHERE c.path = 'design/theme/theme_id';
```

For a Composer theme, check which packages require it. Run the commands on a development copy with a backup.
Composer takes the package name. The theme command takes the full theme path, including the area.

```bash
composer depends vendor/theme-frontend-theme
bin/magento theme:uninstall frontend/Vendor/theme
```

On success, `theme:uninstall` deletes the `theme` row and runs Composer to remove the package. Check both the
database and the Composer files. On Mage-OS 4.1.0, the command stopped at the dependency check even when
`mage-os/project-community-edition` was the only package that required the theme. The
[dependency checker](https://github.com/mage-os/mageos-magento2/blob/4.1.0/lib/internal/Magento/Framework/Composer/DependencyChecker.php#L87)
ignores project names containing `magento/project-` and counts the Mage-OS project as a dependent.

If only the root project requires the theme and you've removed all assignments and child themes, you can remove
the package with `composer remove vendor/theme-frontend-theme` and run `bin/magento setup:upgrade`. This leaves a
virtual theme row (`type = 1`) in the database. Review and deploy the changes to `composer.json` and `composer.lock`.

For a theme kept directly in `app/design`, the command reports that it isn't an installed Composer package.
After switching away from it, remove its directory from the project and run `bin/magento setup:upgrade`.
Registration marks the missing physical theme as virtual in the `theme` table. It leaves the ID and any
configuration that references it in place. Flush the caches and verify the replacement theme on each store view.
