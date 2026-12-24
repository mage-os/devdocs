---
description: Build a Mage-OS shipping carrier with two methods, prices from weight, country and free shipping, an error result, tracking links and a unit test.
keywords: Mage-OS shipping carrier, custom shipping method, AbstractCarrier, CarrierInterface, collectRates, RateRequest, method code, carriers configuration, free shipping cart price rule, handling fee, showmethod, specificcountry, estimate-shipping-methods, getTrackingInfo, Luma checkout, Hyvä Checkout
---

# Add a custom shipping carrier

[TOC]

A shipping carrier is a class that receives a rate request for the cart and returns the shipping methods the customer
can choose, each with a price. This page builds a module `Vendor_ShippingCarrier` with the carrier **Vendor Parcel**.
It has two methods, Standard and Express, and calculates their prices from the package weight. Standard is free from
a subtotal or with a cart price rule, Express is only offered inside the store's own country, a package that is too
heavy gets an error, and tracking numbers link to the carrier's website.

The original carrier example ran on Mage-OS 4.0.0 in developer mode with Luma. Mage-OS 4.1.0 doesn't change the
shipping, quote and cart price rule code it uses. Mage-OS 4.2.0 fixes the free shipping option in REST and the
quantity check in multishipping. See
[Free shipping from a cart price rule](#content-free-shipping-from-a-cart-price-rule).

```text
app/code/Vendor/ShippingCarrier/
├── Model/
│   └── Carrier/
│       └── Parcel.php
├── Test/
│   └── Unit/
│       └── Model/
│           └── Carrier/
│               └── ParcelTest.php
├── etc/
│   ├── adminhtml/
│   │   └── system.xml
│   ├── config.xml
│   └── module.xml
├── composer.json
└── registration.php
```

## Module files

[Module development](/docs/{{version}}/module-development) explains these files. `registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_ShippingCarrier', __DIR__);
```

`composer.json` requires the packages whose classes and configuration the carrier uses:

```json
{
    "name": "vendor/module-shipping-carrier",
    "description": "Vendor Parcel shipping carrier with a standard and an express method",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "magento/framework": "^103.0",
        "magento/module-config": "^101.2",
        "magento/module-directory": "^100.4",
        "magento/module-quote": "^101.2",
        "magento/module-shipping": "^100.4",
        "magento/module-store": "^101.1"
    },
    "autoload": {
        "files": [
            "registration.php"
        ],
        "psr-4": {
            "Vendor\\ShippingCarrier\\": ""
        }
    }
}
```

`etc/module.xml` lists `Magento_Shipping` in `<sequence>`, because the module adds a group to the `carriers`
configuration section that `Magento_Shipping` declares:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_ShippingCarrier">
        <sequence>
            <module name="Magento_Shipping"/>
        </sequence>
    </module>
</config>
```

## Carrier configuration

### Defaults in config.xml

Each carrier keeps its settings under `carriers/<carrier code>/`. This configuration is also how Mage-OS finds the
carrier: for every rate request, it goes through the entries under `carriers`, skips those whose `active` flag isn't set
for the store, and creates the class named in `model`. [config.xml](/docs/{{version}}/config_xml) describes the file.
`etc/config.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <carriers>
            <vendorparcel>
                <active>0</active>
                <model>Vendor\ShippingCarrier\Model\Carrier\Parcel</model>
                <title>Vendor Parcel</title>
                <standard_name>Standard</standard_name>
                <standard_price>4.90</standard_price>
                <express_name>Express</express_name>
                <express_price>12.90</express_price>
                <price_per_weight>0.50</price_per_weight>
                <max_weight>30</max_weight>
                <free_shipping_subtotal>100</free_shipping_subtotal>
                <handling_type>F</handling_type>
                <sallowspecific>0</sallowspecific>
                <showmethod>0</showmethod>
                <specificerrmsg>Vendor Parcel can't deliver this order.</specificerrmsg>
                <tracking_url>https://tracking.example.com/?number={number}</tracking_url>
                <sort_order>20</sort_order>
            </vendorparcel>
        </carriers>
    </default>
</config>
```

- The carrier code, here `vendorparcel`, must be unique and must not contain an underscore; see
  [Method codes](#content-method-codes).
- `active` is `0`, so installing the module doesn't change the checkout. Turn the carrier on after you've configured
  it.
- Some fields have a fixed meaning, because `AbstractCarrier` and the core read them. Name the other fields as you
  like and read them with `getConfigData()`.

| Field | Meaning |
|-------|---------|
| `active` | Mage-OS asks the carrier for rates only when it's set |
| `model` | The carrier class |
| `title` | The carrier name; the checkout shows it next to each method |
| `sallowspecific`, `specificcountry` | `sallowspecific` `1` limits the carrier to the destination countries in `specificcountry`, a comma-separated list |
| `showmethod` | `1` shows an error instead of hiding the carrier when it can't ship |
| `specificerrmsg` | The error text for a country outside the list |
| `handling_type`, `handling_fee` | A handling fee, fixed (`F`) or in percent (`P`), that `getFinalPriceWithHandlingFee()` adds |
| `sort_order` | The position of the carrier among the carriers in the checkout and the API |

### Admin fields in system.xml

`etc/adminhtml/system.xml` adds the group **Vendor Parcel** to **Stores > Configuration > Sales > Delivery Methods**.
Like the core carriers, it sets the on/off switch and the prices per website and the names and messages per store
view:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="carriers">
            <group id="vendorparcel" translate="label" sortOrder="20"
                   showInDefault="1" showInWebsite="1" showInStore="1">
                <label>Vendor Parcel</label>
                <field id="active" translate="label" type="select" sortOrder="10"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Enabled</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
                <field id="title" translate="label" type="text" sortOrder="20"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Title</label>
                </field>
                <field id="standard_name" translate="label" type="text" sortOrder="30"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Standard Method Name</label>
                </field>
                <field id="standard_price" translate="label" type="text" sortOrder="40"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Standard Base Price</label>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
                <field id="express_name" translate="label" type="text" sortOrder="50"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Express Method Name</label>
                </field>
                <field id="express_price" translate="label" type="text" sortOrder="60"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Express Base Price</label>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
                <field id="price_per_weight" translate="label comment" type="text" sortOrder="70"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Price per Weight Unit</label>
                    <comment>Added to both methods for each unit of the package weight.</comment>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
                <field id="max_weight" translate="label" type="text" sortOrder="80"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Maximum Package Weight</label>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
                <field id="free_shipping_subtotal" translate="label comment" type="text" sortOrder="90"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Free Standard Shipping from Subtotal</label>
                    <comment>Leave empty to turn it off.</comment>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
                <field id="handling_type" translate="label" type="select" sortOrder="100"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Calculate Handling Fee</label>
                    <source_model>Magento\Shipping\Model\Source\HandlingType</source_model>
                </field>
                <field id="handling_fee" translate="label" type="text" sortOrder="110"
                       showInDefault="1" showInWebsite="1">
                    <label>Handling Fee</label>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
                <field id="sallowspecific" translate="label" type="select" sortOrder="120"
                       showInDefault="1" showInWebsite="1" canRestore="1">
                    <label>Ship to Applicable Countries</label>
                    <frontend_class>shipping-applicable-country</frontend_class>
                    <source_model>Magento\Shipping\Model\Config\Source\Allspecificcountries</source_model>
                </field>
                <field id="specificcountry" translate="label" type="multiselect" sortOrder="130"
                       showInDefault="1" showInWebsite="1">
                    <label>Ship to Specific Countries</label>
                    <source_model>Magento\Directory\Model\Config\Source\Country</source_model>
                    <can_be_empty>1</can_be_empty>
                </field>
                <field id="showmethod" translate="label" type="select" sortOrder="140"
                       showInDefault="1" showInWebsite="1">
                    <label>Show Method if Not Applicable</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                    <frontend_class>shipping-skip-hide</frontend_class>
                </field>
                <field id="specificerrmsg" translate="label" type="textarea" sortOrder="150"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Displayed Error Message</label>
                </field>
                <field id="tracking_url" translate="label comment" type="text" sortOrder="160"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Tracking URL</label>
                    <comment>{number} is replaced with the tracking number.</comment>
                </field>
                <field id="sort_order" translate="label" type="text" sortOrder="170"
                       showInDefault="1" showInWebsite="1">
                    <label>Sort Order</label>
                    <validate>validate-number validate-zero-or-greater</validate>
                </field>
            </group>
        </section>
    </system>
</config>
```

[system.xml](/docs/{{version}}/system_xml) covers field types, source models and scopes.

## The carrier class

`Model/Carrier/Parcel.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ShippingCarrier\Model\Carrier;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Quote\Model\Quote\Address\RateRequest;
use Magento\Quote\Model\Quote\Address\RateResult\ErrorFactory;
use Magento\Quote\Model\Quote\Address\RateResult\Method;
use Magento\Quote\Model\Quote\Address\RateResult\MethodFactory;
use Magento\Shipping\Model\Carrier\AbstractCarrier;
use Magento\Shipping\Model\Carrier\CarrierInterface;
use Magento\Shipping\Model\Rate\Result;
use Magento\Shipping\Model\Rate\ResultFactory;
use Magento\Shipping\Model\Tracking\Result\Status;
use Magento\Shipping\Model\Tracking\Result\StatusFactory;
use Psr\Log\LoggerInterface;

class Parcel extends AbstractCarrier implements CarrierInterface
{
    private const METHOD_STANDARD = 'standard';
    private const METHOD_EXPRESS = 'express';

    /**
     * @var string
     */
    protected $_code = 'vendorparcel';

    public function __construct(
        ScopeConfigInterface $scopeConfig,
        ErrorFactory $rateErrorFactory,
        LoggerInterface $logger,
        private readonly ResultFactory $rateResultFactory,
        private readonly MethodFactory $rateMethodFactory,
        private readonly StatusFactory $trackStatusFactory,
        array $data = []
    ) {
        parent::__construct($scopeConfig, $rateErrorFactory, $logger, $data);
    }

    public function collectRates(RateRequest $request): Result|false
    {
        if (!$this->getConfigFlag('active')) {
            return false;
        }

        $result = $this->rateResultFactory->create();
        $weight = (float)$request->getPackageWeight();
        $maxWeight = (float)$this->getConfigData('max_weight');

        if ($maxWeight > 0 && $weight > $maxWeight) {
            $error = $this->_rateErrorFactory->create();
            $error->setCarrier($this->_code);
            $error->setCarrierTitle($this->getConfigData('title'));
            $error->setErrorMessage($this->getConfigData('specificerrmsg'));
            $result->append($error);

            return $result;
        }

        $weightPrice = $weight * (float)$this->getConfigData('price_per_weight');

        $standardCost = (float)$this->getConfigData('standard_price') + $weightPrice;
        $standardPrice = $this->isFreeShipping($request)
            ? 0.0
            : (float)$this->getFinalPriceWithHandlingFee($standardCost);
        $result->append($this->createMethod(self::METHOD_STANDARD, $standardCost, $standardPrice));

        if ($request->getDestCountryId() === $request->getCountryId()) {
            $expressCost = (float)$this->getConfigData('express_price') + $weightPrice;
            $expressPrice = (float)$this->getFinalPriceWithHandlingFee($expressCost);
            $result->append($this->createMethod(self::METHOD_EXPRESS, $expressCost, $expressPrice));
        }

        return $result;
    }

    /**
     * Method codes and names, for example for the Shipping Method condition of cart price rules.
     *
     * @return array<string, string>
     */
    public function getAllowedMethods(): array
    {
        return [
            self::METHOD_STANDARD => (string)$this->getConfigData('standard_name'),
            self::METHOD_EXPRESS => (string)$this->getConfigData('express_name'),
        ];
    }

    public function isTrackingAvailable(): bool
    {
        return true;
    }

    public function getTrackingInfo(string $trackingNumber): Status
    {
        $status = $this->trackStatusFactory->create();
        $status->setCarrier($this->_code);
        $status->setCarrierTitle($this->getConfigData('title'));
        $status->setTracking($trackingNumber);
        $status->setUrl(str_replace(
            '{number}',
            rawurlencode($trackingNumber),
            (string)$this->getConfigData('tracking_url')
        ));

        return $status;
    }

    private function isFreeShipping(RateRequest $request): bool
    {
        if ($request->getFreeShipping()) {
            return true;
        }

        $minimumSubtotal = (float)$this->getConfigData('free_shipping_subtotal');

        return $minimumSubtotal > 0 && (float)$request->getPackageValueWithDiscount() >= $minimumSubtotal;
    }

    private function createMethod(string $methodCode, float $cost, float $price): Method
    {
        $method = $this->rateMethodFactory->create();
        $method->setCarrier($this->_code);
        $method->setCarrierTitle($this->getConfigData('title'));
        $method->setMethod($methodCode);
        $method->setMethodTitle($this->getConfigData($methodCode . '_name'));
        $method->setCost($cost);
        $method->setPrice($price);

        return $method;
    }
}
```

A carrier extends `Magento\Shipping\Model\Carrier\AbstractCarrier` and implements
`Magento\Shipping\Model\Carrier\CarrierInterface`:

- `$_code` is the carrier code. `getConfigData('title')` and `getConfigFlag('active')` read
  `carriers/vendorparcel/title` and `carriers/vendorparcel/active` for the store of the request.
- `collectRates()` returns a `Result` with one `Method` per shipping method, or `false` when the carrier has nothing to
  offer and nothing to say.
- `getAllowedMethods()` returns all method codes and names, also those that a request doesn't get. The Admin builds
  the **Shipping Method** condition of cart price rules from it, with the options `[vendorparcel] Standard` and
  `[vendorparcel] Express`.
- `isTrackingAvailable()` and `getTrackingInfo()` are described in [Tracking and labels](#content-tracking-and-labels).

`setPrice()` sets what the customer pays. `setCost()` sets what the shipment costs the merchant; the cart doesn't
store it.

### Method codes

Mage-OS joins the carrier code and the method code with an underscore into the shipping method code:
`vendorparcel_standard` and `vendorparcel_express`. You find it

- in the `code` of the cart's shipping rates and in the `shipping_method` column of `sales_order`,
- as the value of the **Shipping Method** condition of cart price rules,
- in the REST API as two separate fields: `carrier_code` and `method_code` in the rates, `shipping_carrier_code` and
  `shipping_method_code` when you set the method on a cart.

`Magento\Sales\Model\Order::getShippingMethod(true)` splits the code at the first underscore. A carrier code with an
underscore is therefore split in the wrong place; method codes may contain underscores.

### What the rate request contains

`Magento\Quote\Model\Quote\Address::requestShippingRates()` builds the `RateRequest` from the shipping address and the
cart:

| Method | Value |
|--------|-------|
| `getDestCountryId()`, `getDestRegionId()`, `getDestRegionCode()`, `getDestPostcode()`, `getDestCity()`, `getDestStreet()` | The shipping address |
| `getCountryId()`, `getRegionId()`, `getPostcode()`, `getCity()` | The shipping origin from **Stores > Configuration > Sales > Shipping Settings > Origin** |
| `getPackageWeight()` | The weight of the items that ship, in the store's weight unit (`general/locale/weight_unit`, `lbs` by default) |
| `getPackageValue()` | The subtotal in the base currency, including tax when catalog prices include tax |
| `getPackageValueWithDiscount()` | The subtotal after cart price rule discounts |
| `getPackageQty()` | The number of items |
| `getFreeShipping()` | `1` when a cart price rule grants free shipping for the shipment |
| `getFreeMethodWeight()` | The weight of the items that don't ship free |
| `getAllItems()` | The cart items, for rules by product and for free shipping per item (`$item->getFreeShipping()`) |
| `getStoreId()`, `getWebsiteId()` | The store view and the website |

Vendor Parcel uses the request like this:

- **Weight.** Both methods cost their base price plus the package weight times **Price per Weight Unit**. Above
  **Maximum Package Weight**, the carrier returns an error.
- **Destination.** Express is only offered when the destination country is the origin country.
- **Value.** Standard is free when the subtotal after discounts reaches **Free Standard Shipping from Subtotal**.
- **Free shipping.** Standard is free when the request has free shipping from a cart price rule.
- **Handling fee.** `getFinalPriceWithHandlingFee()` adds the configured fee to each price that isn't free.

Mage-OS sorts the methods of a carrier by price. `sort_order` only orders the carriers.

### Countries and errors

Mage-OS checks the destination country before it calls `collectRates()`. When **Ship to Applicable Countries** is set to
**Specific Countries** and the country isn't in the list, `AbstractCarrier::checkAvailableShipCountries()` stops the
carrier. With **Show Method if Not Applicable** set to **No**, the carrier is hidden. With **Yes**, it's listed with
**Displayed Error Message**. Override `processAdditionalValidation()` for other checks that run before
`collectRates()`; it returns `$this` to continue and `false` to hide the carrier.

Inside `collectRates()`, append an `Error` to the result, as `Parcel` does for heavy packages. When a result contains
an error and **Show Method if Not Applicable** is **No**, Mage-OS drops the whole result, so one setting controls all
errors of the carrier. If `collectRates()` returns the `Error` object itself instead of a result, Mage-OS always shows
it.

A carrier that calls an API must catch its exceptions: an exception from `collectRates()` stops the rate collection
for all carriers, and the estimate request fails with HTTP 500. Log the exception with `$this->_logger` (see
[Logging](/docs/{{version}}/logging)) and return an error result.

Two details matter if the carrier sends its requests with `Magento\Framework\HTTP\AsyncClientInterface`, as the core
UPS, DHL and USPS carriers do:

- **Exceptions.** `get()` on the response throws `Magento\Framework\HTTP\AsyncClient\HttpException` when the request
  fails, but in Mage-OS 4.0.0 to 4.2.0 not when the connection fails, for example after a timeout, a refused connection
  or a DNS error. These versions throw Guzzle's `ConnectException` instead, so catch `\RuntimeException`, the parent of
  both. [#601](https://github.com/mage-os/mageos-magento2/pull/601) wraps connection errors in `HttpException` too. It's
  on `main` and unreleased.
- **Timeouts.** The client has no timeout by default, so a carrier API that doesn't answer blocks the whole estimate
  request ([#639](https://github.com/mage-os/mageos-magento2/issues/639)).

The core carriers only catch `HttpException`. In Mage-OS 4.0.0 to 4.2.0, checkout therefore offers no shipping method at
all while the API of an enabled UPS, DHL or USPS carrier is unreachable. Disable the carrier until its API is back.

### Free shipping from a cart price rule

A cart price rule grants free shipping with **Marketing > Cart Price Rules > Actions > Free Shipping**:

- **For shipment with matching items:** as soon as one item matches the rule, `$request->getFreeShipping()` returns
  `1`.
- **For matching items only:** the matching items get free shipping (`$item->getFreeShipping()`), and
  `getFreeMethodWeight()` is the weight of the other items. When all items match, `getFreeShipping()` returns `1`.

The rule only sets these values; each carrier decides what they mean. With a **For shipment with matching items**
rule, Vendor Parcel makes Standard free and keeps the Express price. The core Flat Rate carrier keeps its price: in
Mage-OS 4.0.0 to 4.2.0 it only counts items with free shipping
([magento/magento2#41431](https://github.com/magento/magento2/issues/41431)), so it's free only with **For matching
items only**.

> **Note**
> Mage-OS 4.0.0 and 4.1.0 save the free shipping constants `MATCHING_ITEMS_ONLY` and `FREE_WITH_MATCHING_ITEMS` sent to
> `POST /V1/salesRules` as `0`, so the rule grants no free shipping
> ([mageos-magento2#499](https://github.com/mage-os/mageos-magento2/issues/499)). On these releases, send
> `"simple_free_shipping": "1"` for matching items only or `"2"` for the shipment with matching items.

### Test the rule with multiple shipping addresses

Suppose a **Products subselection** condition grants free shipping when the **total quantity** of matching items
**is one of** `1, 2, 3`. In a multishipping checkout, send two units of SKU A and two of SKU B to the first address
and one unit of SKU A to the second. Both SKUs qualify.

| Address | Matching quantities | Rule grants free shipping |
|---------|---------------------|---------------------------|
| First | 2 + 2 = 4 | No |
| Second | 1 | Yes |

From Mage-OS 4.2.0 the condition compares the sum once per address. Earlier versions could match the first two
units before adding the other two. Repeat the test with a configurable product or a bundle. A child row should
never add a second copy of the parent's quantity.

## Enable the carrier

```bash
bin/magento module:enable Vendor_ShippingCarrier
bin/magento setup:upgrade
bin/magento config:set carriers/vendorparcel/active 1
```

`config:set` turns the carrier on in the default scope. To turn it on for one website only, add
`--scope=websites --scope-code=base`. Configure the prices and countries in the Admin or with more `config:set` calls,
for example `bin/magento config:set carriers/vendorparcel/handling_fee 2`.

## Check the rates with the REST API

The estimate endpoints run the same rate collection as the checkout. The Luma checkout calls
`/V1/guest-carts/:cartId/estimate-shipping-methods` for guests and `/V1/carts/mine/estimate-shipping-methods` for
customers. A guest cart needs no token:

```bash
BASE=https://example.com/rest/default/V1
CART=$(curl -s -X POST "$BASE/guest-carts" | tr -d '"')
curl -s -X POST "$BASE/guest-carts/$CART/items" -H 'Content-Type: application/json' \
  -d '{"cartItem": {"sku": "product_dynamic_1", "qty": 2}}'
curl -s -X POST "$BASE/guest-carts/$CART/estimate-shipping-methods" -H 'Content-Type: application/json' \
  -d '{"address": {"country_id": "US", "postcode": "90210"}}'
```

The product weighs 1 lb, so the package weighs 2 lbs. The estimate returns the core Flat Rate carrier and both Vendor
Parcel methods (formatted here):

```json
[
    {
        "carrier_code": "flatrate",
        "method_code": "flatrate",
        "carrier_title": "Flat Rate",
        "method_title": "Fixed",
        "amount": 10,
        "base_amount": 10,
        "available": true,
        "error_message": "",
        "price_excl_tax": 10,
        "price_incl_tax": 10
    },
    {
        "carrier_code": "vendorparcel",
        "method_code": "standard",
        "carrier_title": "Vendor Parcel",
        "method_title": "Standard",
        "amount": 5.9,
        "base_amount": 5.9,
        "available": true,
        "error_message": "",
        "price_excl_tax": 5.9,
        "price_incl_tax": 5.9
    },
    {
        "carrier_code": "vendorparcel",
        "method_code": "express",
        "carrier_title": "Vendor Parcel",
        "method_title": "Express",
        "amount": 13.9,
        "base_amount": 13.9,
        "available": true,
        "error_message": "",
        "price_excl_tax": 13.9,
        "price_incl_tax": 13.9
    }
]
```

Standard costs 4.90 + 2 × 0.50 and Express 12.90 + 2 × 0.50. The same request with other carts, addresses and
settings returned:

| Cart, address and settings | Standard | Express |
|----------------------------|----------|---------|
| 2 lbs to the US (the request above) | 5.90 | 13.90 |
| 2 lbs to Germany; the origin is the US | 5.90 | not offered |
| 2 lbs to the US, handling fee 2, fixed | 7.90 | 15.90 |
| 2 lbs to the US, handling fee 10, percent | 6.49 | 15.29 |
| 2 lbs to the US, with the coupon of a **For shipment with matching items** rule | 0.00 | 13.90 |
| 16 lbs to the US, subtotal 115.52, after a 10 % cart price rule discount 103.97 | 0.00 | 20.90 |
| 31 lbs to the US | error entry | error entry |
| 2 lbs to France, specific countries US, DE and AT | error entry | error entry |

In the last two rows, the carrier returns no methods. With **Show Method if Not Applicable** set to **Yes**, the
estimate lists one error entry for the carrier; with **No**, the carrier is missing:

```json
{
    "carrier_code": "vendorparcel",
    "method_code": null,
    "carrier_title": "Vendor Parcel",
    "amount": 0,
    "base_amount": null,
    "available": false,
    "error_message": "Vendor Parcel can't deliver this order.",
    "price_excl_tax": 0,
    "price_incl_tax": 0
}
```

To place an order with the method, set the address and the method codes on the cart, then pay. With the cart from
above:

```bash
ADDRESS='{"firstname": "Jane", "lastname": "Doe", "street": ["1 Main St"], "city": "Beverly Hills", "region_id": 12,
  "postcode": "90210", "country_id": "US", "telephone": "5550100", "email": "jane.doe@example.com"}'
curl -s -X POST "$BASE/guest-carts/$CART/shipping-information" -H 'Content-Type: application/json' \
  -d "{\"addressInformation\": {\"shipping_address\": $ADDRESS, \"billing_address\": $ADDRESS,
       \"shipping_carrier_code\": \"vendorparcel\", \"shipping_method_code\": \"standard\"}}"
curl -s -X POST "$BASE/guest-carts/$CART/payment-information" -H 'Content-Type: application/json' \
  -d '{"email": "jane.doe@example.com", "paymentMethod": {"method": "checkmo"}}'
```

The second call returns the order ID. The order stores the method code:

```sql
SELECT increment_id, shipping_method, shipping_description, shipping_amount FROM sales_order ORDER BY entity_id DESC LIMIT 1;
```

```text
increment_id    shipping_method          shipping_description         shipping_amount
000000002       vendorparcel_standard    Vendor Parcel - Standard     5.9000
```

Through the REST API, `GET /V1/orders/:id` returns it as `extension_attributes.shipping_assignments[].shipping.method`.
[Web API overview](/docs/{{version}}/web-api-overview) explains the admin token that this call needs.

## Tracking and labels

Mage-OS calls two methods for tracking numbers:

- `isTrackingAvailable()`: when it returns `true`, the carrier is listed in the **Carrier** field where the Admin adds
  tracking numbers to a shipment. `AbstractCarrier` returns `false`.
- `getTrackingInfo($trackingNumber)`: the tracking page, which customers open from their order and the Admin from the
  shipment, calls it for each tracking number of the carrier. `Parcel` returns a `Status` with a URL built from
  **Tracking URL**, and the page shows the number, the carrier title and the link. A carrier that queries an API can
  set `track_summary` for a text, or `status`, `deliverydate` and `progressdetail` for the details, instead of `url`.

Shipments get tracking numbers in the Admin or with `POST /V1/order/:orderId/ship`, where the `carrier_code` of a track
is the carrier code. `ORDER_ID` is the ID that `payment-information` returned, and `TOKEN` an admin token:

```bash
curl -s -X POST "$BASE/order/$ORDER_ID/ship" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"tracks": [{"track_number": "VP123456789", "title": "Vendor Parcel", "carrier_code": "vendorparcel"}]}'
```

The response is the shipment ID as a JSON string, such as `"2"`. The tracking page then links the number to
`https://tracking.example.com/?number=VP123456789`.

Shipping labels are out of scope for this page. A carrier that creates labels returns `true` from
`isShippingLabelsAvailable()` and implements `requestToShipment()`, which requests the label from the carrier's API.
The core carriers with labels, such as UPS and USPS, extend `Magento\Shipping\Model\Carrier\AbstractCarrierOnline`,
which implements `requestToShipment()` on top of the abstract method `_doShipmentRequest()`.

## Unit test for collectRates()

The test creates the carrier with stubs for the configuration and the factories. The factories return real `Result`,
`Method` and `Error` objects, so the test checks the rates that `collectRates()` builds.
`Test/Unit/Model/Carrier/ParcelTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ShippingCarrier\Test\Unit\Model\Carrier;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Pricing\PriceCurrencyInterface;
use Magento\Quote\Model\Quote\Address\RateRequest;
use Magento\Quote\Model\Quote\Address\RateResult\Error;
use Magento\Quote\Model\Quote\Address\RateResult\ErrorFactory;
use Magento\Quote\Model\Quote\Address\RateResult\Method;
use Magento\Quote\Model\Quote\Address\RateResult\MethodFactory;
use Magento\Shipping\Model\Rate\Result;
use Magento\Shipping\Model\Rate\ResultFactory;
use Magento\Shipping\Model\Tracking\Result\StatusFactory;
use Magento\Store\Model\StoreManagerInterface;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Psr\Log\LoggerInterface;
use Vendor\ShippingCarrier\Model\Carrier\Parcel;

#[CoversClass(Parcel::class)]
class ParcelTest extends TestCase
{
    /**
     * @var array<string, string>
     */
    private array $config = [
        'active' => '1',
        'title' => 'Vendor Parcel',
        'standard_name' => 'Standard',
        'standard_price' => '4.90',
        'express_name' => 'Express',
        'express_price' => '12.90',
        'price_per_weight' => '0.50',
        'max_weight' => '30',
        'free_shipping_subtotal' => '100',
        'handling_type' => 'F',
        'specificerrmsg' => 'Too heavy for Vendor Parcel.',
    ];

    public function testPricesDependOnTheWeight(): void
    {
        $result = $this->collectRates(['package_weight' => 2, 'package_value_with_discount' => 40]);

        self::assertSame(['vendorparcel_standard' => 5.9, 'vendorparcel_express' => 13.9], $this->prices($result));
    }

    public function testExpressIsOnlyOfferedWithinTheOriginCountry(): void
    {
        $result = $this->collectRates(['dest_country_id' => 'DE', 'package_weight' => 2]);

        self::assertSame(['vendorparcel_standard' => 5.9], $this->prices($result));
    }

    public function testHandlingFeeIsAddedToThePrice(): void
    {
        $this->config['handling_fee'] = '2';
        $result = $this->collectRates(['package_weight' => 2, 'package_value_with_discount' => 40]);

        self::assertSame(['vendorparcel_standard' => 7.9, 'vendorparcel_express' => 15.9], $this->prices($result));
    }

    #[DataProvider('freeShippingProvider')]
    public function testStandardShippingIsFree(array $request): void
    {
        $result = $this->collectRates($request + ['package_weight' => 2]);

        self::assertSame(['vendorparcel_standard' => 0.0, 'vendorparcel_express' => 13.9], $this->prices($result));
    }

    public static function freeShippingProvider(): array
    {
        return [
            'cart price rule with free shipping' => [['free_shipping' => true, 'package_value_with_discount' => 20]],
            'subtotal reaches the minimum' => [['package_value_with_discount' => 100]],
        ];
    }

    public function testTooHeavyPackageReturnsAnError(): void
    {
        $result = $this->collectRates(['package_weight' => 31]);

        self::assertTrue($result->getError());
        $error = $result->getAllRates()[0];
        self::assertInstanceOf(Error::class, $error);
        self::assertSame('Too heavy for Vendor Parcel.', $error->getErrorMessage());
    }

    public function testInactiveCarrierReturnsNoResult(): void
    {
        $this->config['active'] = '0';

        self::assertFalse($this->createCarrier()->collectRates(new RateRequest()));
    }

    private function collectRates(array $request): Result
    {
        $result = $this->createCarrier()->collectRates(
            new RateRequest($request + ['country_id' => 'US', 'dest_country_id' => 'US'])
        );
        self::assertInstanceOf(Result::class, $result);

        return $result;
    }

    /**
     * @return array<string, float>
     */
    private function prices(Result $result): array
    {
        $prices = [];
        foreach ($result->getAllRates() as $rate) {
            self::assertInstanceOf(Method::class, $rate);
            $prices[$rate->getCarrier() . '_' . $rate->getMethod()] = $rate->getPrice();
        }

        return $prices;
    }

    private function createCarrier(): Parcel
    {
        $scopeConfig = $this->createStub(ScopeConfigInterface::class);
        $scopeConfig->method('getValue')->willReturnCallback(
            fn (string $path): ?string => $this->config[substr($path, strlen('carriers/vendorparcel/'))] ?? null
        );
        $scopeConfig->method('isSetFlag')->willReturnCallback(
            fn (string $path): bool => (bool)($this->config[substr($path, strlen('carriers/vendorparcel/'))] ?? false)
        );

        $priceCurrency = $this->createStub(PriceCurrencyInterface::class);
        $priceCurrency->method('round')->willReturnCallback(fn ($price): float => round((float)$price, 2));

        $resultFactory = $this->createStub(ResultFactory::class);
        $resultFactory->method('create')->willReturnCallback(
            fn (): Result => new Result($this->createStub(StoreManagerInterface::class))
        );
        $methodFactory = $this->createStub(MethodFactory::class);
        $methodFactory->method('create')->willReturnCallback(fn (): Method => new Method($priceCurrency));
        $errorFactory = $this->createStub(ErrorFactory::class);
        $errorFactory->method('create')->willReturnCallback(fn (): Error => new Error());

        return new Parcel(
            $scopeConfig,
            $errorFactory,
            $this->createStub(LoggerInterface::class),
            $resultFactory,
            $methodFactory,
            $this->createStub(StatusFactory::class)
        );
    }
}
```

- `Method::setPrice()` rounds through `PriceCurrencyInterface`, so the stub rounds to two decimals.
- The factories are generated classes. The unit test bootstrap generates them, as described in
  [Unit testing](/docs/{{version}}/unit-testing#content-factories-and-other-generated-classes).
- The country check runs in `Magento\Shipping\Model\Shipping`, not in `collectRates()`. Check it with the estimate
  endpoint or an [integration test](/docs/{{version}}/integration-testing).

Run the test from `dev/tests/unit`, as [Unit testing](/docs/{{version}}/unit-testing#content-run-unit-tests)
explains:

```bash
cd dev/tests/unit
../../../vendor/bin/phpunit --testdox ../../../app/code/Vendor/ShippingCarrier/Test/Unit
```

```text
PHPUnit 12.5.45 by Sebastian Bergmann and contributors.

Runtime:       PHP 8.4.27
Configuration: /var/www/html/dev/tests/unit/phpunit.xml.dist

.......                                                             7 / 7 (100%)

Time: 00:00.015, Memory: 22.00 MB

Parcel (Vendor\ShippingCarrier\Test\Unit\Model\Carrier\Parcel)
 ✔ Prices depend on the weight
 ✔ Express is only offered within the origin country
 ✔ Handling fee is added to the price
 ✔ Standard shipping is free with data set "cart price rule with free shipping"
 ✔ Standard shipping is free with data set "subtotal reaches the minimum"
 ✔ Too heavy package returns an error
 ✔ Inactive carrier returns no result

OK (7 tests, 24 assertions)
```

## Luma checkout and Hyvä

**Luma.** The shipping step of the checkout lists each method with its price, method name and carrier title, and shows
an error entry as a message under the carrier title. It gets the rates from the estimate endpoints, so the REST check
above shows what the checkout shows. A carrier that only returns rates needs no frontend code. A carrier that asks the
customer for more, such as a pickup point, needs its own KnockoutJS component in the checkout;
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-shipping-methods) shows where it
goes (`shippingAdditional`).

**Hyvä.** The Hyvä theme has no checkout of its own;
[Checkout options with Hyvä](/docs/{{version}}/choosing-a-frontend-stack#content-checkout-options-with-hyvä) lists
the options:

- The Luma checkout through the theme fallback is the Luma checkout described above.
- In Hyvä Checkout, according to Hyvä's
  [shipping integration documentation](https://docs.hyva.io/hyva-checkout/integration-development/shipping/shipping-integration-api.html),
  any active shipping method appears without extra code. A method that needs its own form registers a template as a
  child of the block `checkout.shipping.methods` in `view/frontend/layout/hyva_checkout_components.xml`, with the
  method code (`vendorparcel_standard`) as its alias and an optional Magewire component.
- The cart page of the Hyvä default theme (checked in version 1.5.5) estimates shipping with the same
  `estimate-shipping-methods` endpoints.

None of this was run with Hyvä: the test store uses Luma, and Hyvä Checkout is a commercial product. The Hyvä
Checkout notes come from Hyvä's documentation, the cart page note from the theme's source code.

## Related pages

- [Module development](/docs/{{version}}/module-development)
- [system.xml](/docs/{{version}}/system_xml)
- [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views)
- [Web API overview](/docs/{{version}}/web-api-overview)
- [Unit testing](/docs/{{version}}/unit-testing)
- [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack)

## Frequently asked questions

### Why doesn't my shipping carrier appear in the checkout?

Call the estimate endpoint for the cart and set **Show Method if Not Applicable** to **Yes**, so errors appear instead
of nothing. Then check that `carriers/<code>/active` is `1` for the website, that `model` names your class, that the
destination country is allowed, and that `collectRates()` returns a `Result` with at least one method. A result that
contains an error is dropped completely while **Show Method if Not Applicable** is **No**.

### Can a carrier code contain an underscore?

No. Mage-OS stores the shipping method as `<carrier code>_<method code>` and splits it at the first underscore, for
example in `Order::getShippingMethod(true)`. Use letters and digits for the carrier code; the method code may contain
underscores.

### Does a cart price rule with free shipping make my carrier free?

Only if your carrier handles it. The rule sets `getFreeShipping()` on the rate request, or on the items for **For
matching items only**, and each carrier decides which of its methods become free. In the test above, the same rule
made Vendor Parcel Standard free while the core Flat Rate carrier kept its price, which is an open upstream bug
([magento/magento2#41431](https://github.com/magento/magento2/issues/41431)).

### Why is the error shown although Show Method if Not Applicable is No?

`collectRates()` returns the `Error` object itself. Mage-OS applies **Show Method if Not Applicable** only to errors
inside a `Result`, so append the error to a result instead, or check `getConfigFlag('showmethod')` before you return
it, as the core Free Shipping carrier does.

### What happens when my carrier's API call throws an exception?

Mage-OS doesn't catch exceptions from `collectRates()`. The rate collection stops for all carriers, and the estimate
request of the checkout fails with HTTP 500, so the customer sees no shipping methods at all. Catch the exception in
`collectRates()`, log it, and return a `Result` with an `Error`.
