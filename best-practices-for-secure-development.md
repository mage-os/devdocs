---
description: Secure Mage-OS modules with input validation, access controls, safe outbound requests and regression tests for customer data and permissions.
keywords: Mage-OS secure development, CSRF, form key, HttpPostActionInterface, escaper, ADMIN_RESOURCE, webapi.xml resources, SQL injection, superglobals, CSP, csp_whitelist.xml, SecureHtmlRenderer, encrypted config, logging, mass assignment, SSRF, security tests
---

# Best practices for secure development

[TOC]

Use this checklist for every module you write. It covers your own code. The platform features, such as admin 2FA,
password hashing, file uploads and session cookies, are described in
[Security features](/docs/{{version}}/security-features). Report vulnerabilities as described in
[Reporting security issues](/docs/{{version}}/reporting-security-issues).

## Change data only through POST requests with a form key

Before a controller runs, Mage-OS compares the `form_key` parameter of a POST request with the form key in the session.

In the storefront, `Magento\Framework\App\Request\CsrfValidator` rejects a POST request without a valid form key: it
redirects to the referring page, or to the home page, with the message "Invalid Form Key. Please refresh the page." Two
kinds of storefront requests aren't checked this way:

- Requests with the `X-Requested-With: XMLHttpRequest` header skip the check.
- For actions that implement `Magento\Framework\App\CsrfAwareActionInterface`, the answer of `validateForCsrf()`
  replaces the check: `true` accepts the request, `false` rejects it with the exception from
  `createCsrfValidationException()`, and only `null` keeps the form key check. Implement it only for endpoints that
  verify requests another way, such as a payment provider's callback with a signature, never just to get rid of an
  "Invalid Form Key" error.

In the Admin, controllers that extend `Magento\Backend\App\Action` check the form key on every POST request, with or
without the `X-Requested-With` header. Without a valid form key, they redirect to the dashboard, or return
`{"error":true,"message":"Invalid Form Key. Please refresh the page."}` when the URL has an `isAjax` parameter.
[Accept POST requests](/docs/{{version}}/storefront-controllers-and-routing#content-accept-post-requests) shows the
response for each case on the storefront.

The form key check doesn't cover GET requests, so an action that changes data must not accept them. Implement
`Magento\Framework\App\Action\HttpPostActionInterface`: Mage-OS then answers every other method with a 404 page. An
action that implements none of the `Http*ActionInterface` interfaces accepts every method, so a link in an email or an
`<img>` tag on another site could trigger it.

`Controller/Preference/Save.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Preference;

use Magento\Customer\Model\Session as CustomerSession;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Controller\Result\RedirectFactory;
use Magento\Framework\Message\ManagerInterface;
use Vendor\Module\Api\PreferenceManagementInterface;

class Save implements HttpPostActionInterface
{
    private const ALLOWED_FREQUENCIES = ['weekly', 'monthly'];

    public function __construct(
        private readonly RequestInterface $request,
        private readonly CustomerSession $customerSession,
        private readonly PreferenceManagementInterface $preferenceManagement,
        private readonly RedirectFactory $redirectFactory,
        private readonly ManagerInterface $messageManager
    ) {
    }

    public function execute(): Redirect
    {
        $redirect = $this->redirectFactory->create();
        if (!$this->customerSession->isLoggedIn()) {
            return $redirect->setPath('customer/account/login');
        }

        $frequency = $this->request->getParam('frequency');
        if (!in_array($frequency, self::ALLOWED_FREQUENCIES, true)) {
            $this->messageManager->addErrorMessage(__('Choose a valid frequency.'));

            return $redirect->setPath('vendor_module/preference/index');
        }

        $this->preferenceManagement->setFrequency((int)$this->customerSession->getCustomerId(), $frequency);
        $this->messageManager->addSuccessMessage(__('Your preference has been saved.'));

        return $redirect->setPath('vendor_module/preference/index');
    }
}
```

The form adds the hidden `form_key` field with the `formkey` block, which the default layout of `Magento_Theme`
declares. `view/frontend/templates/preference/form.phtml`:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
?>
<form method="post" action="<?= $escaper->escapeUrl($block->getUrl('vendor_module/preference/save')) ?>">
    <?= $block->getBlockHtml('formkey') ?>
    <select name="frequency">
        <option value="weekly"><?= $escaper->escapeHtml(__('Weekly')) ?></option>
        <option value="monthly"><?= $escaper->escapeHtml(__('Monthly')) ?></option>
    </select>
    <button type="submit"><?= $escaper->escapeHtml(__('Save')) ?></button>
</form>
```

Because storefront requests with `X-Requested-With: XMLHttpRequest` skip the check, a storefront AJAX action that
changes data must check the form key itself: inject
`Magento\Framework\Data\Form\FormKey\Validator` and call `validate($request)`. In the storefront, JavaScript can read
the form key from the `form_key` cookie and send it as the `form_key` parameter. In a Hyvä theme, `hyva.getFormKey()`
returns it.

In the Admin, URLs also carry a secret key while **Stores > Configuration > Advanced > Admin > Security > Add Secret
Key to URLs** (`admin/security/use_form_key`) is on. Build Admin URLs with `getUrl()` so they include it.

## Escape all output

Escape every value in a template, including values that come from the Admin or the database, with the `$escaper`
variable (`Magento\Framework\Escaper`) and the method for its context:

| Context | Method |
|---------|--------|
| Text between HTML tags | `escapeHtml()`; the second argument lists HTML tags to keep, such as `['b', 'a']` |
| HTML attribute values | `escapeHtmlAttr()` |
| URLs in `href` or `src` | `escapeUrl()` |
| Values inside a JavaScript string | `escapeJs()` |
| Values inside CSS | `escapeCss()` |

Don't use the `escape*()` methods of blocks; they are deprecated, and the coding standard reports them. Mark output
that is already safe, such as rendered child blocks, with `/* @noEscape */`, so reviewers and the coding standard can
see it was a decision.

Escaping in the template doesn't protect values that JavaScript later inserts as HTML. Don't pass untrusted values to
Knockout's `html` binding or Alpine's `x-html`; use `text` and `x-text`. Encode data for `x-magento-init` and
`data-mage-init` with `Magento\Framework\Serialize\Serializer\Json` instead of building JSON strings by hand, and escape
it with `escapeHtmlAttr()` when it goes into an attribute.

## Keep private data out of cached pages

The full page cache serves the same HTML to every visitor. Never render customer-specific data, such as the name, the
cart or the addresses, in a block of a cacheable page, and don't set `cacheable="false"` to get around
it, because that turns off the cache for every page with the block. Load such data in the browser instead, as
described in [Private content on Luma](/docs/{{version}}/private-content-on-luma).

## Check authorization

- **Admin controllers:** set `ADMIN_RESOURCE` to a resource from your `etc/acl.xml`, for example
  `public const ADMIN_RESOURCE = 'Vendor_Module::preferences';`. If you don't, the controller inherits
  `Magento_Backend::admin`, which Mage-OS grants to every Admin role, so every Admin user can run it. See
  [acl.xml](/docs/{{version}}/acl_xml).
- **Web API routes:** every route in `etc/webapi.xml` lists the resources a caller needs. Use an ACL resource for Admin
  and integration access, `self` for data that belongs to the logged-in customer, and `anonymous` only for data that is
  public anyway. With `self`, force the customer ID from the token, so customers can't read other customers' data:

```xml
<?xml version="1.0"?>
<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Webapi:etc/webapi.xsd">
    <route url="/V1/vendor-module/preferences/:customerId" method="GET">
        <service class="Vendor\Module\Api\PreferenceManagementInterface" method="getByCustomerId"/>
        <resources>
            <resource ref="Vendor_Module::preferences"/>
        </resources>
    </route>
    <route url="/V1/vendor-module/preferences/mine" method="GET">
        <service class="Vendor\Module\Api\PreferenceManagementInterface" method="getByCustomerId"/>
        <resources>
            <resource ref="self"/>
        </resources>
        <data>
            <parameter name="customerId" force="true">%customer_id%</parameter>
        </data>
    </route>
</routes>
```

- **GraphQL resolvers:** GraphQL has no ACL. Check the caller in the resolver, for example with
  `$context->getExtensionAttributes()->getIsCustomer()` and `$context->getUserId()`, and throw
  `Magento\Framework\GraphQl\Exception\GraphQlAuthorizationException` if the caller may not see the data.
- **Storefront controllers:** when you load a record by an ID from the request, check that it belongs to the
  logged-in customer before you show or change it.
- **Admin grids and forms:** set `<aclResource>` in the `<dataSource>` of the UI component, as
  `cms_page_listing.xml` does with `Magento_Cms::page`. `mui/index/render`, which loads the grid data, then refuses
  users without the resource. Mass action and save controllers are Admin controllers and need their own
  `ADMIN_RESOURCE`.

## Bind values in SQL

Use repositories and collections where they exist. When you write a query, pass values through `?` placeholders, never
by concatenating them into the SQL. `where()` quotes the value that replaces the placeholder, and an array becomes a
quoted list for `IN (?)`:

```php
$connection = $this->resourceConnection->getConnection();
$select = $connection->select()
    ->from($this->resourceConnection->getTableName('vendor_module_preference'), ['customer_id', 'frequency'])
    ->where('frequency = ?', $frequency)
    ->where('store_id IN (?)', $storeIds);
$rows = $connection->fetchAll($select);
```

Here, `$this->resourceConnection` is `Magento\Framework\App\ResourceConnection`. Placeholders work for values only.
Column names and sort directions, for example from a grid's sort parameter, must come from an allowlist, because
`order()` passes expressions such as `IF(...)` into the SQL unchanged:

```php
$sortField = in_array($sortField, ['frequency', 'created_at'], true) ? $sortField : 'created_at';
$select->order($sortField . ' ' . ($sortDirection === 'ASC' ? 'ASC' : 'DESC'));
```

The same applies to collections: `addFieldToFilter()` quotes the value, but never pass a field name from the request.

## Read input from the request object

- Don't read `$GLOBALS`, `$_GET`, `$_POST`, `$_REQUEST`, `$_FILES`, `$_COOKIE`, `$_SERVER`, `$_ENV` or `$_SESSION`. The
  coding standard reports them (`Magento2.Security.Superglobal`). Use `Magento\Framework\App\RequestInterface`
  (`getParam()`; on the HTTP request also `getPostValue()`, `getFiles()`, `getCookie()` and `getServerValue()`),
  `Magento\Framework\Stdlib\CookieManagerInterface` for cookies, and the session classes, such as
  `Magento\Customer\Model\Session`.
- Check the type, format and range before you use a value. For a fixed set,
  use `in_array($value, $allowed, true)` as in the preference form above.
  For an email address, check that the value is a string and use
  `filter_var($email, FILTER_VALIDATE_EMAIL)`.
- There is no general "sanitize" filter, and escaping is not validation. Validate when you read input, and escape when
  you output it.
- Redirect only to URLs of your own store. Check a URL from the request with
  `Magento\Framework\Url\HostChecker::isOwnOrigin()` before you redirect to it.
- Read and write files through `Magento\Framework\Filesystem` and a directory such as `DirectoryList::VAR_DIR`. Its
  directory objects reject paths that lead outside the directory ("Path ... cannot be used with directory ..."). Never
  build a path from request input. For uploads, see
  [Security features](/docs/{{version}}/security-features#content-file-uploads).
- Don't call `unserialize()` on data you didn't write yourself. Use
  `Magento\Framework\Serialize\Serializer\Json`. `exec()`, `shell_exec()`, `system()` and `eval()` are reported by
  `Magento2.Security.InsecureFunction`; if you must run a shell command, use `Magento\Framework\Shell::execute()`
  with the arguments in the second parameter.

### Validate an address ID

Casting `'42abc'` to `int` gives `42`. A malformed request could therefore
select a real address. For a storefront form, accept a positive decimal
string within the range of `customer_address_entity.entity_id`, an unsigned
four-byte integer.

```php
use Magento\Framework\Exception\InputException;

$rawId = $request->getParam('address_id');
$addressId = is_string($rawId)
    ? filter_var($rawId, FILTER_VALIDATE_INT, [
        'options' => ['min_range' => 1, 'max_range' => 4_294_967_295],
    ])
    : false;
if ($addressId === false || (string)$addressId !== $rawId) {
    throw new InputException(__('Enter a valid address ID.'));
}
```

The string comparison rules out extra characters. The form accepts `42`
and rejects `+42`, `042`, whitespace, fractions and arrays. Before returning
or changing the address, check that it belongs to the signed-in customer.

## Limit which fields a caller can change

Passing a whole request to `$model->setData()` lets the caller supply fields
the form never offered. This is called **mass assignment**.

In the preference form above, the customer chooses only `frequency`. The
controller passes that value to `setFrequency()` and takes the customer ID
from the session. A `customer_id` field in the request must have no effect.

For a web API, define a request data interface with only the fields callers
can edit. Keep ownership, approval status and calculated totals under server
control. Enforce the business rules in the service so that callers outside
the storefront controller also get the same validation.

## Choose outbound destinations on the server

**Server-side request forgery** (SSRF) occurs when someone can direct the
store to send a request to an unintended destination. For a shipping quote,
let the shopper select a service code and map it to a fixed HTTPS endpoint
before calling the HTTP client.

```php
use Magento\Framework\Exception\InputException;

$endpoint = match ($request->getParam('service')) {
    'standard' => 'https://rates.example.com/standard',
    'express' => 'https://rates.example.com/express',
    default => throw new InputException(__('Choose a shipping service.')),
};
```

Keep TLS verification on, disable automatic redirects and set a timeout.
If merchants configure destinations, restrict who can edit that setting
and limit outbound network access to the services the store needs. For
integrations that must accept arbitrary public URLs, see the
[OWASP SSRF prevention guide](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

## Work with the Content Security Policy

`Magento_Csp` sends a [Content Security Policy](/docs/{{version}}/content-security-policy) header. By default it is
report-only in the storefront and the Admin, and enforced on the payment pages: the checkout, the multishipping billing
step and the Admin order creation page. Scripts, styles and connections that the policy doesn't allow fail there, and in
every shop that switches the policy to restrict mode.

- Allow the external hosts your module loads from or connects to in `etc/csp_whitelist.xml` (see
  [csp_whitelist.xml](/docs/{{version}}/csp_whitelist_xml)):

```xml
<?xml version="1.0"?>
<csp_whitelist xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
               xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Csp:etc/csp_whitelist.xsd">
    <policies>
        <policy id="script-src">
            <values>
                <value id="vendor-module-widget" type="host">https://widget.example.com</value>
            </values>
        </policy>
        <policy id="connect-src">
            <values>
                <value id="vendor-module-api" type="host">https://api.example.com</value>
            </values>
        </policy>
    </policies>
</csp_whitelist>
```

- Render inline scripts and event handlers with the `$secureRenderer` template variable
  (`Magento\Framework\View\Helper\SecureHtmlRenderer`) instead of writing `<script>` tags and `onclick` attributes.
  On pages whose policy doesn't allow inline scripts, such as the checkout, it adds a nonce to the `<script>` tag and
  to the header, so the browser runs the script. The default storefront policy allows inline scripts, so other pages
  get the tag without a nonce. `view/frontend/templates/print-button.phtml`:

```php
<?php
/** @var \Magento\Framework\Escaper $escaper */
/** @var \Magento\Framework\View\Helper\SecureHtmlRenderer $secureRenderer */
?>
<button type="button" id="vendor-module-print" hidden><?= $escaper->escapeHtml(__('Print')) ?></button>
<?= /* @noEscape */ $secureRenderer->renderTag(
    'script',
    [],
    "document.getElementById('vendor-module-print').hidden = false;",
    false
) ?>
<?= /* @noEscape */ $secureRenderer->renderEventListenerAsTag('onclick', 'window.print()', '#vendor-module-print') ?>
```

- In Hyvä themes, register Alpine.js components with `Alpine.data()` instead of inline expressions that need
  `unsafe-eval`.
- Don't make your module depend on `unsafe-inline` or `unsafe-eval`.

## Store secrets encrypted

Save API keys and passwords from the Admin encrypted with the `Magento\Config\Model\Config\Backend\Encrypted` backend
model. The `obscure` field type hides the value in the form. In `etc/adminhtml/system.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="vendor_module" translate="label" sortOrder="900" showInDefault="1" showInWebsite="1">
            <label>Example Integration</label>
            <tab>service</tab>
            <resource>Vendor_Module::config</resource>
            <group id="api" translate="label" sortOrder="10" showInDefault="1" showInWebsite="1">
                <label>API</label>
                <field id="api_key" translate="label" type="obscure" sortOrder="10" showInDefault="1" showInWebsite="1">
                    <label>API Key</label>
                    <backend_model>Magento\Config\Model\Config\Backend\Encrypted</backend_model>
                </field>
            </group>
        </section>
    </system>
</config>
```

Declare the same backend model for the path in `etc/config.xml`. `ScopeConfigInterface::getValue()` then returns the
decrypted value; without it, you get the encrypted string:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <vendor_module>
            <api>
                <api_key backend_model="Magento\Config\Model\Config\Backend\Encrypted"/>
            </api>
        </vendor_module>
    </default>
</config>
```

Also list the path in the `sensitive` argument of `Magento\Config\Model\Config\TypePool` in `etc/di.xml`. Then
`bin/magento app:config:dump` writes the value to `app/etc/env.php` instead of `app/etc/config.php`, which is usually
committed:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Config\Model\Config\TypePool">
        <arguments>
            <argument name="sensitive" xsi:type="array">
                <item name="vendor_module/api/api_key" xsi:type="string">1</item>
            </argument>
        </arguments>
    </type>
</config>
```

To encrypt a secret that isn't a configuration value, inject `Magento\Framework\Encryption\EncryptorInterface` and
store the result of `encrypt()`; `decrypt()` returns the plain value. Both use the key in `app/etc/env.php`.

Never put credentials into code, `config.xml` defaults or the repository.

## Log without leaking data

- Log through `Psr\Log\LoggerInterface`. Mage-OS writes the logs to `var/log/`, which must not be reachable from the
  web. With `pub/` as the document root, it isn't.
- Never log passwords, payment card data, API keys, access tokens, session IDs or form keys. Don't log complete requests
  and responses of payment or API calls; log the IDs and status codes you need to trace a problem.
- Log only the personal data you need, such as a customer ID instead of the name and address.
- Show customers a general error message and log the details. Exception messages can contain SQL, paths or
  configuration. Use `Magento\Framework\Exception\LocalizedException` only for messages written for the user.

## Test the security rules you change

Use synthetic records. Start with a request that succeeds, then change
one condition at a time. For a rejected write, also reload the record
and assert that its stored values stayed the same.

- **Check ownership** with two customers who each have an address. Verify
  that the first can edit their own address and cannot read or edit the
  second customer's address.
- **Test permissions** by running the same Admin action with and without
  its ACL resource. For a protected API route, verify that an integration
  without the required resource receives no protected data.
- **Check form keys** by submitting a valid storefront form, then repeating
  with a missing or invalid form key. Only the valid request may save changes.
- **Test input validation** with a malformed address ID. Check that the
  request fails before the service loads an address.
- **Check writable fields** by submitting a valid frequency with another
  customer's ID in an extra `customer_id` field. Only the signed-in
  customer's preference should change.
- **Test outbound requests** with a test double for the HTTP client.
  Check the destination for each supported service and assert that an
  unknown code makes no HTTP request.

See [Test controllers](/docs/{{version}}/integration-testing#content-test-controllers)
and [Test the endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-test-the-endpoint)
for examples of the Mage-OS test classes.
