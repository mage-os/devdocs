---
description: pdf.xml reference for Mage-OS. Add or reorder totals in invoice and credit memo PDFs and render the items of a product type.
keywords: Mage-OS, pdf.xml, invoice PDF, credit memo PDF, shipment PDF, totals, source_field, display_zero, sort_order, item renderer
---

# pdf.xml

[TOC]

`etc/pdf.xml` configures the PDFs that the Admin prints for invoices, credit memos and shipments: which total lines
appear below the items, and which class draws the items of each product type. `Magento\Sales\Model\Order\Pdf\Config`
reads the files for `Magento\Sales\Model\Order\Pdf\AbstractPdf` and its subclasses.

## Location and merging

- Path: `<module>/etc/pdf.xml`. There are no area-specific variants.
- Files merge by page `type`, renderer `product_type` and total `name`. A module can change one setting of a core
  total, such as its `sort_order`, by repeating the total `name` with only that element.
- The merged file is cached in the `config` cache. Run `bin/magento cache:clean config` after a change.
- Schemas: each file is validated against `urn:magento:module:Magento_Sales:etc/pdf_file.xsd`, in which every child of
  `total` is optional. The merged result must be valid against `urn:magento:module:Magento_Sales:etc/pdf.xsd`, which
  requires `title` and `source_field` for every total.

## Example

A module that shows the shipping tax in invoice PDFs, also when it's zero, and moves the discount below the shipping
line. `etc/pdf.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Sales:etc/pdf_file.xsd">
    <totals>
        <total name="vendor_shipping_tax">
            <title translate="true">Shipping Tax</title>
            <source_field>shipping_tax_amount</source_field>
            <display_zero>true</display_zero>
            <sort_order>450</sort_order>
        </total>
        <total name="discount">
            <sort_order>500</sort_order>
        </total>
    </totals>
</config>
```

The totals of an invoice PDF of the test store, extracted with `pdftotext -layout`. Before the change:

```text
           Subtotal:   $17.00
         Discount ():  -$1.70
Shipping & Handling:   $10.00
        Grand Total:   $25.30
```

After the change:

```text
           Subtotal:   $17.00
Shipping & Handling:   $10.00
       Shipping Tax:    $0.00
         Discount ():  -$1.70
        Grand Total:   $25.30
```

The core totals are ordered by `sort_order`: `subtotal` 100, `discount` 200, `tax` 300 (`Magento_Tax`), `shipping`
400, `adjustment_positive` 500, `adjustment_negative` 600 and `grand_total` 700. Totals are shared by invoices and
credit memos; a total whose field is missing or zero on a document isn't printed unless `display_zero` is `true`.

## Reference

### config

The root element. Contains an optional `renderers` element and an optional `totals` element.

### renderers

Contains `page` elements.

| Attribute (of `page`) | Required | Description |
|-----------|----------|-------------|
| `type` | yes | `invoice`, `creditmemo` or `shipment`. |

A `page` contains `renderer` elements. The text of a `renderer` is the class that draws one item, for example
`Magento\Sales\Model\Order\Pdf\Items\Invoice\DefaultInvoice`.

| Attribute (of `renderer`) | Required | Description |
|-----------|----------|-------------|
| `product_type` | yes | Product type code, or `default` for every type without its own renderer. `Magento_Bundle`, `Magento_Downloadable` and `Magento_GroupedProduct` declare their types. |

### totals

Contains `total` elements.

### total

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Total code, unique. |

Child elements, in any order:

| Element | Required after merging | Description |
|---------|------------------------|-------------|
| `title` | yes | Label of the line. `translate="true"` translates it. |
| `source_field` | yes | Field of the invoice or credit memo that holds the amount, such as `shipping_tax_amount`. Allowed characters: `[a-z0-9_]`. |
| `title_source_field` | no | Field whose value is added to the label in parentheses. The core discount uses `discount_description`. |
| `display_zero` | no | `true` prints the line also when the amount is zero. Default: `false`. |
| `sort_order` | no | Position, lowest first. |
| `model` | no | Total class, extending `Magento\Sales\Model\Order\Pdf\Total\DefaultTotal`. `Magento_Tax` and `Magento_Weee` use their own. |
| `amount_prefix` | no | Text put before the amount. |
| `font_size` | no | Accepted, but ignored by the invoice and credit memo PDFs: they set the font size of every total to 10. A total with `font_size` 20 was printed at the same size as the others. |

The default model formats every amount as a price in the order currency, so `source_field` must hold an amount.

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with invoice PDFs rendered by
`Magento\Sales\Model\Order\Pdf\Invoice` for an order of the test store. Mage-OS 4.1.0 changes files under `Sales/*`,
but not the PDF classes or `pdf.xml`. Mage-OS 4.2.0 changes neither.

## Related pages

- [sales.xml](/docs/{{version}}/sales_xml)
- [product_types.xml](/docs/{{version}}/product_types_xml)
- [fieldset.xml](/docs/{{version}}/fieldset_xml)
