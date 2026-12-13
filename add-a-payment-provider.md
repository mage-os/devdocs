---
description: Add a Mage-OS payment provider with the gateway adapter, authorize a test payment through REST, handle declines and check the order transaction.
keywords: Mage-OS, payment gateway, provider, payment method, Method Adapter, CommandPool, authorize, capture, payment-information, additional_data
---

# Add a payment provider

[TOC]

This tutorial registers `vendor_demo`, a payment method that authorizes an order through a local test
client. You can exercise the whole server-side flow through guest checkout without a payment account,
card data or an external request. The client can approve or decline. It never moves money.

> **Warning**
> Use an isolated development store. The example accepts a simulated approval from the caller. Never
> enable it on a live store or use the result to fulfill an order.

Start with an empty [Vendor_Module](/docs/{{version}}/module-development) and declare `Magento_Payment`
and `Magento_Sales` in the module's `sequence`. File paths below are relative to the module root.

## Choose a payment flow

| What the provider does | Mage-OS integration |
|---|---|
| Reserve the amount and settle later | Use `authorize` at checkout. Keep the authorization open for a later `capture` or `void`. |
| Charge immediately | Use the `authorize_capture` action and implement the sale or capture command used by the adapter. |
| Redirect the customer or ask for extra verification | Keep the order pending until a verified response confirms the result. Handle the browser return and provider notification separately. |
| Save a payment method | Exchange the provider's reusable token through [Vault](/docs/{{version}}/add-a-vault-enabled-payment-method). |

The example implements only the initial authorization. The payment action, `can_authorize` flag and command
pool entry below must agree. Advertising capture or refunds also requires the corresponding commands.

## Register the method

`etc/config.xml` defines the method under `payment/vendor_demo`. It starts disabled. A method doesn't need
a credit card type or a multishipping declaration in [payment.xml](/docs/{{version}}/payment_xml) to appear
in the list returned by the checkout API.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <payment>
            <vendor_demo>
                <active>0</active>
                <title>Demo authorization</title>
                <model>VendorDemoMethod</model>
                <is_gateway>1</is_gateway>
                <can_use_checkout>1</can_use_checkout>
                <payment_action>authorize</payment_action>
                <can_authorize>1</can_authorize>
            </vendor_demo>
        </payment>
    </default>
</config>
```

`etc/adminhtml/system.xml` exposes the switch under **Stores > Configuration > Sales > Payment Methods**.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="payment">
            <group id="vendor_demo" translate="label" sortOrder="900" showInDefault="1" showInWebsite="1">
                <label>Demo authorization</label>
                <field id="active" translate="label" type="select" sortOrder="10" showInDefault="1" showInWebsite="1">
                    <label>Enabled</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
            </group>
        </section>
    </system>
</config>
```

## Wire the adapter

The `model` in configuration is a virtual type of `Magento\Payment\Model\Method\Adapter`. In `etc/di.xml`,
give the adapter the same code as the configuration node. Its value handler reads settings for that code.
Its command pool selects a class by operation. The pool entries are class names, so they use `xsi:type="string"`.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="VendorDemoConfig" type="Magento\Payment\Gateway\Config\Config">
        <arguments>
            <argument name="methodCode" xsi:type="string">vendor_demo</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorDemoValue" type="Magento\Payment\Gateway\Config\ConfigValueHandler">
        <arguments>
            <argument name="configInterface" xsi:type="object">VendorDemoConfig</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorDemoValues" type="Magento\Payment\Gateway\Config\ValueHandlerPool">
        <arguments>
            <argument name="handlers" xsi:type="array">
                <item name="default" xsi:type="string">VendorDemoValue</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorDemoCommands" type="Magento\Payment\Gateway\Command\CommandPool">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="authorize" xsi:type="string">Vendor\Module\Gateway\Authorize</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorDemoMethod" type="Magento\Payment\Model\Method\Adapter">
        <arguments>
            <argument name="code" xsi:type="string">vendor_demo</argument>
            <argument name="formBlockType" xsi:type="string">Magento\Payment\Block\Form</argument>
            <argument name="infoBlockType" xsi:type="string">Magento\Payment\Block\Info</argument>
            <argument name="valueHandlerPool" xsi:type="object">VendorDemoValues</argument>
            <argument name="commandPool" xsi:type="object">VendorDemoCommands</argument>
        </arguments>
    </virtualType>
</config>
```

## Read checkout data

The method adapter dispatches `payment_method_assign_data_<code>` when it receives the payment details.
Register an observer in `etc/events.xml` so the REST area loads it too.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="payment_method_assign_data_vendor_demo">
        <observer name="vendor_demo_assign" instance="Vendor\Module\Observer\AssignDemoData"/>
    </event>
</config>
```

`Observer/AssignDemoData.php` takes only the test scenario from `additional_data`. A missing or unknown
value resets the choice to decline. Payment additional information can persist on the quote and order.
Never copy the entire request, raw card details or credentials into it.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Framework\Event\Observer;
use Magento\Payment\Observer\AbstractDataAssignObserver;

class AssignDemoData extends AbstractDataAssignObserver
{
    public function execute(Observer $observer): void
    {
        $data = $this->readDataArgument($observer)->getData('additional_data');
        $scenario = ($data['scenario'] ?? null) === 'approve' ? 'approve' : 'decline';
        $this->readPaymentModelArgument($observer)->setAdditionalInformation('scenario', $scenario);
    }
}
```

## Authorize the order

`Gateway/DemoClient.php` stands in for a provider's SDK. It returns an opaque transaction ID for an
approval. Declines have no transaction ID.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Gateway;

class DemoClient
{
    public function authorize(string $scenario, float $amount): ?string
    {
        if ($scenario !== 'approve' || $amount <= 0) {
            return null;
        }

        return 'demo-' . bin2hex(random_bytes(12));
    }
}
```

`Gateway/Authorize.php` receives a payment data object and the amount from the order payment operation.
It refuses to run outside developer mode. It leaves the transaction open because the provider hasn't
captured funds.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Gateway;

use Magento\Framework\App\State;
use Magento\Payment\Gateway\Command\CommandException;
use Magento\Payment\Gateway\CommandInterface;
use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Sales\Model\Order\Payment;

class Authorize implements CommandInterface
{
    public function __construct(
        private readonly State $state,
        private readonly DemoClient $client
    ) {
    }

    public function execute(array $commandSubject): void
    {
        $payment = SubjectReader::readPayment($commandSubject)->getPayment();
        if ($this->state->getMode() !== State::MODE_DEVELOPER || !$payment instanceof Payment) {
            throw new CommandException(__('Demo authorization is unavailable.'));
        }

        $id = $this->client->authorize(
            (string) $payment->getAdditionalInformation('scenario'),
            (float) SubjectReader::readAmount($commandSubject)
        );
        if ($id === null) {
            throw new CommandException(__('The demo provider declined the payment.'));
        }

        $payment->setTransactionId($id);
        $payment->setIsTransactionClosed(false);
    }
}
```

## Test through REST

Run these commands from the development store root.

```bash
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
bin/magento config:set payment/vendor_demo/active 1
bin/magento cache:flush
```

Use a fresh guest cart with an in-stock virtual product. Replace `CONSULT-30` with your own SKU or use
the [service product](/docs/{{version}}/add-a-custom-product-type). Set `BASE` to the store's REST base
URL, including the store code. For a physical product,
[submit shipping information](/docs/{{version}}/rest-apis#content-carts-and-checkout) before requesting
payment methods. The last response should include `vendor_demo`.

```bash
BASE=https://app.shop.test/rest/default
CART=$(curl -fsS -X POST "$BASE/V1/guest-carts" | tr -d '"')
curl -fsS "$BASE/V1/guest-carts/$CART/items" \
  -H 'Content-Type: application/json' \
  -d '{"cartItem":{"sku":"CONSULT-30","qty":1}}'
curl -fsS "$BASE/V1/guest-carts/$CART/payment-methods"
```

Start with a decline. Save the body as `payment.json` and adjust the address for the store's allowed countries.

```json
{
    "email": "casey@example.com",
    "paymentMethod": {
        "method": "vendor_demo",
        "additional_data": {"scenario": "decline"}
    },
    "billingAddress": {
        "firstname": "Casey",
        "lastname": "Example",
        "street": ["123 Example Street"],
        "city": "Austin",
        "region_id": 57,
        "postcode": "78701",
        "country_id": "US",
        "telephone": "5125550100"
    }
}
```

```bash
curl -i "$BASE/V1/guest-carts/$CART/payment-information" \
  -H 'Content-Type: application/json' --data-binary @payment.json
```

On Mage-OS 4.1.0 this returned HTTP 400 with `The demo provider declined the payment.` Change `decline`
to `approve` in the file and submit once on the same cart. The response contains the order entity ID.
Open the order in **Sales > Orders** and check **Transactions**.

On the test order the authorized amount was 49.00. The transaction ID started with `demo-`, the type
was **Authorization** and **Closed** was **No**. No payment had been captured. Disable the demo when you finish.

```bash
bin/magento config:set payment/vendor_demo/active 0
bin/magento cache:flush
```

## Connect a real provider

1. Replace the test scenario with the provider's hosted payment form or SDK. Use the provider's documented
   token exchange and lifetime. Keep secret credentials on the server in
   [encrypted configuration](/docs/{{version}}/best-practices-for-secure-development#content-store-secrets-encrypted).
2. Build the request from the order's amount, matching currency and merchant reference. Follow the
   provider's precision rules for that currency. Use a stable idempotency key for each operation and persist
   the provider reference. A timeout can mean the provider approved the request and the response was lost.
   Query its status before retrying.
3. Validate the response before updating the payment. For a larger integration, split the command into a
   request builder, transfer factory, client, validator and response handler. The
   [gateway example](/docs/{{version}}/add-a-vault-enabled-payment-method#content-the-methods-and-the-commands)
   shows how `Magento\Payment\Gateway\Command\GatewayCommand` connects them.
4. Implement capture, void and refund as needed. Test a partial capture, repeated notifications and a
   refund against the correct parent transaction. Authenticate callbacks according to the provider's
   protocol and verify the merchant, order, currency and amount before updating the order.
5. Add a [Luma renderer](/docs/{{version}}/customize-the-luma-checkout#content-payment-method-renderers)
   or the integration required by your checkout. The API registration alone doesn't render a form.
   For a headless checkout, map the provider input through the GraphQL schema and resolver.

## Related pages

- [Payment provider gateway](https://developer.adobe.com/commerce/php/development/payments-integrations/payment-gateway/)
- [Add a vault-enabled payment method](/docs/{{version}}/add-a-vault-enabled-payment-method)
- [REST APIs](/docs/{{version}}/rest-apis)
