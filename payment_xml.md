---
description: payment.xml reference for Mage-OS. Declare credit card types, payment method groups, and payment methods that work with multishipping checkout.
keywords: Mage-OS, payment.xml, payment method, credit card types, payment groups, allow_multiple_address, multishipping, Magento_Payment
---

# payment.xml

[TOC]

`etc/payment.xml` holds three lists for payment methods: credit card types, groups that methods can be sorted into, and
the methods that can be used in the multishipping checkout. The payment methods themselves are declared in
[config.xml](/docs/{{version}}/config_xml) under `payment/<method code>/`. `Magento\Payment\Model\Config` reads the
files. [Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-payment-method-renderers)
shows the checkout renderer for such a method.

## Location and merging

- Path: `<module>/etc/payment.xml`. There are no area-specific variants.
- Files merge by credit card type `id`, group `id` and method `name`.
- The merged file is cached in the `config` cache. Run `bin/magento cache:clean config` after a change.
- Schema: `urn:magento:module:Magento_Payment:etc/payment.xsd`, the one core files name. Each file is validated against
  `payment_file.xsd`, which makes `label` and `order` of a credit card type optional, so a module can change one of
  them for an existing type.

## Example

A module with an invoice payment method `vendor_invoice` and its own card type. `etc/payment.xml`:

```xml
<?xml version="1.0"?>
<payment xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Payment:etc/payment.xsd">
    <credit_cards>
        <type id="VND" order="140">
            <label>Vendor Card</label>
        </type>
    </credit_cards>
    <groups>
        <group id="vendor">
            <label>Vendor Payment Methods</label>
        </group>
    </groups>
    <methods>
        <method name="vendor_invoice">
            <allow_multiple_address>1</allow_multiple_address>
        </method>
    </methods>
</payment>
```

The method joins the group through `group` in its `config.xml` defaults (shortened to the relevant lines):

```xml
<payment>
    <vendor_invoice>
        <active>1</active>
        <title>Pay by Invoice</title>
        <group>vendor</group>
    </vendor_invoice>
</payment>
```

After `bin/magento cache:clean config`, on the test store:

```text
Offline Payment Methods: banktransfer, cashondelivery, checkmo, free, purchaseorder
Vendor Payment Methods: vendor_invoice
cc types: AE,VI,MC,DI,JCB,SM,DN,SO,MI,MD,HC,ELO,AU,VND,OT
multishipping vendor_invoice: true
```

The first two lines are the option groups of `Magento\Payment\Model\Config\Source\Allmethods`, the third is
`Magento\Payment\Model\Config::getCcTypes()`, sorted by `order`, and the last is the multishipping check
`Magento\Multishipping\Model\Payment\Method\Specification\Enabled`. Without the `method` entry, that check returned
`false`, and the method isn't offered in the multishipping checkout.

## Reference

### payment

The root element. Contains up to one each of `credit_cards`, `groups` and `methods`, in any order.

### credit_cards

Contains `type` elements: the card types that card payment methods can offer, for example in the **Credit Card Types**
setting of a method.

| Attribute (of `type`) | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Card type code, such as `VI` for Visa. Unique. |
| `order` | yes | Position in the list, lowest first. Core puts `OT` (Other) last with 1000. |

A `type` contains one `label` element with the name of the card.

### groups

Contains `group` elements. Lists of all payment methods show the methods of a group under its label, for example
the payment method filter of **Sales > Transactions**. `Magento_OfflinePayments` declares `offline`.

| Attribute (of `group`) | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Group code, used as the value of `payment/<method code>/group` in `config.xml`. |

A `group` contains one `label` element.

### methods

Contains `method` elements.

| Attribute (of `method`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Payment method code, as in `config.xml`. |

A `method` can contain `allow_multiple_address`: `1` offers the method in the checkout with multiple addresses
(`Magento_Multishipping`). Core sets it for the offline methods.

Everything on this page was run on Mage-OS 4.0.0 in developer mode. Mage-OS 4.1.0 and 4.2.0 don't change
`Magento_Payment`.

## Related pages

- [Add a payment provider](/docs/{{version}}/add-a-payment-provider)
- [config.xml](/docs/{{version}}/config_xml)
- [system.xml](/docs/{{version}}/system_xml)
- [sales.xml](/docs/{{version}}/sales_xml)
- [Add a vault-enabled payment method](/docs/{{version}}/add-a-vault-enabled-payment-method)
