---
description: UI components and Knockout in Luma themes - uiComponent, jsLayout, Knockout templates, imports and exports, mixins, and where Admin grids are covered.
keywords: Mage-OS UI components, Knockout, uiComponent, uiElement, jsLayout, scope binding, imports, exports, links, mixins
---

# UI components in Luma

[TOC]

> **Note**
> This page applies to Luma-based themes. The Admin always uses UI components; its grids and forms are covered in
> [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms). Hyvä themes don't use UI components or Knockout on
> the storefront; see [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack).

UI components are JavaScript objects from the `Magento_Ui` module that render themselves with Knockout templates. On the
Luma storefront they power the minicart, the checkout and everything that shows customer data on pages from the full
page cache. In the Admin, grids and forms are UI components declared in XML.
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout) applies these building blocks to the
checkout: its `jsLayout`, layout processors, steps and payment renderers.

## The building blocks

| Name | Module | What it is |
|------|--------|------------|
| `uiElement` | `Magento_Ui/js/lib/core/element/element` | Base class: `defaults`, `template`, `imports`/`exports`/`links`/`listens`, `tracks`. |
| `uiComponent` / `uiCollection` | `Magento_Ui/js/lib/core/collection` | An element that can have child components. Extend it for your own views. |
| `uiRegistry` | `Magento_Ui/js/lib/registry/registry` | Holds every component by name. |
| `Magento_Ui/js/core/app` | | Creates components from a JSON layout (`jsLayout`). |

The aliases on the left are defined in `Magento_Ui`'s `view/base/requirejs-config.js`.

## Don't call ko.applyBindings()

Mage-OS already applies Knockout to the whole page. `Magento_Ui/js/lib/knockout/bootstrap`, which `mage/bootstrap`
loads on every Luma page, installs Mage-OS's template engine and calls `ko.applyBindings()` on the document when
the DOM is ready. Calling it again on markup inside the page fails with "You cannot apply bindings multiple times
to the same element", and a view model you bind yourself is not in the registry, so no other component can talk to
it. Instead, create a component through `Magento_Ui/js/core/app` and attach it to markup with the `scope` binding,
as shown below.

## A storefront component step by step

This component greets logged-in customers by first name. It works on pages from the full page cache because the
name comes from customer data, which Mage-OS loads per visitor with JavaScript (see
[Private content and customer sections](/docs/{{version}}/private-content-on-luma)).

### 1. Declare the component in layout XML

`view/frontend/layout/default.xml` adds a block whose `jsLayout` argument lists the component, its JavaScript
module and its configuration:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="header.panel">
            <block class="Magento\Framework\View\Element\Template"
                   name="vendor.greeting"
                   template="Vendor_Module::greeting.phtml">
                <arguments>
                    <argument name="jsLayout" xsi:type="array">
                        <item name="components" xsi:type="array">
                            <item name="vendorGreeting" xsi:type="array">
                                <item name="component" xsi:type="string">Vendor_Module/js/view/greeting</item>
                                <item name="config" xsi:type="array">
                                    <item name="template" xsi:type="string">Vendor_Module/greeting</item>
                                </item>
                            </item>
                        </item>
                    </argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`vendorGreeting` becomes the component's name in the registry. Values under `config` override the component's
`defaults`. Because all layout files are merged, other modules and themes can change this configuration with a
`referenceBlock` on `vendor.greeting`.

### 2. Bind it in the template

`view/frontend/templates/greeting.phtml` binds the markup to the component with `scope` and hands the `jsLayout` to
`Magento_Ui/js/core/app`:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 */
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

`$block->getJsLayout()` returns the `jsLayout` argument as JSON. Core templates such as
`Magento_Catalog::product/compare/link.phtml` use the same pattern.

### 3. Write the component

`view/frontend/web/js/view/greeting.js`:

```javascript
define([
    'uiComponent',
    'Magento_Customer/js/customer-data'
], function (Component, customerData) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Module/greeting'
        },

        initialize: function () {
            this._super();
            this.customer = customerData.get('customer');

            return this;
        },

        isLoggedIn: function () {
            return !!this.customer().firstname;
        }
    });
});
```

`customerData.get('customer')` returns a Knockout observable with the `customer` section, so the template updates
as soon as the data arrives.

### 4. Write the Knockout template

The template ID `Vendor_Module/greeting` points to `view/frontend/web/template/greeting.html`:

```html
<p class="vendor-greeting-text" if="isLoggedIn()">
    <span translate="'Welcome back,'"></span>
    <span text="customer().firstname"></span>
</p>
```

Run `bin/magento cache:flush` after the layout change. Sign in as a customer and open any page: the header panel
shows "Welcome back," and the customer's first name. A guest sees nothing, because `isLoggedIn()` is false.

To check the component in the browser console, get it from the registry with
`require('uiRegistry').get('vendorGreeting')`. It returns `undefined` when the component wasn't created, for example
because the block isn't on the page or the `scope` name doesn't match. `require('ko').dataFor($0)` returns the view
model bound to the element selected in the developer tools.

## Knockout templates

Knockout templates are `.html` files in `web/template/`. Mage-OS's template engine accepts standard Knockout syntax
(`data-bind` and `<!-- ko -->` comments) plus shorthand that it converts to bindings:

- Attributes such as `text`, `if`, `ifnot`, `visible`, `css`, `attr`, `click` and `event`:
  `<span text="title"></span>` is `<span data-bind="text: title"></span>`.
- `translate="'Some text'"` (attribute) or `<translate args="'Some text'"/>` (element) translates a string.
- `<render/>` renders the component's template; `<each args="...">` loops like `foreach`.

The shorthand works only in `.html` templates loaded by the template engine. In `.phtml` markup, use standard
`data-bind` syntax, as in the `scope` example above.

The `text` binding escapes its value. `html` inserts raw HTML, so never use it with data a visitor can change.

## imports, exports, links and listens

Components exchange data through the registry. A link names a component and one of its properties, separated by a
colon. Declare the links in the component's `defaults` or in its `jsLayout` configuration.

Try this in the browser console on a loaded Luma page. `uiLayout` creates two components in memory. The summary
reads the item count from the cart, tells the cart when to show the summary and shares an editable note with it.
Neither component needs a template for this test.

```javascript
require(['uiLayout', 'uiRegistry'], function (layout, registry) {
    layout([
        {
            name: 'vendorCart',
            component: 'uiElement',
            count: 0,
            showSummary: false,
            note: '',
            tracks: {count: true, showSummary: true, note: true}
        },
        {
            name: 'vendorSummary',
            component: 'uiElement',
            count: 0,
            visible: false,
            note: '',
            tracks: {count: true, visible: true, note: true},
            imports: {count: 'vendorCart:count'},
            exports: {visible: 'vendorCart:showSummary'},
            links: {note: 'vendorCart:note'},
            listens: {count: 'updateVisibility'},
            updateVisibility: function (count) {
                this.visible = count > 0;
            }
        }
    ]);

    registry.get(['vendorCart', 'vendorSummary'], function (cart, summary) {
        cart.count = 2;
        summary.note = 'Gift';
        console.log(summary.count, cart.showSummary, cart.note);
        cart.count = 0;
        cart.note = 'Card';
        console.log(summary.count, cart.showSummary, summary.note);
    });
});
```

`registry.get` waits for both components. The first change to `cart.count` reaches `summary.count` through
`imports`. The listener changes `visible`, which `exports` writes back to `cart.showSummary`. The two writes to
`note` travel in opposite directions through `links`. The console prints both results.

```text
2 true Gift
0 false Card
```

Reload the page before running the example again. The registry keeps the components by name until you leave the page.

| Option | Effect |
|--------|--------|
| `imports` | Copies the other component's property into this one and keeps it in sync. |
| `exports` | Writes this property into the other component whenever it changes. |
| `links` | Both directions. |
| `listens` | Calls a method of this component when the property changes. |
| `tracks` | Makes the properties observable, so templates update. |

Names can use template strings that refer to the component's own properties, for example
`'${ $.provider }:data.title'` or `'${ $.parentName }:visible'`. Admin grids and forms use this heavily.

## Change an existing component

- **Configuration:** change the `jsLayout` of the block in your own layout file. All `jsLayout` arguments of a
  block are merged, so you only add the items you change.
- **Behavior:** write a [mixin](/docs/{{version}}/javascript-in-luma-themes). For a UI component, the mixin receives
  the component class and returns an extended class; `this._super()` calls the original method:

```javascript
define(function () {
    'use strict';

    return function (Component) {
        return Component.extend({
            initialize: function () {
                this._super();
                // your additions

                return this;
            }
        });
    };
});
```

Register it in `requirejs-config.js` under `config.mixins`, keyed by the component's module ID, for example
`Magento_Catalog/js/view/compare-products`.

## Admin grids and forms

The building blocks above are the same in the Admin, where grids (listings) and forms are UI components declared in
XML in `view/adminhtml/ui_component/`. [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms) builds a
complete grid and form with their data providers and controllers, and extends core grids and forms.
