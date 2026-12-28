---
description: How the Content Security Policy works in Mage-OS 4.2.0 - report-only and restrict mode, csp_whitelist.xml, nonces and hashes, checkout, SRI and reports.
keywords: Mage-OS CSP, Content Security Policy, Magento_Csp, report-only, csp_whitelist.xml, SecureHtmlRenderer, nonce, unsafe-inline, unsafe-eval, Subresource Integrity, report-uri, env.php, magerun2
---

# Content Security Policy

[TOC]

`Magento_Csp` adds a Content Security Policy (CSP) header to every storefront and Admin response. The browser uses it
to decide which scripts, styles, images, frames and connections a page may load, and what it does with the rest: it
either blocks them (restrict mode) or only reports them (report-only mode). This page describes the default policy in
Mage-OS 4.2.0, how to change it, and how to write code that works under a strict policy. Checks on the running store
use `curl` and the browser console, and the examples belong to a module `Vendor_Module`.

## The default policy

The policy is not one setting. The module builds it for each request from four sources and merges them, directive by
directive, into one header:

1. The configuration (`etc/config.xml` of `Magento_Csp` and of other modules, and `app/etc/env.php`).
2. The `csp_whitelist.xml` files of all modules.
3. Policies that templates add while they render, through `$secureRenderer`.
4. Policies that a controller adds if it implements `Magento\Csp\Api\CspAwareActionInterface`.

```text diagram=policy-sources
Configuration ──┐
Whitelists ─────┤
Templates ──────┼→ Merge each directive → Report-only or enforced response header
Controllers ────┘
```

The mode decides the header name: `Content-Security-Policy-Report-Only` or `Content-Security-Policy`. Look at what
a page sends:

```bash
curl -sk -D - -o /dev/null https://app.shop.test/ | grep -i '^content-security-policy'
```

On a fresh Mage-OS 4.0.0 store the storefront sends this (hosts shortened). 4.1.0 and 4.2.0 don't change the policy:

```text
content-security-policy-report-only: font-src www.paypalobjects.com data: 'self' 'unsafe-inline'; form-action ... 'self'
'unsafe-inline'; frame-ancestors 'self'; frame-src ... 'self' 'unsafe-inline'; img-src ... data: 'self' 'unsafe-inline';
script-src assets.adobedtm.com *.adobe.com ... 'self' 'unsafe-inline' 'unsafe-eval'; style-src *.adobe.com 'self'
'unsafe-inline'; object-src 'self' 'unsafe-inline'; media-src ...; manifest-src ...; connect-src ...; child-src http:
https: blob: 'self' 'unsafe-inline'; default-src 'self' 'unsafe-inline' 'unsafe-eval'; base-uri 'self' 'unsafe-inline';
```

These are the defaults from `Magento_Csp` `etc/config.xml`:

- Every directive allows `'self'`. Every directive except `frame-ancestors` also allows `'unsafe-inline'`.
- `'unsafe-eval'` is allowed in `default-src` and `script-src`.
- The host lists come from the `csp_whitelist.xml` files of core modules: Adobe, PayPal, Google, New Relic, Cardinal
  Commerce, YouTube and Vimeo, and from Mage-OS modules such as `directory.mage-os.org`.
- The mode is report-only on all storefront and Admin pages, except for the three pages in
  [The stricter policy of the payment pages](#content-the-stricter-policy-of-the-payment-pages).

Report-only mode with these defaults rarely reports anything. A policy that allows `'unsafe-inline'` and `'unsafe-eval'`
also stops little. If you want protection against injected scripts, you have to make the policy stricter, and that is
mostly work on your templates (see [Inline scripts and styles](#content-inline-scripts-and-styles)).

## Configure the policy

All CSP settings live under the path `csp/` and are read for the current store view. There are two kinds.

| Path | Meaning |
|------|---------|
| `csp/mode/<area>/report_only` | `1` reports only, `0` blocks. `<area>` is `storefront` or `admin`. |
| `csp/mode/<area>/report_uri` | Where the browser sends violation reports. |
| `csp/mode/<area>_<action>/report_only`, `.../report_uri` | The same for one page. `<action>` is the full action name, such as `checkout_index_index`. |
| `csp/policies/<area>/<group>/...` | One directive. |
| `csp/policies/<area>_<action>/<group>/...` | Changes to the directives of one page. |

A directive group has these keys. The group name is free, only `policy_id` matters:

| Key | Meaning |
|-----|---------|
| `policy_id` | The directive, such as `script-src` or `img-src`. |
| `self`, `inline`, `eval` | `1` adds `'self'`, `'unsafe-inline'`, `'unsafe-eval'`. |
| `dynamic` | `1` adds `'strict-dynamic'`. |
| `event_handlers` | `1` adds `'unsafe-hashes'`. |
| `none` | `1` renders `'none'` and nothing else. |
| `hosts/<name>` | A host, such as `https://cdn.example.com`. |
| `schemes/<name>` | A scheme, such as `data`, rendered as `data:`. |

A page-level group is merged over the group of the area with the same name, so it only has to contain the keys that
change. To change the `script-src` of one page, use the group name `scripts`, as in the defaults. The flag
directives `upgrade-insecure-requests` and `block-all-mixed-content` are groups with just a `policy_id`.

### Why `config:set` does not work

Only the two `report_uri` fields have a place in an Admin form (**Stores > Configuration > Security > Content Security
Policy (CSP)**, with extra fields for the Admin order creation page and the checkout). `bin/magento config:set`
accepts a path only if a `system.xml` field declares it, so it rejects the others, also with `--lock-env`:

```bash
bin/magento config:set csp/mode/storefront/report_only 0
```

```text
The "csp/mode/storefront/report_only" path doesn't exist. Verify and try again.
```

`config:set csp/mode/storefront/report_uri https://reports.example.com/csp` works and saves the value to the database.

Put all other settings in the `system` section of `app/etc/env.php`. The key `default` sets a value for all scopes,
and `stores/<store view code>` (for example `stores/default`) sets it for one store view:

```php
<?php
return [
    // ...
    'system' => [
        'default' => [
            'csp' => [
                'mode' => [
                    'storefront' => ['report_only' => '0'],
                ],
                'policies' => [
                    'storefront' => [
                        'scripts' => [
                            'hosts' => ['my-cdn' => 'https://cdn.example.com'],
                        ],
                    ],
                ],
            ],
        ],
    ],
];
```

magerun2, which ships with Mage-OS 4, sets the same values from the command line. The path is `system/<scope>/` plus the
configuration path:

```bash
vendor/bin/n98-magerun2 config:env:set system/default/csp/mode/storefront/report_only 0
vendor/bin/n98-magerun2 config:env:set \
    system/default/csp/policies/storefront/scripts/hosts/my-cdn https://cdn.example.com
vendor/bin/n98-magerun2 config:env:delete system/default/csp/mode/storefront/report_only
```

magerun2 rewrites the whole of `app/etc/env.php` with its own formatting (double quotes), so the first run produces a
large diff. The values are saved as strings, which is fine for `0` and `1`.

After a change in `env.php`, run both commands:

```bash
bin/magento app:config:import
bin/magento cache:flush
```

`app:config:import` is not optional. Mage-OS compares a hash of the deployment configuration on every request. If you
only clear the cache, the next storefront and Admin request fails with a 500 error and the message "The configuration
file has changed. Run the "app:config:import" or the "setup:upgrade" command to synchronize the configuration."

After you remove a value from `env.php`, the first request after `cache:flush` failed once with the same error on the
test store, even after `app:config:import` had run. The next request worked.

Varnish stores the header with the page and keeps the policy that was current at that time, so a change that you don't
flush stays invisible. Cleaning only the `config` cache after a change left the old header in place on a store with
Varnish. Run `cache:flush`, or `cache:clean config full_page`. The built-in full page cache doesn't store the header:
Mage-OS builds it again for every response, and a new host appeared on a cached page after `cache:clean config`. The
nonces of a cached page are missing from that header, see
[Inline scripts and styles](#content-inline-scripts-and-styles).

## Report-only and restrict mode

Start in report-only mode. The browser then runs everything and writes a message to the console for each rule that the
page breaks. In Chrome, the message for a script from a host that the policy doesn't list reads like this:

```text
Loading the script 'https://cdn.jsdelivr.net/npm/zepto@1.2.0/dist/zepto.min.js' violates the following Content
Security Policy directive: "script-src ... 'self' 'unsafe-inline' 'unsafe-eval'". Note that 'script-src-elem' was not
explicitly set, so 'script-src' is used as a fallback. The policy is report-only, so the violation has been logged but
no further action has been taken.
```

With `report_only` set to `0`, the same page prints the message as an error and the script doesn't load. When the
console stays quiet on all pages that you use, switch the mode. To go back for a single page, set `report_only` to `1`
for that page only. This overrides the area setting:

```bash
vendor/bin/n98-magerun2 config:env:set system/default/csp/mode/storefront_checkout_index_index/report_only 1
```

Restrict mode with the default directives, which allow `'unsafe-inline'`, only blocks hosts that no whitelist lists. A
stock Luma storefront in restrict mode printed no console error on the product page and the checkout.

## Allow a host or a hash

Declare the external hosts that your module needs in `etc/csp_whitelist.xml`.
[csp_whitelist.xml](/docs/{{version}}/csp_whitelist_xml) lists its elements and policies:

```xml
<?xml version="1.0"?>
<csp_whitelist xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
               xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Csp:etc/csp_whitelist.xsd">
    <policies>
        <policy id="script-src">
            <values>
                <value id="vendor-module-cdn" type="host">https://cdn.example.com</value>
                <value id="vendor-module-inline-init" type="hash"
                       algorithm="sha256">rQAgUVcrnpVzHPqvbgsVG1qGIa+amaBXpv04OeYb9v8=</value>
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

- `id` of the `policy` is the directive. Use the directive names from the policy, such as `script-src`, `style-src`,
  `img-src`, `font-src`, `connect-src`, `frame-src` and `form-action`.
- `id` of a `value` must be unique within the policy across all modules. Prefix it with your module name.
- `type="host"` takes a host as it should appear in the header: `https://cdn.example.com`, `*.example.com`, or a
  scheme like `data:`. `type="hash"` takes the base64 hash of an inline script or style and needs `algorithm`, for
  example `sha256`.
- The file works for both areas. Put it in `etc/frontend/` or `etc/adminhtml/` to restrict it to one. On the test store,
  an `img-src` host in `etc/frontend/csp_whitelist.xml` appeared only in storefront headers.
- A whitelist is global for its area. It can't be limited to one page. For one page, use
  `csp/policies/<area>_<action>/...` or a controller.

Flush the config and full page caches after a change. The entry appears in the header, merged into the directive:

```text
script-src ... https://cdn.example.com 'self' 'unsafe-inline' 'unsafe-eval'
```

Create a hash for a static inline script from its exact content, whitespace included:

```bash
printf '%s' 'window.vendorInit = true;' | openssl dgst -sha256 -binary | base64
```

Hashes and nonces only appear in the header where the policy disallows inline code. Where `'unsafe-inline'` is on, the
module leaves them out, because a browser that sees a hash or a nonce next to `'unsafe-inline'` ignores
`'unsafe-inline'`. A hash in a whitelist therefore has no effect on the storefront default, and takes effect on the
payment pages.

## Inline scripts and styles

To run under a policy without `'unsafe-inline'`, an inline script needs a nonce or a hash, and an inline style needs a
hash. Don't write the tags by hand. Every `.phtml` template gets `$secureRenderer`
(`Magento\Framework\View\Helper\SecureHtmlRenderer`), which takes care of it:

```php
<?php

declare(strict_types=1);

/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\View\Helper\SecureHtmlRenderer $secureRenderer */
?>
<button type="button" id="vendor-button">Click</button>

<?= /* @noEscape */ $secureRenderer->renderTag('script', [], 'window.vendorInit = true;', false) ?>

<?= /* @noEscape */ $secureRenderer->renderTag('style', [], '#vendor-button { color: #c00; }', false) ?>

<?= /* @noEscape */ $secureRenderer->renderTag(
    'script',
    ['src' => 'https://cdnjs.cloudflare.com/ajax/libs/zepto/1.2.0/zepto.min.js']
) ?>

<?= /* @noEscape */ $secureRenderer->renderEventListenerAsTag(
    'onclick',
    'window.vendorClicked = true',
    '#vendor-button'
) ?>
```

The fourth argument of `renderTag()`, `$textContent`, defaults to `true` and HTML-escapes the content. Pass `false` for
JavaScript and CSS. The method does different things depending on the policy of the page:

| Call | Policy allows inline | Policy disallows inline |
|------|----------------------|-------------------------|
| `renderTag('script', [], $js, false)` | Plain `<script>` tag. | `<script nonce="...">`, and the nonce goes into `script-src`. |
| `renderTag('style', [], $css, false)` | Plain `<style>` tag. | Plain tag, and the SHA-256 of the content goes into `style-src`. |
| `renderTag('script', ['src' => $url])` | Adds the host of `$url` to `script-src`. | The same. |
| `renderEventListenerAsTag($event, $js, $selector)` | A `<script>` that assigns the handler, rendered like the first row. | The same, with a nonce. |
| `renderStyleAsTag($css, $selector)` | A `<script>` that sets the style properties on the elements. | The same, with a nonce. |

`renderTag()` knows `script`, `style`, `img`, `audio`, `video`, `track`, `source`, `object`, `embed`, `applet`, `link`,
`form`, `iframe` and `frame`, and adds a remote `src`, `href` or `action` host to the matching directive. This is the
simplest way to allow an external host that only one template uses. Put hosts that several templates or pages need in
the whitelist file, where they are easy to find.

A plain `<script>` in a template, as well as an `onclick` attribute, is blocked as soon as the page's policy disallows
inline code. `<script type="text/x-magento-init">` and `data-mage-init` don't execute code, so the browser leaves them
alone. See [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes) for how they work.

> **Warning**
> `renderEventListener()`, which renders an `onclick="..."` attribute, adds `'unsafe-inline'` to `script-src` for the
> whole page (the `useUnsafeHashes` argument of `Magento\Csp\Helper\InlineUtil` is `false` by default). On a page whose
> policy disallows inline scripts, the header then loses the nonces and allows every inline script. On the test store, a
> plain `<script>` that had been blocked ran as soon as the template called `renderEventListener()`, although the nonces
> were still in the markup.
> Use `renderEventListenerAsTag()` or add the listener in a JavaScript module.

> **Warning**
> Don't disallow inline scripts for the whole storefront with the built-in full page cache in Mage-OS 4.2.0. On a cache
> hit, the HTML keeps its nonces but the header has none, so the browser blocks every inline script that relies on a
> nonce. On the test store, the cached home page had 11 blocked scripts and jQuery didn't load
> ([#763](https://github.com/mage-os/mageos-magento2/issues/763), open). With Varnish 7.7, the header and the HTML kept
> the same nonce. Pages that aren't cached, such as the checkout, aren't affected.

Inline styles are less forgiving than scripts. Setting `inline` to `0` for `style-src` blocks every `style="..."`
attribute and every style that JavaScript writes, which Luma uses throughout, and a page that disables it printed a
console error for each one. `renderStyleAsTag()` exists for the attribute case, but treat strict `style-src` as
something to try in report-only mode first. Magento's own configuration only disables inline for scripts.

## The stricter policy of the payment pages

Three pages are enforced and have stricter script rules in the configuration of their modules:

| Page | Module | Config key |
|------|--------|------------|
| Storefront checkout | `Magento_Checkout` | `storefront_checkout_index_index` |
| Multishipping billing step | `Magento_Multishipping` | `storefront_multishipping_checkout_billing` |
| Admin order creation | `Magento_Sales` | `admin_sales_order_create_index` |

Each sets `report_only` to `0`, `scripts/inline` to `0` and `scripts/event_handlers` to `1`. The rest of the policy is
the area default. The checkout header on the test store contained this for `script-src` (hosts and most hashes
removed):

```text
script-src ... 'self' 'unsafe-eval' 'unsafe-hashes' 'nonce-MnJkODJ1MDFjdHFmZGFkaXNtcGp5NzFhYWd1a2xkZmE='
'sha256-W5akSSK6LD5BjIlNICMcXaUObQSRAaj6bs7JHADURBA=' ...
```

There is no `'unsafe-inline'` for scripts, but `'unsafe-eval'` stays, and `style-src` still allows `'unsafe-inline'`.
The checkout loaded without console errors. Every inline script in the page source carried a nonce, 13 on the test
page.

For you this means:

- Every inline script on these pages must come from `$secureRenderer`, or it is blocked. This includes the output of
  payment and shipping modules, so test them on the checkout before you release.
- Scripts and frames from payment providers need a host in `script-src`, `frame-src`, `connect-src` and `img-src`.
  Declare them in `csp_whitelist.xml`.
- To find out what a module breaks, set the page to report-only first (see above) and read the console.
- The checkout success page (`checkout_onepage_success`) is not enforced.

[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout) shows checkout customizations that run
under this policy.

The Admin order creation page works the same way. It is enforced, while the other Admin pages only report.

### Add policies from a controller

A controller can add policies for its own page. It implements `CspAwareActionInterface`, which receives the policies
collected so far and returns the list to use:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Widget;

use Magento\Csp\Api\CspAwareActionInterface;
use Magento\Csp\Model\Policy\FetchPolicy;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\View\Result\PageFactory;

class Index implements HttpGetActionInterface, CspAwareActionInterface
{
    public function __construct(private readonly PageFactory $pageFactory)
    {
    }

    public function execute()
    {
        return $this->pageFactory->create();
    }

    /**
     * @param \Magento\Csp\Api\Data\PolicyInterface[] $appliedPolicies
     * @return \Magento\Csp\Api\Data\PolicyInterface[]
     */
    public function modifyCsp(array $appliedPolicies): array
    {
        $appliedPolicies[] = new FetchPolicy('img-src', false, ['https://images.example.com']);

        return $appliedPolicies;
    }
}
```

The first argument of `FetchPolicy` is the directive, and the second, `$noneAllowed`, must be `false` when you add
hosts. The result is merged with the other policies, so the page sends the host in addition to the default list.

## Find violations

**The browser console.** In report-only mode the console shows every violation without breaking the page. Open the
console on each template type of your store and in the Admin. A violation that only
appears when a script runs later, such as a payment form that opens after a click, shows up only when you trigger it.

**The report URI.** Set an address for the reports and the browser posts every violation to it, also from your
customers' browsers. Set it for all pages of an area:

```bash
bin/magento config:set csp/mode/storefront/report_uri https://reports.example.com/csp
bin/magento config:set csp/mode/admin/report_uri https://reports.example.com/csp
bin/magento cache:flush
```

The Admin has the same fields under **Stores > Configuration > Security > Content Security Policy (CSP)**, for the two
areas, and for the checkout and the Admin order creation page. A page value overrides the area value. The path of the
page fields is `csp/mode/<area>_<action>/report_uri`. The module then adds `report-uri` and `report-to` to the header,
and a `Report-To` header with the endpoint:

```text
content-security-policy: ... default-src 'self' 'unsafe-inline' 'unsafe-eval'; base-uri 'self' 'unsafe-inline';
report-uri https://reports.example.com/csp; report-to report-endpoint;
report-to: {"group":"report-endpoint","max_age":10886400,"endpoints":[{"url":"https:\/\/reports.example.com\/csp"}]}
```

Chrome used `report-to` and sent the reports as one `application/reports+json` POST request with a JSON array of
`csp-violation` entries. Each entry has `body.blockedURL`, `body.effectiveDirective`, `body.disposition` (`enforce` or
`report`), `body.documentURL`, `body.sourceFile`, `body.lineNumber` and `body.originalPolicy`. The endpoint receives
a POST request without a Magento form key. Use a service that collects CSP reports, or a small endpoint that doesn't
check form keys.

In developer mode, expect reports from `Swissup_Ignition` (the error page module), which injects an inline style.

## Subresource integrity

Subresource Integrity (SRI) makes the browser compare a script with a hash before it runs it. `Magento_Csp` supports
it for the pages that handle payment data: `checkout_index_index`, `checkout_onepage_success`,
`multishipping_checkout_billing`, `sales_order_create_index` and `sales_order_create_loadBlock`. Other pages get no
`integrity` attributes. The list is the `paymentActions` argument of
`Magento\Csp\Model\SubresourceIntegrity\SriEnabledActions` in the `di.xml` of the module.

The hashes are written when the static files are deployed. They are stored per theme and locale in
`pub/static/<area>/<Vendor>/<theme>/<locale>/sri-hashes.json`, one SHA-256 entry for each JavaScript file:

```bash
bin/magento setup:static-content:deploy -f en_US --area frontend --theme Magento/luma
```

On the test store this wrote 1050 entries for Magento/luma. On the checkout page, 276 of the 289 `<script>` elements had
an `integrity` attribute with `crossorigin="anonymous"`, and the page exposed the map as `window.sriHashes`. A small
script, `Magento_Csp::js/sri.js`, adds the attribute to every script that RequireJS loads and that is in the map.

Without a deployment, there is nothing to compare. In developer mode without a static content deployment,
`window.sriHashes` was an empty object and no script had an attribute. A new deployment replaces the hashes, so deploy
the static files for every theme and locale that customers use on the payment pages.

## Hyvä themes

The standard Alpine.js build needs `'unsafe-eval'` in `script-src`. Hyvä loads a CSP build of Alpine.js when the policy
doesn't allow it, and then needs templates written for that build. This page doesn't cover that part, and it was not
verified here. See [Hyvä’s CSP guide](https://docs.hyva.io/hyva-themes/writing-code/csp/index.html) for the compatible
theme and component syntax.

## Related pages

- [Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development): the checklist that
  includes the CSP rules for your module.
- [Security features](/docs/{{version}}/security-features): the Admin and platform features around the
  policy.
