---
description: product_types.xml reference for Mage-OS. Declare a product type with its type model, price model and price indexer, and its stock and composite behaviour.
keywords: Mage-OS, product_types.xml, product type, type_id, modelInstance, priceModel, indexerModel, isQty, composableTypes, custom product type
---

# product_types.xml

[TOC]

`etc/product_types.xml` declares product types: the value of `catalog_product_entity.type_id`, the class that implements
the type, and how prices, stock and composite products treat it. The core types `simple`, `virtual`, `bundle`,
`downloadable`, `grouped` and `configurable` are declared this way. `Magento\Catalog\Model\ProductTypes\Config` reads
the files.

## Location and merging

- Path: `<module>/etc/product_types.xml`. There are no area-specific variants.
- Files merge by type `name`. `Magento_CatalogInventory` adds `isQty="true"` to `simple` and `virtual` this way.
- The merged file is cached in the `config` cache. Run `bin/magento cache:flush` after a change.
- Schema: `urn:magento:module:Magento_Catalog:etc/product_types.xsd`.

## Example

A type `vendor_service` for services that are sold like virtual products, with their own stock. `etc/product_types.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Catalog:etc/product_types.xsd">
    <type name="vendor_service" label="Service" modelInstance="Vendor\Module\Model\Product\Type\Service"
          isQty="true" canUseQtyDecimals="false" indexPriority="25" sortOrder="45">
        <indexerModel instance="Vendor\Module\Model\ResourceModel\Product\Indexer\Price\ServicePrice"/>
        <customAttributes>
            <attribute name="is_real_product" value="false"/>
            <attribute name="refundable" value="true"/>
        </customAttributes>
    </type>
    <composableTypes>
        <type name="vendor_service"/>
    </composableTypes>
</config>
```

The type model extends the virtual type:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Product\Type;

use Magento\Catalog\Model\Product\Type\Virtual;

class Service extends Virtual
{
    public const TYPE_CODE = 'vendor_service';
}
```

The price indexer is a virtual type of the core simple product indexer, in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Vendor\Module\Model\ResourceModel\Product\Indexer\Price\ServicePrice"
                 type="Magento\Catalog\Model\ResourceModel\Product\Indexer\Price\SimpleProductPrice">
        <arguments>
            <argument name="productType" xsi:type="string">vendor_service</argument>
        </arguments>
    </virtualType>
</config>
```

After `bin/magento cache:flush`, the **Add Product** button in **Catalog > Products** listed "Service" between
"Virtual Product" (sort order 40) and "Bundle Product" (50), and a product of the type saved through
`ProductRepositoryInterface` got a stock item with its quantity.

The price, though, was not saved, and the price index held `0.000000`. Product attributes with an `apply_to` list,
such as `price`, `special_price`, `tax_class_id`, `tier_price` and `cost`, only apply to the types in that list. Add
your type to their `apply_to` in a [data patch](/docs/{{version}}/create-attributes-with-data-patches), as
`Magento_Downloadable` does for `downloadable`. With the type added, the product saved its price of 49.00 and
`bin/magento indexer:reindex catalog_product_price` indexed it.

To order the type in the Admin, also list it in [sales.xml](/docs/{{version}}/sales_xml#content-order).

## Reference

### config

The root element. Contains `type` and `composableTypes` elements in any order.

### type

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Type code, stored in `catalog_product_entity.type_id`. Unique. |
| `label` | no | Name in the Admin, for example in the **Add Product** button. |
| `modelInstance` | no | Type class, extending `Magento\Catalog\Model\Product\Type\AbstractType`. Default: `Magento\Catalog\Model\Product\Type\Simple`. |
| `composite` | no | `true` for types with child products, such as `bundle`, `grouped` and `configurable`. Default: `false`. |
| `isQty` | no | `true`: the stock of the product is managed by quantity. Default: `false`. |
| `canUseQtyDecimals` | no | Whether the quantity can be a decimal number. Default: `true`. |
| `indexPriority` | no | Order in which the price indexer processes the types, lowest first. Default: `0`. |
| `sortOrder` | no | Position in the **Add Product** button. Default: `0`. |

Child elements, all optional, in any order:

| Element | Description |
|---------|-------------|
| `priceModel` | `instance`: price model class. Default: `Magento\Catalog\Model\Product\Type\Price`. |
| `indexerModel` | `instance`: price indexer class or virtual type for the type. Without one, products of the type use the default price indexer. |
| `stockIndexerModel` | `instance`: stock indexer class for the type. `Magento_Bundle`, `Magento_GroupedProduct` and `Magento_ConfigurableProduct` declare one. |
| `allowedSelectionTypes` | `type` elements with a `name`: the types that can be selections of the type. `Magento_Bundle` allows `simple` and `virtual`. |
| `customAttributes` | `attribute` elements with a `name` and a `value`: flags that other code reads, such as `refundable`, `is_real_product` and `is_product_set`. |

### composableTypes

Contains `type` elements, each with a required `name`: product types that can be children of composite products,
such as the products of a grouped product. Core lists `simple`, `virtual` and `downloadable`.

Everything on this page was run on Mage-OS 4.0.0 in developer mode. Mage-OS 4.1.0 and 4.2.0 don't change the code that
reads `product_types.xml`.

## Related pages

- [Add a custom product type](/docs/{{version}}/add-a-custom-product-type)
- [sales.xml](/docs/{{version}}/sales_xml)
- [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)
- [di.xml](/docs/{{version}}/di_xml)
- [Indexers](/docs/{{version}}/indexers)
