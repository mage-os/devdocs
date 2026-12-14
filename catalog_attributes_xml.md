---
description: catalog_attributes.xml reference for Mage-OS. Load product attributes on quote and wishlist items, and protect attributes in attribute sets.
keywords: Mage-OS, catalog_attributes.xml, quote_item, wishlist_item, unassignable, catalog_product, catalog_category, used_in_autogeneration, product attributes, cart
---

# catalog_attributes.xml

[TOC]

`etc/catalog_attributes.xml` adds attribute codes to named groups. Core code asks for the codes of a group when it
loads products or categories for a specific purpose, so the file decides, for example, which product attributes are
available on the products of cart items. `Magento\Catalog\Model\Attribute\Config` reads it.

## Location and merging

- Path: `<module>/etc/catalog_attributes.xml`. There are no area-specific variants.
- Files merge by group `name` and attribute `name`. An attribute can be added to a group, not removed.
- The merged file is cached in the `config` cache. Run `bin/magento cache:clean config` after a change.
- Schema: `urn:magento:module:Magento_Catalog:etc/catalog_attributes.xsd`.

## Groups

The group names are fixed by the code that reads them:

| Group | Read by | Effect |
|-------|---------|--------|
| `quote_item` | `Magento\Quote\Model\Quote\Config` | The attributes are loaded on the product of every cart item (`$item->getProduct()`), and the product flat table includes them. |
| `wishlist_item` | `Magento\Wishlist\Model\Config` | The attributes are loaded on the products of wishlist items. |
| `unassignable` | `Magento\Catalog\Model\Product\Attribute\AttributeSetUnassignValidator` and the attribute set editor | The attributes can't be removed from an attribute set. The validator refuses with "The system attribute can't be deleted." |
| `catalog_product` | `Magento\Catalog\Helper\Product\Flat\Indexer` | The product flat table always includes the attributes. |
| `catalog_category` | `Magento\Catalog\Model\ResourceModel\Category\Tree` | The attributes are loaded for the category tree. |
| `used_in_autogeneration` | `Magento\Catalog\Helper\Product::getAttributesAllowedForAutogeneration()` | In Mage-OS 4.2, only the legacy block `Magento\Catalog\Block\Adminhtml\Product\Edit` calls it. |

A group name that no code reads has no effect. `Magento_SalesRule` adds the attributes used in cart price rule
conditions to `quote_item` by itself, so they don't need an entry.

## Example

A module that shows the meta title of each product in the cart, and keeps the attribute in every attribute set.
`etc/catalog_attributes.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Catalog:etc/catalog_attributes.xsd">
    <group name="quote_item">
        <attribute name="meta_title"/>
    </group>
    <group name="unassignable">
        <attribute name="meta_title"/>
    </group>
</config>
```

On the test store, a script loaded an active quote with one product and read the attribute from the item's product:

```php
foreach ($quote->getAllItems() as $item) {
    echo $item->getSku() . ': ' . var_export($item->getProduct()->getData('meta_title'), true) . PHP_EOL;
}
```

```text
product_dynamic_1: NULL                  (before the change)
product_dynamic_1: 'product_dynamic_1'   (after bin/magento cache:clean config)
```

Without the entry, the product of a quote item has only the attributes of the `quote_item` group and those that other
modules add. Load the full product with `ProductRepositoryInterface` only where you really need all attributes, because
it costs one query per item.

After the change, `AttributeSetUnassignValidatorInterface::validate()` refused to remove `meta_title` from the default
attribute set with "The system attribute can't be deleted.", as it does for `sku`.

## Reference

### config

The root element. Contains one or more `group` elements.

### group

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Group name, see [Groups](#content-groups). |

Contains one or more `attribute` elements.

### attribute

Has no content.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Attribute code, such as `meta_title`. |

Everything on this page was run on Mage-OS 4.0.0 in developer mode. Mage-OS 4.1.0 and 4.2.0 don't change the code that
reads `catalog_attributes.xml`.

## Related pages

- [Add a custom product type](/docs/{{version}}/add-a-custom-product-type)
- [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [fieldset.xml](/docs/{{version}}/fieldset_xml)
