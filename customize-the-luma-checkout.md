---
description: Customize the Mage-OS Luma checkout with jsLayout, layout processors, config providers, mixins, a new step, payment renderers, totals and CSP.
keywords: Mage-OS checkout, Luma checkout, checkout_index_index.xml, jsLayout, LayoutProcessorInterface, ConfigProviderInterface, checkoutConfig, uiRegistry, step-navigator, checkout step, shipping-information, extension attributes, payment method renderer, renderer-list, additional_data, abstract-total, totals, Content Security Policy, Hyvä checkout
---

# Customize the Luma checkout

[TOC]

The Luma checkout (`Magento_Checkout`) is one page built from KnockoutJS UI components. Layout XML declares the
components, PHP adds data to them, and the components talk to the REST API. This page explains how the checkout is put
together and builds a module `Vendor_Checkout` that:

- adds a **Delivery instructions** field to the shipping address and saves it on the order,
- refuses PO box addresses with a mixin,
- adds a **Delivery** step between shipping and payment, with a dispatch date from a config provider,
- shows a notice under the Flat Rate shipping method and renders the rates with its own template,
- adds a payment method renderer whose input reaches the order,
- shows a handling fee in the order summary.

The page applies what [UI components in Luma](/docs/{{version}}/ui-components) and
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes) explain: `uiComponent`, `jsLayout`, Knockout
templates, `requirejs-config.js` and mixins. For a Hyvä storefront, see
[The checkout on Hyvä](#content-the-checkout-on-hyvä) for which parts apply.

The `Vendor_Checkout` examples were run on Mage-OS 4.0.0 in developer mode with
Luma and Varnish. Test orders were placed in the browser as a guest with Flat
Rate shipping. Mage-OS 4.1.0 and 4.2.0 leave the code these examples use
unchanged. The notes on the loading indicator and the cart subtotal cover
unreleased changes.

```text
app/code/Vendor/Checkout/
├── Block/
│   └── Checkout/
│       └── DeliveryNoteProcessor.php
├── Model/
│   ├── DispatchDateConfigProvider.php
│   └── Total/
│       └── HandlingFee.php
├── Observer/
│   ├── AssignInvoiceReference.php
│   └── CopyDeliveryNoteToOrder.php
├── Plugin/
│   └── SaveDeliveryNote.php
├── etc/
│   ├── config.xml
│   ├── db_schema.xml
│   ├── db_schema_whitelist.json
│   ├── di.xml
│   ├── events.xml
│   ├── extension_attributes.xml
│   ├── frontend/
│   │   └── di.xml
│   ├── module.xml
│   └── sales.xml
├── registration.php
└── view/
    └── frontend/
        ├── layout/
        │   ├── checkout_cart_index.xml
        │   └── checkout_index_index.xml
        ├── requirejs-config.js
        └── web/
            ├── js/
            │   └── view/
            │       ├── delivery-step.js
            │       ├── payment/
            │       │   ├── method-renderer/
            │       │   │   └── vendor-invoice.js
            │       │   └── vendor-invoice.js
            │       ├── shipping/
            │       │   └── flatrate-notice.js
            │       ├── shipping-mixin.js
            │       └── summary/
            │           └── handling-fee.js
            └── template/
                ├── delivery-step.html
                ├── payment/
                │   └── vendor-invoice.html
                ├── shipping/
                │   └── flatrate-notice.html
                ├── shipping-address/
                │   └── shipping-method-item.html
                └── summary/
                    └── handling-fee.html
```

[Module development](/docs/{{version}}/module-development) explains `registration.php`. `etc/module.xml` loads the
module after the modules whose files it extends:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Checkout">
        <sequence>
            <module name="Magento_Checkout"/>
            <module name="Magento_Payment"/>
            <module name="Magento_Quote"/>
            <module name="Magento_Sales"/>
        </sequence>
    </module>
</config>
```

## How the Luma checkout is built

### The layout and the component tree

The URL `/checkout` runs the layout handle `checkout_index_index`. `Magento_Checkout` declares the block `checkout.root`
there, a `Magento\Checkout\Block\Onepage` with the template `Magento_Checkout::onepage.phtml` and a large `jsLayout`
argument. The template hands the `jsLayout` to `Magento_Ui/js/core/app` in a `text/x-magento-init` script, which
creates every component and registers it in `uiRegistry` under its path, such as
`checkout.steps.shipping-step.shippingAddress`. The main branches of the tree:

```text
checkout                              uiComponent
├── authentication                    Magento_Checkout/js/view/authentication
├── progressBar                       Magento_Checkout/js/view/progress-bar
├── estimation                        Magento_Checkout/js/view/estimation
├── steps                             uiComponent
│   ├── shipping-step                 uiComponent
│   │   └── shippingAddress           Magento_Checkout/js/view/shipping
│   │       ├── customer-email        Magento_Checkout/js/view/form/element/email
│   │       ├── address-list          Magento_Checkout/js/view/shipping-address/list
│   │       └── shipping-address-fieldset   uiComponent with the address fields
│   └── billing-step                  uiComponent
│       └── payment                   Magento_Checkout/js/view/payment
│           ├── renders               uiComponent with the payment method renderer lists
│           └── payments-list         Magento_Checkout/js/view/payment/list
└── sidebar                           Magento_Checkout/js/view/sidebar
    ├── summary                       Magento_Checkout/js/view/summary
    │   ├── totals                    Magento_Checkout/js/view/summary/totals
    │   └── cart_items                Magento_Checkout/js/view/summary/cart-items
    └── shipping-information          Magento_Checkout/js/view/shipping-information
checkoutProvider                      uiComponent that holds the form data
```

Other modules add to the tree with their own `checkout_index_index.xml`: `Magento_OfflinePayments` adds its payment
renderers under `renders`, `Magento_Tax` adds the tax total. Your module does the same. All `jsLayout` arguments of
the block merge, so a layout file only contains the path to the items it adds or changes.

The components share state through models rather than through the registry. `Magento_Checkout/js/model/quote` holds
the shipping address, the selected shipping method, the payment method and the totals as observables, and
`Magento_Checkout/js/model/step-navigator` holds the steps. The actions in `Magento_Checkout/js/action/` send the data
to the REST API. For a guest:

| When | Request |
|------|---------|
| The customer leaves the shipping step | `POST /V1/guest-carts/:cartId/shipping-information`; the response contains the totals and the available payment methods |
| The customer places the order | `POST /V1/guest-carts/:cartId/payment-information` |
| A step is opened with its URL hash, such as `#payment` | `GET /V1/guest-carts/:cartId/payment-information` |

Logged-in customers use the same endpoints under `/V1/carts/mine/`. [REST](/docs/{{version}}/rest-apis) explains
the API.

The block has `cacheable="false"`, so the page is never stored in the full page cache. On the test store with
Varnish, `/checkout` and `/checkout/cart` were a cache miss on every request, while product pages were cache hits.

On `main`, `onepage.phtml` shows a CSS spinner while the checkout loads.
The shipping methods panel uses the same spinner while it fetches rates.
This change is unreleased. If your theme overrides the checkout template
or the loader image, see
[Style the loading indicator](/docs/{{version}}/styling-luma-themes-with-less#content-style-the-loading-indicator).

### checkoutConfig and config providers

`onepage.phtml` also writes `window.checkoutConfig`, a JSON object with the quote, the customer, the store settings and
the configuration of the payment methods. `Magento\Checkout\Model\CompositeConfigProvider` builds it from the
providers in its `configProviders` argument; each implements `Magento\Checkout\Model\ConfigProviderInterface` and
returns an array that is merged into the result. The cart page gets the same object.

The Delivery step of this page shows the next working day as the dispatch date. `Model/DispatchDateConfigProvider.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Checkout\Model;

use Magento\Checkout\Model\ConfigProviderInterface;
use Magento\Framework\Stdlib\DateTime\TimezoneInterface;

class DispatchDateConfigProvider implements ConfigProviderInterface
{
    public function __construct(
        private readonly TimezoneInterface $timezone
    ) {
    }

    public function getConfig(): array
    {
        $date = $this->timezone->date()->modify('+1 weekday');

        return [
            'vendorCheckout' => [
                'dispatchDate' => $this->timezone->formatDate($date, \IntlDateFormatter::LONG),
            ],
        ];
    }
}
```

Register it in `etc/frontend/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Checkout\Model\CompositeConfigProvider">
        <arguments>
            <argument name="configProviders" xsi:type="array">
                <item name="vendor_dispatch_date" xsi:type="object">Vendor\Checkout\Model\DispatchDateConfigProvider</item>
            </argument>
        </arguments>
    </type>
</config>
```

After `bin/magento setup:upgrade`, which enables the module, `window.checkoutConfig.vendorCheckout` was
`{dispatchDate: "December 10, 2026"}` on the checkout and on the cart page. The providers run on every load of these
pages and the value is read once, so keep them fast and don't put values there that change while the customer fills
in the checkout. Payment methods put their settings under `payment.<method code>`; the Check / Money order renderer, for
example, reads `window.checkoutConfig.payment.checkmo.payableTo`.

### Inspect the tree in the browser

Open the checkout, then run these lines in the browser console. `require()` with a single module ID returns a module
that the page has already loaded:

```javascript
var registry = require('uiRegistry');

registry.get('checkout.steps.shipping-step.shippingAddress');  // a component by its full name
registry.get('index = vendor_delivery_note').name;              // find a component by the last part of its name
registry.filter('parentName = checkout.sidebar.summary.totals') // all children of a component
    .map(function (component) { return component.index + ' ' + component.sortOrder; });
registry.get('checkoutProvider').get('shippingAddress');        // the data of the shipping address form
require('Magento_Checkout/js/model/quote').shippingMethod();    // the selected shipping rate
require('Magento_Checkout/js/model/step-navigator').steps();    // the registered steps
```

Each component's `component` property shows its JavaScript module, and `template` its Knockout template. The page
source contains the complete `jsLayout` as JSON in the `text/x-magento-init` script of `#checkout`.

## Layout processors

Before the `jsLayout` is written to the page, `Magento\Checkout\Block\Onepage::getJsLayout()` passes the array through
every class in the block's `layoutProcessors` argument. Each implements
`Magento\Checkout\Block\Checkout\LayoutProcessorInterface` and returns the changed array. `Magento_Checkout` registers
three in `etc/frontend/di.xml`:

| Name | Class | Job |
|------|-------|-----|
| `addressFormAttributes` | `Magento\Checkout\Block\Checkout\LayoutProcessor` | Builds the address fields from the customer address attributes, and a billing address form for each payment method that needs one |
| `totalsSortOrder` | `Magento\Checkout\Block\Checkout\TotalsProcessor` | Sorts the totals in the summary by **Stores > Configuration > Sales > Sales > Checkout Totals Sort Order** |
| `directoryData` | `Magento\Checkout\Block\Checkout\DirectoryDataProcessor` | Adds the country and region lists |

Other modules add their own; on the test store there were seven more, among them CAPTCHA, reCAPTCHA, in-store pickup
and PayPal. DI merges the `layoutProcessors` items in module load order, so the processor of this page ran last.

Use layout XML for items that are always the same, and a layout processor when the tree depends on configuration, the
store or the quote, for example to add a field only when a setting is on.

## Add a field to the shipping address

The field **Delivery instructions** goes into the shipping address form, travels with the address to the server, is
stored on the quote address and is copied to the order address.

```text diagram=delivery-note
Delivery instructions  “Leave the parcel at the back door”
           ↓
REST  →  extensionAttributes.vendor_delivery_note
           ↓
Plugin  →  quote_address.vendor_delivery_note
           ↓
           ├─ fieldset.xml alone  →  empty order field
           └─ submit observer     →  sales_order_address.vendor_delivery_note
```

### The field

`Block/Checkout/DeliveryNoteProcessor.php` adds the field to `shipping-address-fieldset`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Checkout\Block\Checkout;

use Magento\Checkout\Block\Checkout\LayoutProcessorInterface;

class DeliveryNoteProcessor implements LayoutProcessorInterface
{
    public function process($jsLayout): array
    {
        $jsLayout['components']['checkout']['children']['steps']['children']['shipping-step']['children']
            ['shippingAddress']['children']['shipping-address-fieldset']['children']['vendor_delivery_note'] = [
                'component' => 'Magento_Ui/js/form/element/abstract',
                'config' => [
                    'customScope' => 'shippingAddress',
                    'template' => 'ui/form/field',
                    'elementTmpl' => 'ui/form/element/input',
                ],
                'dataScope' => 'shippingAddress.extension_attributes.vendor_delivery_note',
                'label' => __('Delivery instructions'),
                'provider' => 'checkoutProvider',
                'sortOrder' => 1000,
                'validation' => [
                    'max_text_length' => 255,
                ],
            ];

        return $jsLayout;
    }
}
```

Register it next to the config provider in `etc/frontend/di.xml`:

```xml
<type name="Magento\Checkout\Block\Onepage">
    <arguments>
        <argument name="layoutProcessors" xsi:type="array">
            <item name="vendorDeliveryNote" xsi:type="object">Vendor\Checkout\Block\Checkout\DeliveryNoteProcessor</item>
        </argument>
    </arguments>
</type>
```

- `dataScope` decides where the value lives in the form data. Under `shippingAddress.extension_attributes`, the
  checkout's address model (`Magento_Checkout/js/model/new-customer-address`) copies it into the address, so the
  shipping-information request sends it as `shipping_address.extensionAttributes.vendor_delivery_note` without any
  extra JavaScript.
- `customScope` makes the field part of the shipping address validation: the shipping step validates it with the
  other address fields when the customer clicks **Next**.
- `validation` takes the rules of `mage/validation`, such as `required-entry` or `max_text_length`.

The field belongs to the form for a new address. A logged-in customer with saved addresses sees it only in the
**New Address** popup; for a saved address it stays empty.

`Magento_Checkout` also has `Magento_Checkout/js/model/shipping-save-processor/payload-extender`, a module that
receives the shipping-information payload and sets `addressInformation.extension_attributes` to an empty object. A
mixin on it is the place for values that aren't part of the address, for example from a step of your own; they then
need extension attributes on `Magento\Checkout\Api\Data\ShippingInformationInterface`.

### Accept and store the value

The REST API only accepts `extensionAttributes` that are declared. `etc/extension_attributes.xml` declares the
attribute on the quote address interface (see [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Api/etc/extension_attributes.xsd">
    <extension_attributes for="Magento\Quote\Api\Data\AddressInterface">
        <attribute code="vendor_delivery_note" type="string"/>
    </extension_attributes>
</config>
```

`etc/db_schema.xml` adds a column to the quote and the order addresses (see
[db_schema.xml](/docs/{{version}}/db_schema_xml)):

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="quote_address">
        <column xsi:type="varchar" name="vendor_delivery_note" nullable="true" length="255"
                comment="Delivery Instructions"/>
    </table>
    <table name="sales_order_address">
        <column xsi:type="varchar" name="vendor_delivery_note" nullable="true" length="255"
                comment="Delivery Instructions"/>
    </table>
</schema>
```

An extension attribute is not saved by itself. A [plugin](/docs/{{version}}/plugins) on
`Magento\Checkout\Model\ShippingInformationManagement::saveAddressInformation()`, which handles the shipping-information
request of guests and customers, copies the value into the column. `Plugin/SaveDeliveryNote.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Checkout\Plugin;

use Magento\Checkout\Api\Data\ShippingInformationInterface;
use Magento\Checkout\Model\ShippingInformationManagement;

class SaveDeliveryNote
{
    /**
     * @param int|string $cartId
     */
    public function beforeSaveAddressInformation(
        ShippingInformationManagement $subject,
        $cartId,
        ShippingInformationInterface $addressInformation
    ): ?array {
        $address = $addressInformation->getShippingAddress();
        $note = trim((string) $address->getExtensionAttributes()?->getVendorDeliveryNote());
        $address->setData('vendor_delivery_note', $note !== '' ? $note : null);

        return null;
    }
}
```

`etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Checkout\Model\ShippingInformationManagement">
        <plugin name="vendor_checkout_save_delivery_note" type="Vendor\Checkout\Plugin\SaveDeliveryNote"/>
    </type>
</config>
```

### Copy it to the order

A `fieldset.xml` entry for `sales_convert_quote_address` and `to_order_address` doesn't copy this column:
`Magento\Quote\Model\Quote\Address\ToOrderAddress` fills the order address only with the fields that
`Magento\Sales\Api\Data\OrderAddressInterface` has a setter for. On the test store, the column of the order address
stayed empty with that entry. An [observer](/docs/{{version}}/events) on `sales_model_service_quote_submit_before`,
which receives the quote and the new order before the order is saved, copies it instead.
`Observer/CopyDeliveryNoteToOrder.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Checkout\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;

class CopyDeliveryNoteToOrder implements ObserverInterface
{
    public function execute(Observer $observer): void
    {
        /** @var \Magento\Quote\Model\Quote $quote */
        $quote = $observer->getEvent()->getQuote();
        /** @var \Magento\Sales\Model\Order $order */
        $order = $observer->getEvent()->getOrder();

        if ($quote->isVirtual() || $order->getShippingAddress() === null) {
            return;
        }

        $order->getShippingAddress()->setData(
            'vendor_delivery_note',
            $quote->getShippingAddress()->getData('vendor_delivery_note')
        );
    }
}
```

`etc/events.xml` (the second event belongs to the [payment method](#content-payment-method-renderers) below):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="sales_model_service_quote_submit_before">
        <observer name="vendor_checkout_copy_delivery_note"
                  instance="Vendor\Checkout\Observer\CopyDeliveryNoteToOrder"/>
    </event>
    <event name="payment_method_assign_data_vendor_invoice">
        <observer name="vendor_checkout_assign_invoice_reference"
                  instance="Vendor\Checkout\Observer\AssignInvoiceReference"/>
    </event>
</config>
```

### Check it with an order

Generate the whitelist and apply the schema:

```bash
bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Checkout
bin/magento setup:upgrade
```

On the test store, the field appeared below **Phone Number**. With "Leave the parcel at the back door" entered, the
shipping-information request contained:

```json
{
    "addressInformation": {
        "shipping_address": {
            "extensionAttributes": {
                "vendor_delivery_note": "Leave the parcel at the back door"
            }
        }
    }
}
```

(shortened to the relevant keys). After the order was placed:

```sql
SELECT address_type, street, vendor_delivery_note FROM sales_order_address WHERE parent_id = 82;
```

```text
address_type  street            vendor_delivery_note
shipping      1 Example Street  Leave the parcel at the back door
billing       1 Example Street  NULL
```

The note is stored, but the Admin order view doesn't show it; displaying it there is outside the checkout.

## Change a checkout component with a mixin

A [mixin](/docs/{{version}}/javascript-in-luma-themes#content-mixins) changes a checkout component without copying
it, and several modules can extend the same component. This one extends the shipping step
(`Magento_Checkout/js/view/shipping`) so that it refuses PO box addresses. `view/frontend/requirejs-config.js`:

```javascript
var config = {
    config: {
        mixins: {
            'Magento_Checkout/js/view/shipping': {
                'Vendor_Checkout/js/view/shipping-mixin': true
            }
        }
    }
};
```

`view/frontend/web/js/view/shipping-mixin.js`:

```javascript
define([
    'Magento_Checkout/js/model/quote',
    'mage/translate'
], function (quote, $t) {
    'use strict';

    var poBoxPattern = /\bp\.?\s*o\.?\s*box\b/i;

    return function (Shipping) {
        return Shipping.extend({
            validateShippingInformation: function () {
                var street;

                if (!this._super()) {
                    return false;
                }

                street = (quote.shippingAddress().street || []).join(' ');

                if (poBoxPattern.test(street)) {
                    this.errorValidationMessage($t('We can\'t deliver to a PO box. Enter a street address.'));

                    return false;
                }

                return true;
            }
        });
    };
});
```

`validateShippingInformation()` runs when the customer clicks **Next**. The original validates the form and copies it
into `quote.shippingAddress()`, so the mixin calls `this._super()` first and then checks the address. That works for a
new address and for a saved one. `errorValidationMessage` is the observable the shipping step shows above the
**Next** button. On the test store, the street "PO Box 123" showed the message and no shipping-information request
was sent.

## Add a checkout step

The Delivery step sits between shipping and payment and shows the dispatch date from the config provider. A step is a
component that registers itself with the step navigator. `view/frontend/web/js/view/delivery-step.js`:

```javascript
define([
    'ko',
    'underscore',
    'uiComponent',
    'Magento_Checkout/js/model/quote',
    'Magento_Checkout/js/model/step-navigator',
    'Magento_Checkout/js/action/get-payment-information',
    'mage/translate'
], function (ko, _, Component, quote, stepNavigator, getPaymentInformation, $t) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Checkout/delivery-step'
        },

        initialize: function () {
            this._super();
            this.isVisible = ko.observable(false);
            this.dispatchDate = window.checkoutConfig.vendorCheckout.dispatchDate;

            if (!quote.isVirtual()) {
                stepNavigator.registerStep(
                    'delivery',
                    null,
                    $t('Delivery'),
                    this.isVisible,
                    _.bind(this.navigate, this),
                    this.sortOrder
                );
            }

            return this;
        },

        navigate: function () {
            var self = this;

            if (window.checkoutConfig.selectedShippingMethod === null) {
                stepNavigator.setHash('shipping');

                return;
            }

            getPaymentInformation().done(function () {
                self.isVisible(true);
            });
        },

        getShippingMethodTitle: function () {
            var method = quote.shippingMethod();

            return method ? method['carrier_title'] + ' - ' + method['method_title'] : '';
        },

        navigateToNextStep: function () {
            stepNavigator.next();
        }
    });
});
```

`registerStep()` takes the step code (also the URL hash, `#delivery`), an alias, the title in the progress bar, the
observable that shows the step, the function to call when the step is opened from its URL, and the sort order.

- **Order.** The step navigator sorts by the `sortOrder` of the step components: 10 for the shipping step
  (`shippingAddress`) and 20 for the payment step (`payment`). The Delivery step uses 15. The values are strings from
  layout XML and are compared as strings, so keep yours two digits long.
- **Virtual quotes.** A cart with only virtual products has no shipping step. The step doesn't register for it, as the
  shipping step doesn't.
- **Opening the step from its URL.** When the customer reloads the page on `#delivery`, the step navigator calls
  `navigate()`. In the normal flow, the response of the shipping-information request loads the payment methods; after a
  reload it is missing, and the payment step showed no methods. `navigate()` therefore loads them with
  `get-payment-information`, as the payment step does, or sends the customer back to the shipping step if no shipping
  method was saved.

`view/frontend/web/template/delivery-step.html`:

```html
<li id="delivery" data-bind="fadeVisible: isVisible">
    <div class="step-title" data-role="title" translate="'Delivery'"></div>
    <div id="checkout-step-delivery" class="step-content" data-role="content">
        <p>
            <span translate="'Your order ships on'"></span>
            <strong text="dispatchDate"></strong>
            (<span text="getShippingMethodTitle()"></span>).
        </p>
        <form novalidate="novalidate" data-bind="submit: navigateToNextStep">
            <div class="actions-toolbar">
                <div class="primary">
                    <button type="submit" class="button action continue primary" data-role="opc-continue">
                        <span translate="'Next'"></span>
                    </button>
                </div>
            </div>
        </form>
    </div>
</li>
```

In the shorthand attributes of a Knockout template, a value that contains a colon is read as an object:
`translate="'Ships on:'"` makes the whole template fail with "Unable to parse bindings". Leave the colon out, or
escape it as `\:`.

Add the step to `steps` in `view/frontend/layout/checkout_index_index.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="checkout.root">
            <arguments>
                <argument name="jsLayout" xsi:type="array">
                    <item name="components" xsi:type="array">
                        <item name="checkout" xsi:type="array">
                            <item name="children" xsi:type="array">
                                <item name="steps" xsi:type="array">
                                    <item name="children" xsi:type="array">
                                        <item name="vendor-delivery-step" xsi:type="array">
                                            <item name="component" xsi:type="string">Vendor_Checkout/js/view/delivery-step</item>
                                            <item name="sortOrder" xsi:type="string">15</item>
                                        </item>
                                    </item>
                                </item>
                            </item>
                        </item>
                    </item>
                </argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

The module has one `checkout_index_index.xml`. The following sections add more items to it; each shows only its own
branch of the tree.

After `bin/magento cache:clean layout`, the progress bar showed **Shipping**, **Delivery** and **Review & Payments**.
**Next** in the shipping step opened the Delivery step with "Your order ships on December 10, 2026 (Flat Rate -
Fixed).", and its **Next** button opened the payment step. A reload on `#delivery` showed the Delivery step again, and
the payment step then listed the payment methods.

## Shipping methods

The shipping step lists the rates that the `estimate-shipping-methods` requests return. The carriers produce them; see
[Add a custom shipping carrier](/docs/{{version}}/add-custom-shipping-carrier). The frontend side has two places to
change.

**The markup of the rates.** `Magento_Checkout/js/view/shipping` renders the list with the template in its
`shippingMethodListTemplate` option and each rate with `shippingMethodItemTemplate`
(`Magento_Checkout/shipping-address/shipping-method-item`). To change a rate's markup, copy
`view/frontend/web/template/shipping-address/shipping-method-item.html` from `Magento_Checkout` into your module,
change it, and point the option to your copy:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="checkout.root">
            <arguments>
                <argument name="jsLayout" xsi:type="array">
                    <item name="components" xsi:type="array">
                        <item name="checkout" xsi:type="array">
                            <item name="children" xsi:type="array">
                                <item name="steps" xsi:type="array">
                                    <item name="children" xsi:type="array">
                                        <item name="shipping-step" xsi:type="array">
                                            <item name="children" xsi:type="array">
                                                <item name="shippingAddress" xsi:type="array">
                                                    <item name="config" xsi:type="array">
                                                        <item name="shippingMethodItemTemplate" xsi:type="string">Vendor_Checkout/shipping-address/shipping-method-item</item>
                                                    </item>
                                                    <item name="children" xsi:type="array">
                                                        <item name="vendor-flatrate-notice" xsi:type="array">
                                                            <item name="component" xsi:type="string">Vendor_Checkout/js/view/shipping/flatrate-notice</item>
                                                            <item name="displayArea" xsi:type="string">shippingAdditional</item>
                                                        </item>
                                                    </item>
                                                </item>
                                            </item>
                                        </item>
                                    </item>
                                </item>
                            </item>
                        </item>
                    </item>
                </argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

The price cell of a rate is a region of its own (`price`), which `Magento_Tax` fills, so the price shows with or
without tax as configured. Keep that region in your copy.

**Content for one method.** The template of the shipping step has a region `shippingAdditional` below the rates. A
child of `shippingAddress` with this `displayArea`, as `vendor-flatrate-notice` in the layout above, appears there.
This is where a carrier puts what it needs from the customer, such as a pickup point selector. The notice of this
module shows only while Flat Rate is selected. `view/frontend/web/js/view/shipping/flatrate-notice.js`:

```javascript
define([
    'ko',
    'uiComponent',
    'Magento_Checkout/js/model/quote'
], function (ko, Component, quote) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Checkout/shipping/flatrate-notice'
        },

        initialize: function () {
            this._super();
            this.isVisible = ko.pureComputed(function () {
                var method = quote.shippingMethod();

                return !!method && method['carrier_code'] === 'flatrate';
            });

            return this;
        }
    });
});
```

`view/frontend/web/template/shipping/flatrate-notice.html`:

```html
<div class="message notice" if="isVisible()">
    <span translate="'Flat rate parcels arrive within two business days.'"></span>
</div>
```

On the test store, the rate rows used the copied template (checked with a class added to its `<tr>`), and the notice
appeared below the rates when Flat Rate was selected.

## Payment method renderers

The payment step shows a payment method only if a renderer is registered for its code:

- The server sends the available methods with the response of the shipping-information request.
- `payments-list` (`Magento_Checkout/js/view/payment/list`) creates one renderer component for each available method
  whose code matches the `type` of an entry in `Magento_Checkout/js/model/payment/renderer-list`.
- The entries come from the components under `billing-step > payment > renders`. Each pushes its methods into the list
  when it loads.

Every matching entry creates a component, so don't push a second entry for a method that already has one. To change
an existing renderer, such as `Magento_OfflinePayments/js/view/payment/method-renderer/checkmo-method`, write a mixin
for it.

This section adds the method **Pay by invoice** (`vendor_invoice`) with an input for the customer's reference. A
payment provider integration with authorization, capture and refunds is out of scope; the backend here is the
smallest method the checkout offers.

### The method on the server

`etc/config.xml` declares the method and its defaults (see [config.xml](/docs/{{version}}/config_xml) and
[payment.xml](/docs/{{version}}/payment_xml) for groups and multishipping):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <payment>
            <vendor_invoice>
                <model>VendorInvoiceFacade</model>
                <active>1</active>
                <title>Pay by invoice</title>
                <order_status>pending</order_status>
                <is_offline>1</is_offline>
                <can_use_checkout>1</can_use_checkout>
            </vendor_invoice>
        </payment>
    </default>
</config>
```

`model` names a virtual type of `Magento\Payment\Model\Method\Adapter` that reads its settings from this
configuration. Add it to `etc/di.xml`:

```xml
<virtualType name="VendorInvoiceFacade" type="Magento\Payment\Model\Method\Adapter">
    <arguments>
        <argument name="code" xsi:type="string">vendor_invoice</argument>
        <argument name="formBlockType" xsi:type="string">Magento\Payment\Block\Form</argument>
        <argument name="infoBlockType" xsi:type="string">Magento\Payment\Block\Info</argument>
        <argument name="valueHandlerPool" xsi:type="object">VendorInvoiceValueHandlerPool</argument>
    </arguments>
</virtualType>
<virtualType name="VendorInvoiceValueHandlerPool" type="Magento\Payment\Gateway\Config\ValueHandlerPool">
    <arguments>
        <argument name="handlers" xsi:type="array">
            <item name="default" xsi:type="string">VendorInvoiceConfigValueHandler</item>
        </argument>
    </arguments>
</virtualType>
<virtualType name="VendorInvoiceConfigValueHandler" type="Magento\Payment\Gateway\Config\ConfigValueHandler">
    <arguments>
        <argument name="configInterface" xsi:type="object">VendorInvoiceConfig</argument>
    </arguments>
</virtualType>
<virtualType name="VendorInvoiceConfig" type="Magento\Payment\Gateway\Config\Config">
    <arguments>
        <argument name="methodCode" xsi:type="string">vendor_invoice</argument>
    </arguments>
</virtualType>
```

The adapter answers `can_use_checkout`, `is_offline` and the other flags from `payment/vendor_invoice/*`. Without
`can_use_checkout`, the method isn't offered in the checkout. It has no commands, so placing an order doesn't
authorize or capture anything: the order is created in the state `new` with the status from `order_status`.

### Register the renderer

`view/frontend/web/js/view/payment/vendor-invoice.js` pushes the renderer for the method code into the list:

```javascript
define([
    'uiComponent',
    'Magento_Checkout/js/model/payment/renderer-list'
], function (Component, rendererList) {
    'use strict';

    rendererList.push({
        type: 'vendor_invoice',
        component: 'Vendor_Checkout/js/view/payment/method-renderer/vendor-invoice'
    });

    return Component.extend({});
});
```

The layout adds this component under `renders`. `methods` lists the method codes that need a billing address:
`Magento\Checkout\Block\Checkout\LayoutProcessor` creates a billing address form `vendor_invoice-form` for each, which
the renderer shows when the customer unchecks **My billing and shipping address are the same**. Without it, the method
has no billing address form.

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="checkout.root">
            <arguments>
                <argument name="jsLayout" xsi:type="array">
                    <item name="components" xsi:type="array">
                        <item name="checkout" xsi:type="array">
                            <item name="children" xsi:type="array">
                                <item name="steps" xsi:type="array">
                                    <item name="children" xsi:type="array">
                                        <item name="billing-step" xsi:type="array">
                                            <item name="children" xsi:type="array">
                                                <item name="payment" xsi:type="array">
                                                    <item name="children" xsi:type="array">
                                                        <item name="renders" xsi:type="array">
                                                            <item name="children" xsi:type="array">
                                                                <item name="vendor-invoice" xsi:type="array">
                                                                    <item name="component" xsi:type="string">Vendor_Checkout/js/view/payment/vendor-invoice</item>
                                                                    <item name="methods" xsi:type="array">
                                                                        <item name="vendor_invoice" xsi:type="array">
                                                                            <item name="isBillingAddressRequired" xsi:type="boolean">true</item>
                                                                        </item>
                                                                    </item>
                                                                </item>
                                                            </item>
                                                        </item>
                                                    </item>
                                                </item>
                                            </item>
                                        </item>
                                    </item>
                                </item>
                            </item>
                        </item>
                    </item>
                </argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

### The renderer and its data

The renderer extends `Magento_Checkout/js/view/payment/default`, which provides the selection, the billing address,
the agreements and `placeOrder()`. `getData()` returns what is sent as the payment method when the order is placed;
values for the server go into `additional_data`. `view/frontend/web/js/view/payment/method-renderer/vendor-invoice.js`:

```javascript
define([
    'Magento_Checkout/js/view/payment/default'
], function (Component) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Checkout/payment/vendor-invoice',
            reference: ''
        },

        initObservable: function () {
            this._super().observe(['reference']);

            return this;
        },

        getData: function () {
            return {
                method: this.getCode(),
                'additional_data': {
                    'vendor_reference': this.reference()
                }
            };
        }
    });
});
```

The template follows the one of Check / Money order (`Magento_OfflinePayments::payment/checkmo.html`) and adds the
input. `view/frontend/web/template/payment/vendor-invoice.html`:

```html
<div class="payment-method" data-bind="css: {'_active': (getCode() == isChecked())}">
    <div class="payment-method-title field choice">
        <input type="radio"
               name="payment[method]"
               class="radio"
               data-bind="attr: {'id': getCode()}, value: getCode(), checked: isChecked, click: selectPaymentMethod, visible: isRadioButtonVisible()">
        <label data-bind="attr: {'for': getCode()}" class="label"><span data-bind="text: getTitle()"></span></label>
    </div>
    <div class="payment-method-content">
        <!-- ko foreach: getRegion('messages') -->
        <!-- ko template: getTemplate() --><!-- /ko -->
        <!--/ko-->
        <div class="payment-method-billing-address">
            <!-- ko foreach: $parent.getRegion(getBillingAddressFormName()) -->
            <!-- ko template: getTemplate() --><!-- /ko -->
            <!--/ko-->
        </div>
        <div class="field">
            <label class="label" data-bind="attr: {'for': getCode() + '_reference'}">
                <span data-bind="i18n: 'Your reference'"></span>
            </label>
            <div class="control">
                <input type="text"
                       class="input-text"
                       maxlength="64"
                       data-bind="attr: {'id': getCode() + '_reference'}, textInput: reference">
            </div>
        </div>
        <div class="checkout-agreements-block">
            <!-- ko foreach: $parent.getRegion('before-place-order') -->
            <!-- ko template: getTemplate() --><!-- /ko -->
            <!--/ko-->
        </div>
        <div class="actions-toolbar">
            <div class="primary">
                <button class="action primary checkout"
                        type="submit"
                        data-bind="click: placeOrder, attr: {title: $t('Place Order')}, css: {disabled: !isPlaceOrderActionAllowed()}, enable: (getCode() == isChecked())"
                        disabled>
                    <span data-bind="i18n: 'Place Order'"></span>
                </button>
            </div>
        </div>
    </div>
</div>
```

On the server, the payment method arrives as `Magento\Quote\Api\Data\PaymentInterface`. The adapter's `assignData()`
dispatches `payment_method_assign_data_vendor_invoice`, and an observer copies the reference into the additional
information of the payment, which is stored on the order. `Observer/AssignInvoiceReference.php`, registered in the
`etc/events.xml` shown [above](#content-copy-it-to-the-order):

```php
<?php

declare(strict_types=1);

namespace Vendor\Checkout\Observer;

use Magento\Framework\Event\Observer;
use Magento\Payment\Observer\AbstractDataAssignObserver;
use Magento\Quote\Api\Data\PaymentInterface;

class AssignInvoiceReference extends AbstractDataAssignObserver
{
    public function execute(Observer $observer): void
    {
        $additionalData = $this->readDataArgument($observer)->getData(PaymentInterface::KEY_ADDITIONAL_DATA);

        if (!is_array($additionalData) || !isset($additionalData['vendor_reference'])) {
            return;
        }

        $this->readPaymentModelArgument($observer)->setAdditionalInformation(
            'vendor_reference',
            mb_substr(trim((string) $additionalData['vendor_reference']), 0, 64)
        );
    }
}
```

The value comes from the customer's browser, so the observer limits and trims it like any other input.

On the test store, **Pay by invoice** appeared below Check / Money order. With "PO-4711" entered, **Place Order** sent
`POST /V1/guest-carts/:cartId/payment-information` with:

```json
{
    "paymentMethod": {
        "method": "vendor_invoice",
        "additional_data": {
            "vendor_reference": "PO-4711"
        }
    }
}
```

(shortened to the payment method). The order was created:

```sql
SELECT o.increment_id, o.state, o.status, p.method, p.additional_information
FROM sales_order o JOIN sales_order_payment p ON p.parent_id = o.entity_id
WHERE o.increment_id = '000000002';
```

```text
increment_id  state  status   method          additional_information
000000002     new    pending  vendor_invoice  {"vendor_reference":"PO-4711","method_title":"Pay by invoice"}
```

The Admin order view showed **Pay by invoice** under **Payment Information**. `Magento\Payment\Block\Info` shows only
the title; to show the reference there, the method needs an info block of its own.

## Show a custom total in the summary

The amounts in the order summary come from the total collectors of the quote, which are declared in `sales.xml`. Each
collector adds a total segment to the totals that the checkout receives. The summary shows a segment only if a
component under `sidebar > summary > totals` renders it.

This module uses the handling fee collector from [sales.xml](/docs/{{version}}/sales_xml): copy its `etc/sales.xml`
and `Model/Total/HandlingFee.php` into the module and change the namespace to `Vendor\Checkout`. The collector adds
2.50 to every quote with items, with the code `vendor_handling_fee` and the title "Handling Fee".

The component extends `Magento_Checkout/js/view/summary/abstract-total`, which provides `getFormattedPrice()` and the
totals. `view/frontend/web/js/view/summary/handling-fee.js`:

```javascript
define([
    'Magento_Checkout/js/view/summary/abstract-total',
    'Magento_Checkout/js/model/totals'
], function (Component, totals) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Checkout/summary/handling-fee'
        },

        getSegment: function () {
            return totals.getSegment('vendor_handling_fee');
        },

        isDisplayed: function () {
            var segment = this.getSegment();

            return !!segment && Number(segment.value) !== 0;
        },

        getTitle: function () {
            return this.getSegment().title;
        },

        getValue: function () {
            return this.getFormattedPrice(this.getSegment().value);
        }
    });
});
```

`view/frontend/web/template/summary/handling-fee.html`:

```html
<tr class="totals vendor-handling-fee" if="isDisplayed()">
    <th class="mark" scope="row" text="getTitle()"></th>
    <td class="amount">
        <span class="price" text="getValue()" attr="'data-th': getTitle()"></span>
    </td>
</tr>
```

The title comes from the collector's `fetch()`, so it is translated on the server. Add the component to the totals of
the checkout:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="checkout.root">
            <arguments>
                <argument name="jsLayout" xsi:type="array">
                    <item name="components" xsi:type="array">
                        <item name="checkout" xsi:type="array">
                            <item name="children" xsi:type="array">
                                <item name="sidebar" xsi:type="array">
                                    <item name="children" xsi:type="array">
                                        <item name="summary" xsi:type="array">
                                            <item name="children" xsi:type="array">
                                                <item name="totals" xsi:type="array">
                                                    <item name="children" xsi:type="array">
                                                        <item name="vendor_handling_fee" xsi:type="array">
                                                            <item name="component" xsi:type="string">Vendor_Checkout/js/view/summary/handling-fee</item>
                                                            <item name="sortOrder" xsi:type="string">35</item>
                                                        </item>
                                                    </item>
                                                </item>
                                            </item>
                                        </item>
                                    </item>
                                </item>
                            </item>
                        </item>
                    </item>
                </argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

The cart page renders its totals with the same components in the block `checkout.cart.totals`.
`view/frontend/layout/checkout_cart_index.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="checkout.cart.totals">
            <arguments>
                <argument name="jsLayout" xsi:type="array">
                    <item name="components" xsi:type="array">
                        <item name="block-totals" xsi:type="array">
                            <item name="children" xsi:type="array">
                                <item name="vendor_handling_fee" xsi:type="array">
                                    <item name="component" xsi:type="string">Vendor_Checkout/js/view/summary/handling-fee</item>
                                    <item name="sortOrder" xsi:type="string">35</item>
                                </item>
                            </item>
                        </item>
                    </item>
                </argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

The core totals get their sort order from **Checkout Totals Sort Order**: subtotal 10, discount 20, shipping 30, tax
40 and grand total 100. `TotalsProcessor` applies these values only to the totals listed in that setting, so the item
keeps its own `sortOrder`, and 35 puts the fee between shipping and tax.

On the test store, the cart and the checkout summary showed:

```text
Cart Subtotal          $7.22
Shipping               $5.00
Handling Fee           $2.50
Order Total           $14.72
```

The order had a grand total of 14.72. The fee isn't stored on the order as an amount of its own, and invoices and
credit memos don't know it; [sales.xml](/docs/{{version}}/sales_xml) explains what that takes.

## How Luma checks the cart subtotal

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, Luma can reload the cart form twice even when the
> totals agree, for example when prices include tax or the store formats
> prices as `1.234,56 €`
> ([mageos-magento2#561](https://github.com/mage-os/mageos-magento2/issues/561)).
> Each request renders the full cart page. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/562)
> is unreleased.

With the fix, `Magento_Checkout/js/cart/ensure-subtotal-sync` adds up the row
subtotals when the cart loads and whenever `quote.getTotals()` changes. Under
**Stores > Configuration > Sales > Tax > Shopping Cart Display Settings**,
**Display Prices** (`tax/cart_display/price`) determines which amounts to
compare. **Display Subtotal** controls the summary independently.

| Display Prices | Row subtotals to add | Field in the quote totals |
|----------------|----------------------|---------------------------|
| Including Tax | Including tax | `subtotal_incl_tax` |
| Excluding Tax | Excluding tax | `subtotal` |
| Including and Excluding Tax | Excluding tax | `subtotal` |

Luma reads the separators from `window.checkoutConfig.priceFormat` and compares
the amounts at the precision shown in the rows. It skips the check if the cart
has a pager or a row subtotal is missing or can't be read.

If the amounts differ, Luma requests the cart URL with `ajax=1` and replaces
only `#form-validate`. It skips the request if a shopper has changed a quantity
without updating the cart or has an item's gift options open. Luma checks
again when the response arrives and discards it if either condition now
applies. A later change to the totals can trigger another request after a
failure or a discarded response. Luma replaces the form at most once per page
load.

If you override `Magento_Checkout::cart/item/default.phtml`, keep
`data-role="cart-item-qty"` and the saved quantity in `data-item-qty` on the
quantity input. Luma uses them to detect unsaved changes.

To backport the fix, create a patch for `mage-os/module-checkout` from a clone
of `mage-os/mageos-magento2` next to your project. Run these commands from the
project root.

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=app/code/Magento/Checkout \
    '32d582725edf^1' 32d582725edf -- '*.js' > patches/cart-subtotal.patch
```

[Apply the patch with Composer](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor).
To check it, set **Display Prices** to **Including Tax** and
**Display Subtotal** to **Excluding Tax**. Open a cart with a taxable item and
filter the browser's Network panel for `checkout/cart`. When the row subtotals
add up to `subtotal_incl_tax`, there should be no extra
`GET /checkout/cart/?ajax=1`.

### How Luma checks the cart section

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, every view of the cart and the checkout reloads the `cart` section when **Display
> Subtotal** is **Including Tax** or **Including and Excluding Tax** and the cart has a taxed item
> ([mageos-magento2#580](https://github.com/mage-os/mageos-magento2/issues/580)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/581) is unreleased.

`Magento_Checkout/js/model/totals` compares `subtotalAmount` of the `cart` section with the subtotal of the quote and
reloads the section when they differ, for example after a change in another tab. `subtotalAmount` follows **Display
Subtotal**, but without the fix, the script always compares it with the subtotal excluding tax. The extra request to
`customer/section/load` starts a session and changes nothing, so the next view sends it again.

With the fix, the script picks the quote's `subtotal` or `subtotal_incl_tax` to match the setting, and ignores
differences below half a cent. To backport it, create a second patch for `mage-os/module-checkout`:

```bash
git -C ../mageos-magento2 diff --relative=app/code/Magento/Checkout \
    '59e96c1ce545^1' 59e96c1ce545 -- '*/js/model/totals.js' > patches/cart-section.patch
```

Apply it like the first one and deploy the static files again. To check it, set **Display Subtotal** to **Including
Tax** and open the cart with a taxed item twice. Filter the Network panel for `section/load`: the second view should
send no request.

## Content Security Policy on the checkout

Mage-OS enforces its Content Security Policy on the checkout, while the other storefront pages only report
violations. On the test store, `/checkout` sent a `Content-Security-Policy` header, and the home page, a product page
and the cart sent `Content-Security-Policy-Report-Only`. The checkout's policy also disallows inline scripts without a
nonce. A script element without a nonce and a script from a host that isn't allowed were both blocked on the checkout;
on the product page, the inline script ran and the external script was only reported.

For checkout customizations this means:

- Knockout templates, `text/x-magento-init` and `data-mage-init` are not inline scripts. Everything on this page works
  under the enforced policy without changes.
- A `<script>` in a `.phtml` template on the checkout must be rendered with `$secureRenderer`, which adds the nonce.
- A payment provider's SDK, iframe or API host must be allowed in `csp_whitelist.xml` for `script-src`, `frame-src`,
  `connect-src` or `img-src` as needed.

[Content Security Policy](/docs/{{version}}/content-security-policy#content-the-stricter-policy-of-the-payment-pages)
explains the policy of the checkout and how to switch a page to report-only while you test, and
[csp_whitelist.xml](/docs/{{version}}/csp_whitelist_xml) the file format.

## What to run after a change

In developer mode on the test store:

| You changed | Run |
|-------------|-----|
| `checkout_index_index.xml` or `checkout_cart_index.xml` | `bin/magento cache:clean layout` |
| A layout processor or config provider in `etc/frontend/di.xml` | `bin/magento cache:clean config` |
| A JavaScript component or Knockout template in `view/frontend/web/` | Nothing. Reload with the browser cache disabled |
| `requirejs-config.js` | Nothing. Reload the checkout with the browser cache disabled |
| `extension_attributes.xml` | `bin/magento setup:upgrade`, or see [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml) |
| `db_schema.xml` | `bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Checkout`, then `bin/magento setup:upgrade` |

The checkout and the cart are never in the full page cache, so `full_page` doesn't matter for them. A cleaned
`layout` cache was enough for a layout change on the checkout. In developer mode, Mage-OS writes the merged
`requirejs-config.js` again on every page that doesn't come from the full page cache, which includes the checkout. The
browser caches static files for a year, though, so a reload without disabling the cache kept the old file and the
mixin didn't load. For plugins, observers, `sales.xml` and the other changes, see
[What to run after a change](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change).
In production mode, deploy the static files again with `bin/magento setup:static-content:deploy`.

## The checkout on Hyvä

The Hyvä theme has no checkout of its own.
[Checkout options with Hyvä](/docs/{{version}}/choosing-a-frontend-stack#content-checkout-options-with-hyvä)
describes the choices:

- **The Luma checkout through the theme fallback.** `hyva-themes/magento2-luma-checkout`, which requires
  `hyva-themes/magento2-theme-fallback`, renders `checkout/index` with a Luma-based theme (`frontend/Magento/luma` by
  default). The checkout parts of this page apply there, because the checkout page is rendered with that theme and the
  module's `view/frontend` files work in any Luma-based theme. Template overrides in a theme go into the fallback
  theme, not into the Hyvä theme. The cart page stays a Hyvä page without Knockout, so the total component of
  `checkout_cart_index.xml` doesn't render there.
- **Hyvä Checkout**, a commercial product. It is built with Magewire instead of `jsLayout` and Knockout, so the
  frontend parts of this page don't apply. Its fields, steps and payment and shipping integrations are described in
  the [Hyvä Checkout documentation](https://docs.hyva.io/hyva-checkout/).

On Mage-OS 4.2.0 with Hyvä Default 1.5.7, Luma Checkout 1.1.7 and Theme
Fallback 1.0.4, the cart used Hyvä. At checkout the Delivery step showed
the dispatch date in the store's locale and the selected shipping method.
**Next** opened payment and a test order reached the Hyvä success page.

This check covers the Luma fallback. Hyvä Checkout's address and payment
flows, including whether they invoke these plugins and observers, remain
untested.

## Related pages

- [UI components in Luma](/docs/{{version}}/ui-components)
- [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)
- [requirejs-config.js](/docs/{{version}}/requirejs-config_js)
- [Add a custom shipping carrier](/docs/{{version}}/add-custom-shipping-carrier)
- [sales.xml](/docs/{{version}}/sales_xml)
- [payment.xml](/docs/{{version}}/payment_xml)
- [Add a vault-enabled payment method](/docs/{{version}}/add-a-vault-enabled-payment-method)
- [Content Security Policy](/docs/{{version}}/content-security-policy)
- [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack)

## Frequently asked questions

### Why doesn't my change to a checkout JavaScript file or mixin show up?

The browser caches static files, including the merged `requirejs-config.js`, for a year. In developer mode Mage-OS
serves your current files and writes `requirejs-config.js` again when you load the checkout, but a normal reload uses
the cached copies. Reload with the browser cache disabled, for example with the developer tools open and **Disable
cache** checked.

### Why is my new checkout field saved on the quote address but empty on the order?

A `fieldset.xml` entry for `sales_convert_quote_address` doesn't copy fields to the order address, because
`ToOrderAddress` only sets fields that `OrderAddressInterface` has a setter for. Copy the value in an observer on
`sales_model_service_quote_submit_before`, as in [Copy it to the order](#content-copy-it-to-the-order).

### Why doesn't my payment method appear in the checkout?

The method must be available on the server, with `active` and `can_use_checkout` set to `1`, and a renderer must be
registered for its exact code in `Magento_Checkout/js/model/payment/renderer-list`. A method without a matching renderer
isn't shown. The response of the shipping-information request lists the available methods, and
`require('Magento_Checkout/js/model/payment/renderer-list')()` in the console lists the registered renderers.

### Why are no payment methods shown after a reload on my custom step?

The payment methods arrive with the response of the shipping-information request. When the customer reloads the page
on your step, that request doesn't run, so your step's `navigate()` must load them with
`Magento_Checkout/js/action/get-payment-information`, as the payment step does.

### Why is my inline script blocked only on the checkout?

The checkout enforces the Content Security Policy and allows inline scripts only with a nonce, while the other
storefront pages use report-only mode. Render the script with `$secureRenderer`, or better, move the code into a
JavaScript module that you load with `text/x-magento-init`.
