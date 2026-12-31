---
description: config.xml reference for Mage-OS. Set default configuration values per scope, decrypt secrets with backend_model and see where the defaults show up.
keywords: Mage-OS, config.xml, default configuration, core_config_data, websites, stores, backend_model, Encrypted, ScopeConfigInterface, config:show
---

# config.xml

[TOC]

`etc/config.xml` sets the default values of configuration paths, such as the fields of a module's
[system.xml](/docs/{{version}}/system_xml). `Magento\Framework\App\Config\Initial\Reader` merges the `config.xml` files
of all enabled modules, and `ScopeConfigInterface` returns the result when no other source has a value for a path. The
defaults are never written to the database. The merged file is cached in the `config` cache, so run
`bin/magento cache:flush` after a change. `cache:clean config` picks up changed values, but not a changed
[backend_model](#content-backendmodel).

## Location and merging

- Path: `<module>/etc/config.xml`. There are no area-specific variants.
- Files merge by element path in module load order: where two modules set the same path, the module that loads later
  wins. To override a default of another module, add that module to the `<sequence>` in your
  [module.xml](/docs/{{version}}/module_xml).
- Schema: `urn:magento:module:Magento_Store:etc/config.xsd`.

A value in `config.xml` has the lowest priority. A value saved in the Admin or with `config:set`, a value in
`app/etc/config.php` or `app/etc/env.php` and a `CONFIG__...` environment variable all win over it, see
[Which value wins](/docs/{{version}}/basic-configuration#content-which-value-wins).

## Example

Defaults for the FAQ module of the [system.xml](/docs/{{version}}/system_xml) reference. `etc/config.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <vendor_faq>
            <general>
                <enabled>0</enabled>
                <layout>accordion</layout>
                <page_size>20</page_size>
            </general>
            <api>
                <url>https://search.example.com/v1</url>
                <api_key backend_model="Magento\Config\Model\Config\Backend\Encrypted"/>
            </api>
        </vendor_faq>
    </default>
    <websites>
        <base>
            <vendor_faq>
                <general>
                    <page_size>50</page_size>
                </general>
            </vendor_faq>
        </base>
    </websites>
    <stores>
        <default>
            <vendor_faq>
                <general>
                    <layout>list</layout>
                </general>
            </vendor_faq>
        </default>
    </stores>
</config>
```

- `vendor_faq/general/page_size` is 20, but 50 on the website with the code `base` and its store views.
- `vendor_faq/general/layout` is `accordion`, but `list` on the store view with the code `default`.
- `vendor_faq/api/api_key` has no default. A value saved in the Admin is stored encrypted, and `backend_model` makes
  `ScopeConfigInterface` return it decrypted, see [backend_model](#content-backendmodel).

Read the values with `Magento\Framework\App\Config\ScopeConfigInterface`, as shown on
[Module development](/docs/{{version}}/module-development) and
[Scopes](/docs/{{version}}/scopes-websites-stores-and-store-views).

## Reference

### config

The root element. Contains `default`, `websites` and `stores` elements, in any order.

### default

Values of the default scope. Each value is a path of elements: `<section><group><field>value</field></group></section>`
is the path `section/group/field`, the same path that `system.xml` builds from the `id` of the section, group and field.
Any element name is allowed below `default`. Paths can be deeper than three levels, for example
`carriers/<code>/<setting>` or `payment/<code>/<setting>`.

### websites

Values of the website scope. Each child is named after a website code (`store_website.code`) and contains paths like
`default` does. Core uses `<websites><admin>` in `Magento_Backend` for the Admin website.

### stores

Values of the store view scope. Each child is named after a store view code (`store.code`) and contains paths like
`default` does. Core uses `<stores><admin>` in `Magento_Backend` for the Admin store view.

### Values

- The value is the text of the innermost element. Whitespace around it is kept, so write `<enabled>1</enabled>`, not
  the value on its own line. Use `<![CDATA[...]]>` for text with `<` or `&`.
- Flags are `1` and `0`; `ScopeConfigInterface::isSetFlag()` reads them.
- An empty element, such as `<api_key/>`, sets no value: `getValue()` returns `null`, or an empty string when the
  element has the `Encrypted` backend model.

### backend_model

An optional attribute on the innermost element of a path. When Mage-OS builds the configuration, it passes the value
of that path at every scope through `processValue()` of the class, which must implement
`Magento\Framework\App\Config\Data\ProcessorInterface`. Values from `CONFIG__...` environment variables are left as
they are.

Core uses it only with `Magento\Config\Model\Config\Backend\Encrypted`, whose `processValue()` decrypts. A field with
the same backend model in `system.xml` encrypts the value when it's saved. You need both:

| `backend_model` in `config.xml` | Value saved with `config:set` | `ScopeConfigInterface::getValue()` returns |
|---------------------------------|-------------------------------|--------------------------------------------|
| yes | `secret123`, stored as `0:3:...` | `secret123` |
| no | `secret123`, stored as `0:3:...` | `0:3:...`, the encrypted string |

Leave the default of an encrypted path empty. A default such as
`<api_key backend_model="...\Encrypted">abc</api_key>` is decrypted as well, and returns unreadable bytes.
`Magento_Email` declares `system/smtp/password` this way, and so do the carriers and payment methods with API keys.

`backend_model` on a `config.xml` path is not the `<backend_model>` of a `system.xml` field: that one runs when the
value is saved in the Admin or with `config:set`.

After you add or remove `backend_model`, run `bin/magento cache:flush`.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, one `bin/magento cache:clean config` keeps the old `backend_model`: it rebuilds the
> configuration from the cached `config.xml` declarations before it cleans them, and saves that result
> ([mageos-magento2#519](https://github.com/mage-os/mageos-magento2/issues/519)). Run `cache:flush`, or
> `cache:clean config` twice. `setup:upgrade` isn't affected. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/785), with which one clean is enough, is unreleased.

## Defaults and the CLI

`bin/magento config:show` and `config:set` don't read `config.xml`:

- `config:show <path>` prints an empty line for a path that only has a `config.xml` default, for example
  `catalog/frontend/grid_per_page`, although the storefront uses `12` from the `config.xml` of `Magento_Catalog`.
  `config:show` without a path lists only saved values.
- Both commands refuse a path that no `system.xml` field declares, with
  `The "vendor_faq/general/internal_flag" path doesn't exist. Verify and try again.`, even when `config.xml` sets it.

To see the value that applies, read it in code with `ScopeConfigInterface`.

## Scopes

`ScopeConfigInterface` resolves the scope first, and the source second. For a store view, it takes the first value
that exists at the store view, then the website, then the default scope, and only within one scope does the order of
sources apply. So a `<stores>` or `<websites>` value in `config.xml` beats a value saved at the default scope:

```sql
INSERT INTO core_config_data (scope, scope_id, path, value)
VALUES ('default', 0, 'vendor_faq/general/layout', 'grid');
```

After `bin/magento cache:clean config`, `vendor_faq/general/layout` was `grid` at the default scope and on the website
`base`, but still `list` on the store view `default`. To change such a value, save it at the same scope or a more
specific one. Use `<websites>` and `<stores>` only for values that must differ per website or store view when the
module is installed; most modules only need `<default>`.

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with test modules that set the same kinds of
values. Mage-OS 4.1.0 and 4.2.0 don't change the code that reads `config.xml`.

## Related pages

- [system.xml](/docs/{{version}}/system_xml)
- [Basic configuration](/docs/{{version}}/basic-configuration)
- [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views)
- [module.xml](/docs/{{version}}/module_xml)
- [Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development)
