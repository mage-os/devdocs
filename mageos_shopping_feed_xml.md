---
description: mageos_shopping_feed.xml reference for Mage-OS. Add a directive or a default column to a MageOS_ShoppingFeed feed type, with a tested mapper.
keywords: Mage-OS, mageos_shopping_feed.xml, MageOS_ShoppingFeed, shopping feed, feed type, directive, mapper, Columns Map
---

# mageos_shopping_feed.xml

[TOC]

`etc/mageos_shopping_feed.xml` belongs to [MageOS_ShoppingFeed](/docs/{{version}}/mage-os-module-shopping-feed). It
defines the feed types (presets) that **Create New Feed** offers, the directives that the **Columns Map** of a feed
can use, and the settings a new feed starts with. The module's own file defines eight types: `generic`,
`google_shopping`, `meta_catalog`, `pinterest_catalog`, `tiktok_catalog`, `microsoft_merchant_center`,
`openai_google_compatible` and `google_local_inventory`.

A column of a feed takes its value from a product attribute or from a directive. A directive is a PHP mapper that
computes the value, for example the price with tax or the product URL. Another module adds its own directives and
default columns to a feed type with its own file.

Everything on this page was run on Mage-OS 4.0.0 with MageOS_ShoppingFeed 1.2.5, the version that Mage-OS 4.1.0 and
4.2.0 also ship.

## Location and merging

- Path: `<module>/etc/mageos_shopping_feed.xml`. Only the global `etc/` file is read.
- Schema: `urn:magento:module:MageOS_ShoppingFeed:etc/mageos_shopping_feed.xsd`. It validates the merged result
  only, in developer mode; there is no schema for single files.
- Reader: `MageOS\ShoppingFeed\Model\FeedTypes\Config\Reader`. Files merge by `feed` `name`, by `directive` `name` and
  by default `column` `attribute`. The result is cached in the `config` cache as `mageos_shopping_feed_types_config`.
  Run `bin/magento cache:clean config` after a change.
- Add `MageOS_ShoppingFeed` to the `<sequence>` of your [module.xml](/docs/{{version}}/module_xml).
- A directive belongs to one feed type. To offer it in several types, declare it in each `<feed>`.

## Elements

### feed

| Attribute | Description |
|-----------|-------------|
| `name` | The type ID, stored in the `type` column of `mageos_shopping_feed_feed`. |
| `translate` | `label,description` in the module's file. |
| `taxonomyProvider` | The class that supplies the category taxonomy of the **Categories Map**, for example `MageOS\ShoppingFeed\Model\Taxonomy\Type\GoogleShopping`. |

Children, in this order: `label` and `description` (shown when creating a feed), `directives` (required, at least one
`directive`), `default_product_columns` and `default_feed_config`.

### directive

| Attribute | Description |
|-----------|-------------|
| `name` | The directive ID. It's stored as the column's attribute, so keep the `directive_` prefix that all core directives use: the output-limit list only treats names with that prefix as directives. |
| `translate` | `label`, or `label param`. |
| `allow_output_limit` | Offers the directive's columns in the output-limit setting of **Product Filters**. Before 1.3.0, any value turns it on, even `false`, see [Known problems](#content-known-problems). Leave it out to keep it off. |

| Child | Description |
|-------|-------------|
| `label` | The name in the **Attribute or Directive** list of the Columns Map. |
| `renderer` | `type`: the Admin block that renders the **Parameters** field of the column, for example `...\Renderer\StaticValue` (a text field labelled **Value**) or `...\Renderer\HelpMessage`. The core renderers are in `MageOS\ShoppingFeed\Block\Adminhtml\Feed\Edit\Form\Options\Renderer`. Optional: 16 of the 193 core directives have none. |
| `mappers` | One or more `mapper` elements. `filter="true"` on `mappers` also calls each mapper's `filter()` on the finished row, and a row for which it returns `true` is skipped. Core uses it for prices. Before 1.3.0, any value turns it on, even `false`. |
| `mappers/mapper` | `type`: the mapper class. `for`: a space-separated list of product types, or `<parent type>_child` such as `configurable_child`; default `default`. The mapper for the product's type wins, then `default`. Optional `<configuration name="...">value</configuration>` children are passed to the mapper's `setConfiguration()`. |
| `formatters/formatter` | `type`: a class that formats the mapped value, for example `MageOS\ShoppingFeed\Model\Product\Formatter\Price\Currency`. `for` works as on `mapper`. |
| `param` | The default value of the column's parameter. |

A mapper extends `MageOS\ShoppingFeed\Model\Product\Mapper\MapperAbstract` and implements `map(array $params = [])`.
`$params` holds the column's settings, including `column`, `attribute` and `param`.
`$this->getAdapter()->getProduct()` returns the product.

### default_product_columns

The columns of a new feed of this type. Each `<column attribute="...">` holds `column` (the column name in the file),
`order` and an optional `param`. `attribute` is a product attribute code or a directive name.

Default columns only reach feeds that are created afterwards. A saved feed keeps the columns stored with it: after a
column was added to the file, the existing test feed still had 18 columns and a new one had 19.

Because columns merge by `attribute`, a second file can add one column per attribute. A second column with the same
`attribute` replaces the first one.

### default_feed_config

The initial settings of a new feed, in groups that match the tabs of the feed form: `general`, `columns`,
`categories`, `filters`, `options`, `configurable`, `grouped`, `bundle`, `shipping`, `schedule`, `ftp`, `promotions`,
`output_params` and `file`. A feed stores them in `mageos_shopping_feed_feed_config` as `<group>_<key>`, for example
`categories_locale`. When a feed is loaded, the code takes any setting it has no stored value for from here. The keys
of each group are listed in the XSD and the defaults in the module's own file.

## Example: a directive with a parameter

This adds a directive "Name with SKU" to the `generic` type, with the separator as its parameter, and a default column
`name_with_sku` that uses it.

`etc/mageos_shopping_feed.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:MageOS_ShoppingFeed:etc/mageos_shopping_feed.xsd">
    <feed name="generic">
        <directives>
            <directive name="directive_vendor_name_with_sku" translate="label">
                <label>Name with SKU</label>
                <renderer type="MageOS\ShoppingFeed\Block\Adminhtml\Feed\Edit\Form\Options\Renderer\StaticValue"/>
                <mappers>
                    <mapper type="Vendor\Alpha\Model\Feed\Mapper\NameWithSku"/>
                </mappers>
                <param> / </param>
            </directive>
        </directives>
        <default_product_columns>
            <column attribute="directive_vendor_name_with_sku">
                <column>name_with_sku</column>
                <order>25</order>
                <param> / </param>
            </column>
        </default_product_columns>
    </feed>
</config>
```

`Model/Feed/Mapper/NameWithSku.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Alpha\Model\Feed\Mapper;

use MageOS\ShoppingFeed\Model\Product\Mapper\MapperAbstract;

class NameWithSku extends MapperAbstract
{
    /**
     * @param array $params The column settings; 'param' holds the separator from the Columns Map
     * @return string
     */
    public function map(array $params = [])
    {
        $product = $this->getAdapter()->getProduct();
        $separator = ($params['param'] ?? '') !== '' ? $params['param'] : ' - ';
        $value = $product->getName() . $separator . $product->getSku();

        return $this->getAdapter()->getFilter()->cleanField($value, $params);
    }
}
```

`cleanField()` applies the feed's find-and-replace rules and output encoding, as the core mappers do.

After `setup:upgrade` and `cache:flush`, the `generic` type had 25 directives instead of 24, and `google_shopping`
didn't offer the new one. A new generic feed opened in the Admin with the row `25 | name_with_sku | Name with SKU` and a
**Value** field holding ` / `. The spaces in `<param>` are kept. A test run printed the column:

```bash
bin/magento mage-os:shopping-feed:generate 1 product_dynamic_1
```

```text
name_with_sku: Simple Product 1 / product_dynamic_1
```

## Known problems

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `allow_output_limit` and `filter` are read as strings, so `allow_output_limit="false"` and
> `filter="false"` turn the option on
> ([module-shopping-feed#39](https://github.com/mage-os/module-shopping-feed/issues/39)). Leave both attributes out
> instead of setting them to `false`.

With `allow_output_limit="false"`, the output-limit list of the test feed had 6 entries including `name_with_sku`, and
without the attribute 5.

Version 1.3.0 of the module reads only `true` and `1` as true, so `false` turns the option off. Mage-OS doesn't ship
1.3.0 yet, see
[Upgrade to version 1.3.0](/docs/{{version}}/mage-os-module-shopping-feed#content-upgrade-to-version-130).
After the upgrade, run `bin/magento cache:clean config`, because the merged feed types are cached.
