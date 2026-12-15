---
description: The five Mage-OS component types (module, theme, language pack, library, setup), how each one registers, its directory layout and where it's installed.
keywords: Mage-OS components, ComponentRegistrar, registration.php, module structure, theme structure, language pack, library, app/code, app/design, app/i18n
---

# Component types

[TOC]

Everything Mage-OS loads is a component: a directory with a `registration.php` that registers its type, its name
and its path with `Magento\Framework\Component\ComponentRegistrar`. This page lists the types and their files. The
[Architectural overview](/docs/{{version}}/overview-of-the-architectural-components) explains how they work
together. The commands on this page were run on Mage-OS 4.0.0; Mage-OS 4.1.0 and 4.2.0 don't change them.

## Types and locations

| Type | Name format | Composer `type` | Installed with Composer | Local path |
|------|-------------|-----------------|-------------------------|------------|
| `ComponentRegistrar::MODULE` | `Vendor_Module`, for example `Magento_Catalog` | `magento2-module` | `vendor/mage-os/module-catalog` | `app/code/<Vendor>/<Module>` |
| `ComponentRegistrar::THEME` | `<area>/<Vendor>/<theme>`, for example `frontend/Magento/luma` | `magento2-theme` | `vendor/mage-os/theme-frontend-luma` | `app/design/<area>/<Vendor>/<theme>` |
| `ComponentRegistrar::LANGUAGE` | `<vendor>_<language>`, for example `magento_de_de` | `magento2-language` | `vendor/mage-os/language-de_de` | `app/i18n/<Vendor>/<language>` |
| `ComponentRegistrar::LIBRARY` | `<vendor>/<name>`, for example `magento/framework` | `magento2-library` | `vendor/mage-os/framework` | `lib/internal/<Vendor>/<Name>` |
| `ComponentRegistrar::SETUP` | `magento/setup` | - | `setup/src/Magento/Setup`, copied from `mage-os/magento2-base` | - |

The core packages keep their `Magento` names and namespaces; only the Composer vendor is `mage-os`.

Two other Composer types appear in every project but aren't components. `mage-os/product-community-edition` is a
`metapackage`: it has no files and only requires the other packages. `mage-os/magento2-base` is a
`magento2-component`: the Magento Composer installer copies its files, such as `setup/`, `pub/index.php` and
`bin/magento`, into the project root.

Mage-OS finds components in two ways:

- **Composer packages** list `registration.php` under `autoload.files` in their `composer.json`, so the Composer
  autoloader runs it.
- **Local components** are found by `app/etc/NonComposerComponentRegistration.php`, which includes every file that
  matches a pattern in `app/etc/registration_globlist.php`: `app/code/*/*/cli_commands.php`,
  `app/code/*/*/registration.php`, `app/design/*/*/*/registration.php`, `app/i18n/*/*/registration.php`,
  `lib/internal/*/*/registration.php`, `lib/internal/*/*/*/registration.php` and `setup/src/*/*/registration.php`.

Use `app/code` and `app/design` for code that belongs to one project. Code you reuse across projects is better
off as a Composer package.

## Naming rules

Mage-OS checks only that a name is registered once: a second component with the same type and name stops every
`bin/magento` command with "Module 'Vendor_Module' from '...' has been already defined in '...'". The formats below
come from the XML schemas and the core components. Follow them, so that names stay unique and recognizable:

- **Modules:** `Vendor_Module`, both parts starting with an uppercase letter and made of letters and digits only, such
  as `Vendor_Faq`. That is the pattern `module.xsd` allows for the name in `etc/module.xml`. The PHP namespace is
  `Vendor\Module`, the same as the directory `app/code/Vendor/Module`.
- **Vendor name:** use your own. `Magento` and `MageOS` belong to the core and to Mage-OS's own modules, and a module
  with the name of an existing one triggers the error above. See
  [Best practices for extension development](/docs/{{version}}/best-practices-for-extension-development).
- **Themes:** the vendor directory starts with an uppercase letter and the theme directory is lowercase, as in
  `frontend/Magento/luma` and `adminhtml/MageOS/m137-admin-theme`.
- **Language packs:** the directory and the registered name are lowercase, as in `app/i18n/Vendor/de_de` and
  `vendor_de_de`. `language.xml` names the locale in the form `de_DE`, which `package.xsd` requires.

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
│   ├── email_templates.xml
│   ├── events.xml
│   ├── extension_attributes.xml
│   ├── indexer.xml
│   ├── module.xml           module name and load order
│   ├── schema.graphqls      GraphQL schema
│   ├── webapi.xml
│   └── widget.xml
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
│   ├── adminhtml/           admin layouts, templates, ui_component/, assets
│   ├── base/                files used in every area
│   └── frontend/
│       ├── email/           email templates
│       ├── layout/          layout XML
│       ├── templates/       .phtml templates
│       └── web/             JavaScript, CSS, images
├── ViewModel/               view models for templates
├── composer.json
└── registration.php
```

Static assets live in `view/<area>/web/`, not in the module root. The other area directories under `etc/`
(`webapi_rest`, `webapi_soap`, `graphql`, `crontab`) hold `di.xml` and `events.xml` files for these areas. Each file
under `etc/` has a page in the File references section of the navigation, such as
[module.xml](/docs/{{version}}/module_xml), [di.xml](/docs/{{version}}/di_xml) and
[db_schema.xml](/docs/{{version}}/db_schema_xml).

A module needs `registration.php`, which registers it as `Vendor_Module`, and `etc/module.xml`, which names it and can
list modules to load first in `<sequence>`.
[What a module consists of](/docs/{{version}}/module-development#content-what-a-module-consists-of) shows both files,
`composer.json`, and how to enable the module.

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

`theme.xml` is required and sets the title and the parent theme. `registration.php` registers the theme under its full
name, including the area, such as `frontend/Vendor/theme`.
[Create the theme](/docs/{{version}}/theme-development#content-create-the-theme) shows both files.

Mage-OS ships the storefront themes `Magento/blank` and `Magento/luma`, the Admin theme `Magento/backend`, and its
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

`<sort_order>` and `<use>`, which let a pack build on another one, are described under
[Language packages](/docs/{{version}}/i18n#content-language-packages).

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::LANGUAGE, 'vendor_de_de', __DIR__);
```

`composer.json`, with the type `magento2-language` and `registration.php` under `autoload.files`, as in the packs that
Mage-OS ships:

```json
{
    "name": "vendor/language-de_de",
    "description": "German (Germany) language",
    "type": "magento2-language",
    "require": {
        "magento/framework": "^103.0"
    },
    "autoload": {
        "files": [
            "registration.php"
        ]
    }
}
```

Composer packages of modules and themes are shown in
[Module development](/docs/{{version}}/module-development#content-what-a-module-consists-of) and
[Theme development](/docs/{{version}}/theme-development#content-composerjson).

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

The setup application in `setup/src/Magento/Setup` registers as `magento/setup` with `ComponentRegistrar::SETUP`. It
comes with `mage-os/magento2-base` and contains the installer, the `module:*` commands and most `setup:*` commands, for
example `setup:install`, `setup:upgrade` and `setup:di:compile`. The interactive `bin/magento install` wizard of Mage-OS
sits next to it in `setup/src/MageOS/Installer`. You don't write setup components.

## Check the registration

For a module, `bin/magento module:status Vendor_Module` prints `Module is enabled`, `Module is disabled` or, if no
`registration.php` registers the name, `Module does not exist`.
[Enable and check a module](/docs/{{version}}/module-development#content-enable-and-check-a-module) shows the commands
around it.

A theme also needs a row in the `theme` table before you can select it under **Content > Design > Configuration**.
`bin/magento setup:upgrade` adds every theme it finds on disk, and in developer and default mode, opening any Admin
page, even the login page, does too. Mage-OS adds a command that compares the themes on disk with the table, which
Magento Open Source doesn't have:

```bash
bin/magento theme:registration:status
```

For a new theme before `setup:upgrade`:

```text
Unregistered themes detected:
  - frontend/Vendor/theme
Run setup:upgrade to register themes.
```

The command then exits with code 2, so a deployment script can stop on it. Once every theme is registered, it prints
`All themes are registered.` and exits with 0.

## Related pages

- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [Directory structure](/docs/{{version}}/directory-structure)
- [Module development](/docs/{{version}}/module-development)
- [Theme development](/docs/{{version}}/theme-development)
- [Internationalization (i18n)](/docs/{{version}}/i18n)
