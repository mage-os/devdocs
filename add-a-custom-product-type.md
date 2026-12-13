---
description: Build a service product type for Mage-OS. Register the model, enable price attributes, index stock and prices and verify a virtual cart.
keywords: Mage-OS, custom product type, product_types.xml, sales.xml, apply_to, virtual product, product price index, stock, ProductRepositoryInterface
---

# Add a custom product type

[TOC]

Suppose you sell consultations. A consultation has a SKU, a price and a limited quantity, and needs no
shipping address. A **Virtual Product** already handles those requirements. If you only need a duration or
the name of a consultant, [add an attribute](/docs/{{version}}/create-attributes-with-data-patches).

Use a separate type when the store needs its own behavior, for example to check the selected appointment
when adding a consultation to the cart. This tutorial builds the starting point, a **Service** type with
the code `vendor_service`. It uses virtual product behavior and doesn't implement a booking calendar.

## Install the example

Copy the [example package](https://github.com/mage-os/devdocs/tree/main/examples/service-product)
to `extensions/service-product` under the root of a development store. The paths below are relative to
the module root. Run the following commands from the **store** root.

```bash
composer config repositories.service-product '{"type":"path","url":"extensions/service-product","options":{"symlink":true}}'
composer require 'vendor/module-service-product:@dev'
bin/magento module:enable Vendor_ServiceProduct
bin/magento setup:upgrade
bin/magento cache:flush
```

The path repository links the package into `vendor/`. Edit the source in `extensions/service-product`.
The data patch changes the product attributes shared by all websites. Use a disposable store or take a
database backup before installing it.

## Register the type

`etc/product_types.xml` connects the type code to its model and price indexer. Keep the name stable.
Mage-OS saves it in `catalog_product_entity.type_id` and copies it to quote and order items.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Catalog:etc/product_types.xsd">
    <type name="vendor_service" label="Service" modelInstance="Vendor\ServiceProduct\Model\Product\Type\Service"
          isQty="true" canUseQtyDecimals="false" indexPriority="25" sortOrder="45">
        <indexerModel instance="Vendor\ServiceProduct\Model\ResourceModel\Product\Indexer\Price\ServicePrice"/>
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

`isQty` lets Inventory manage the stock by quantity. `sortOrder` puts Service after Virtual Product in the
Admin. `composableTypes` makes the type available to composite products that allow it. See
[product_types.xml](/docs/{{version}}/product_types_xml) for the other flags.

The complete type model in `Model/Product/Type/Service.php` inherits `isVirtual()` and `hasWeight()`.

```php
<?php

declare(strict_types=1);

namespace Vendor\ServiceProduct\Model\Product\Type;

use Magento\Catalog\Model\Product\Type\Virtual;

class Service extends Virtual
{
    public const TYPE_CODE = 'vendor_service';
}
```

The product's type selects the model. Code that only needs the stored value can call
`ProductInterface::getTypeId()`. To look up the declaration, inject
[ProductTypes\ConfigInterface](https://github.com/mage-os/mageos-magento2/blob/4.1.0/app/code/Magento/Catalog/Model/ProductTypes/ConfigInterface.php)
and call `getType('vendor_service')`. A loaded `Magento\Catalog\Model\Product` resolves the model through
`getTypeInstance()`. The base class
[AbstractType](https://github.com/mage-os/mageos-magento2/blob/4.1.0/app/code/Magento/Catalog/Model/Product/Type/AbstractType.php)
implements the cart preparation and option handling shared by product types.

## Save and index the price

Adding a type to XML doesn't add it to an attribute's **Apply To** list. If `price` excludes the type,
the repository can save a product whose price disappears on reload. Reindexing then indexes zero.

`Setup/Patch/Data/EnableServiceAttributes.php` updates the regular, special and tier prices, the special
price dates, cost and tax class. This is the loop in the patch. An empty list means the attribute already
applies to all types. Keep it empty and preserve any types other modules added.

```php
foreach (self::ATTRIBUTES as $code) {
    $applyTo = (string) $setup->getAttribute(Product::ENTITY, $code, 'apply_to');
    if ($applyTo === '') {
        continue;
    }

    $types = explode(',', $applyTo);
    if (!in_array(Service::TYPE_CODE, $types, true)) {
        $types[] = Service::TYPE_CODE;
        $setup->updateAttribute(Product::ENTITY, $code, 'apply_to', implode(',', $types));
    }
}
```

`etc/di.xml` declares `ServicePrice` as a virtual type of
`Magento\Catalog\Model\ResourceModel\Product\Indexer\Price\SimpleProductPrice`. Its `productType` argument
is `vendor_service`. This gives the price indexer the right rows to process. There is no PHP file named
`ServicePrice.php`. See the [price indexer example](/docs/{{version}}/product_types_xml#content-example).

## Verify a consultation

1. Under **Catalog > Products**, open the arrow next to **Add Product** and select **Service**.
2. Enter `30 minute consultation`, SKU `CONSULT-30`, price `49.00`, tax class **None** and quantity `10`.
   Use the default stock, an enabled product, **In Stock** and **Catalog, Search** visibility. Assign the
   store's website and save. Reopen the product and check the price.
3. Rebuild the indexes if the store updates them on schedule and you don't want to wait for cron.

   ```bash
   bin/magento indexer:reindex catalog_product_price cataloginventory_stock inventory catalogsearch_fulltext
   ```

4. Open the product URL on the storefront. Add one unit to an empty cart. With no discounts, the subtotal
   and total should both be 49.00. A cart containing only this type skips the shipping address step.

On Mage-OS 4.1.0 the product saved through `ProductRepositoryInterface` had a salable quantity of 10.
Luma displayed **In Stock** and the cart total was $49.00. Adding the same SKU to a fresh REST guest cart
returned `product_type` of `vendor_service` and `price` of `49`.

## Adapt the type

| Requirement | Where to change it |
|---|---|
| Show stock status in Luma | The package's `view/frontend/layout/catalog_product_view_type_vendor_service.xml` includes the virtual product layout handle. Add type-specific blocks here. |
| Select the product in Admin order creation | Declare `available_product_type` in [sales.xml](/docs/{{version}}/sales_xml#content-order). The package includes this file. |
| Add a service-only attribute | Set `apply_to` to `vendor_service` when creating the attribute. [catalog_attributes.xml](/docs/{{version}}/catalog_attributes_xml) controls which attributes certain collections load. |
| Require a selection | Start with required customizable options. For extra validation, inspect `prepareForCartAdvanced()` and `_prepareProduct()` in `AbstractType`. Preserve the parent result and test missing options and repeated adds. |
| Ship a physical item | Start from the simple product model, include the weight attribute and test a cart that requires shipping. |
| Expose the type over GraphQL | Define the schema type and register how the product interface resolves it. Test `products` and the cart separately. XML registration alone doesn't supply a GraphQL type. |

Before removing the module, migrate or retire its products, check existing carts and historical orders and
plan a data patch to remove the type code from the attribute lists. Removing the package alone leaves the
stored type IDs behind.

## Related pages

- [Create and package an extension](/docs/{{version}}/create-and-package-an-extension)
- [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)
- [Indexers](/docs/{{version}}/indexers)
- [REST APIs](/docs/{{version}}/rest-apis)
