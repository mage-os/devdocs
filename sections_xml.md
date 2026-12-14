---
description: sections.xml reference for Mage-OS. Name the customer data sections that Luma reloads after a POST request to a storefront action.
keywords: Mage-OS, sections.xml, customer data, customer-data.js, section-config, private content, SectionSourceInterface, section/load, Luma, Hyvä
---

# sections.xml

[TOC]

`etc/frontend/sections.xml` maps storefront actions to customer data sections. Customer data, also called private
content, holds what differs per visitor, such as the mini cart, the customer name and messages. Pages from the full page
cache don't contain it; the browser loads it from `/customer/section/load/` and keeps it in local storage. After a POST,
PUT or DELETE request to an action listed in `sections.xml`, Luma marks the listed sections as outdated and loads them
again. [Private content and customer sections](/docs/{{version}}/private-content-on-luma) builds a section and shows how
Luma loads it.

`Magento\Customer\CustomerData\SectionConfigConverter` reads the files. `Magento\Customer\Block\SectionConfig` writes
the merged list into every storefront page for `Magento_Customer/js/section-config`, which
`Magento_Customer/js/customer-data` uses.

## Location and merging

- Path: `<module>/etc/frontend/sections.xml`. Mage-OS reads only the `frontend` area; core modules have no other
  `sections.xml`.
- Files merge by action `name` and section `name`. A module can add its section to a core action: the example adds
  `vendor-faq` to `checkout/cart/add`, next to the `cart` and `directory-data` sections of `Magento_Checkout`.
- The merged file is cached in the `config` cache, and the list is part of every cached page. Run
  `bin/magento cache:flush` after a change.
- Schema: `urn:magento:module:Magento_Customer:etc/sections.xsd`.

## Example

A module shows how many FAQ answers the visitor voted for. The section `vendor-faq` holds the number, the action
`vendorfaq/question/vote` adds a vote, and adding a product to the cart reloads the section as well.

`etc/frontend/sections.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Customer:etc/sections.xsd">
    <action name="vendorfaq/question/vote">
        <section name="vendor-faq"/>
    </action>
    <action name="checkout/cart/add">
        <section name="vendor-faq"/>
    </action>
</config>
```

The section is a class that implements `Magento\Customer\CustomerData\SectionSourceInterface`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\CustomerData;

use Magento\Customer\CustomerData\SectionSourceInterface;
use Magento\Customer\Model\Session;

class FaqVotes implements SectionSourceInterface
{
    public function __construct(
        private readonly Session $customerSession
    ) {
    }

    public function getSectionData(): array
    {
        return [
            'votes' => (int) $this->customerSession->getData('vendor_faq_votes'),
        ];
    }
}
```

`etc/frontend/di.xml` registers it under the section name:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Customer\CustomerData\SectionPoolInterface">
        <arguments>
            <argument name="sectionSourceMap" xsi:type="array">
                <item name="vendor-faq" xsi:type="string">Vendor\Module\CustomerData\FaqVotes</item>
            </argument>
        </arguments>
    </type>
</config>
```

The action is a POST controller of the route `vendorfaq` (see [routes.xml](/docs/{{version}}/routes_xml)):

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Question;

use Magento\Customer\Model\Session;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;

class Vote implements HttpPostActionInterface
{
    public function __construct(
        private readonly Session $customerSession,
        private readonly JsonFactory $jsonFactory
    ) {
    }

    public function execute(): Json
    {
        $votes = (int) $this->customerSession->getData('vendor_faq_votes') + 1;
        $this->customerSession->setData('vendor_faq_votes', $votes);

        return $this->jsonFactory->create()->setData(['success' => true]);
    }
}
```

A script that shows the vote count and posts to the action with an absolute URL:

```javascript
require(['jquery', 'mage/url', 'Magento_Customer/js/customer-data'], function ($, urlBuilder, customerData) {
    customerData.get('vendor-faq').subscribe(function (section) {
        console.log('Votes: ' + section.votes);
    });

    $.ajax({
        url: urlBuilder.build('vendorfaq/question/vote'),
        type: 'POST',
        data: {form_key: $.mage.cookies.get('form_key')}
    });
});
```

In the browser, with Luma, the POST was followed by the reload of the section, and the vote count changed without a
page reload. Adding a product to the cart reloaded `vendor-faq` together with the core sections:

```text
[POST] /vendorfaq/question/vote => [200]
[GET] /customer/section/load/?sections=vendor-faq%2Cmessages&force_new_section_timestamp=true&_=... => [200]
[POST] /checkout/cart/add/uenc/.../product/1/ => [200]
[GET] /customer/section/load/?sections=cart%2Cdirectory-data%2Cvendor-faq%2Cmessages&force_new_section_timestamp=true&_=... => [200]
```

`messages` is always added, because `Magento_Theme` lists it for the action `*`.

## Reference

### config

The root element. Contains one or more `action` elements.

### action

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Path of the action: `<front name>/<controller>/<action>`, such as `checkout/cart/add`. Case doesn't matter. |

Contains `section` elements. An `action` without `section` elements invalidates all sections, like
`<section name="*"/>`, which `Magento_Customer` uses for `customer/account/logout`.

How Luma matches a request URL to an action:

- An action matches every URL that starts with it after the base URL. `vendorfaq/question/vote` also matches
  `/vendorfaq/question/vote/id/5`.
- `*` in the name stands for one path segment, as in `rest/*/V1/carts/*/payment-information` of `Magento_Checkout`.
- The action named `*` applies to every request.
- The URL must be absolute and start with the base URL of the store. A relative URL such as `/vendorfaq/question/vote`
  matched nothing on the test store: only `messages` was reloaded. Build URLs with `mage/url` or pass them from PHP
  with `$block->getUrl()`.

### section

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Section name, as registered in `sectionSourceMap` of `Magento\Customer\CustomerData\SectionPoolInterface`. `*` stands for all sections. |

## When sections are invalidated

`Magento_Customer/js/customer-data` reacts to two kinds of requests:

- **Ajax requests** with the method POST, PUT or DELETE, sent with jQuery. When the request completes, the listed
  sections are marked as outdated and loaded at once. If the JSON response contains `redirect` or `backUrl`, they're
  only marked, and the next page loads them. The HTTP status doesn't matter: a POST to an action without a controller,
  answered with 404, still reloaded the sections. Requests sent with `fetch()` or `XMLHttpRequest` aren't seen.
- **Form submits** with `method="post"` (or PUT or DELETE). The sections are marked as outdated, and the next page
  loads them.

To reload sections from your own code, call `customerData.reload(['vendor-faq'], true)` or
`customerData.invalidate(['vendor-faq'])`.

## Hyvä

Hyvä themes load all sections together and don't use the action list of `sections.xml` to decide what to reload.
After your own POST request, dispatch the `reload-customer-section-data` event, see
[Read customer section data](/docs/{{version}}/hyva-alpine-components#content-read-customer-section-data). The section
sources in `di.xml` are used by both.

Everything on this page except the Hyvä section was run on Mage-OS 4.0.0 in developer mode with Luma. Mage-OS 4.1.0
and 4.2.0 don't change `Magento_Customer` section data.

## Related pages

- [routes.xml](/docs/{{version}}/routes_xml)
- [di.xml](/docs/{{version}}/di_xml)
- [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)
- [Layout XML](/docs/{{version}}/layout_xml)
