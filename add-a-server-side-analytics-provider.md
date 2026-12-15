---
description: Send purchase and refund events from the Mage-OS server to an analytics service through a message queue, with a GA4 Measurement Protocol example.
keywords: Mage-OS, server-side analytics, server-side tracking, GA4, Google Analytics 4, Measurement Protocol, Magento_GoogleGtag, gtag.js, client_id, purchase event, refund event, checkout_submit_all_after, sales_order_creditmemo_save_commit_after, message queue, consumer, cookie restriction mode, consent
---

# Add a server-side analytics provider

[TOC]

The analytics modules of Mage-OS run in the browser: they print a script into the page, and the visitor's browser
sends the events to the analytics service. A server-side provider sends events from Mage-OS itself, so a purchase
counts even when the browser blocks the tracking script, and a refund made in the Admin reaches the analytics
service at all.

This page explains what Mage-OS ships, which events to observe, and the rules for sending events from the server
without slowing down or breaking checkout. It then builds `Vendor_ServerAnalytics`, a module with a provider pool and
one provider that sends `purchase` and `refund` events to the Google Analytics 4 (GA4) Measurement Protocol through a
message queue.

Every sample on this page was run on Mage-OS 4.0.0 in developer mode with Luma and RabbitMQ; Mage-OS 4.1.0 doesn't
change the code involved. The example sent its events to a local capture endpoint, never to Google; the GA4 side is
described from Google's documentation. The capture and queue were also
checked on Mage-OS 4.2.0 with Hyvä's Luma checkout fallback.

## What Mage-OS ships

| Module | Installed | What it does |
|--------|-----------|--------------|
| `Magento_GoogleGtag` | Yes | GA4 page views and the `purchase` event through gtag.js, and Google Ads conversions |
| `Magento_GoogleAnalytics` | Yes | Universal Analytics through analytics.js. Google stopped processing Universal Analytics data on July 1, 2023. |
| `Magento_GoogleAdwords` | Yes | The older Google Ads conversion snippet on the checkout success page |
| `Magento_AdminAnalytics` | Yes | Tracking of Admin usage. Off by default; see below. |
| `Magento_Analytics` and the `*Analytics` modules that depend on it | No | Advanced Reporting, an Adobe service. Mage-OS doesn't install these packages. |

None of them sends anything from the server. `bin/magento module:status` lists the first four as enabled on a
Mage-OS 4.2 store, and `composer.lock` contains `mage-os/module-google-gtag`, `mage-os/module-google-analytics`,
`mage-os/module-google-adwords` and `mage-os/module-admin-analytics`, but no `mage-os/module-analytics`. See
[What Mage-OS does not install](/docs/{{version}}/migrate-magento-open-source-to-mage-os#content-what-mage-os-does-not-install).

### GA4 in the browser: Magento_GoogleGtag

The settings are under **Stores > Configuration > Sales > Google API > Google GTag > Google Analytics4**:

| Path | Field | Default |
|------|-------|---------|
| `google/gtag/analytics4/active` | **Enable** | `0` |
| `google/gtag/analytics4/measurement_id` | **Measurement ID**, such as `G-XXXXXXXX` | Empty |

Both have store view scope. `etc/di.xml` marks the measurement ID as sensitive, so `app:config:dump` writes it to
`app/etc/env.php` instead of `app/etc/config.php`. Google Ads conversions have their own group, `google/gtag/adwords/*`.

While **Enable** is **Yes**, the layout handle `default` adds the block `google_gtag_analytics`
(`Magento\GoogleGtag\Block\Ga`, template `Magento_GoogleGtag::ga.phtml`) to `head.additional` on every storefront
page. The template prints a `text/x-magento-init` script that runs `Magento_GoogleGtag/js/google-analytics` with a
JSON configuration. The script checks cookie consent, loads `https://www.googletagmanager.com/gtag/js`, and calls
`gtag('config', <measurement ID>, {'anonymize_ip': true})`, which sends the page view.

The order data reaches the success page through an observer. `etc/frontend/events.xml` registers
`Magento\GoogleGtag\Observer\SetGoogleAnalyticsOnOrderSuccessPageViewObserver` for
`checkout_onepage_controller_success_action` and `multishipping_checkout_controller_success_action`. Both events
carry the IDs of the orders just placed, and the observer passes them to the block with `setOrderIds()`. The block's
`getOrdersTrackingData()` loads the orders and adds them to the JSON. On the test store, the success page of a guest
order for two units of one product, with a 10% cart discount, contained:

```json
{
  "isCookieRestrictionModeEnabled": false,
  "currentWebsite": 1,
  "cookieName": "user_allowed_save_cookie",
  "pageTrackingData": {"optPageUrl": "", "measurementId": "G-TEST12345"},
  "ordersTrackingData": {
    "products": [
      {"item_id": "product_dynamic_1", "item_name": "Simple Product 1", "affiliation": "Main Website Store",
       "price": 7.22, "quantity": 2}
    ],
    "orders": [
      {"transaction_id": "000000002", "value": 23, "tax": 0, "shipping": 10, "currency": "USD"}
    ]
  },
  "googleAnalyticsAvailable": true
}
```

The script sends `gtag('event', 'purchase', ...)` with the first entry of `orders` and all `products`. The
`transaction_id` is the order increment ID, and `value` is the grand total, including shipping and tax.

Everything depends on the browser:

- The event is sent only if the customer reaches the success page and the script loads. Ad blockers and tracking
  protection commonly block `googletagmanager.com`.
- With cookie restriction mode on (`web/cookie/cookie_restriction`), the script runs only if the cookie
  `user_allowed_save_cookie` holds `1` for the current website, which the Luma cookie notice sets.
- Refunds, cancellations and orders created in the Admin send nothing.
- `text/x-magento-init` needs RequireJS. On Luma it works; Hyvä doesn't load RequireJS, so this script doesn't run
  there. Check what your Hyvä setup uses for GA4.

### Universal Analytics, Admin usage and Advanced Reporting

`Magento_GoogleAnalytics` still adds its block `google_analytics` to every page and, with `google/analytics/active`
and an account number set, loads `analytics.js`. Universal Analytics no longer processes data, so leave it off and use
`Magento_GoogleGtag`.

`Magento_AdminAnalytics` adds a `tracking` block to every Admin page. In Mage-OS, its layout sets the argument
`tracking_url` to an empty string, so the Admin loads no tracking script, and `admin/usage/enabled` (**Stores >
Configuration > Advanced > Admin > Admin Usage > Enable Admin Usage Tracking**) is `0`, which also hides the pop-up that
asks for permission.

## Why send events from the server

The server knows every order, credit memo and cancellation. Sending those events from Mage-OS helps where the browser
can't:

- **Purchases that the browser misses:** the customer closes the tab before the success page, a payment provider's
  redirect never comes back, or an ad blocker stops gtag.js.
- **Events without a browser:** refunds and cancellations in the Admin, orders created in the Admin, and anything a
  cron job or an import does.
- **Control over the data:** the server decides which fields leave the shop, and secrets such as the GA4 API secret
  stay on the server.

The server can't replace the browser tag. Page views, sessions, traffic sources and campaign attribution come from the
browser. Run both, and give the server events the browser's client ID so that the analytics service joins them to
the visitor.

## Design rules

### Observe events that fire after the commit

An analytics event must describe an order that exists. Many order events fire before the order is saved or inside the
database transaction of the save. A temporary observer that logged `getTransactionLevel()` of the database connection
showed this for a guest order through REST, an invoice through `POST /V1/order/<id>/invoice` and a refund through
`POST /V1/order/<id>/refund`:

| Event | When | Transaction level | Order or document ID |
|-------|------|-------------------|----------------------|
| `sales_model_service_quote_submit_before` | Before the order is placed | 0 | Not set |
| `sales_order_place_after` | In `Order::place()`, before the order is saved | 0 | Not set |
| `sales_order_save_after` | After each save of an order | 1 | Set |
| `sales_order_save_commit_after` | After each committed save of an order | 0 | Set |
| `sales_model_service_quote_submit_success` | After the order is saved, before the quote is saved | 0 | Set |
| `checkout_submit_all_after` | Once per checkout, after the order and the quote are saved | 0 | Set |
| `sales_order_invoice_pay` | When an invoice is paid, before it's saved | 1 | Not set |
| `sales_order_invoice_save_commit_after` | After each committed save of an invoice | 0 | Set |
| `sales_order_creditmemo_refund` | Once per refund, before the credit memo is saved | 1 | Not set |
| `sales_order_creditmemo_save_commit_after` | After each committed save of a credit memo | 0 | Set |

Level 0 means the data is committed. The `_save_commit_after` events fire after the outermost transaction commits, but
they fire for every save: an order is saved again, for example, for each invoice and each credit memo. The
`isObjectNew()` flag doesn't help, because the sales resource models reset it right after the insert.

Use these events:

- **Purchase:** `checkout_submit_all_after`. `Magento\Quote\Model\QuoteManagement::placeOrder()` dispatches it for the
  storefront checkout, REST and GraphQL, `Magento\Sales\Model\AdminOrder\Create` for orders created in the Admin, and
  the PayPal Express controllers for their orders. Multishipping checkout dispatches it once with `orders`, an array,
  instead of `order`. Orders created with `POST /V1/orders` or by an import don't fire it.
- **Refund:** `sales_order_creditmemo_refund` to mark the credit memo, and `sales_order_creditmemo_save_commit_after`
  to publish a marked credit memo. The first fires once per refund, in the Admin and through the web API, but inside
  the transaction; the second fires after the commit.
- **Purchase on payment instead of on order:** the same pair for invoices, `sales_order_invoice_pay` and
  `sales_order_invoice_save_commit_after`.

[Events and observers](/docs/{{version}}/events) explains the commit events in general.

### Keep the HTTP call out of the request

Don't call the analytics API in the observer. A slow endpoint then delays the checkout, and an exception reaches the
customer. On the test store, an observer of `checkout_submit_all_after` that threw an exception made
`POST /V1/guest-carts/<cart-id>/payment-information` answer "An error occurred on the server. Please try to place the
order again.", although the order was saved and the cart closed. A customer who tries again places a second order.

Publish a small message instead, with the event name and the ID of the order or credit memo, and let a queue
consumer load the data and call the API. [Message queues](/docs/{{version}}/message-queues) explains publishers,
consumers and how cron starts them.

### Plan for failures

- **What fails:** the GA4 Measurement Protocol answers with a 2xx status whenever it receives a request, also for an
  invalid payload. Only network errors and server errors reach your code. Check payloads against the validation
  endpoint `/debug/mp/collect` while you develop; it returns `validationMessages`, and its events don't show up in
  reports.
- **Retries:** the consumer drops a message whose handler throws an exception; Mage-OS doesn't retry it, see
  [When a handler fails](/docs/{{version}}/message-queues#content-when-a-handler-fails). Catch the exception, publish
  the message again with a counter, and give up after a few attempts.
- **Isolation:** catch `\Throwable` per provider, so that one broken provider doesn't stop the others and a PHP error
  doesn't end the consumer process.
- **Timestamps:** send the time of the order or refund, not the time of sending. GA4 accepts events up to 72 hours
  in the past through `timestamp_micros`; events that should join gtag.js data must arrive within 48 hours.
- **Duplicates:** a request that timed out may still have reached the service, so a retry can send an event twice.
  GA4 deduplicates purchases by transaction ID (see below); for other events, accept the risk or keep the number of
  retries low.

### One interface, several providers

Define an interface for providers and inject the providers as an array through [di.xml](/docs/{{version}}/di_xml). The
consumer builds one neutral event from the order and passes it to each enabled provider, and each provider maps it to
its own API. Another module adds a provider with one `<item>` in its `etc/di.xml`. When a provider fails, retry only
that provider, so the others don't receive the event twice.

### Join server events to the browser visitor

GA4 attributes a Measurement Protocol event to a visitor through `client_id`, which must match the ID that the GA4 tag
on the website generated. The browser can read it with `gtag('get', '<measurement-id>', 'client_id', callback)`.
gtag.js also keeps it in the first-party cookie `_ga`, whose value looks like `GA1.1.1234567890.1765300000`; the last
two numbers are the client ID. Google doesn't document the cookie format, so validate it.

The server sees cookies only in requests from the browser. The last such request before the consumer runs is the one
that places the order, so read the client ID there and store it on the order. The Luma checkout places the order with
`POST /rest/<store>/V1/guest-carts/<cart-id>/payment-information` from the browser, which sends the cookies of the
store's domain. A headless frontend on another domain must send the client ID to Mage-OS itself, for example in a cart
attribute. For session attribution, GA4 also takes `session_id` in the event parameters, which gtag.js returns for
`gtag('get', '<measurement-id>', 'session_id', callback)`; the example on this page doesn't store it.

### Respect consent

With cookie restriction mode on (**Stores > Configuration > General > Web > Default Cookie Settings > Cookie
Restriction Mode**, `web/cookie/cookie_restriction`), Luma asks the visitor to accept cookies and stores the answer in
the cookie `user_allowed_save_cookie`. `Magento\Cookie\Helper\Cookie::isUserNotAllowSaveCookie()` returns `true` while
the mode is on and the visitor hasn't accepted. Magento_GoogleGtag doesn't load gtag.js for such a visitor.

The consumer runs without a request and can't read the cookie. Decide at checkout and store the decision on the order,
next to the client ID. Whether you may send an anonymous purchase without consent is a legal question; the example
sends nothing for such orders. If you use a consent management platform instead of the Mage-OS cookie notice, read its
consent state at the same place. The Measurement Protocol also takes a `consent` object with `ad_user_data` and
`ad_personalization` (`GRANTED` or `DENIED`) for the use of the event in advertising.

### Avoid duplicate purchases

When the browser tag and the server both send a purchase, GA4 deduplicates purchase events with the same transaction
ID from the same user, according to Google's help on ecommerce measurement. Use the order increment ID as
`transaction_id`, as Magento_GoogleGtag does, and the browser's client ID. Never send an empty or shared transaction
ID: GA4 would merge unrelated purchases into one.

Values can still differ. Google's reference defines `value` as the sum of `price * quantity` of the items, without tax
and shipping; Magento_GoogleGtag sends the grand total. For a service that doesn't deduplicate, send purchases from one
side only.

### Keep personal data out

Send what the report needs: the transaction ID, amounts, currency, SKUs, product names and quantities, plus the client
ID, a pseudonymous ID that gtag.js generated. Don't send names, email addresses, phone numbers, postal addresses or IP
addresses. GA4's `user_data` takes user-provided data for Google's matching features only as normalized,
SHA-256-hashed, hex-encoded values, and only if your privacy policy and consent allow it. The example sends none of
it, and no `user_id`.

## Build Vendor_ServerAnalytics

`Vendor_ServerAnalytics` follows the rules above:

- At checkout, it stores the client ID from the `_ga` cookie and the consent decision on the order.
- After the commit, it publishes a message for each placed order and each refund.
- A queue consumer turns the message into a neutral `AnalyticsEvent` and passes it to every enabled provider in a DI
  pool. Failed providers get the message again, up to a configurable number of attempts.
- The only provider sends `purchase` and `refund` events to the GA4 Measurement Protocol. Its endpoint URL is
  configurable and its API secret is stored encrypted.

The module lives in `app/code/Vendor/ServerAnalytics`:

```text
app/code/Vendor/ServerAnalytics/
├── Api/
│   └── ProviderInterface.php
├── Model/
│   ├── Provider/
│   │   └── Ga4MeasurementProtocol.php
│   ├── AnalyticsEvent.php
│   ├── Consumer.php
│   ├── EventBuilder.php
│   └── EventPublisher.php
├── Observer/
│   ├── CaptureClientId.php
│   ├── MarkRefund.php
│   ├── PublishPurchase.php
│   └── PublishRefund.php
├── etc/
│   ├── adminhtml/
│   │   └── system.xml
│   ├── frontend/
│   │   └── events.xml
│   ├── graphql/
│   │   └── events.xml
│   ├── webapi_rest/
│   │   └── events.xml
│   ├── acl.xml
│   ├── communication.xml
│   ├── config.xml
│   ├── db_schema.xml
│   ├── db_schema_whitelist.json
│   ├── di.xml
│   ├── events.xml
│   ├── module.xml
│   ├── queue_consumer.xml
│   ├── queue_publisher.xml
│   └── queue_topology.xml
├── composer.json
└── registration.php
```

### Module files

[Module development](/docs/{{version}}/module-development) explains these files. `registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_ServerAnalytics', __DIR__);
```

`composer.json`:

```json
{
    "name": "vendor/module-server-analytics",
    "description": "Sends purchase and refund events from the server to analytics providers",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "magento/framework": "^103.0",
        "magento/framework-message-queue": "^100.4",
        "magento/module-config": "^101.2",
        "magento/module-cookie": "^100.4",
        "magento/module-sales": "^103.0",
        "magento/module-store": "^101.1"
    },
    "autoload": {
        "files": [
            "registration.php"
        ],
        "psr-4": {
            "Vendor\\ServerAnalytics\\": ""
        }
    }
}
```

`etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_ServerAnalytics">
        <sequence>
            <module name="Magento_Cookie"/>
            <module name="Magento_Sales"/>
        </sequence>
    </module>
</config>
```

### Store the client ID and the consent on the order

Two columns on `sales_order` keep what the browser knew at checkout. [db_schema.xml](/docs/{{version}}/db_schema_xml)
describes the format. `etc/db_schema.xml`:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="sales_order" resource="sales">
        <column xsi:type="varchar" name="vendor_analytics_client_id" length="64" nullable="true"
                comment="Analytics client ID of the browser"/>
        <column xsi:type="smallint" name="vendor_analytics_consent" unsigned="true" nullable="true"
                comment="Analytics consent at checkout"/>
    </table>
</schema>
```

Generate `etc/db_schema_whitelist.json` with
`bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_ServerAnalytics`. The order resource model
saves every key of the order's data that has a column, so `setData()` on the order is enough.

The observer runs on `sales_model_service_quote_submit_before`, which passes the new order before it's saved. It
asks the cookie helper for consent, and takes the client ID from the `_ga` cookie only if it has the expected format.
`Observer/CaptureClientId.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Observer;

use Magento\Cookie\Helper\Cookie;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Magento\Framework\Stdlib\CookieManagerInterface;

class CaptureClientId implements ObserverInterface
{
    public function __construct(
        private readonly CookieManagerInterface $cookieManager,
        private readonly Cookie $cookieHelper
    ) {
    }

    public function execute(Observer $observer): void
    {
        $order = $observer->getEvent()->getOrder();
        if ($this->cookieHelper->isUserNotAllowSaveCookie()) {
            $order->setData('vendor_analytics_consent', 0);
            return;
        }
        $order->setData('vendor_analytics_consent', 1);

        // gtag.js stores GA1.<n>.<random>.<timestamp>; the client ID is <random>.<timestamp>.
        $cookie = (string) $this->cookieManager->getCookie('_ga');
        if (preg_match('/^GA\d+\.\d+\.(\d+\.\d+)$/', $cookie, $matches)) {
            $order->setData('vendor_analytics_client_id', $matches[1]);
        }
    }
}
```

Register it only in the areas where a browser places orders, so that an Admin user's own `_ga` cookie never ends up on
an order created in the Admin. `etc/webapi_rest/events.xml` covers the Luma checkout:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="sales_model_service_quote_submit_before">
        <observer name="vendor_server_analytics_capture"
                  instance="Vendor\ServerAnalytics\Observer\CaptureClientId"/>
    </event>
</config>
```

`etc/graphql/events.xml` (GraphQL `placeOrder`) and `etc/frontend/events.xml` (checkouts that place the order in a
storefront controller, such as multishipping) have the same content. [events.xml](/docs/{{version}}/events_xml) lists
the area files.

Check the request that places the order. With Hyvä Default 1.5.7 and
Luma Checkout 1.1.7, the REST checkout sent a test `_ga` cookie. The order
stored the last two components as `vendor_analytics_client_id`, recorded
consent and queued one `vendor_server_analytics.event` message. No GA4
credentials were needed to check the queue. Hyvä Checkout was not tested.

### Configuration

The settings go into their own section under **Stores > Configuration > Sales > Server-side Analytics**.
[system.xml](/docs/{{version}}/system_xml) describes the format. The API secret is an `obscure` field with the backend
model `Magento\Config\Model\Config\Backend\Encrypted`, which encrypts the value before it's saved and shows `******` in
the form. `etc/adminhtml/system.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="vendor_server_analytics" translate="label" sortOrder="350" showInDefault="1"
                 showInWebsite="1" showInStore="1">
            <label>Server-side Analytics</label>
            <tab>sales</tab>
            <resource>Vendor_ServerAnalytics::config</resource>
            <group id="general" translate="label" sortOrder="10" showInDefault="1" showInWebsite="1"
                   showInStore="1">
                <label>General</label>
                <field id="enabled" translate="label" type="select" sortOrder="10" showInDefault="1"
                       showInWebsite="1" showInStore="1">
                    <label>Send Events from the Server</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
                <field id="max_attempts" translate="label comment" type="text" sortOrder="20" showInDefault="1">
                    <label>Attempts per Event</label>
                    <comment>How often the consumer tries to send an event to a provider before it gives up.</comment>
                    <validate>required-entry validate-digits validate-greater-than-zero</validate>
                </field>
            </group>
            <group id="ga4" translate="label" sortOrder="20" showInDefault="1" showInWebsite="1" showInStore="1">
                <label>Google Analytics 4 Measurement Protocol</label>
                <field id="active" translate="label" type="select" sortOrder="10" showInDefault="1"
                       showInWebsite="1" showInStore="1">
                    <label>Enable</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
                <field id="measurement_id" translate="label comment" type="text" sortOrder="20" showInDefault="1"
                       showInWebsite="1" showInStore="1">
                    <label>Measurement ID</label>
                    <comment>The web data stream of the storefront's GA4 tag, such as G-XXXXXXXX.</comment>
                    <depends>
                        <field id="active">1</field>
                    </depends>
                </field>
                <field id="api_secret" translate="label comment" type="obscure" sortOrder="30" showInDefault="1"
                       showInWebsite="1" showInStore="1">
                    <label>API Secret</label>
                    <comment>Created in GA4 under Admin, Data streams, Measurement Protocol API secrets.</comment>
                    <backend_model>Magento\Config\Model\Config\Backend\Encrypted</backend_model>
                    <depends>
                        <field id="active">1</field>
                    </depends>
                </field>
                <field id="endpoint" translate="label comment" type="text" sortOrder="40" showInDefault="1"
                       showInWebsite="1" showInStore="1">
                    <label>Endpoint URL</label>
                    <comment>Use https://region1.google-analytics.com/mp/collect to collect in the EU.</comment>
                    <validate>required-entry validate-url</validate>
                    <depends>
                        <field id="active">1</field>
                    </depends>
                </field>
            </group>
        </section>
    </system>
</config>
```

The section needs its own ACL resource, see [acl.xml](/docs/{{version}}/acl_xml). `etc/acl.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Acl/etc/acl.xsd">
    <acl>
        <resources>
            <resource id="Magento_Backend::admin">
                <resource id="Magento_Backend::stores">
                    <resource id="Magento_Backend::stores_settings">
                        <resource id="Magento_Config::config">
                            <resource id="Vendor_ServerAnalytics::config" title="Server-side Analytics"/>
                        </resource>
                    </resource>
                </resource>
            </resource>
        </resources>
    </acl>
</config>
```

`etc/config.xml` sets the defaults. The `backend_model` attribute on `api_secret` makes
`ScopeConfigInterface::getValue()` return the decrypted value. Without it, the provider got the encrypted string
`0:3:...`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <vendor_server_analytics>
            <general>
                <enabled>0</enabled>
                <max_attempts>3</max_attempts>
            </general>
            <ga4>
                <active>0</active>
                <api_secret backend_model="Magento\Config\Model\Config\Backend\Encrypted"/>
                <endpoint>https://www.google-analytics.com/mp/collect</endpoint>
            </ga4>
        </vendor_server_analytics>
    </default>
</config>
```

### The event and the provider interface

The consumer hands every provider the same object. It holds no names or contact data: the client ID is the
pseudonymous ID that gtag.js generated, and the transaction ID is the order increment ID. `Model/AnalyticsEvent.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Model;

class AnalyticsEvent
{
    /**
     * @param string $name purchase or refund
     * @param int $storeId
     * @param string|null $clientId The browser's analytics client ID, if known
     * @param string $transactionId The order increment ID
     * @param string $currency
     * @param float $value Sum of price * quantity of the items
     * @param float $tax
     * @param float $shipping
     * @param array<int, array{sku: string, name: string, price: float, discount: float, quantity: float}> $items
     *        Unit prices after discount, without tax
     * @param int $timestamp Unix time of the order or the refund
     */
    public function __construct(
        public readonly string $name,
        public readonly int $storeId,
        public readonly ?string $clientId,
        public readonly string $transactionId,
        public readonly string $currency,
        public readonly float $value,
        public readonly float $tax,
        public readonly float $shipping,
        public readonly array $items,
        public readonly int $timestamp
    ) {
    }
}
```

`Api/ProviderInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Api;

use Vendor\ServerAnalytics\Model\AnalyticsEvent;

interface ProviderInterface
{
    /**
     * Whether the provider sends events for orders of this store view.
     */
    public function isEnabled(int $storeId): bool;

    /**
     * Send the event. Throw an exception if it may not have arrived, so that the consumer retries.
     */
    public function send(AnalyticsEvent $event): void;
}
```

### The GA4 provider

The provider maps the event to a Measurement Protocol request: a `POST` to the endpoint with `measurement_id` and
`api_secret` in the query string and a JSON body with `client_id`, `timestamp_micros` and the event with its
parameters. It uses short timeouts, because a hanging endpoint would hold up the whole queue, and throws an exception
for anything but a 2xx answer. An event without a client ID from the browser gets a random one, which counts the
purchase without joining it to a visitor. `Model/Provider/Ga4MeasurementProtocol.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Model\Provider;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Exception\LocalizedException;
use Magento\Framework\HTTP\Client\CurlFactory;
use Magento\Framework\Serialize\Serializer\Json;
use Magento\Store\Model\ScopeInterface;
use Vendor\ServerAnalytics\Api\ProviderInterface;
use Vendor\ServerAnalytics\Model\AnalyticsEvent;

class Ga4MeasurementProtocol implements ProviderInterface
{
    private const XML_PATH = 'vendor_server_analytics/ga4/';

    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig,
        private readonly CurlFactory $curlFactory,
        private readonly Json $json
    ) {
    }

    public function isEnabled(int $storeId): bool
    {
        return $this->scopeConfig->isSetFlag(self::XML_PATH . 'active', ScopeInterface::SCOPE_STORE, $storeId)
            && $this->getConfig('measurement_id', $storeId) !== ''
            && $this->getConfig('api_secret', $storeId) !== '';
    }

    public function send(AnalyticsEvent $event): void
    {
        $url = $this->getConfig('endpoint', $event->storeId) . '?' . http_build_query([
            'measurement_id' => $this->getConfig('measurement_id', $event->storeId),
            'api_secret' => $this->getConfig('api_secret', $event->storeId),
        ]);

        $curl = $this->curlFactory->create();
        $curl->setOption(CURLOPT_CONNECTTIMEOUT, 2);
        $curl->setTimeout(5);
        $curl->addHeader('Content-Type', 'application/json');
        $curl->post($url, $this->json->serialize($this->buildPayload($event)));

        $status = $curl->getStatus();
        if ($status < 200 || $status > 299) {
            throw new LocalizedException(__('The Measurement Protocol answered with HTTP %1.', $status));
        }
    }

    private function buildPayload(AnalyticsEvent $event): array
    {
        $items = [];
        foreach ($event->items as $item) {
            $items[] = [
                'item_id' => $item['sku'],
                'item_name' => $item['name'],
                'price' => $item['price'],
                'discount' => $item['discount'],
                'quantity' => (int) $item['quantity'],
            ];
        }

        return [
            // Without a client ID from the browser, the event isn't joined to a visitor.
            'client_id' => $event->clientId ?? random_int(1000000000, 2147483647) . '.' . $event->timestamp,
            'timestamp_micros' => $event->timestamp * 1000000,
            'events' => [
                [
                    'name' => $event->name,
                    'params' => [
                        'transaction_id' => $event->transactionId,
                        'currency' => $event->currency,
                        'value' => $event->value,
                        'tax' => $event->tax,
                        'shipping' => $event->shipping,
                        'items' => $items,
                    ],
                ],
            ],
        ];
    }

    private function getConfig(string $field, int $storeId): string
    {
        return (string) $this->scopeConfig->getValue(self::XML_PATH . $field, ScopeInterface::SCOPE_STORE, $storeId);
    }
}
```

### The queue message

A message holds only the event name, the ID of the order or credit memo, the provider code for a retry and the attempt
number, as a JSON string such as `{"name":"purchase","entity_id":81,"provider":"","attempt":1}`. The consumer loads
the current data when it runs. A `string` topic needs no data interface and its PHPDoc; the consumer decodes the JSON
itself. [Message queues](/docs/{{version}}/message-queues) explains the four files.

`etc/communication.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Communication/etc/communication.xsd">
    <topic name="vendor_server_analytics.event" request="string"/>
</config>
```

`etc/queue_publisher.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/publisher.xsd">
    <publisher topic="vendor_server_analytics.event"/>
</config>
```

`etc/queue_topology.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/topology.xsd">
    <exchange name="magento">
        <binding id="vendorServerAnalyticsEvent" topic="vendor_server_analytics.event"
                 destination="vendor_server_analytics.event"/>
    </exchange>
</config>
```

`etc/queue_consumer.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/consumer.xsd">
    <consumer name="vendor_server_analytics.event" queue="vendor_server_analytics.event"
              handler="Vendor\ServerAnalytics\Model\Consumer::process"/>
</config>
```

### Publish after the commit

`EventPublisher` checks the store's **Send Events from the Server** setting and the consent stored on the order, so
that no message is queued for an order without consent. The consumer also uses it to queue retries.
`Model/EventPublisher.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\MessageQueue\PublisherInterface;
use Magento\Framework\Serialize\Serializer\Json;
use Magento\Sales\Api\Data\OrderInterface;
use Magento\Store\Model\ScopeInterface;

class EventPublisher
{
    private const TOPIC = 'vendor_server_analytics.event';

    public function __construct(
        private readonly PublisherInterface $publisher,
        private readonly ScopeConfigInterface $scopeConfig,
        private readonly Json $json
    ) {
    }

    /**
     * Queue an event for all providers, unless the store doesn't send events or the customer didn't consent.
     */
    public function publishForOrder(string $name, int $entityId, OrderInterface $order): void
    {
        $enabled = $this->scopeConfig->isSetFlag(
            'vendor_server_analytics/general/enabled',
            ScopeInterface::SCOPE_STORE,
            $order->getStoreId()
        );
        if ($enabled && (string) $order->getData('vendor_analytics_consent') !== '0') {
            $this->publish($name, $entityId, '', 1);
        }
    }

    /**
     * Queue an event for one provider ($provider) or for all of them ('').
     */
    public function publish(string $name, int $entityId, string $provider, int $attempt): void
    {
        $this->publisher->publish(self::TOPIC, $this->json->serialize([
            'name' => $name,
            'entity_id' => $entityId,
            'provider' => $provider,
            'attempt' => $attempt,
        ]));
    }
}
```

`Observer/PublishPurchase.php` handles both shapes of `checkout_submit_all_after`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Vendor\ServerAnalytics\Model\EventPublisher;

class PublishPurchase implements ObserverInterface
{
    public function __construct(
        private readonly EventPublisher $eventPublisher
    ) {
    }

    public function execute(Observer $observer): void
    {
        // Multishipping checkout passes 'orders', every other checkout 'order'.
        $orders = $observer->getEvent()->getOrders() ?: [$observer->getEvent()->getOrder()];
        foreach (array_filter($orders) as $order) {
            $this->eventPublisher->publishForOrder('purchase', (int) $order->getEntityId(), $order);
        }
    }
}
```

Refunds take two observers. `Observer/MarkRefund.php` runs on `sales_order_creditmemo_refund`, inside the
transaction:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;

class MarkRefund implements ObserverInterface
{
    public function execute(Observer $observer): void
    {
        // Runs inside the refund transaction; PublishRefund queues the event after the commit.
        $observer->getEvent()->getCreditmemo()->setData('vendor_analytics_refund', true);
    }
}
```

`Observer/PublishRefund.php` runs after each committed save of a credit memo and publishes only a marked one:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Vendor\ServerAnalytics\Model\EventPublisher;

class PublishRefund implements ObserverInterface
{
    public function __construct(
        private readonly EventPublisher $eventPublisher
    ) {
    }

    public function execute(Observer $observer): void
    {
        $creditmemo = $observer->getEvent()->getCreditmemo();
        if (!$creditmemo->getData('vendor_analytics_refund')) {
            return;
        }
        $creditmemo->unsetData('vendor_analytics_refund');
        $this->eventPublisher->publishForOrder('refund', (int) $creditmemo->getEntityId(), $creditmemo->getOrder());
    }
}
```

`etc/events.xml` registers the three observers in all areas, because orders and refunds happen in the storefront, the
web API and the Admin:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="checkout_submit_all_after">
        <observer name="vendor_server_analytics_purchase"
                  instance="Vendor\ServerAnalytics\Observer\PublishPurchase"/>
    </event>
    <event name="sales_order_creditmemo_refund">
        <observer name="vendor_server_analytics_mark_refund" instance="Vendor\ServerAnalytics\Observer\MarkRefund"/>
    </event>
    <event name="sales_order_creditmemo_save_commit_after">
        <observer name="vendor_server_analytics_refund" instance="Vendor\ServerAnalytics\Observer\PublishRefund"/>
    </event>
</config>
```

### Build and send the event in the consumer

`EventBuilder` loads the order or the credit memo and builds the event. It leaves out the child rows of configurable
and bundle products, sets the item price to the unit price after discount with the discount per unit next to it, and
computes `value` as the sum of `price * quantity`, as Google's reference defines it. Tax and shipping go into their
own fields. `Model/EventBuilder.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Model;

use Magento\Framework\Exception\NoSuchEntityException;
use Magento\Sales\Api\CreditmemoRepositoryInterface;
use Magento\Sales\Api\Data\OrderInterface;
use Magento\Sales\Api\OrderRepositoryInterface;

class EventBuilder
{
    public function __construct(
        private readonly OrderRepositoryInterface $orderRepository,
        private readonly CreditmemoRepositoryInterface $creditmemoRepository
    ) {
    }

    /**
     * @throws NoSuchEntityException
     */
    public function build(string $name, int $entityId): AnalyticsEvent
    {
        return $name === 'refund' ? $this->buildRefund($entityId) : $this->buildPurchase($entityId);
    }

    private function buildPurchase(int $orderId): AnalyticsEvent
    {
        $order = $this->orderRepository->get($orderId);
        $items = [];
        foreach ($order->getItems() as $item) {
            if (!$item->getParentItemId()) {
                $items[] = $this->item(
                    (string) $item->getSku(),
                    (string) $item->getName(),
                    (float) $item->getPrice(),
                    (float) $item->getDiscountAmount(),
                    (float) $item->getQtyOrdered()
                );
            }
        }
        return $this->event(
            'purchase',
            $order,
            $items,
            (float) $order->getTaxAmount(),
            (float) $order->getShippingAmount(),
            (string) $order->getCreatedAt()
        );
    }

    private function buildRefund(int $creditmemoId): AnalyticsEvent
    {
        $creditmemo = $this->creditmemoRepository->get($creditmemoId);
        $order = $this->orderRepository->get((int) $creditmemo->getOrderId());
        $childItemIds = [];
        foreach ($order->getItems() as $orderItem) {
            if ($orderItem->getParentItemId()) {
                $childItemIds[] = (int) $orderItem->getItemId();
            }
        }
        $items = [];
        foreach ($creditmemo->getItems() as $item) {
            if ((float) $item->getQty() > 0 && !in_array((int) $item->getOrderItemId(), $childItemIds, true)) {
                $items[] = $this->item(
                    (string) $item->getSku(),
                    (string) $item->getName(),
                    (float) $item->getPrice(),
                    (float) $item->getDiscountAmount(),
                    (float) $item->getQty()
                );
            }
        }
        return $this->event(
            'refund',
            $order,
            $items,
            (float) $creditmemo->getTaxAmount(),
            (float) $creditmemo->getShippingAmount(),
            (string) $creditmemo->getCreatedAt()
        );
    }

    private function item(string $sku, string $name, float $price, float $rowDiscount, float $qty): array
    {
        $discount = $qty > 0 ? $rowDiscount / $qty : 0.0;
        return [
            'sku' => $sku,
            'name' => $name,
            'price' => round($price - $discount, 2),
            'discount' => round($discount, 2),
            'quantity' => $qty,
        ];
    }

    private function event(
        string $name,
        OrderInterface $order,
        array $items,
        float $tax,
        float $shipping,
        string $createdAt
    ): AnalyticsEvent {
        $value = 0.0;
        foreach ($items as $item) {
            $value += $item['price'] * $item['quantity'];
        }
        $clientId = $order->getData('vendor_analytics_client_id');
        return new AnalyticsEvent(
            $name,
            (int) $order->getStoreId(),
            $clientId ? (string) $clientId : null,
            (string) $order->getIncrementId(),
            (string) $order->getOrderCurrencyCode(),
            round($value, 2),
            round($tax, 2),
            round($shipping, 2),
            $items,
            (new \DateTimeImmutable($createdAt, new \DateTimeZone('UTC')))->getTimestamp()
        );
    }
}
```

The consumer sends the event to each enabled provider, or only to the provider named in a retry message. It catches
`\Throwable`, logs a warning and queues the message for that provider again, until **Attempts per Event** is reached;
then it logs the event as critical. An order that no longer exists is logged and skipped. `Model/Consumer.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\ServerAnalytics\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Exception\NoSuchEntityException;
use Magento\Framework\Serialize\Serializer\Json;
use Psr\Log\LoggerInterface;
use Vendor\ServerAnalytics\Api\ProviderInterface;

class Consumer
{
    /**
     * @param ProviderInterface[] $providers Keyed by provider code
     */
    public function __construct(
        private readonly EventBuilder $eventBuilder,
        private readonly EventPublisher $eventPublisher,
        private readonly ScopeConfigInterface $scopeConfig,
        private readonly Json $json,
        private readonly LoggerInterface $logger,
        private readonly array $providers = []
    ) {
    }

    public function process(string $message): void
    {
        $data = $this->json->unserialize($message);
        try {
            $event = $this->eventBuilder->build($data['name'], $data['entity_id']);
        } catch (NoSuchEntityException $e) {
            $this->logger->warning('Server analytics: ' . $e->getMessage(), $data);
            return;
        }

        foreach ($this->providers as $code => $provider) {
            if (($data['provider'] !== '' && $data['provider'] !== $code) || !$provider->isEnabled($event->storeId)) {
                continue;
            }
            try {
                $provider->send($event);
                $this->logger->info(
                    sprintf('Server analytics: sent %s of order %s to %s', $event->name, $event->transactionId, $code)
                );
            } catch (\Throwable $e) {
                $this->retry($data, $code, $e);
            }
        }
    }

    private function retry(array $data, string $code, \Throwable $error): void
    {
        $context = array_merge($data, ['provider' => $code, 'error' => $error->getMessage()]);
        $maxAttempts = (int) $this->scopeConfig->getValue('vendor_server_analytics/general/max_attempts');
        if ($data['attempt'] >= $maxAttempts) {
            $this->logger->critical('Server analytics: giving up', $context);
            return;
        }
        $this->logger->warning('Server analytics: will retry', $context);
        $this->eventPublisher->publish($data['name'], $data['entity_id'], $code, $data['attempt'] + 1);
    }
}
```

`etc/di.xml` fills the provider pool and marks the API secret as sensitive. On the test store, `app:config:dump` then
wrote the encrypted secret to `app/etc/env.php`, not to `app/etc/config.php`, which is usually in version control:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Vendor\ServerAnalytics\Model\Consumer">
        <arguments>
            <argument name="providers" xsi:type="array">
                <item name="ga4" xsi:type="object">Vendor\ServerAnalytics\Model\Provider\Ga4MeasurementProtocol</item>
            </argument>
        </arguments>
    </type>
    <type name="Magento\Config\Model\Config\TypePool">
        <arguments>
            <argument name="sensitive" xsi:type="array">
                <item name="vendor_server_analytics/ga4/api_secret" xsi:type="string">1</item>
            </argument>
        </arguments>
    </type>
</config>
```

Another module adds a provider with an `<item>` in the `providers` argument of `Vendor\ServerAnalytics\Model\Consumer`
in its own `etc/di.xml`, and a configuration group of its own.

### Enable the module

```bash
bin/magento module:enable Vendor_ServerAnalytics
bin/magento setup:upgrade
bin/magento queue:consumers:list | grep vendor_server_analytics
```

`setup:upgrade` adds the two columns to `sales_order` and, on RabbitMQ, creates the queue
`vendor_server_analytics.event`. The last command prints the consumer's name, `vendor_server_analytics.event`.

### Test against a local capture endpoint

Don't test against Google. A small PHP script can stand in for the endpoint: it logs each request and answers `204`,
or `503` while a file `mp-capture.fail` exists. Save it as `mp-capture.php` in an empty directory outside the project,
such as `/tmp/mp-capture`, on the machine or container where the consumer runs. With Warden, that's the `php-fpm`
container (`warden shell`):

```php
<?php

declare(strict_types=1);

// Stands in for the Measurement Protocol: logs each request and answers 204, or 503 while mp-capture.fail exists.
$status = is_file(__DIR__ . '/mp-capture.fail') ? 503 : 204;
$entry = sprintf("%s %s -> %d\n%s\n", $_SERVER['REQUEST_METHOD'], $_SERVER['REQUEST_URI'], $status, file_get_contents('php://input'));
file_put_contents(__DIR__ . '/mp-capture.log', $entry, FILE_APPEND);
http_response_code($status);
```

Start it with PHP's built-in web server, in a shell of its own:

```bash
cd /tmp/mp-capture
php -S 127.0.0.1:8099 mp-capture.php
```

Then turn on the module for the default scope and point the GA4 provider to the script. `config:set` runs the field's
backend model, so the API secret is stored encrypted: `core_config_data` holds a value that starts with `0:3:`, and
`bin/magento config:show vendor_server_analytics/ga4/api_secret` prints `******`.

```bash
bin/magento config:set vendor_server_analytics/general/enabled 1
bin/magento config:set vendor_server_analytics/ga4/active 1
bin/magento config:set vendor_server_analytics/ga4/measurement_id G-TEST12345
bin/magento config:set vendor_server_analytics/ga4/api_secret <api-secret>
bin/magento config:set vendor_server_analytics/ga4/endpoint http://127.0.0.1:8099/mp/collect
```

The same settings are in the Admin under **Stores > Configuration > Sales > Server-side Analytics**. For production,
set **Endpoint URL** back to `https://www.google-analytics.com/mp/collect`, or to
`https://region1.google-analytics.com/mp/collect` to collect in the EU, and use the measurement ID of the web data
stream that the storefront's tag uses.

### Send a purchase

Place a guest order through the REST API, the way the Luma checkout does, with a `_ga` cookie in the last request.
The cart ID is the masked ID that `POST /V1/guest-carts` returns; `<sku>` is a simple product of your store:

```bash
STORE=https://app.shop.test/rest/default/V1
CART=$(curl -s -X POST "$STORE/guest-carts" | tr -d '"')
curl -s -X POST "$STORE/guest-carts/$CART/items" -H 'Content-Type: application/json' \
     -d "{\"cartItem\":{\"sku\":\"<sku>\",\"qty\":2,\"quote_id\":\"$CART\"}}"
ADDRESS='{"firstname":"Jane","lastname":"Doe","street":["1 Example Street"],"city":"Austin","region_id":57,
  "postcode":"78701","country_id":"US","telephone":"5125550100","email":"jane.doe@example.com"}'
curl -s -X POST "$STORE/guest-carts/$CART/shipping-information" -H 'Content-Type: application/json' \
     -d "{\"addressInformation\":{\"shipping_address\":$ADDRESS,\"billing_address\":$ADDRESS,
         \"shipping_carrier_code\":\"flatrate\",\"shipping_method_code\":\"flatrate\"}}"
curl -s -X POST "$STORE/guest-carts/$CART/payment-information" -H 'Content-Type: application/json' \
     -b '_ga=GA1.1.1234567890.1765300000' \
     -d "{\"email\":\"jane.doe@example.com\",\"paymentMethod\":{\"method\":\"checkmo\"},\"billingAddress\":$ADDRESS}"
```

The last request returns the order ID. The order carries the client ID and the consent:

```sql
SELECT increment_id, vendor_analytics_client_id, vendor_analytics_consent
FROM sales_order ORDER BY entity_id DESC LIMIT 1;
```

```text
increment_id    vendor_analytics_client_id    vendor_analytics_consent
000000001       1234567890.1765300000         1
```

The message waits in the queue: `rabbitmqctl list_queues name messages_ready consumers` showed
`vendor_server_analytics.event` with one ready message and no consumer. Run the consumer for one message:

```bash
bin/magento queue:consumers:start vendor_server_analytics.event --max-messages=1
```

`/tmp/mp-capture/mp-capture.log` shows the request, here with the JSON body formatted:

```text
POST /mp/collect?measurement_id=G-TEST12345&api_secret=<api-secret> -> 204
{
  "client_id": "1234567890.1765300000",
  "timestamp_micros": 1796857975000000,
  "events": [
    {
      "name": "purchase",
      "params": {
        "transaction_id": "000000001",
        "currency": "USD",
        "value": 13,
        "tax": 0,
        "shipping": 10,
        "items": [
          {"item_id": "product_dynamic_1", "item_name": "Simple Product 1", "price": 6.5, "discount": 0.72, "quantity": 2}
        ]
      }
    }
  ]
}
```

and `var/log/system.log`:

```text
[2026-12-09T23:13:00.353772+00:00] main.INFO: Server analytics: sent purchase of order 000000001 to ga4 [] []
```

The test store gives 10% off the cart: the item costs 7.22, so its price after discount is 6.50 and `value` is 13.
`timestamp_micros` is the order's `created_at`. The success page of the same kind of order showed
`"value": 23`, the grand total, in Magento_GoogleGtag's data.

Orders placed through GraphQL `placeOrder` and through the storefront controller `checkout/onepage/saveOrder` got
the client ID from their `_ga` cookie as well. In production, cron starts the consumer, see
[Cron and consumers](/docs/{{version}}/message-queues#content-cron-and-consumers).

### Send a refund

Invoice the order and refund one of the two items through the REST API, with an admin token as described in
[Web API overview](/docs/{{version}}/web-api-overview#content-admin-tokens-and-two-factor-authentication).
`<order-item-id>` is the `item_id` of the order item in `sales_order_item`:

```bash
curl -s -X POST "$STORE/order/<order-id>/invoice" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' -d '{"capture":true}'
curl -s -X POST "$STORE/order/<order-id>/refund" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' \
     -d '{"items":[{"order_item_id":<order-item-id>,"qty":1}],"arguments":{"shipping_amount":0}}'
bin/magento queue:consumers:start vendor_server_analytics.event --max-messages=1
```

The invoice queued nothing; the refund queued one message, and the consumer sent:

```json
{
  "client_id": "1234567890.1765300000",
  "timestamp_micros": 1796857988000000,
  "events": [
    {
      "name": "refund",
      "params": {
        "transaction_id": "000000001",
        "currency": "USD",
        "value": 6.5,
        "tax": 0,
        "shipping": 0,
        "items": [
          {"item_id": "product_dynamic_1", "item_name": "Simple Product 1", "price": 6.5, "discount": 0.72, "quantity": 1}
        ]
      }
    }
  ]
}
```

A credit memo for the second item, created in the Admin with **Refund Offline**, queued one message too, and its
event had `"shipping": 10`, the refunded shipping. Saving that credit memo again through
`Magento\Sales\Api\CreditmemoRepositoryInterface::save()` fired `sales_order_creditmemo_save_commit_after` but queued
nothing, because `MarkRefund` hadn't marked it.

### When the endpoint fails

Make the capture script answer `503`, place another order, and let the consumer handle up to three messages:

```bash
touch /tmp/mp-capture/mp-capture.fail
bin/magento queue:consumers:start vendor_server_analytics.event --max-messages=3
```

The capture log shows three requests with `-> 503`, and `var/log/system.log`:

```text
[2026-12-09T23:14:55.395779+00:00] main.WARNING: Server analytics: will retry {"name":"purchase","entity_id":83,"provider":"ga4","attempt":1,"error":"The Measurement Protocol answered with HTTP 503."} []
[2026-12-09T23:14:55.397990+00:00] main.WARNING: Server analytics: will retry {"name":"purchase","entity_id":83,"provider":"ga4","attempt":2,"error":"The Measurement Protocol answered with HTTP 503."} []
[2026-12-09T23:14:55.399119+00:00] main.CRITICAL: Server analytics: giving up {"name":"purchase","entity_id":83,"provider":"ga4","attempt":3,"error":"The Measurement Protocol answered with HTTP 503."} []
```

With the capture server stopped, the error was `Failed to connect to 127.0.0.1 port 8099: Connection refused`, with the
same three steps. The order and the checkout weren't affected in either case. A message for an order that was deleted
before the consumer ran logged `Server analytics: The entity that was requested doesn't exist. Verify the entity and try
again.` as a warning.

The three attempts took a few milliseconds, because a republished message reaches the consumer at once. That covers a
dropped connection, not an outage of the endpoint; see the next section. Remove the file again with
`rm /tmp/mp-capture/mp-capture.fail`.

### Consent and orders without a client ID

With cookie restriction mode on:

```bash
bin/magento config:set web/cookie/cookie_restriction 1
bin/magento cache:flush
```

an order placed without the cookie `user_allowed_save_cookie` got `vendor_analytics_consent` `0`, no client ID, and no
message. With `-b 'user_allowed_save_cookie=%7B%221%22%3A1%7D'` added to the last request, which is `{"1":1}` as the
Luma cookie notice stores it for website 1, the order got consent `1` and its purchase was sent. An order placed without
a `_ga` cookie was sent with a random client ID, such as `"client_id": "1860296894.1796858120"`. So was an order created
in the Admin, which has neither column set.

### What a production module adds

- **Delayed retries:** store events that failed in a table and let a cron job publish them again after a delay. GA4
  accepts events up to 72 hours old; give up before that.
- **Session ID:** store `session_id` from gtag.js next to the client ID and send it in the event parameters, so that
  GA4 can attribute the purchase to the browser's session.
- **Headless frontends:** accept the client ID and the consent through the API that places the order, for example
  as an extension attribute of the cart, when the frontend doesn't share the store's cookie domain.
- **More events:** cancellations, invoices or subscription renewals follow the same pattern: an event that marks the
  change, a commit event that publishes it.
- **Validation:** a CLI command that sends a test event to `/debug/mp/collect` and prints the `validationMessages`.
- **Tests:** an integration test that places an order and checks the published message, see
  [Integration testing](/docs/{{version}}/integration-testing).

## Related pages

- [Message queues](/docs/{{version}}/message-queues): publishers, consumers, failed messages and cron
- [Events and observers](/docs/{{version}}/events)
- [events.xml](/docs/{{version}}/events_xml)
- [di.xml](/docs/{{version}}/di_xml)
- [system.xml](/docs/{{version}}/system_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [Security features](/docs/{{version}}/security-features)
- [Migrate a Magento Open Source project to Mage-OS](/docs/{{version}}/migrate-magento-open-source-to-mage-os): the
  modules that Mage-OS doesn't install, including Advanced Reporting

## Frequently asked questions

### Does Mage-OS send analytics events from the server?

No. `Magento_GoogleGtag` and `Magento_GoogleAnalytics` print scripts that the browser runs, and Advanced Reporting
(`Magento_Analytics`) isn't installed. Refunds, cancellations and orders created in the Admin reach no analytics
service unless a module sends them from the server.

### Why shouldn't an observer call the analytics API when an order is placed?

Because the customer waits for it and sees its errors. On the test store, an exception in an observer of
`checkout_submit_all_after` made the checkout answer "An error occurred on the server. Please try to place the order
again." although the order was saved, which invites a second order. Publish a message and send from a queue consumer.

### Which event should I observe for a purchase?

`checkout_submit_all_after`. It fires once per checkout after the order and the cart are committed, for the storefront
checkout, REST, GraphQL, the Admin order form and PayPal Express. Multishipping passes `orders` instead of `order`.
`sales_order_place_after` fires before the order is saved, and `sales_order_save_after` inside the transaction.

### Does GA4 count a purchase twice when gtag.js and the server both send it?

According to Google's documentation, GA4 deduplicates purchase events with the same transaction ID from the same
user. Send the order increment ID as `transaction_id`, as `Magento_GoogleGtag` does, and the browser's client ID. This
page's example was tested against a local endpoint, not against GA4.

### How do I keep the GA4 API secret out of the database in plain text and out of config.php?

Declare the field as `type="obscure"` with the backend model `Magento\Config\Model\Config\Backend\Encrypted` in
`system.xml`, add `backend_model` with the same class to the path in `config.xml` so that reads are decrypted, and
list the path in the `sensitive` argument of `Magento\Config\Model\Config\TypePool`. `app:config:dump` then writes
the encrypted value to `app/etc/env.php`.
