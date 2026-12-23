---
description: Run Jasmine with Grunt for Luma and Admin JavaScript in Mage-OS 4. Test Hyvä Alpine.js components in the browser with Playwright.
keywords: Mage-OS, JavaScript testing, Jasmine, Grunt, grunt spec, RequireJS, Squire, Luma, Admin, dev/tests/js/jasmine, UI component, jQuery widget, spy, Puppeteer, CI, Hyvä, Alpine.js, Playwright
---

# JavaScript testing

[TOC]

Mage-OS ships a Jasmine test setup for the RequireJS modules of the Luma, Blank and Admin themes: widgets, UI components
and other scripts in `view/*/web/js`. Grunt runs the specs in a headless browser against the theme's deployed static
files.

On a Hyvä store, use Jasmine for the Admin and
[test storefront components in the browser](#content-test-an-alpinejs-component-on-hyvä).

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

Run these commands once, from the project root, with Node.js and npm installed. Mage-OS names no Node.js version for
Grunt; see [System requirements](/docs/{{version}}/system-requirements#content-nodejs). The first `cp` overwrites a
`package.json` that the project root already has, so merge the two files by hand in that case:

```bash
cp package.json.sample package.json
cp Gruntfile.js.sample Gruntfile.js
npm install
```

`package.json.sample` contains Grunt, `grunt-contrib-jasmine`, `grunt-template-jasmine-requirejs` and `squirejs`, which
the specs use to mock dependencies. `npm install` also downloads, through Puppeteer, the headless Chrome that runs the
specs.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `grunt spec` never finishes
> ([mageos-magento2#444](https://github.com/mage-os/mageos-magento2/issues/444)). The first time it runs,
> `grunt-contrib-jasmine` downloads the latest Jasmine release. Current releases ship a single `boot.js` instead of the
> `boot0.js` and `boot1.js` that the Mage-OS spec runner loads, so the run stops after
> `Testing specs with Jasmine/latest via HeadlessChrome/...` and never finishes. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/544) is unreleased.

The fix pins Jasmine 5.1.2 in `dev/tests/js/jasmine/spec_runner/tasks/jasmine.js`. Until it's released, put Jasmine 5
into the download cache of `grunt-contrib-jasmine` once after `npm install`:

```bash
rm -rf node_modules/grunt-contrib-jasmine/.jasmine
npx pacote extract jasmine-core@5 node_modules/grunt-contrib-jasmine/.jasmine/latest
```

The cache lives in `node_modules`, so a fresh checkout, `npm ci` and every CI run start without it: run the two commands
there as well.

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

The run covers all core specs for the theme's area plus your own: on the test store, 1,522 specs for Luma in about four
minutes, and 1,301 Admin specs in less than a minute. Grunt lists every spec and writes JUnit reports to
`var/log/js-unit`. To run a single spec file, pass its path with `--file`:

```bash
npx grunt spec:luma --file=dev/tests/js/jasmine/tests/app/code/Vendor/Module/frontend/js/free-shipping-hint.test.js
```

`npx grunt spec:backend` runs the Admin specs. Deploy the Admin theme first:

```bash
bin/magento setup:static-content:deploy -f --area adminhtml --theme Magento/backend en_US
```

> **Note**
> In Mage-OS 4.0.0 to 4.2.0, the Admin run reports two failures in the core `validate-admin-password` specs of
> `tests/lib/mage/validation.test.js`. The bundled module `Aligent_Pci4Compatibility` adds an Admin mixin
> to `mage/validation` that replaces the rule with a fixed minimum of 12 characters, while the specs test the core rule,
> which reads the minimum from the field. They aren't caused by your code.

## Write a spec for your module

This module returns how much is missing for free shipping, based on the cart data that Luma keeps in the browser. Save
it as `app/code/Vendor/Module/view/frontend/web/js/free-shipping-hint.js`:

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
  `dev/tests/js` comes from the package `mage-os/magento2-base`, so a module installed with Composer can't put its specs
  there. Keep them in the module and copy them into `dev/tests/js/jasmine/tests` before the run, for example in CI.

Code that needs a real page, a session or the server is better covered by browser tests; see
[Functional testing](/docs/{{version}}/functional-testing).

## Spec a UI component

UI components are RequireJS modules too, so a spec loads them through Squire the same way. This component keeps the
missing amount in a tracked property, for a template to show. Save it as
`app/code/Vendor/Module/view/frontend/web/js/view/free-shipping-hint.js`:

```javascript
define([
    'uiComponent',
    'Magento_Customer/js/customer-data'
], function (Component, customerData) {
    'use strict';

    return Component.extend({
        defaults: {
            minimumAmount: 0,
            remainingAmount: 0,
            tracks: {
                remainingAmount: true
            }
        },

        initialize: function () {
            this._super();

            this.cart = customerData.get('cart');
            this.cart.subscribe(this.update, this);
            this.update(this.cart());

            return this;
        },

        update: function (cart) {
            var subtotal = Number(cart.subtotalAmount || 0);

            this.remainingAmount = Math.max(0, Math.round((this.minimumAmount - subtotal) * 100) / 100);
        }
    });
});
```

The spec mocks `customer-data` with a Knockout observable, so it can change the cart and check that the component
follows. Save it as `dev/tests/js/jasmine/tests/app/code/Vendor/Module/frontend/js/view/free-shipping-hint.test.js`:

```javascript
/* eslint-disable max-nested-callbacks */
define(['squire', 'ko'], function (Squire, ko) {
    'use strict';

    describe('Vendor_Module/js/view/free-shipping-hint', function () {
        var cart = ko.observable(),
            customerData = {
                get: jasmine.createSpy('get').and.returnValue(cart)
            },
            injector,
            Component;

        beforeEach(function (done) {
            cart({subtotalAmount: 20});
            injector = new Squire();
            injector.mock({'Magento_Customer/js/customer-data': customerData});
            injector.require(
                ['Vendor_Module/js/view/free-shipping-hint', 'knockoutjs/knockout-es5'],
                function (Constructor) {
                    Component = Constructor;
                    done();
                }
            );
        });

        afterEach(function () {
            injector.clean();
            injector.remove();
        });

        it('reads the cart section and computes the remaining amount', function () {
            var component = new Component({minimumAmount: 50});

            expect(customerData.get).toHaveBeenCalledWith('cart');
            expect(component.remainingAmount).toBe(30);
        });

        it('updates when the cart changes', function () {
            var component;

            spyOn(Component.prototype, 'update').and.callThrough();
            component = new Component({minimumAmount: 50});
            cart({subtotalAmount: 80});

            expect(component.update).toHaveBeenCalledWith({subtotalAmount: 80});
            expect(component.remainingAmount).toBe(0);
        });
    });
});
```

- Load `knockoutjs/knockout-es5` together with the component. `tracks` needs it, and without it the constructor fails
  with `Cannot read properties of undefined (reading 'isTracked')`. In the store, Magento_Ui loads it on every page.
- `jasmine.createSpy('get').and.returnValue(cart)` is a spy that also returns a value, so the spec checks which section
  the component reads.
- `spyOn(Component.prototype, 'update')` comes before `new Component()`. The subscription keeps a reference to the
  method it got in `initialize()`, so a spy set on the object afterwards is never called.
- The spec creates a new Squire injector for every test and removes it afterwards. Reusing one after `remove()` fails
  with `Cannot read properties of undefined (reading 'undef')`.

## Spec a jQuery widget

A jQuery widget works on a DOM element, so the spec creates one and removes it after each test. This widget loads the
cart subtotal from a URL and shows the missing amount. Save it as
`app/code/Vendor/Module/view/frontend/web/js/free-shipping-banner.js`:

```javascript
define([
    'jquery',
    'jquery-ui-modules/widget'
], function ($) {
    'use strict';

    $.widget('vendor.freeShippingBanner', {
        options: {
            url: '',
            minimumAmount: 0
        },

        _create: function () {
            this.refresh();
        },

        refresh: function () {
            return $.ajax({
                url: this.options.url,
                dataType: 'json'
            }).done(function (cart) {
                var remaining = Math.max(0, this.options.minimumAmount - Number(cart.subtotal || 0));

                this.element.toggleClass('free-shipping-reached', remaining === 0)
                    .text(remaining === 0 ? 'Free shipping' : 'Add ' + remaining.toFixed(2) + ' more');
            }.bind(this));
        }
    });

    return $.vendor.freeShippingBanner;
});
```

The spec replaces `$.ajax` with a spy that returns a jQuery Deferred, so no request leaves the browser and each test
decides when and with what the "server" answers. Save it as
`dev/tests/js/jasmine/tests/app/code/Vendor/Module/frontend/js/free-shipping-banner.test.js`:

```javascript
/* eslint-disable max-nested-callbacks */
define([
    'jquery',
    'Vendor_Module/js/free-shipping-banner'
], function ($) {
    'use strict';

    describe('Vendor_Module/js/free-shipping-banner', function () {
        var element;

        beforeEach(function () {
            element = $('<div></div>').appendTo('body');
        });

        afterEach(function () {
            element.freeShippingBanner('destroy');
            element.remove();
        });

        it('shows the missing amount from the server response', function () {
            spyOn($, 'ajax').and.returnValue($.Deferred().resolve({subtotal: 20}).promise());

            element.freeShippingBanner({url: '/vendor/cart/summary', minimumAmount: 50});

            expect($.ajax).toHaveBeenCalledWith(jasmine.objectContaining({url: '/vendor/cart/summary'}));
            expect(element.text()).toBe('Add 30.00 more');
        });

        it('marks the banner once the minimum is reached', function (done) {
            var response = $.Deferred();

            spyOn($, 'ajax').and.returnValue(response.promise());
            element.freeShippingBanner({minimumAmount: 50});
            expect(element.text()).toBe('');

            element.freeShippingBanner('refresh').then(function () {
                expect(element.hasClass('free-shipping-reached')).toBe(true);
                expect(element.text()).toBe('Free shipping');
                done();
            });
            setTimeout(function () {
                response.resolve({subtotal: 80});
            }, 10);
        });
    });
});
```

- The first test resolves the Deferred before the widget asks, so the callbacks run at once and the test stays
  synchronous.
- The second test answers later. It takes Jasmine's `done` callback and calls it in a `then()` on the promise that
  `refresh()` returns. Jasmine waits until `done` is called, by default for up to five seconds.
- The coding standard's ESLint rules allow three nested callbacks, and specs need more. The core specs turn the rule off
  with the comment in the first line, and so do these.
- `jasmine.objectContaining()` checks only the options the test cares about.
- `destroy` removes the widget, so the next test starts with a clean element.

## Debug a spec in a browser

A failing spec is easier to understand in a browser, with the developer tools open. Add this task to the project's
`Gruntfile.js`, next to the `spec` task. It builds the spec runner page and serves it instead of running it headless:

```javascript
'spec-debug': function (theme) {
    var runner = require('./dev/tests/js/jasmine/spec_runner');

    runner.init(grunt, { theme: theme });

    grunt.task.run(['jasmine:' + theme + ':build', 'connect:' + theme + ':keepalive']);
},
```

Start it with the theme and, optionally, one spec file:

```bash
npx grunt spec-debug:luma --file=dev/tests/js/jasmine/tests/app/code/Vendor/Module/frontend/js/view/free-shipping-hint.test.js
```

```text
Running "jasmine:luma:build" (jasmine) task

Running "connect:luma:keepalive" (connect) task
Waiting forever...
Started connect web server on http://localhost:8000
```

Open `http://localhost:8000/_SpecRunner.html`. Jasmine shows the results on the page, and you can set breakpoints in
the spec or in the module and reload. The server reads the specs from `dev/tests/js/jasmine/tests` on every request,
but the module from `pub/static`, so deploy the static files again after you change the module. If Grunt runs in a
container, publish port 8000. Stop the server with Ctrl+C.

## Run the specs in CI

The runner starts Chrome through Puppeteer with `--no-sandbox` and `--disable-setuid-sandbox`
(`dev/tests/js/jasmine/spec_runner/tasks/jasmine.js`), so it also runs as root in a container. The container needs
Node.js 20 or newer, because Grunt's dependencies in `package.json.sample` don't load on Node.js 18
(`TypeError: (0 , I.tracingChannel) is not a function`), and the system libraries of Chrome. The PHP container of a
Warden environment has both. For a separate container, this `Dockerfile` takes the Puppeteer image with the Chrome that
`grunt-contrib-jasmine` expects and adds Node.js 22:

```text
FROM node:22-bookworm-slim AS node
FROM ghcr.io/puppeteer/puppeteer:19.11.1
COPY --from=node /usr/local/bin/node /usr/local/bin/node
```

Build it once, then run Grunt in it with the project mounted:

```bash
docker build -t jasmine-runner .
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PUPPETEER_CACHE_DIR=/home/pptruser/.cache/puppeteer \
    -v "$PWD":/var/www/html -w /var/www/html --entrypoint node jasmine-runner \
    node_modules/grunt/bin/grunt spec:luma
```

`PUPPETEER_CACHE_DIR` points Puppeteer to the Chrome of the image, because `HOME` is changed so that the user of the
host can write to it. Before the run, the job needs `npm ci` or `npm install`, the Jasmine workaround from
[Set up Grunt](#content-set-up-grunt) and the deployed static files of the theme. To save downloads, cache
`node_modules`, which then also keeps the Jasmine 5 copy, and Puppeteer's Chrome download in `~/.cache/puppeteer` if
the job doesn't use the image above. The JUnit reports in `var/log/js-unit` can be published as test results.

## Test an Alpine.js component on Hyvä

The [delivery notice](/docs/{{version}}/hyva-alpine-components#content-write-a-component) registers its Alpine.js
component in a product page template. Test the rendered page so the test also checks the layout handle, script
registration and the store's Content Security Policy. A unit test of the `toggle()` method alone misses those steps.

Install the example template and layout in an enabled module, flush the cache and follow the
[Playwright setup](/docs/{{version}}/functional-testing#content-test-a-hyvä-storefront-with-playwright).
Set `PRODUCT_URL` to an English product page that shows the button. Save the following test in
`dev/tests/storefront/delivery.spec.js`.

```javascript
const { test, expect } = require('@playwright/test');

test('delivery information opens and closes', async ({ page }) => {
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(process.env.PRODUCT_URL);

    const button = page.getByRole('button', { name: 'Delivery information' });
    const details = page.getByText('Orders placed on weekdays before 2 pm ship the same day.');
    await expect(button).toHaveAttribute('aria-expanded', 'false');
    await expect(details).toBeHidden();

    await button.click();
    await expect(button).toHaveAttribute('aria-expanded', 'true');
    await expect(details).toBeVisible();

    await button.click();
    await expect(button).toHaveAttribute('aria-expanded', 'false');
    await expect(details).toBeHidden();
    expect(errors).toEqual([]);
});
```

Run the test from `dev/tests/storefront`.

```bash
npx playwright test delivery.spec.js
```

Expect `1 passed`. Checking the initial `aria-expanded` value waits for Alpine to bind the button. A hidden-text
assertion alone would also pass if the template were missing. If the button appears but the attribute never does,
check the browser console for Alpine errors and blocked scripts. A CSP violation can appear there without raising
a `pageerror`. Repeat the test on a
[strict CSP store](/docs/{{version}}/hyva-getting-started#content-test-against-a-strict-csp)
if you support both Alpine builds.

## Lint JavaScript

The coding standard's ESLint rules check the same RequireJS and jQuery code. How to run them is on
[Static testing](/docs/{{version}}/static-testing#content-eslint).

## Related pages

- [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)
- [UI components in Luma](/docs/{{version}}/ui-components)
- [Functional testing](/docs/{{version}}/functional-testing)
- [Unit testing](/docs/{{version}}/unit-testing)
