---
description: The five Mage-OS component types (module, theme, language pack, library, setup), how each one registers, its directory layout and where it's installed.
keywords: Mage-OS components, ComponentRegistrar, registration.php, module structure, theme structure, language pack, library, app/code, app/design, app/i18n
---

# Component types

[TOC]

Everything Mage-OS loads is a component: a directory with a `registration.php` that registers its type, its name
and its path with `Magento\Framework\Component\ComponentRegistrar`. This page lists the types and their files. The
[Architectural overview](/docs/{{version}}/overview-of-the-architectural-components) explains how they work
together.

## Types and locations

| Type | Name format | Composer `type` | Installed with Composer | Local path |
|------|-------------|-----------------|-------------------------|------------|
| `ComponentRegistrar::MODULE` | `Vendor_Module`, for example `Magento_Catalog` | `magento2-module` | `vendor/mage-os/module-catalog` | `app/code/<Vendor>/<Module>` |
| `ComponentRegistrar::THEME` | `<area>/<Vendor>/<theme>`, for example `frontend/Magento/luma` | `magento2-theme` | `vendor/mage-os/theme-frontend-luma` | `app/design/<area>/<Vendor>/<theme>` |
| `ComponentRegistrar::LANGUAGE` | `<vendor>_<language>`, for example `magento_de_de` | `magento2-language` | `vendor/mage-os/language-de_de` | `app/i18n/<Vendor>/<language>` |
| `ComponentRegistrar::LIBRARY` | `<vendor>/<name>`, for example `magento/framework` | `magento2-library` | `vendor/mage-os/framework` | `lib/internal/<Vendor>/<Name>` |
| `ComponentRegistrar::SETUP` | `magento/setup` | Part of `mage-os/magento2-base` | Copied to `setup/src/Magento/Setup` | - |

The core packages keep their `Magento` names and namespaces; only the Composer vendor is `mage-os`.

Mage-OS finds components in two ways:

- **Composer packages** list `registration.php` under `autoload.files` in their `composer.json`, so the Composer
  autoloader runs it.
- **Local components** are found by `app/etc/NonComposerComponentRegistration.php`, which includes every file that
  matches a pattern in `app/etc/registration_globlist.php`: `app/code/*/*/cli_commands.php`,
  `app/code/*/*/registration.php`, `app/design/*/*/*/registration.php`, `app/i18n/*/*/registration.php`,
  `lib/internal/*/*/registration.php`, `lib/internal/*/*/*/registration.php` and `setup/src/*/*/registration.php`.

Use `app/code` and `app/design` for code that belongs to one project. Code you reuse across projects is better
off as a Composer package.

## Module

A module is the unit of functionality: PHP classes, configuration and view files for one feature. Only
`registration.php` and `etc/module.xml` are required; the other directories are conventions that Mage-OS and other
developers expect:

```text
app/code/Vendor/Module/
├── Api/                     service contracts: repository and management interfaces
│   └── Data/                data interfaces
├── Block/                   blocks
├── Console/Command/         bin/magento commands
├── Controller/              storefront actions
│   └── Adminhtml/           admin actions
├── Cron/                    cron job classes
├── etc/
│   ├── adminhtml/           admin only: routes.xml, menu.xml, system.xml, di.xml, events.xml
│   ├── frontend/            storefront only: routes.xml, di.xml, events.xml
│   ├── acl.xml
│   ├── config.xml           default values of the configuration
│   ├── crontab.xml
│   ├── db_schema.xml
│   ├── db_schema_whitelist.json
│   ├── di.xml
│   ├── events.xml
│   ├── module.xml           module name and load order
│   └── webapi.xml
├── i18n/                    translations: en_US.csv, de_DE.csv, ...
├── Model/                   models and service contract implementations
│   └── ResourceModel/       resource models and collections
├── Observer/                event observers
├── Plugin/                  plugins
├── Setup/Patch/
│   ├── Data/                data patches
│   └── Schema/              schema patches
├── Test/Unit/               unit tests
├── view/
│   ├── adminhtml/           admin layouts, templates, UI components, assets
│   ├── base/                files used in every area
│   └── frontend/
│       ├── layout/          layout XML
│       ├── templates/       .phtml templates
│       └── web/             JavaScript, CSS, images
├── ViewModel/               view models for templates
├── composer.json
└── registration.php
```

Static assets live in `view/<area>/web/`, not in the module root. The other area directories under `etc/`
(`webapi_rest`, `webapi_soap`, `graphql`, `crontab`) hold `di.xml` and `events.xml` files for these areas.

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Module', __DIR__);
```

`etc/module.xml`. The `<sequence>` loads `Magento_Catalog` before this module:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Catalog"/>
        </sequence>
    </module>
</config>
```

Enable it with `bin/magento module:enable Vendor_Module` and `bin/magento setup:upgrade`. See
[Module development](/docs/{{version}}/module-development).

### Commands come from modules

`bin/magento` is only the entry point: it starts `Magento\Framework\Console\Cli`. Every command is a class in a
module, or in the setup application for installer commands such as `setup:install`, `setup:upgrade` and
`module:enable`. A module adds its commands to
`Magento\Framework\Console\CommandListInterface` in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Console\CommandListInterface">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="vendor_module_export_items" xsi:type="object">Vendor\Module\Console\Command\ExportItems</item>
            </argument>
        </arguments>
    </type>
</config>
```

See [CLI commands](/docs/{{version}}/cli-commands) for the command class.

## Theme

A theme changes the look of one area, usually the storefront. It inherits everything from its parent and contains
only what it changes:

```text
app/design/frontend/Vendor/theme/
├── etc/
│   └── view.xml             image sizes and other view settings
├── i18n/                    theme translations, for example de_DE.csv
├── media/
│   └── preview.jpg          preview image named in theme.xml
├── Magento_Catalog/         changes to one module
│   ├── layout/              layout XML that extends the module's layouts
│   ├── templates/           templates that replace the module's templates
│   └── web/                 assets of this module
├── web/                     theme-wide assets: css/, fonts/, images/, js/
├── composer.json
├── registration.php
└── theme.xml
```

`theme.xml` is required. It sets the title and the parent theme:

```xml
<?xml version="1.0"?>
<theme xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/theme.xsd">
    <title>Vendor Theme</title>
    <parent>Magento/luma</parent>
</theme>
```

`registration.php` uses the theme's full name, including the area:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::THEME, 'frontend/Vendor/theme', __DIR__);
```

Mage-OS ships the storefront themes `Magento/blank` and `Magento/luma`, the admin theme `Magento/backend`, and its
own admin theme `MageOS/m137-admin-theme`. Hyvä themes have the same structure and build their CSS with Tailwind. See
[Theme development](/docs/{{version}}/theme-development).

## Language pack

A language pack translates every module and theme into one language. Mage-OS installs language packages such as
`vendor/mage-os/language-de_de`, but they contain no translations: only `language.xml` and `registration.php`. Your
own pack lives in `app/i18n/<Vendor>/<language>`:

```text
app/i18n/Vendor/de_de/
├── composer.json
├── de_DE.csv
├── language.xml
└── registration.php
```

`language.xml` names the locale:

```xml
<?xml version="1.0"?>
<language xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:noNamespaceSchemaLocation="urn:magento:framework:App/Language/package.xsd">
    <code>de_DE</code>
    <vendor>Vendor</vendor>
    <package>de_DE</package>
</language>
```

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::LANGUAGE, 'vendor_de_de', __DIR__);
```

Mage-OS loads translations in this order, and later ones win: the CSV files in the modules' `i18n/`, the language
pack, the theme's `i18n/`, and the translations stored in the database. See
[Internationalization](/docs/{{version}}/i18n).

## Library

A library is code without configuration: no `etc/module.xml`, nothing to enable or disable. The framework itself
is a library, `vendor/mage-os/framework` registered as `magento/framework`, and Mage-OS ships a few more, such as
`vendor/mage-os/framework-amqp` and `vendor/mage-os/framework-message-queue`. A library registers with
`ComponentRegistrar::LIBRARY`. A general PHP package that doesn't need to be known to Mage-OS doesn't have to
register at all; Composer's autoloader is enough.

## Setup

The setup application in `setup/src/Magento/Setup` registers as `magento/setup` with `ComponentRegistrar::SETUP`.
It comes with `mage-os/magento2-base` and contains the installer, the `module:*` commands and most `setup:*`
commands, for example `setup:install`, `setup:upgrade` and `setup:di:compile`. The interactive `bin/magento install` wizard of
Mage-OS sits next to it in `setup/src/MageOS/Installer`. You don't write setup components.

## Related pages

- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [Directory structure](/docs/{{version}}/directory-structure)
- [Module development](/docs/{{version}}/module-development)
- [Theme development](/docs/{{version}}/theme-development)
- [Internationalization](/docs/{{version}}/i18n)
