---
description: Show customer-specific data on cached Luma pages with customer sections, sections.xml and customer-data.js instead of uncacheable blocks.
keywords: Mage-OS, private content, customer sections, customer data, customer-data.js, SectionSourceInterface, sectionSourceMap, sections.xml, customer/section/load, section_data_ids, private_content_version, mage-cache-storage, section_data_lifetime, cacheable false, depersonalize, Varnish, full page cache, Luma, Knockout
---

# Private content and customer sections

[TOC]

> **Note**
> This page applies to Luma-based themes. Hyvä uses the same section classes without `customer-data.js`; see
> [Read customer section data](/docs/{{version}}/hyva-alpine-components#content-read-customer-section-data).

With the full page cache, Varnish sends the same HTML to every visitor who shares a customer group, store view and
currency. Data that belongs to one visitor, such as the name, the cart or a message, is private content and isn't in
that HTML. Luma loads it in the browser as customer sections: JSON from `customer/section/load`, kept in local storage
and rendered with Knockout.

This page builds a module `Vendor_Greeting` that greets the visitor on every page and shows how much is missing for
free shipping, while the pages stay in the cache. [sections.xml](/docs/{{version}}/sections_xml) is the reference for
the file that maps actions to sections.

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with Luma, Varnish as the full page cache and
Valkey, in Chrome. Mage-OS 4.1.0 and 4.2.0 don't change `Magento_Customer`, the customer data scripts or the
depersonalization plugins.

## Why cached pages don't contain customer data

A page from the full page cache was rendered once and is sent to every visitor with the same `X-Magento-Vary` cookie,
a hash of the customer group, store view, currency and similar context.
[What the full page cache does with the response](/docs/{{version}}/storefront-controllers-and-routing#content-what-the-full-page-cache-does-with-the-response)
explains the headers. To keep personal data out of these pages, Mage-OS clears the customer session before it renders
the blocks of a cacheable page, so a template that reads the customer name gets an empty string.

The browser adds the personal data afterwards. After a customer logged in, Luma requested all sections at once:

```text
GET /customer/section/load/?sections=greeting%2Ccustomer%2Ccompare-products%2Clast-ordered-items%2Ccart%2C...&force_new_section_timestamp=false
```

Each section is a JSON object with a `data_id`, the server time when it was loaded. The `customer` and `messages`
sections for the customer Max Muster:

```json
{
    "customer": {
        "fullname": "Max Muster",
        "firstname": "Max",
        "websiteId": "1",
        "data_id": 1796827590
    },
    "messages": {
        "messages": [],
        "data_id": 1796827590
    }
}
```

`customer/section/load/` without the `sections` parameter returns all sections. The core modules of the test store
have 17; these are the ones a Luma page shows most often:

| Section | Module | Content |
|---------|--------|---------|
| `customer` | `Magento_Customer` | `fullname`, `firstname` and `websiteId` of the logged-in customer; empty for guests. |
| `cart` | `Magento_Checkout` | The mini cart: `summary_count`, `subtotalAmount`, `items`, `storeId`, `website_id`. |
| `directory-data` | `Magento_Checkout` | Countries and regions, 57 KB on the test store. |
| `messages` | `Magento_Theme` | Session messages, such as "You added Simple Product 1 to your shopping cart." |
| `wishlist` | `Magento_Wishlist` | The wish list sidebar. |
| `compare-products` | `Magento_Catalog` | The compare list. |
| `last-ordered-items` | `Magento_Sales` | The reorder sidebar. |

The others belong to `Magento_Captcha`, `Magento_Persistent`, `Magento_Review`, `Magento_InstantPurchase`,
`Magento_LoginAsCustomerFrontendUi`, `Magento_Paypal` and the recently viewed and compared products widgets.

## How Luma keeps section data

`Magento_Customer/js/customer-data` runs on every Luma page. It keeps the sections in local storage and loads a section
from the server only when its copy is missing or outdated:

| Name | Stored in | Purpose |
|------|-----------|---------|
| `mage-cache-storage` | local storage | The data of every loaded section. |
| `section_data_ids` | cookie | The `data_id` of each loaded section. When it differs from the copy in local storage, the section is loaded again. |
| `mage-cache-storage-section-invalidation` | local storage | Sections marked as outdated. They are loaded on the next page. |
| `mage-cache-timeout` | local storage | The time one cookie lifetime after the last page view. After it, all sections are dropped. |
| `mage-cache-sessid` | cookie | When it's missing, all sections are dropped. |
| `mage-customer-login` | local storage | Whether the visitor was logged in on the last page. When it changes, all sections are dropped. |
| `private_content_version` | cookie | A new random value in the response to every POST request, from `Magento\Framework\App\PageCache\Version`. |

Luma doesn't read `private_content_version` for sections. It uses the value to load the blocks that are marked as
private with the deprecated `$_isScopePrivate` property, such as the customer menu in the header, from
`page_cache/block/render`. Hyvä uses it to decide when to reload sections.

A new visitor has no sections. On the test store, the first page of a guest made no request to
`customer/section/load`. Sections are loaded after a POST request, a login, or when your own code asks for them, as
the component below does.

## Add a section

The module has these files:

```text
app/code/Vendor/Greeting/
├── Controller/
│   └── Name/
│       └── Save.php
├── CustomerData/
│   └── Greeting.php
├── etc/
│   ├── frontend/
│   │   ├── di.xml
│   │   ├── routes.xml
│   │   └── sections.xml
│   └── module.xml
├── registration.php
└── view/
    └── frontend/
        ├── layout/
        │   └── default.xml
        ├── templates/
        │   └── greeting.phtml
        └── web/
            ├── js/
            │   ├── free-shipping.js
            │   └── view/
            │       └── greeting.js
            └── template/
                └── greeting.html
```

`registration.php`, `module.xml` and `routes.xml` (front name `greeting`) are the same as in
[Module development](/docs/{{version}}/module-development); `module.xml` lists `Magento_Customer` and
`Magento_Checkout` in `<sequence>`.

A section is a class that implements `Magento\Customer\CustomerData\SectionSourceInterface`. `getSectionData()` returns
an array that becomes the JSON of the section. `CustomerData/Greeting.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Greeting\CustomerData;

use Magento\Checkout\Model\Session as CheckoutSession;
use Magento\Customer\CustomerData\SectionSourceInterface;
use Magento\Customer\Model\Session as CustomerSession;
use Magento\Framework\Pricing\PriceCurrencyInterface;
use Magento\Store\Model\StoreManagerInterface;

class Greeting implements SectionSourceInterface
{
    private const FREE_SHIPPING_FROM = 100.0;

    public function __construct(
        private readonly CustomerSession $customerSession,
        private readonly CheckoutSession $checkoutSession,
        private readonly PriceCurrencyInterface $priceCurrency,
        private readonly StoreManagerInterface $storeManager
    ) {
    }

    public function getSectionData(): array
    {
        $name = (string) $this->customerSession->getData('greeting_name');
        if ($name === '' && $this->customerSession->isLoggedIn()) {
            $name = (string) $this->customerSession->getCustomer()->getFirstname();
        }

        $remaining = self::FREE_SHIPPING_FROM - (float) $this->checkoutSession->getQuote()->getBaseSubtotal();

        return [
            'name' => $name,
            'free_shipping_remaining' => $remaining > 0
                ? $this->priceCurrency->convertAndFormat($remaining, false)
                : null,
            'store_id' => (string) $this->storeManager->getStore()->getId(),
        ];
    }
}
```

The name comes from a preferred name in the session or from the logged-in customer. The amount is formatted in the
currency of the store view; `store_id` is explained in
[Data that depends on the store view](#content-data-that-depends-on-the-store-view).

`etc/frontend/di.xml` registers the class under the section name `greeting`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Customer\CustomerData\SectionPoolInterface">
        <arguments>
            <argument name="sectionSourceMap" xsi:type="array">
                <item name="greeting" xsi:type="string">Vendor\Greeting\CustomerData\Greeting</item>
            </argument>
        </arguments>
    </type>
</config>
```

Enable the module with `bin/magento module:enable Vendor_Greeting` and `bin/magento setup:upgrade`, then load the
section as a guest:

```bash
curl -s 'https://shop.example.com/customer/section/load/?sections=greeting'
```

```json
{"greeting":{"name":"","free_shipping_remaining":"$100.00","store_id":"1","data_id":1796828087}}
```

- `customer/section/load` adds `data_id`. The response is never cached: Varnish answered every request with `MISS`,
  and the request took about 70 ms on the test store, against 5 ms for a page from the cache.
- An unknown section name returns status 400 with
  `{"message":"The &quot;nope&quot; section source isn&#039;t supported."}`.
- Keep the data small and cheap to compute. Every section ends up in local storage, where every script on the page can
  read it, so don't put tokens or other secrets in it.

## Invalidate the section

`etc/frontend/sections.xml` names the actions after which Luma loads the section again: the module's own action, and
adding a product to the cart, which changes the amount:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Customer:etc/sections.xsd">
    <action name="greeting/name/save">
        <section name="greeting"/>
    </action>
    <action name="checkout/cart/add">
        <section name="greeting"/>
    </action>
</config>
```

```text diagram=section-reload
Cached page → add to cart (jQuery POST) → sections.xml matches checkout/cart/add
             → invalidate greeting → GET customer/section/load
             → update local storage → render the new greeting in the same page
```

`Controller/Name/Save.php` stores the preferred name in the session. It checks the form key itself, because the core
doesn't check it for Ajax requests:

```php
<?php

declare(strict_types=1);

namespace Vendor\Greeting\Controller\Name;

use Magento\Customer\Model\Session as CustomerSession;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;
use Magento\Framework\Data\Form\FormKey\Validator as FormKeyValidator;

class Save implements HttpPostActionInterface
{
    public function __construct(
        private readonly RequestInterface $request,
        private readonly CustomerSession $customerSession,
        private readonly FormKeyValidator $formKeyValidator,
        private readonly JsonFactory $jsonFactory
    ) {
    }

    public function execute(): Json
    {
        $result = $this->jsonFactory->create();
        if (!$this->formKeyValidator->validate($this->request)) {
            return $result->setHttpResponseCode(400)->setData(['success' => false]);
        }

        $name = trim((string) $this->request->getParam('name'));
        $this->customerSession->setData('greeting_name', mb_substr($name, 0, 40));

        return $result->setData(['success' => true]);
    }
}
```

Run `bin/magento cache:flush` after changing `sections.xml`. Then post a name with jQuery and an absolute URL:

```javascript
require(['jquery', 'mage/url'], function ($, urlBuilder) {
    $.ajax({
        url: urlBuilder.build('greeting/name/save'),
        type: 'POST',
        data: {name: 'Sam', form_key: $.mage.cookies.get('form_key')}
    });
});
```

The browser sent two requests, and the greeting on the page changed to "Hello, Sam!" without a page reload:

```text
[POST] /greeting/name/save => 200
[GET] /customer/section/load/?sections=greeting%2Cmessages&force_new_section_timestamp=true&_=1796827056638 => 200
```

1. The response to the POST request set a new `private_content_version` cookie. Mage-OS does that for every POST
   request, whether `sections.xml` lists the action or not.
2. When the request completed, `customer-data.js` matched the URL against the actions of `sections.xml`. It removed
   `greeting` from local storage and added 1000 to its entry in `section_data_ids`. `messages` was added because
   `Magento_Theme` lists it for every action.
3. It loaded both sections with `force_new_section_timestamp=true`, stored them and wrote the new `data_id` values
   into the cookie: `{"greeting":1796827057}` became `{"greeting":1796827059,"messages":1796827059}`.
4. `customerData.get('greeting')` notified its subscribers, so the Knockout template rendered the new name.

Adding a product to the cart from the product page reloaded the section together with the core sections, and the
greeting changed from "Add $100.00 more for free shipping." to "Add $92.78 more for free shipping.":

```text
[POST] /checkout/cart/add/uenc/aHR0cHM6.../product/1/ => 200
[GET] /customer/section/load/?sections=cart%2Cdirectory-data%2Cgreeting%2Cmessages&force_new_section_timestamp=true&_=1796827184829 => 200
```

A form submitted with `method="post"` to a listed action marks the sections as outdated, and the next page loads them.
The login form works this way.

Requests that don't invalidate anything:

- **GET requests.** A jQuery GET request to `greeting/name/save` and to `checkout/cart/add` was followed by no section
  request. `customer-data.js` only reacts to POST, PUT and DELETE. A link to a listed URL doesn't count either.
- **Requests sent with `fetch()`.** A `fetch()` POST to `greeting/name/save` changed the name in the session, but the
  page kept showing the old one. `customer-data.js` only sees jQuery's `ajaxComplete` event.
- **Relative URLs**, such as `/greeting/name/save`. See [action](/docs/{{version}}/sections_xml#content-action).

For these, call `customerData.reload()` yourself, as described in
[Reload or invalidate from JavaScript](#content-reload-or-invalidate-from-javascript).

## Show the section on a cached page

`view/frontend/layout/default.xml` adds a UI component below the header of every page. The block itself is cacheable:
it contains only markup and the component configuration.

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="page.top">
            <block name="vendor.greeting" template="Vendor_Greeting::greeting.phtml">
                <arguments>
                    <argument name="jsLayout" xsi:type="array">
                        <item name="components" xsi:type="array">
                            <item name="vendorGreeting" xsi:type="array">
                                <item name="component" xsi:type="string">Vendor_Greeting/js/view/greeting</item>
                            </item>
                        </item>
                    </argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/greeting.phtml` binds the markup to the component.
[UI components in Luma](/docs/{{version}}/ui-components) explains `scope`, `jsLayout` and `Magento_Ui/js/core/app`.

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
?>
<div class="vendor-greeting" data-bind="scope: 'vendorGreeting'">
    <!-- ko template: getTemplate() --><!-- /ko -->
</div>
<script type="text/x-magento-init">
{
    ".vendor-greeting": {
        "Magento_Ui/js/core/app": <?= /* @noEscape */ $block->getJsLayout() ?>
    }
}
</script>
```

`view/frontend/web/js/view/greeting.js`:

```javascript
define([
    'uiComponent',
    'Magento_Customer/js/customer-data',
    'mage/translate'
], function (Component, customerData, $t) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Greeting/greeting'
        },

        initialize: function () {
            this._super();
            this.greeting = customerData.get('greeting');

            customerData.getInitCustomerData().done(function () {
                var greeting = this.greeting(),
                    expired = customerData.getExpiredSectionNames().indexOf('greeting') !== -1,
                    otherStore = window.checkout && greeting.store_id !== window.checkout.storeId;

                if (!expired && (!greeting.data_id || otherStore)) {
                    customerData.reload(['greeting'], false);
                }
            }.bind(this));

            return this;
        },

        getHello: function () {
            return $t('Hello, %1!').replace('%1', this.greeting().name);
        },

        getFreeShippingHint: function () {
            return $t('Add %1 more for free shipping.').replace('%1', this.greeting().free_shipping_remaining);
        }
    });
});
```

- `customerData.get('greeting')` returns a Knockout observable. It holds `{}` until the section is available, and the
  template updates when it changes. Asking for a section that doesn't exist yet doesn't load it.
- `getInitCustomerData()` resolves after `customer-data.js` has read local storage. If the section is still empty, the
  visitor is new, and the component loads it once.
- `getExpiredSectionNames()` lists the sections that `customer-data.js` is already loading on this page. Without this
  check, a visitor whose stored sections had been dropped got two identical requests for `greeting`.
- `otherStore` reloads the section when it was loaded on another store view; see
  [Data that depends on the store view](#content-data-that-depends-on-the-store-view).

`view/frontend/web/template/greeting.html` renders nothing until the section has data:

```html
<p class="vendor-greeting-text" if="greeting().name || greeting().free_shipping_remaining">
    <span if="greeting().name" text="getHello()"></span>
    <span if="greeting().free_shipping_remaining" text="getFreeShippingHint()"></span>
</p>
```

The `text` binding escapes the value, so a name such as `<b>Sam</b>` is shown as text. After `bin/magento cache:flush`,
a guest saw "Add $100.00 more for free shipping." on the home page, and the page was still a `HIT` in Varnish. The HTML
from Varnish contained only the empty `<div class="vendor-greeting">` and the `text/x-magento-init` script.

Code that doesn't use Knockout subscribes to the observable. `subscribe()` is called only for changes, so render the
current value first. `view/frontend/web/js/free-shipping.js`, used with
`data-mage-init='{"Vendor_Greeting/js/free-shipping": {}}'` on an element:

```javascript
define([
    'Magento_Customer/js/customer-data'
], function (customerData) {
    'use strict';

    return function (config, element) {
        var greeting = customerData.get('greeting'),
            render = function (data) {
                element.textContent = data.free_shipping_remaining || '';
            };

        render(greeting());
        greeting.subscribe(render);
    };
});
```

The element showed `$96.93` and changed to `$89.71` when a product was added to the cart.

Neither file needs an inline script, so both work with the storefront's
[Content Security Policy](/docs/{{version}}/content-security-policy). Mage-OS sends it in
[report-only mode](/docs/{{version}}/content-security-policy#content-report-only-and-restrict-mode) on most storefront
pages; the console showed no report for the greeting. Knockout itself evaluates its bindings with `new Function()`,
which needs `'unsafe-eval'`. The default storefront policy allows it, also on the checkout, where the policy is
enforced.

## Reload or invalidate from JavaScript

`Magento_Customer/js/customer-data` has two methods for your own requests:

```javascript
require(['Magento_Customer/js/customer-data'], function (customerData) {
    // Load the section now. The second argument asks the server for a new data_id.
    customerData.reload(['greeting'], true).done(function (sections) {
        console.log(sections.greeting.name);
    });

    // Or mark the section as outdated; the next page loads it.
    customerData.invalidate(['greeting']);
});
```

- `reload()` sent `GET /customer/section/load/?sections=greeting&force_new_section_timestamp=true` at once and updated
  the observable. Use it after a request that `customer-data.js` doesn't see, such as `fetch()`.
- `invalidate()` sent no request. It removed `greeting` from local storage, added 1000 to its entry in
  `section_data_ids` (1796827217 became 1796828217) and listed it in `mage-cache-storage-section-invalidation`. The
  next page loaded it. Use it before a redirect.

Each reload is a request that Varnish passes to PHP. Reload a section when its data changed, not on every page.

## How long section data stays

- **One cookie lifetime after the last page view.** Every page sets `mage-cache-timeout` to now plus the cookie
  lifetime, **Stores > Configuration > General > Web > Default Cookie Settings > Cookie Lifetime**
  (`web/cookie/cookie_lifetime`, 3600 seconds by default). On the first page after that time, all sections are dropped,
  and the sections listed in `section_data_ids` are loaded again in one request.
- **Customer Data Lifetime** applies to expirable sections only. In the core, those are `cart` and `persistent`. The
  setting is **Stores > Configuration > Customers > Customer Configuration > Online Customers Options > Customer Data
  Lifetime** (`customer/online_customers/section_data_lifetime`, 60 minutes by default). A section whose `data_id` is
  older is loaded again on the next page.

Make your own section expirable in `etc/frontend/di.xml`:

```xml
<type name="Magento\Customer\Block\CustomerData">
    <arguments>
        <argument name="expirableSectionNames" xsi:type="array">
            <item name="greeting" xsi:type="string">greeting</item>
        </argument>
    </arguments>
</type>
```

With the lifetime set to 1 minute, a page 65 seconds after the last load requested
`sections=cart,persistent,greeting`. The lifetime and the list are written into every page, so pages that are already
in the cache keep the old values: after `bin/magento config:set customer/online_customers/section_data_lifetime 1`,
Varnish still served pages with 60 until `bin/magento cache:clean full_page`.

### Login, logout and new sessions

Luma drops all sections when the visitor logs in or out or gets a new session, so the data of one session isn't shown
in the next:

- **Login.** `sections.xml` of `Magento_Customer` lists `*` for `customer/account/loginPost`, so submitting the form
  marked all sections as outdated. The response deleted the `mage-cache-sessid` cookie, and on the account page
  `mage-customer-login` changed from `0` to `1`. Luma loaded all 18 sections, the 17 of the core and `greeting`, in
  one request, and the header showed "Welcome, Jane Doe!".
- **Logout.** The **Sign Out** link is a GET request, so `sections.xml` plays no part. The response deleted
  `mage-cache-sessid`, `mage-customer-login` changed back to `0`, and the next page loaded all sections again. The
  greeting showed the amount for an empty cart.
- **New session.** The plugin `Magento\Customer\CustomerData\Plugin\SessionChecker` deletes `mage-cache-sessid` when a
  request has no session cookie. A new visitor's first section request starts a session, so Luma drops the sections
  on the second page and loads them once more.

Session data that your section reads survives the login. A preferred name set as a guest was still shown after the
login, instead of the customer's first name.

## What cacheable="false" does to a page

The alternative to a section is a block that reads the session in PHP and is excluded from the cache:

```xml
<referenceContainer name="page.top">
    <block name="vendor.greeting.server" template="Vendor_Greeting::server-greeting.phtml" cacheable="false"/>
</referenceContainer>
```

One block with `cacheable="false"` makes the whole page uncacheable: Mage-OS sends
`Cache-Control: no-store, no-cache, must-revalidate, max-age=0`, Varnish passes every request to PHP, and every block of
the page is rendered again. In `default.xml`, that is every page of the store. Time to first byte on the test store,
measured with `curl` (the times of a production server differ, the ratio doesn't):

| Page | With the section | With the `cacheable="false"` block |
|------|------------------|------------------------------------|
| Home page | `HIT`, 5 ms | `MISS`, 110 ms |
| Product page | `HIT`, 5 ms | `MISS`, 155 ms |
| Category page | `HIT`, 5 ms | `MISS`, 190 ms |

```bash
curl -s -o /dev/null -D - -w '%{time_starttransfer}\n' https://shop.example.com/ | grep -i -E '^x-cache:|^x-magento-cache-control:|^0\.'
```

```text
x-cache: MISS
x-magento-cache-control: max-age=0, must-revalidate, no-cache, no-store
0.109544
```

With the section, the page stays in the cache, and the 70 ms request for the section runs after the page is shown,
only when the data changed. Use `cacheable="false"` only on pages that are private anyway, such as the pages under
**My Account**; see
[Require a logged-in customer](/docs/{{version}}/storefront-controllers-and-routing#content-require-a-logged-in-customer).
The header is `X-Cache` on the Varnish image of Warden; the VCL from `bin/magento varnish:vcl:generate` sends
`X-Magento-Cache-Debug` instead.

## Pitfalls

### Data that depends on the store view

Local storage and the `section_data_ids` cookie belong to the host name, so store views on the same host share the
sections. The currency switcher handles this: it posts to `directory/currency/switch`, which `Magento_Directory` lists
with `*`, and the next page loaded every section with the amount in euros. A direct link to another store view
doesn't. With store codes in URLs, the greeting loaded on `/default/` said "Add $100.00 more for free shipping." on
`/de/`, a store view with euros, and no request was made.

The core mini cart solves this with the `storeId` in the `cart` section, which it compares with
`window.checkout.storeId`, the store ID that the mini cart writes into every Luma page. The greeting does the same with
`store_id`: with the `otherStore` check in `greeting.js`, `/de/` loaded the section again and showed "Add €90.00 more
for free shipping.".

### Session reads before depersonalization

Mage-OS clears the session after the layout is generated, which is after the blocks and their view models are
created, but before the templates are rendered. A view model that read the customer's first name in its constructor
put Max's name into the cached product page. Jane, logged in with the same customer group, got the page from Varnish
(`HIT`) with "Max". Read the session only in methods that the template calls, where it's already empty, and load
personal data through a section.

### The customer section has three fields

The `customer` section contains only `fullname`, `firstname` and `websiteId`. The email address, the customer group or
an attribute of the customer isn't in it. Put such data into your own section, which is reloaded when your actions
change it.

## Hyvä

Hyvä themes use the same section classes, the `sectionSourceMap` in `di.xml` and `customer/section/load`, but not
`customer-data.js` or Knockout. Hyvä loads all sections in one request and sends them to Alpine.js components with the
`private-content-loaded` event; there are no observables for single sections. After your own POST request, dispatch
`reload-customer-section-data`.
[Read customer section data](/docs/{{version}}/hyva-alpine-components#content-read-customer-section-data) shows a
component.

## Related pages

- [sections.xml](/docs/{{version}}/sections_xml)
- [Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing)
- [UI components in Luma](/docs/{{version}}/ui-components)
- [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)
- [Cache management](/docs/{{version}}/cache-management)
- [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)

## Frequently asked questions

### Why is my section empty for a new visitor?

Luma loads a section only when its copy in local storage is missing or outdated, and a new visitor has no copy and no
`section_data_ids` cookie, so nothing is outdated. The first page of a guest made no request to
`customer/section/load`. Once `customerData.getInitCustomerData()` has resolved, call
`customerData.reload(['your-section'], false)` if `customerData.get('your-section')()` has no `data_id`.

### Why doesn't my section update after my Ajax request?

`customer-data.js` reloads the sections of `sections.xml` only after POST, PUT or DELETE requests sent with jQuery to
an absolute URL. GET requests, `fetch()` and relative URLs aren't matched, and a changed `sections.xml` needs
`bin/magento cache:flush`. Call `customerData.reload()` after such a request.

### Should I mark a block with customer data cacheable="false"?

Not on pages that every visitor sees. One such block makes the whole page uncacheable; on the test store, the home
page went from a 5 ms Varnish `HIT` to a 110 ms `MISS` on every request. Load the data as a customer section and keep
`cacheable="false"` for pages under **My Account**.

### How long does Luma keep section data in the browser?

Until one cookie lifetime (`web/cookie/cookie_lifetime`, 3600 seconds) after the last page view, until the visitor
logs in or out, or until an action listed in `sections.xml` invalidates the section. Sections listed in
`expirableSectionNames`, such as `cart`, are also loaded again after the Customer Data Lifetime, 60 minutes by
default.

### Why did a customer see another customer's name on a cached page?

The name was read from the session before Mage-OS depersonalized the layout, for example in the constructor of a view
model or block, and the page went into Varnish with it. Every customer of the same customer group then got that page.
Show personal data through a customer section instead.
