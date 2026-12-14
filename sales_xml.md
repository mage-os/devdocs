---
description: sales.xml reference for Mage-OS. Add total collectors to quotes, invoices and credit memos, and allow product types in Admin order creation.
keywords: Mage-OS, sales.xml, total collector, quote totals, AbstractTotal, invoice totals, credit memo totals, sort_order, available_product_type
---

# sales.xml

[TOC]

`etc/sales.xml` declares total collectors: the classes that compute the subtotal, shipping, tax, discount, grand total
and any other total of a quote, an invoice or a credit memo. It also lists the product types that can be added to an
order in the Admin. `Magento\Sales\Model\Config` reads the files; `Magento\Quote\Model\Quote\Address\Total\Collector`
and the invoice and credit memo configurations take the collectors of their section from it.

## Location and merging

- Path: `<module>/etc/sales.xml`. There are no area-specific variants.
- Files merge by section `name`, group `name`, item `name` and renderer `name`. A module can change the `sort_order`
  or the renderer of a core total by repeating its item `name`.
- The merged file is cached in the `config` cache. Run `bin/magento cache:clean config` after a change.
- Schema: `urn:magento:module:Magento_Sales:etc/sales.xsd`.

## Example

A fixed handling fee of 2.50 on every quote with items, and a custom product type that can be ordered in the Admin.
`etc/sales.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Sales:etc/sales.xsd">
    <section name="quote">
        <group name="totals">
            <item name="vendor_handling_fee" instance="Vendor\Module\Model\Total\HandlingFee" sort_order="500"/>
        </group>
    </section>
    <order>
        <available_product_type name="vendor_service"/>
    </order>
</config>
```

The collector extends `Magento\Quote\Model\Quote\Address\Total\AbstractTotal`. `collect()` runs once per address of
the quote; `fetch()` returns the line shown in the totals:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Total;

use Magento\Quote\Api\Data\ShippingAssignmentInterface;
use Magento\Quote\Model\Quote;
use Magento\Quote\Model\Quote\Address\Total;
use Magento\Quote\Model\Quote\Address\Total\AbstractTotal;

class HandlingFee extends AbstractTotal
{
    private const FEE = 2.50;

    public function __construct()
    {
        $this->setCode('vendor_handling_fee');
    }

    public function collect(Quote $quote, ShippingAssignmentInterface $shippingAssignment, Total $total): self
    {
        parent::collect($quote, $shippingAssignment, $total);

        if (count($shippingAssignment->getItems()) === 0) {
            return $this;
        }

        $baseFee = self::FEE;
        $fee = $quote->getStore()->getBaseCurrency()->convert($baseFee, $quote->getQuoteCurrencyCode());
        $total->setBaseTotalAmount($this->getCode(), $baseFee);
        $total->setTotalAmount($this->getCode(), $fee);

        return $this;
    }

    public function fetch(Quote $quote, Total $total): array
    {
        return [
            'code' => $this->getCode(),
            'title' => __('Handling Fee'),
            'value' => self::FEE,
        ];
    }
}
```

The collector skips the address without items, so the fee is added once. `setTotalAmount()` is enough for the grand
total: the `grand_total` collector (sort order 550) adds up all amounts that the collectors before it set. On the test
store, a quote with one product of 7.22 then had these totals, in this collector order:

```text
subtotal: 7.22
shipping: 0
tax: 0
vendor_handling_fee: 2.5
grand_total: 9.72
subtotal > tax_subtotal > weee > discount > shipping > tax_shipping > shipping_discount > tax > weee_tax > vendor_handling_fee > grand_total
```

The Luma cart showed **Order Total** $14.72 (7.22, 5.00 flat rate shipping and the fee), but no line for the fee. Luma
renders the cart and checkout totals with JavaScript components that layout XML declares; a new total needs its own
component in `checkout_cart_index.xml` and `checkout_index_index.xml` to get a line;
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-show-a-custom-total-in-the-summary)
adds it for this fee. To store the fee on the order, add columns to the quote and order tables and copy the value in an
observer on `sales_model_service_quote_submit_before`: a field added to the `sales_convert_quote_address` fieldset
doesn't reach the order, see [fieldset.xml](/docs/{{version}}/fieldset_xml#content-fieldsets-that-core-code-copies).

## Reference

### config

The root element. Contains `section` and `order` elements in any order.

### section

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | `quote`, `order_invoice` or `order_creditmemo`. |

Contains `group` elements. Core uses the group `totals` in every section.

### group

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | `totals`. |

Contains `item` elements.

### item

One total collector.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Total code, unique in the group. |
| `instance` | yes, after merging | Collector class. In `quote`, it extends `Magento\Quote\Model\Quote\Address\Total\AbstractTotal`; in `order_invoice` and `order_creditmemo`, `Magento\Sales\Model\Order\Invoice\Total\AbstractTotal` and `Magento\Sales\Model\Order\Creditmemo\Total\AbstractTotal`. |
| `sort_order` | no | Order in which the collectors run, lowest first. A total that the grand total must include needs a value below the `grand_total` of its section: 550 in `quote`, 350 in `order_invoice` and 400 in `order_creditmemo`. |

An `item` can contain `renderer` elements:

| Attribute (of `renderer`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Area: `adminhtml` for the totals of the Admin order creation page, `frontend` for `Magento\Checkout\Block\Cart\Totals`. |
| `instance` | yes | Block class that renders the total. |

### order

Contains `available_product_type` elements, each with a required `name`: a product type code that can be added to an
order in **Sales > Orders > Create New Order**. Core lists `simple`, `virtual`, `bundle`, `downloadable`, `grouped` and
`configurable`. On the test store, products of a custom type `vendor_service` (see
[product_types.xml](/docs/{{version}}/product_types_xml)) appeared in the product grid of the order creation page only
after the type was added here.

Everything on this page was run on Mage-OS 4.0.0 in developer mode with Luma. Mage-OS 4.1.0 changes files under
`Sales/*`, but not `sales.xml` or the collector framework. Mage-OS 4.2.0 changes neither.

## Related pages

- [product_types.xml](/docs/{{version}}/product_types_xml)
- [fieldset.xml](/docs/{{version}}/fieldset_xml)
- [pdf.xml](/docs/{{version}}/pdf_xml)
- [Layout XML](/docs/{{version}}/layout_xml)
