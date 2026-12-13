---
description: JavaScript in Luma-based Mage-OS themes - RequireJS modules, data-mage-init, text/x-magento-init, requirejs-config.js, mixins, jQuery widgets and CSP.
keywords: Mage-OS JavaScript, Luma, RequireJS, requirejs-config.js, data-mage-init, x-magento-init, mixins, jQuery widget, CSP, secureRenderer
---

# JavaScript in Luma themes

[TOC]

> **Note**
> This page applies to Luma-based themes, that is themes that inherit from `Magento/blank` or `Magento/luma`. Hyvä
> themes use Alpine.js instead of RequireJS; see
> [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack) and
> [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).

Luma loads JavaScript as AMD modules through RequireJS. Mage-OS ships jQuery, jQuery UI widgets, Knockout and
Underscore (not Lodash) as modules. You write your code as a module, and the template tells Mage-OS which module
to run on which element.

## JavaScript modules

A module is a file that calls `define()` with its dependencies and returns what it exports. Its ID comes from its
location:

| File | Module ID |
|------|-----------|
| `app/code/Vendor/Module/view/frontend/web/js/notice.js` | `Vendor_Module/js/notice` |
| `app/design/frontend/Vendor/theme/web/js/menu.js` | `js/menu` |
| `app/design/frontend/Vendor/theme/Vendor_Module/web/js/notice.js` | `Vendor_Module/js/notice` (replaces the module's file in this theme) |

A module that should run on an element returns a function. Mage-OS calls it with the configuration from the
template and the element. `view/frontend/web/js/notice.js` of `Vendor_Module`:

```javascript
define([
    'jquery'
], function ($) {
    'use strict';

    return function (config, element) {
        $(element).find('[data-role="close"]').on('click', function () {
            $(element).hide();
        });

        if (config.message) {
            $(element).find('[data-role="message"]').text(config.message);
        }
    };
});
```

RequireJS loads all dependencies before it runs the callback; the order of the dependency array doesn't define a
load order between them. Mage-OS sets the RequireJS `baseUrl` to the static files of the current theme and locale,
so don't set `baseUrl` yourself and don't load a second jQuery from a CDN.

You can use ES2015 syntax such as `const` inside the factory function if your target browsers support it.
RequireJS expects an AMD module here. Compile code with native `import` and `export` to AMD before shipping
it. Static content deployment doesn't transpile JavaScript. Test the deployed, minified files as well.

### Common dependencies

Use the IDs in the first column in your `define()` array. The examples use the callback parameter names in
the second column.

| Module ID | Parameter | Use |
|-----------|-----------|-----|
| `mage/url` | `url` | `url.build('checkout/cart/')` prepends the store's base URL. |
| `mage/storage` | `storage` | `storage.get(path)` builds the URL and returns a jQuery request. For a JSON endpoint, use `storage.post(path, JSON.stringify(data))`. |
| `mage/translate` | `$t` | `$t('Close')` looks up the phrase in the dictionary built from `js-translation.json`. |
| `Magento_Ui/js/modal/modal` | `modal` | `modal(options, $(element))` initializes the modal widget. Open it with `$(element).modal('openModal')`. |
| `mage/cookies` | | Also require `jquery` as `$`. Read a cookie with `$.mage.cookies.get('form_key')`. |
| `domReady!` | | Wait for the DOM before running the callback. |
| `text!Magento_Ui/templates/modal/modal-popup.html` | `template` | Load the file contents as a string. |

Put dependencies that you load only for their side effects last so that the parameters line up.
See [JavaScript translations](/docs/{{version}}/i18n#content-javascript-translations) for how to get a phrase
into the dictionary.

## Run a module on a page

Mage-OS loads `mage/bootstrap` on every Luma page (it is a `deps` entry of `Magento_Theme`). It looks for
`data-mage-init` attributes and `text/x-magento-init` scripts, loads the named modules and calls them. This works
anywhere in the page's HTML, including CMS content. HTML that your code inserts later is processed only after you
trigger `contentUpdated` on it: `$(element).trigger('contentUpdated')`.

### data-mage-init

The attribute holds a JSON object: module ID (or alias) as key, configuration as value. In a template of the module:

```html
<div class="vendor-notice" data-mage-init='{"Vendor_Module/js/notice": {"message": "Welcome!"}}'>
    <p data-role="message"></p>
    <button type="button" data-role="close">Close</button>
</div>
```

The block shows "Welcome!", and **Close** hides it. If the module ID is wrong, nothing happens on the page, and the
browser console shows `Script error for "<module id>"`.

When the configuration comes from PHP, encode it with `json_encode()` and escape it as an attribute:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\Escaper $escaper
 */
$config = ['Vendor_Module/js/notice' => ['message' => (string) __('Welcome!')]];
?>
<div class="vendor-notice"
     data-mage-init="<?= $escaper->escapeHtmlAttr(json_encode($config, JSON_THROW_ON_ERROR)) ?>">
    <p data-role="message"></p>
    <button type="button" data-role="close"><?= $escaper->escapeHtml(__('Close')) ?></button>
</div>
```

### text/x-magento-init

A `text/x-magento-init` script does the same for any CSS selector. The browser doesn't execute it; Mage-OS reads
it as JSON:

```html
<script type="text/x-magento-init">
{
    ".vendor-notice": {
        "Vendor_Module/js/notice": {"message": "Welcome!"}
    }
}
</script>
```

- The module runs once for every element that matches the selector.
- `"*"` runs the module once without an element (the second argument is `false`). Use it for code that isn't
  tied to markup.
- The content must be valid JSON: no comments, no functions. Build dynamic content with `json_encode()`, which
  escapes `/` by default, so a value can't close the `<script>` tag.

Inside Knockout templates (`.html` files of UI components), neither of the two runs. Use the `mageInit` binding
there, or a UI component (see [UI components in Luma](/docs/{{version}}/ui-components)).

To read customer data in a module, use `Magento_Customer/js/customer-data`; see
[Private content and customer sections](/docs/{{version}}/private-content-on-luma). To send data to a controller,
with the form key, see
[Call the endpoint from JavaScript](/docs/{{version}}/storefront-controllers-and-routing#content-call-the-endpoint-from-javascript).

### Find the template that initialized a module

1. In the browser's **Network** panel, open the document response and search for the module ID or its
   `map` alias. Inspecting the live DOM can miss it. `mage/apply/main` removes `data-mage-init` and
   `mage/apply/scripts` removes the initialization scripts as it processes them.
2. Search the module's `view/frontend` directory and the active theme for the ID, alias or a distinctive
   selector from the response. Check the layout XML for the block that renders the template.
3. If several themes override the same template, enable
   [template hints](/docs/{{version}}/getting-started-with-mage-os-development#content-debug)
   on your development store to see which file rendered the block. To locate the JavaScript file itself,
   run `require.toUrl('Vendor_Module/js/notice.js')` in the console.

### Inline scripts and CSP

Mage-OS sends a [Content Security Policy](/docs/{{version}}/content-security-policy). On most storefront pages it runs
in report-only mode, but on the checkout
(`checkout_index_index`) and the multishipping billing step it is enforced with inline scripts disabled (see `csp` in
`Magento_Checkout` and `Magento_Multishipping` `etc/config.xml`). There, a plain `<script>require([...])</script>` is
blocked, and the console shows "Executing inline script violates the following Content Security Policy directive". On
the other pages the report-only policy allows inline scripts, so the same tag runs without a report.

Use `data-mage-init` or `text/x-magento-init` instead; both are data, not executable script. If you really need
inline JavaScript, render the tag with `$secureRenderer`. On pages that block inline scripts, it adds a CSP nonce
to the tag:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\View\Helper\SecureHtmlRenderer $secureRenderer
 */
$scriptString = <<<JS
    require(['Vendor_Module/js/tracker'], function (tracker) {
        tracker.start();
    });
JS;
?>
<?= /* @noEscape */ $secureRenderer->renderTag('script', [], $scriptString, false) ?>
```

The last argument `false` means the content is not text to escape. Don't write inline event handlers such as
`onclick="..."`; bind events in a module, or use `$secureRenderer->renderEventListenerAsTag()`.

[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-content-security-policy-on-the-checkout)
lists what this means for checkout code.

## requirejs-config.js

Each module and theme can add RequireJS configuration in a `requirejs-config.js` file. The merge order and which value
wins are in [requirejs-config.js](/docs/{{version}}/requirejs-config_js). The file goes here:

- In a module: `view/frontend/requirejs-config.js` (or `view/base/` for both areas).
- In a theme: `requirejs-config.js` in the theme root, or `<Vendor_Module>/requirejs-config.js`.

The file declares a `config` variable. Mage-OS wraps every file, passes `config` to `require.config()` and merges
all of them into one `requirejs-config.js` per theme and locale in `pub/static`:

```javascript
var config = {
    map: {
        '*': {
            vendorNotice: 'Vendor_Module/js/notice'
        }
    },
    paths: {
        'vendor/slider': 'Vendor_Module/js/lib/slider.min'
    },
    shim: {
        'vendor/slider': {
            deps: ['jquery']
        }
    },
    deps: [
        'Vendor_Module/js/everywhere'
    ],
    config: {
        mixins: {
            'mage/validation': {
                'Vendor_Module/js/validation-mixin': true
            }
        }
    }
};
```

| Key | Use |
|-----|-----|
| `map` | An alias for a module ID, so templates can write `data-mage-init='{"vendorNotice": {}}'`. An alias loads nothing on its own. |
| `paths` | A module ID for a file at another location, typically a third-party library (without `.js`). |
| `shim` | Dependencies and the exported global of a script that is not an AMD module. AMD modules need no shim. |
| `deps` | Modules loaded on every page. Each one costs every page load; prefer initializing modules from templates. |
| `config.mixins` | Mixins for other modules (see below). |

`map` can also replace a module. With this entry under `'*'`, every module that requires the original gets yours:
`'Magento_Catalog/js/catalog-add-to-cart': 'Vendor_Module/js/catalog-add-to-cart'`. With the ID of one module as the
key instead of `'*'`, only that module gets the replacement. A replaced file no longer receives fixes from Mage-OS
updates, so prefer a mixin when you only change part of a module.

In developer mode, Mage-OS writes the merged file
(`pub/static/frontend/<Vendor>/<theme>/<locale>/requirejs-config.js`) again on every page request that the full
page cache doesn't answer. Browsers cache it like every static file, so reload with the browser cache disabled. In
production mode, run `bin/magento setup:static-content:deploy` after changes. In the browser console,
`require.s.contexts._.config` shows the merged configuration that the page uses, including `map` and
`config.mixins`.

The same goes for your `.js` files. In developer mode, the files in `pub/static` are links to your source files, so a
change shows after a reload with the browser cache disabled, and a new file is published on its first request. In
production mode, run `bin/magento setup:static-content:deploy`.

### Production settings

`dev/js/minify_files` minifies JavaScript. `dev/js/merge_files` combines eligible script tags from the page
head. RequireJS can still request individual modules. `dev/js/enable_js_bundling` groups modules into bundles
that can include code the current page never uses. Compare the bytes transferred and the time to interaction
on the same pages before and after each change. See
[Optimize storefront assets](/docs/{{version}}/performance-best-practices#content-optimize-storefront-assets)
for the deployment commands and a measured example.

## Mixins

A mixin changes what another module returns, before any other code receives it. It is the upgrade-safe way to
change core JavaScript without copying the file.

Declare it under `config.mixins` with the full module ID of the target (not a `map` alias), as in the
`requirejs-config.js` above. `true` enables the mixin; `false` disables a mixin that another module declared.

The mixin returns a function. That function receives the target's return value and must return it, changed or
not. This mixin for `mage/validation` adds a validation rule:

```javascript
define([
    'jquery',
    'mage/translate'
], function ($, $t) {
    'use strict';

    return function (validation) {
        $.validator.addMethod(
            'validate-vendor-code',
            function (value) {
                return value === '' || /^[A-Z]{3}-\d{4}$/.test(value);
            },
            $t('Enter a code like ABC-1234.')
        );

        return validation;
    };
});
```

Save it as `view/frontend/web/js/validation-mixin.js`. Any form that uses Mage-OS validation can now use the rule:

```html
<form class="form" action="#" method="post" data-mage-init='{"validation": {}}'>
    <input type="text" name="vendor_code" data-validate="{'validate-vendor-code':true}">
    <button type="submit" class="action primary">Save</button>
</form>
```

For a jQuery UI widget, the mixin redefines the widget on top of the original and returns the new constructor.
`this._super()` calls the original method:

```javascript
define([
    'jquery'
], function ($) {
    'use strict';

    return function (widget) {
        $.widget('mage.catalogAddToCart', widget, {
            disableAddToCartButton: function (form) {
                this._super(form);
                $(form).addClass('vendor-adding');
            },

            enableAddToCartButton: function (form) {
                this._super(form);
                $(form).removeClass('vendor-adding');
            }
        });

        return $.mage.catalogAddToCart;
    };
});
```

Save it as `view/frontend/web/js/catalog-add-to-cart-mixin.js`. Its target is
`Magento_Catalog/js/catalog-add-to-cart`; register it under that key in `config.mixins`.

## jQuery UI widgets

Many Luma components are jQuery UI widgets, and you can write your own. Define it with `$.widget()` and return the
constructor; `data-mage-init` then creates the widget on the element with the configuration as options.
`view/frontend/web/js/notice-widget.js`:

```javascript
define([
    'jquery',
    'jquery-ui-modules/widget'
], function ($) {
    'use strict';

    $.widget('vendor.notice', {
        options: {
            closeSelector: '[data-role="close"]'
        },

        _create: function () {
            this._on(this.element.find(this.options.closeSelector), {
                click: function () {
                    this.element.hide();
                }
            });
        }
    });

    return $.vendor.notice;
});
```

```html
<div class="vendor-notice" data-mage-init='{"Vendor_Module/js/notice-widget": {"closeSelector": ".close"}}'>
    <button type="button" class="close">Close</button>
</div>
```

Mage-OS's own widgets have short aliases in `Magento_Theme`'s `requirejs-config.js`, for example `collapsible`,
`tabs`, `accordion`, `dropdownDialog`, `tooltip` and `validation`.
