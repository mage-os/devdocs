---
description: Run the Jasmine tests for Luma and Admin JavaScript in Mage-OS 4 with Grunt, and write specs for your own RequireJS modules.
keywords: Mage-OS, JavaScript testing, Jasmine, Grunt, grunt spec, RequireJS, Squire, Luma, Admin, dev/tests/js/jasmine
---

# JavaScript testing

[TOC]

Mage-OS ships a Jasmine test setup for the RequireJS modules of the Luma, Blank and Admin themes: widgets, UI components
and other scripts in `view/*/web/js`. Grunt runs the specs in a headless browser against the theme's deployed static
files.

> **Note**
> Hyvä themes use Alpine.js instead of RequireJS and KnockoutJS, so this setup doesn't cover Hyvä storefront code. It
> still covers JavaScript in the Admin.

## How the setup works

| Part | Location |
|------|----------|
| Specs | `dev/tests/js/jasmine/tests`, for example `tests/app/code/Magento/Catalog/frontend/js/product/breadcrumbs.test.js` |
| Spec runner and its settings | `dev/tests/js/jasmine/spec_runner` (`settings.json`) |
| RequireJS configuration for the tests | `dev/tests/js/jasmine/require.conf.js` |
| Themes you can test | `dev/tools/grunt/configs/themes.js`: `blank` and `luma` (frontend), `backend` (Admin) |

The runner collects the specs that match `tests/app/code/**/<area>/**/*.test.js` (plus the `base` area and
`tests/lib`) for the area of the theme you test. It loads RequireJS, the theme's `requirejs-config.js` and the modules
under test from `pub/static/<area>/<theme>/<locale>`, so the theme's static files must be deployed first.

## Set up Grunt

Run these commands once, from the project root, with Node.js and npm installed:

```bash
cp package.json.sample package.json
cp Gruntfile.js.sample Gruntfile.js
npm install
```

`package.json.sample` contains Grunt, `grunt-contrib-jasmine`, `grunt-template-jasmine-requirejs` and `squirejs`, which
the specs use to mock dependencies.

Deploy the static files of the theme you want to test, here Luma with the `en_US` locale that `themes.js` configures for
it. Repeat the deployment after you change the JavaScript under test.

```bash
bin/magento setup:static-content:deploy -f --theme Magento/luma en_US
```

## Run the specs

Pass the theme name from `themes.js` to the `spec` task:

```bash
npx grunt spec:luma
```

`npx grunt spec:backend` runs the Admin specs. The run covers all core specs for that area, plus your own.

## Write a spec for your module

This module returns how much is missing for free shipping, based on the cart data that Luma keeps in the browser. Save it
as `app/code/Vendor/Module/view/frontend/web/js/free-shipping-hint.js`:

```javascript
define(['Magento_Customer/js/customer-data'], function (customerData) {
    'use strict';

    return {
        remainingAmount: function (minimumAmount) {
            var subtotal = Number(customerData.get('cart')().subtotalAmount || 0);

            return Math.max(0, Math.round((minimumAmount - subtotal) * 100) / 100);
        }
    };
});
```

The spec replaces `Magento_Customer/js/customer-data` with a mock through Squire, so it controls the cart subtotal and
doesn't need a session or a server. Save it as
`dev/tests/js/jasmine/tests/app/code/Vendor/Module/frontend/js/free-shipping-hint.test.js`, the path of the module with
`view/frontend/web` replaced by `frontend` under `tests/app/code`:

```javascript
define(['squire'], function (Squire) {
    'use strict';

    describe('Vendor_Module/js/free-shipping-hint', function () {
        var injector = new Squire(),
            cart = {},
            mocks = {
                'Magento_Customer/js/customer-data': {
                    get: function () {
                        return function () {
                            return cart;
                        };
                    }
                }
            },
            freeShippingHint;

        beforeAll(function (done) {
            injector.mock(mocks);
            injector.require(['Vendor_Module/js/free-shipping-hint'], function (instance) {
                freeShippingHint = instance;
                done();
            });
        });

        afterAll(function () {
            injector.clean();
            injector.remove();
        });

        it('returns the amount that is missing for free shipping', function () {
            cart = {subtotalAmount: 20};
            expect(freeShippingHint.remainingAmount(50)).toBe(30);
        });

        it('returns 0 once the minimum amount is reached', function () {
            cart = {subtotalAmount: 80};
            expect(freeShippingHint.remainingAmount(50)).toBe(0);
        });
    });
});
```

- The spec tests the module's own logic: the subtraction, the rounding and the lower limit of 0. The mock only supplies
  the input.
- `injector.require()` loads the module with the mocks in place. `injector.clean()` and `injector.remove()` drop the
  mocks and the RequireJS context after the spec, so other specs get the real modules.
- Specs live in `dev/tests/js/jasmine/tests`, not in your module, because the runner only collects specs from there.

Code that needs a real page, a session or the server is better covered by browser tests; see
[Functional testing](/docs/{{version}}/functional-testing).
