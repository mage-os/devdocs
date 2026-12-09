---
description: Write CSP-compatible Alpine.js components in Hyvä templates, pass PHP data safely, use view models and section data, and connect components with events.
keywords: Hyvä, Alpine.js, Alpine.data, CSP, hyvaCsp, registerInlineScript, viewModels, view models, section data, private-content-loaded, dispatch
---

# Alpine.js components in Hyvä

[TOC]

In a Hyvä theme, the JavaScript of a feature lives in the `.phtml` template next to the HTML it controls: an inline
`<script>` defines an Alpine.js component, and the markup binds to it. Write every component in the CSP-compatible
style shown on this page. That code works with both the regular and the CSP build of Alpine.js, so it keeps working
when a store moves to a strict Content Security Policy. To check your components against such a policy on a
development store, follow
[Test against a strict CSP](/docs/{{version}}/hyva-getting-started#content-test-against-a-strict-csp).

The examples belong to a module `Vendor_Module` and use `hyva_*` layout handles, which Hyvä applies only on store
views with a Hyvä theme. In a Hyvä theme, put the same templates in the theme instead.

## Write a component

`view/frontend/templates/delivery-notice.phtml`:

```php
<?php

declare(strict_types=1);

use Hyva\Theme\ViewModel\HyvaCsp;
use Magento\Framework\Escaper;
use Magento\Framework\View\Element\Template;

/** @var Template $block */
/** @var Escaper $escaper */
/** @var HyvaCsp $hyvaCsp */
?>
<div x-data="vendorDeliveryNotice" class="my-4">
    <button type="button" class="btn" @click="toggle" :aria-expanded="ariaExpanded">
        <?= $escaper->escapeHtml(__('Delivery information')) ?>
    </button>
    <div x-show="open" class="mt-2">
        <?= $escaper->escapeHtml(__('Orders placed on weekdays before 2 pm ship the same day.')) ?>
    </div>
</div>
<script>
    function vendorDeliveryNotice() {
        return {
            open: false,
            toggle() {
                this.open = !this.open;
            },
            ariaExpanded() {
                return this.open ? 'true' : 'false';
            }
        };
    }

    window.addEventListener(
        'alpine:init',
        () => Alpine.data('vendorDeliveryNotice', vendorDeliveryNotice),
        {once: true}
    );
</script>
<?php $hyvaCsp->registerInlineScript() ?>
```

`view/frontend/layout/hyva_catalog_product_view.xml` adds it to the product page:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block name="vendor.delivery.notice" template="Vendor_Module::delivery-notice.phtml"/>
        </referenceContainer>
    </body>
</page>
```

The product page then shows a **Delivery information** button. A click shows the text below it and sets
`aria-expanded` to `true`; a second click hides it again.

What makes this component CSP-compatible:

- `x-data` names a component registered with `Alpine.data()`, without parentheses and without an inline object.
  Register it in an `alpine:init` listener, because `Alpine.data()` may not exist yet when the script runs.
- The constructor is a named global function, as in Hyvä's own templates, so a theme can wrap or replace it. Prefix
  the name with your vendor name to avoid clashes.
- Attributes only reference properties and methods (`open`, `toggle`, `ariaExpanded`). Anything that negates,
  combines, assigns or passes arguments goes into a method.
- `$hyvaCsp->registerInlineScript()` follows directly after every `</script>`, with nothing in between. It authorizes
  the script under a strict CSP: with a hash in the CSP header on cacheable pages, with a nonce otherwise. While
  `script-src` allows `unsafe-inline`, as it does by default, it adds nothing. `$hyvaCsp`
  exists only in templates rendered with a Hyvä theme, so use it only in templates that Luma never renders, for
  example templates added in `hyva_*` layout files.

## CSP-compatible syntax at a glance

| Regular Alpine.js | CSP-compatible |
| --- | --- |
| `x-data="{ open: false }"`, `x-data="initFoo()"` | `x-data="initFoo"` plus `Alpine.data('initFoo', initFoo)` |
| `x-show="!open"` | `x-show="isClosed"` with `isClosed() { return !this.open; }` |
| `:class="{ 'hidden': !open }"` | `:class="panelClasses"` with a method that returns the class object |
| `@click="open = false"` | `@click="close"` with a `close()` method |
| `@click="select('blue')"` | `@click="select" data-color="blue"`, the method reads `this.$el.dataset.color` |
| `x-model="qty"` | `:value="qty" @input="setQty"`, the method reads `event.target.value` (the CSP build can show an `x-model` value but can't write it back) |
| `x-for="item in itemsFor('sale')"` | `x-for="item in items"`, with `items` computed beforehand |

Dot notation still works (`x-show="item.is_visible"`). Inside methods, Alpine's magic properties are available on
`this` (`this.$el`, `this.$root`, `this.$event`, `this.$dispatch`), and so are `x-for` loop variables (`this.item`).
Hyvä's [Alpine CSP documentation](https://docs.hyva.io/hyva-themes/writing-code/csp/alpine-csp.html) covers the
remaining cases, and its [migration tool](https://docs.hyva.io/hyva-themes/writing-code/csp/migration-tool.html)
converts existing components.

## Pass data from PHP

Put values from PHP into `data-*` attributes, not into the script, and read them in the component. This keeps the
script static and is the only way to hand values to methods in the CSP build.

- Escape every value with `$escaper->escapeHtmlAttr()`, because it is output in an HTML attribute. Don't use
  `escapeJs()` there: it encodes for JavaScript strings, which is the wrong context.
- Read the value on the component's root element with `this.$root.dataset.<name>`, or on the element whose directive
  called the method with `this.$el.dataset.<name>`. `data-item-id` becomes `dataset.itemId`.
- Pass arrays and objects as JSON, escaped the same way, and parse them once in `init()`:
  `this.items = JSON.parse(this.$root.dataset.items);`.
- Render translated phrases with `__()` into an attribute as well. `hyva.str()` replaces `%1`, `%2` and so on in
  JavaScript, like `__()` does in PHP.

The cart summary in [Read customer section data](#content-read-customer-section-data) passes a translated phrase
this way, in `data-message`.

## Use view models

Hyvä adds a `$viewModels` variable to every template. `$viewModels->require()` returns the shared instance of any class
that implements `Magento\Framework\View\Element\Block\ArgumentInterface`, so you don't need to declare view models as
block arguments in layout XML. It throws an exception if the class doesn't exist or isn't a view model. Keep the logic
in the view model and the template limited to output.

`ViewModel/CartSummary.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\View\Element\Block\ArgumentInterface;
use Magento\Store\Model\ScopeInterface;

class CartSummary implements ArgumentInterface
{
    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function isEnabled(): bool
    {
        return $this->scopeConfig->isSetFlag('checkout/sidebar/display', ScopeInterface::SCOPE_STORE);
    }
}
```

The next template loads this view model to respect the store’s **Display Mini Cart** setting.
`$viewModels->require()` has an optional second parameter, `$block`. Pass it only for a view model that adds cache tags
and is used in a block that Varnish caches as an ESI section (a block with a `ttl` attribute in layout XML, or a child
of one).

## Read customer section data

Customer-specific data such as the cart or the customer's name must not end up in the HTML of cached pages.
[Private content and customer sections](/docs/{{version}}/private-content-on-luma) explains the Luma side and how to
declare a section. Hyvä loads it as customer section data, like Luma, but handles it differently:

- All sections are loaded together. When the data is available, Hyvä dispatches the `private-content-loaded` event on
  `window`; `event.detail.data` holds one property per section, such as `cart` and `customer`. You can't subscribe
  to a single section, and there are no KnockoutJS observables.
- After your own Ajax POST request, dispatch `reload-customer-section-data` on `window`. Hyvä then loads fresh data
  if the private content version changed, and dispatches `private-content-loaded` again. Which requests invalidate which
  sections is declared in [sections.xml](/docs/{{version}}/sections_xml).
- Since Hyvä 1.5.4, the `$store.privateContent` Alpine store holds the latest section data
  (`this.$store.privateContent.cart`), with `$store.privateContent.loaded` set to `true` once it has arrived. Use it
  for components that are initialized after the event.

`view/frontend/templates/cart-summary.phtml` shows the current cart subtotal when the cart contains items. Add it with a
`<block>` in a `hyva_*` layout file as in the first example, for example to the `page.top` container in
`hyva_default.xml` to show it on every page:

```php
<?php

declare(strict_types=1);

use Hyva\Theme\Model\ViewModelRegistry;
use Hyva\Theme\ViewModel\HyvaCsp;
use Magento\Framework\Escaper;
use Magento\Framework\View\Element\Template;
use Vendor\Module\ViewModel\CartSummary;

/** @var Template $block */
/** @var Escaper $escaper */
/** @var ViewModelRegistry $viewModels */
/** @var HyvaCsp $hyvaCsp */

if (!$viewModels->require(CartSummary::class)->isEnabled()) {
    return;
}
?>
<div x-data="vendorCartSummary"
     x-cloak
     x-show="hasItems"
     @private-content-loaded.window="receiveCustomerData"
     data-message="<?= $escaper->escapeHtmlAttr(__('Cart subtotal: %1')) ?>"
     class="p-2 text-center">
    <span x-text="message"></span>
</div>
<script>
    function vendorCartSummary() {
        return {
            subtotal: 0,
            hasItems: false,
            receiveCustomerData(event) {
                const cart = event.detail.data.cart || {};
                this.hasItems = cart.summary_count > 0;
                this.subtotal = Number(cart.subtotalAmount || 0);
            },
            message() {
                return hyva.str(this.$root.dataset.message, hyva.formatPrice(this.subtotal));
            }
        };
    }

    window.addEventListener(
        'alpine:init',
        () => Alpine.data('vendorCartSummary', vendorCartSummary),
        {once: true}
    );
</script>
<?php $hyvaCsp->registerInlineScript() ?>
```

While the cart is empty, the block stays hidden. Once the cart has items, it shows "Cart subtotal:" with the
formatted subtotal, and it updates whenever Hyvä loads new section data.

The event handler gets the event as its first argument, so `@private-content-loaded.window="receiveCustomerData"`
needs no expression. The cart section supplies `subtotalAmount` in the quote currency, and `hyva.formatPrice()`
formats it for display. Code outside Alpine.js listens
with `window.addEventListener('private-content-loaded', handler)`; add `{once: true}` as the third argument if it
should run only for the first load. See
[Working with sectionData](https://docs.hyva.io/hyva-themes/writing-code/working-with-sectiondata.html) for forcing a
reload and declaring default section values.

## Communicate between components

Components on a page talk to each other through browser events. Dispatch with `this.$dispatch(name, detail)` from a
method and listen with the `.window` modifier, so the listener receives the event wherever the components are in the
DOM. `view/frontend/templates/size-guide.phtml`:

```php
<?php

declare(strict_types=1);

use Hyva\Theme\ViewModel\HyvaCsp;
use Magento\Framework\Escaper;
use Magento\Framework\View\Element\Template;

/** @var Template $block */
/** @var Escaper $escaper */
/** @var HyvaCsp $hyvaCsp */
?>
<button type="button" class="btn" x-data="vendorSizeGuideButton" @click="openGuide">
    <?= $escaper->escapeHtml(__('Size guide')) ?>
</button>

<div x-data="vendorSizeGuide"
     x-show="open"
     @vendor-size-guide-open.window="show"
     @keydown.window.escape="hide"
     class="p-4 border">
    <p><?= $escaper->escapeHtml(__('Measure your chest at the widest point.')) ?></p>
    <button type="button" class="btn" @click="hide"><?= $escaper->escapeHtml(__('Close')) ?></button>
</div>
<script>
    function vendorSizeGuideButton() {
        return {
            openGuide() {
                this.$dispatch('vendor-size-guide-open', {source: 'product-page'});
            }
        };
    }

    function vendorSizeGuide() {
        return {
            open: false,
            source: '',
            show(event) {
                this.source = event.detail.source;
                this.open = true;
            },
            hide() {
                this.open = false;
            }
        };
    }

    window.addEventListener('alpine:init', () => {
        Alpine.data('vendorSizeGuideButton', vendorSizeGuideButton);
        Alpine.data('vendorSizeGuide', vendorSizeGuide);
    }, {once: true});
</script>
<?php $hyvaCsp->registerInlineScript() ?>
```

A click on **Size guide** shows the panel; **Close** or the Escape key hides it.

- Use lowercase, dash-separated event names with a vendor prefix; HTML attribute names are not case-sensitive, so
  `@sizeGuideOpen` would not match.
- The second argument of `$dispatch()` arrives as `event.detail`.
- Plain JavaScript uses the same events: `window.dispatchEvent(new CustomEvent('vendor-size-guide-open', {detail:
  {source: 'banner'}}))` and `window.addEventListener('vendor-size-guide-open', handler)`.
- Hyvä's own components react to events too. For example, `window.dispatchEvent(new Event('toggle-cart'))` opens the
  mini cart. See [Hyvä JavaScript events](https://docs.hyva.io/hyva-themes/writing-code/hyva-javascript-events.html)
  for the list.

## Call the server

A component that sends data to a controller uses `fetch()` with the form key from `hyva.getFormKey()`.
[Call the endpoint from JavaScript](/docs/{{version}}/storefront-controllers-and-routing#content-call-the-endpoint-from-javascript)
shows such a component together with the controller it calls. After a POST request that changes customer data,
dispatch `reload-customer-section-data`, as described above.

## Related pages

- [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started)
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates) for blocks, view models and
  escaping in general
- Hyvä docs:
  [Alpine CSP example component](https://docs.hyva.io/hyva-themes/writing-code/csp/alpine-csp-example-component.html),
  [Working with view models](https://docs.hyva.io/hyva-themes/writing-code/working-with-view-models/index.html) and
  [The window.hyva object](https://docs.hyva.io/hyva-themes/writing-code/the-window-hyva-object.html)
