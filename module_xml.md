---
description: module.xml reference for Mage-OS. Declare a module, set its load order with sequence, and see what sequence does and doesn't do.
keywords: Mage-OS, module.xml, sequence, load order, setup_version, app/etc/config.php, module:enable, setup:upgrade, composer.json require
---

# module.xml

[TOC]

`etc/module.xml` declares a module: its name and the modules it must load after (`<sequence>`). Every module needs
one. `Magento\Framework\Module\ModuleList\Loader` reads the `module.xml` of every registered module, sorts the modules
by their `<sequence>` and returns the list. `bin/magento setup:upgrade`, `module:enable` and `module:disable` write
that order to the `modules` array of `app/etc/config.php`, and Mage-OS reads configuration files, layout files and
patches in the order of that array.

The other files of a module, `registration.php` and `composer.json`, are explained on
[Module development](/docs/{{version}}/module-development).

## Location and merging

- Path: `<module>/etc/module.xml`. There are no area-specific variants.
- The file isn't merged with other files. Each module has exactly one.
- The module name must be the same as in `registration.php`.
- Schema: `urn:magento:framework:Module/etc/module.xsd`. Mage-OS doesn't validate the file against the schema when it
  loads it: an unknown element is ignored without a message. Your IDE and the static tests use the schema.

## Example

`etc/module.xml` of a module that changes the configuration and layout of `Magento_Catalog` and `Magento_Checkout`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Catalog"/>
            <module name="Magento_Checkout"/>
        </sequence>
    </module>
</config>
```

`Magento_Wishlist` shows that `<sequence>` and the Composer `require` are separate lists. Its `module.xml` names three
modules, because its files build on theirs:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Magento_Wishlist">
        <sequence>
            <module name="Magento_Customer"/>
            <module name="Magento_Catalog"/>
            <module name="Magento_Captcha"/>
        </sequence>
    </module>
</config>
```

Its `composer.json` requires eleven modules, among them `module-checkout`, `module-sales` and `module-ui`, because its
code uses their classes.

## Reference

### config

The root element. Contains one `module` element. The schema allows more than one, but Mage-OS reads only the first and
ignores the others.

### module

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Module name `Vendor_Module`. Both parts start with an uppercase letter and are at least two characters long. Allowed characters: `[A-Za-z0-9]` in each part. |
| `setup_version` | no | Leave it out. See [setup_version](#content-setupversion). Allowed characters: `[0-9.]`. |

Contains an optional `sequence` element.

### sequence

Contains `module` elements, each with one required attribute, `name`: a module that this module loads after. Each
name may appear once. A module in the list that doesn't exist or is disabled is ignored without a message.

## How the load order is computed

1. Mage-OS sorts all registered modules alphabetically and puts the `Magento_*` modules first.
2. It expands each `<sequence>` with the sequences of the modules it names, so the order is transitive.
3. It swaps modules until every module comes after all modules in its expanded sequence.

Only the order between a module and the modules in its sequence is guaranteed. The swap can move other modules too:
on a test store, `Acme_Beta` with `Vendor_Alpha` in its `<sequence>` ended up as the last module, and `Vendor_Alpha`
moved to the place where `Acme_Beta` had been, in front of all other third-party modules.

A module without `<sequence>` already loads after all `Magento_*` modules. Add a `<sequence>` when your module must
come after a module that sorts later, such as another third-party module.

A cycle, for example two modules that name each other, stops `setup:upgrade` with an error like
`Circular sequence reference from 'Vendor_Alpha' to 'Acme_Beta'.` The storefront returns HTTP 500 until you remove the
cycle.

## What the order changes

The order in `app/etc/config.php` decides:

- the merge order of configuration files such as [config.xml](/docs/{{version}}/config_xml),
  [di.xml](/docs/{{version}}/di_xml) and [routes.xml](/docs/{{version}}/routes_xml): where two modules set the same
  value, the module that loads later wins,
- the merge order of [layout files](/docs/{{version}}/layout_xml): an `<argument>` in a later file replaces the same
  argument of an earlier file,
- the order in which `setup:upgrade` applies schema and data patches, module by module.

Two test modules that set the same `config.xml` default and the same layout argument showed this: without a
`<sequence>`, `Acme_Beta` loaded before `Vendor_Alpha` and the value of `Vendor_Alpha` won. With `Vendor_Alpha` in the
`<sequence>` of `Acme_Beta`, the value of `Acme_Beta` won.

After you change a `<sequence>`, run:

```bash
bin/magento setup:upgrade
bin/magento cache:flush
```

`cache:flush` alone doesn't change the order, because `app/etc/config.php` still has the old one.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `setup:upgrade --keep-generated` writes the new order to `app/etc/config.php`, but the
> configuration cache it rebuilds still merges `config.xml` in the old order
> ([magento/magento2#41867](https://github.com/magento/magento2/issues/41867)). Run `bin/magento cache:clean config`
> or `cache:flush` after it. `di.xml` isn't affected.

## What sequence doesn't do

`<sequence>` only sets the order. It doesn't declare a dependency:

- `module:enable` doesn't enable the modules in the `<sequence>`. `module:enable Acme_Beta` enabled `Acme_Beta` while
  `Vendor_Alpha`, which it names, stayed disabled.
- `module:disable` doesn't check it. `module:disable Vendor_Alpha` succeeded while `Acme_Beta` was enabled.
- Composer doesn't read it, so it doesn't install the modules it names.

Declare dependencies in the `require` of your `composer.json`. Mage-OS reads the `require` of enabled modules, and
`module:disable` refuses to disable a module that another one requires:

```text
$ bin/magento module:disable Vendor_Alpha
Unable to change status of modules because of the following constraints:
Cannot disable Vendor_Alpha because modules depend on it:
Acme_Beta: Acme_Beta->Vendor_Alpha
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `module:enable` doesn't check the Composer `require` of the module you enable, so it
> enables a module whose dependencies are disabled
> ([mageos-magento2#492](https://github.com/mage-os/mageos-magento2/issues/492)). Enable the modules that yours
> requires first.

When a module needs `<sequence>` and when a Composer `require` is explained in
[Sequence versus the Composer require](/docs/{{version}}/module-development#content-sequence-versus-the-composer-require).

## setup_version

`setup_version` belongs to the install and upgrade scripts that declarative schema and patches replaced. No core
module sets it. When a module sets it, `setup:upgrade` stores the value in the `schema_version` and `data_version`
columns of the `setup_module` table. Before it dispatches a request, Mage-OS compares the two and caches the result
until the next cache flush. If you raise `setup_version` and don't run `setup:upgrade`, the storefront stops with:

```text
Please upgrade your database: Run "bin/magento setup:upgrade" from the Magento root directory.
The following modules are outdated:
Vendor_Alpha schema: current version - 1.0.0, required version - 1.0.1
Vendor_Alpha data: current version - 1.0.0, required version - 1.0.1
```

`bin/magento setup:db:status` reports the same and exits with code 2. Without `setup_version`, Mage-OS skips this check
for the module. Remove the attribute when you migrate an old module to
[declarative schema](/docs/{{version}}/db_schema_xml).

Everything on this page was run on Mage-OS 4.0.0 in developer mode. Mage-OS 4.1.0 changes how `ModuleList` loads a
single module's declaration, but not the format of the file or the sort order. Mage-OS 4.2.0 changes neither.

## Related pages

- [Module development](/docs/{{version}}/module-development)
- [Create and package an extension](/docs/{{version}}/create-and-package-an-extension)
- [config.xml](/docs/{{version}}/config_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
