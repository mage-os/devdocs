---
description: How MageOS_ThemeAdminhtmlSwitcher selects the Admin theme in Mage-OS 4.2.0, what the M137 Admin theme is, how to build a child theme and what breaks it.
keywords: Mage-OS, MageOS_ThemeAdminhtmlSwitcher, M137, admin theme, adminhtml, backend theme, child theme, active_theme
---

# Admin theme switcher and the M137 Admin theme

[TOC]

Magento Open Source has no setting for the Admin theme: the Admin always uses `Magento/backend`. Mage-OS 4.2.0 adds two
packages that change this:

- `MageOS_ThemeAdminhtmlSwitcher` (`mage-os/module-theme-adminhtml-switcher`) adds the setting **Active Admin Theme**
  and a plugin that applies it.
- The **M137 Admin theme** (`mage-os/theme-adminhtml-m137`, theme path `MageOS/m137-admin-theme`) is a theme that
  inherits from `Magento/backend`. It brings the Mage-OS look: the Inter font, a new color scheme, new icons and a
  Mage-OS logo on the login page. The package requires the switcher module in its `composer.json`.

Both only affect the Admin area. The storefront theme is not touched.

## Is it active after installation?

Yes, in both senses. The module is enabled, the theme is registered, and the theme is selected by default:

```bash
bin/magento module:status MageOS_ThemeAdminhtmlSwitcher
```

```text
MageOS_ThemeAdminhtmlSwitcher : Module is enabled
```

The `theme` table of a fresh installation contains `MageOS/m137-admin-theme` (area `adminhtml`, parent
`Magento/backend`). The module's `config.xml` sets `admin/system_admin_design/active_theme` to
`MageOS/m137-admin-theme`, so no one has to choose it. On a fresh store the Admin pages loaded their CSS from
`adminhtml/MageOS/m137-admin-theme/en_US/css/styles.css` and the `<body>` had the class `m137-admin-theme`, which the
theme adds in `Magento_Backend/layout/default.xml`.

## Configuration

Admin path: **Stores > Configuration > Advanced > Admin > Admin Design**.

| Field | Config path | Scope | Default |
|-------|-------------|-------|---------|
| Active Admin Theme | `admin/system_admin_design/active_theme` | default only | `MageOS/m137-admin-theme` |

The drop-down lists every installed theme package of the `adminhtml` area, formatted as `<title> (<theme path>)`. A
theme whose package was removed isn't listed, even if the `theme` table still has its row. On a fresh store the
drop-down shows two entries:

```text
MageOS/m137-admin-theme | M137 Admin Theme (MageOS/m137-admin-theme)
Magento/backend | Magento Default (Magento/backend)
```

The field has **Use system value** (`canRestore`). Choosing `Magento Default` and flushing the cache switched the Admin
to `adminhtml/Magento/backend/en_US/css/styles.css` and removed the `m137-admin-theme` body class; no deployment of
static content was needed in developer mode.

You can set it from the CLI too. The value is a theme path, not a theme id:

```bash
bin/magento config:set admin/system_admin_design/active_theme Magento/backend
bin/magento cache:flush
```

To pin the theme in code, lock it into `app/etc/config.php`:

```bash
bin/magento config:set --lock-config admin/system_admin_design/active_theme Magento/backend
```

This wrote the value below `system > default > admin > system_admin_design` of `config.php`. The locked value beat a
different value saved in the database, and the Admin field was rendered disabled.

## CLI commands, cron jobs and database tables

The module has none of these. Registering a theme uses core tables and commands:

- Theme registration is stored in the core `theme` table. A new theme under `app/design/adminhtml/<Vendor>/<theme>`
  shows up there after `bin/magento setup:upgrade` (checked: it got the next `theme_id` and a `parent_id`).
- The only module data is the one config row (`core_config_data`), written when someone saves the field.

## How it works

`MageOS\ThemeAdminhtmlSwitcher\Plugin\ThemeAdminhtmlSwitcherPlugin` is a `before` plugin on
`Magento\Theme\Model\View\Design::setDesignTheme()` (`etc/adminhtml/di.xml`, so it exists only in the `adminhtml` area).
If the call is for another area, or the design object's area is not `adminhtml`, it changes nothing. Otherwise it reads
`admin/system_admin_design/active_theme` at the **default** scope and passes that value as the theme. That is why the
field cannot be set per website or store view.

The source model `MageOS\ThemeAdminhtmlSwitcher\Model\Config\Source\AdminThemeList` builds the drop-down from
`Magento\Framework\View\Design\Theme\ThemeList` with the constraint area `adminhtml`. `Magento/backend` is labelled
`Magento Default`.

### When the configured theme isn't available

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a configured Admin theme that can't be loaded makes every Admin page return HTTP 500
> ([module-theme-adminhtml-switcher#12](https://github.com/mage-os/module-theme-adminhtml-switcher/issues/12)).
> The [fix on `main`](https://github.com/mage-os/module-theme-adminhtml-switcher/pull/15) is unreleased. See
> [Known problems](#content-known-problems) for the way out.

With the fix, the plugin uses the configured theme only if Magento can load it for the Admin and its package is
installed. Otherwise the Admin uses `Magento/backend`:

| Situation | Admin theme with the fix |
|-----------|--------------------------|
| The path or ID doesn't exist, the value is empty, or it names a storefront theme | `Magento/backend` |
| The theme is installed, but the `theme` table has no row for it, for example after a database import | `Magento/backend` until `bin/magento setup:upgrade` registers the theme. In developer mode, the first Admin request registers it. |
| The theme package was removed, or the store has the switcher without the M137 theme | `Magento/backend` |

The Admin shows no message about this. Each time the plugin falls back, it writes a warning to `var/log/system.log`,
at least once per Admin page:

```text
main.WARNING: Configured Admin theme is unavailable; using the incoming theme. {"active_theme":"Foo/bar"}
```

To stop the warnings, install the missing theme or select another one. If the saved theme isn't in the drop-down, the
Admin form shows the first entry as selected. Check the saved value with
`bin/magento config:show admin/system_admin_design/active_theme`.

## Extend it

There are no events, interfaces marked `@api`, web API routes or ACL resources. The extension points are the theme
system and the config path.

### Create a child Admin theme

A theme that has `MageOS/m137-admin-theme` as its parent keeps the Mage-OS look and shows up in the drop-down. This
child theme adds one stylesheet to every Admin page. Create these files under `app/design/adminhtml/Vendor/my-admin/`:

`theme.xml`

```xml
<theme xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/theme.xsd">
    <title>Vendor Admin</title>
    <parent>MageOS/m137-admin-theme</parent>
</theme>
```

`registration.php`

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::THEME, 'adminhtml/Vendor/my-admin', __DIR__);
```

`Magento_Backend/layout/default.xml`

```xml
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <head>
        <css src="css/custom.css"/>
    </head>
</page>
```

`web/css/custom.css`

```css
.page-header { border-bottom: 4px solid #e22626; }
```

Register and select it:

```bash
bin/magento setup:upgrade
bin/magento config:set admin/system_admin_design/active_theme Vendor/my-admin
bin/magento cache:flush
```

The theme got `theme_id` 5 with `parent_id` 3, the drop-down listed `Vendor Admin (Vendor/my-admin)`, the Admin loaded
`adminhtml/Vendor/my-admin/en_US/css/styles.css` and `.../css/custom.css`, and `.page-header` had a 4px red bottom
border. The `m137-admin-theme` body class stayed, because the child merges the parent's
`Magento_Backend/layout/default.xml`.

The layout file must be named `default.xml`: a first attempt with `default_head_blocks.xml`, the name used by storefront
themes, was ignored in the Admin. Do not copy a LESS file such as `web/css/source/_extend.less` from the parent
unchanged. A file of the same path in your theme replaces the parent's file and with it the parent's styles.

### Choose the theme in your own deployment

Set the config value at install time with `config:set` or lock it in `config.php` as shown above. Both need the theme
path of an installed theme (see the next section).

## Luma and Hyvä

Not applicable. The module and the theme have no storefront files, and the plugin returns early for any area other than
`adminhtml`. Luma and Hyvä storefronts are not affected. With the Admin theme set to `Magento/backend`, the
home page and a category page of the Luma storefront returned HTTP 200 and loaded the Luma stylesheets. Hyvä is not
installed on the test store. The separate [Hyvä Admin](/docs/{{version}}/hyva-admin) alpha overrides this setting for
the pages it renders.

## Turn it off or remove it

- **Switch back to the stock Admin theme:** set **Active Admin Theme** to `Magento Default`. This is the safe way.
- **Disable the module:** `bin/magento module:disable MageOS_ThemeAdminhtmlSwitcher`. With the module disabled the Admin
  loaded `adminhtml/Magento/backend/en_US/css/styles.css`, even though the config row still named another theme, because
  nothing applies the setting any more. After `module:enable MageOS_ThemeAdminhtmlSwitcher` and `setup:upgrade` the
  saved theme applied again. The module creates no tables, so nothing is dropped.
- Mage-OS 4.2.0 requires the M137 theme, which in turn requires the switcher. Both packages stay installed.

## Known problems

- **A theme that can't be loaded takes the Admin down in Mage-OS 4.0.0 to 4.2.0.**
  ([module-theme-adminhtml-switcher#12](https://github.com/mage-os/module-theme-adminhtml-switcher/issues/12)) The
  plugin passes the configured value to the design object without checking that the theme exists. The
  [fix on `main`](https://github.com/mage-os/module-theme-adminhtml-switcher/pull/15) is unreleased. It
  [falls back to `Magento/backend`](#content-when-the-configured-theme-isnt-available). Steps run on Mage-OS 4.0.0 and
  4.2.0:

  1. `bin/magento config:set admin/system_admin_design/active_theme Foo/bar` (the command saves the value and prints
     `Unable to load theme by specified key: 'Foo/bar'`, exit code 1).
  2. `bin/magento cache:flush`.
  3. Open `/backend`. The response is HTTP 500.

  `bin/magento config:set` and `config:show` fail with the same message from then on, so they cannot repair the value.
  Delete the row `admin/system_admin_design/active_theme` from `core_config_data` (or edit `config.php`), then flush
  the cache. The Admin form only offers installed themes, so this happens through the CLI, a database import from
  another environment, or a leftover configuration row after removing a theme package.

  **Missing row in the `theme` table.** The Admin also returned HTTP 500 when the theme was installed and configured
  correctly, but the `theme` table had no row for it. `bin/magento setup:upgrade` registered the theme and brought the
  Admin back.

  **Missing M137 package.** On Mage-OS 4.2.0 with the switcher enabled,
  its default setting and no `mage-os/theme-adminhtml-m137` package,
  the Admin returned HTTP 500. The report said `Required parameter
  'theme_dir' was not passed`. The CLI could not save a replacement
  theme either. Restoring the package from the original lock file and
  flushing the cache brought the Admin login back. Check the installed
  packages as well as the configuration row.

- **The setting works only at the default scope.** This is by design, but a `config:set --scope=websites` value is
  ignored.
- **Static files in production mode.** In production mode a newly selected theme may need
  `bin/magento setup:static-content:deploy`. Only developer mode was tested.
