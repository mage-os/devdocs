---
description: Test Mage-OS 4 in the browser with MFTF and Selenium or Playwright on Hyvä, and test REST and GraphQL with the API-functional suite.
keywords: Mage-OS, functional testing, MFTF, Magento Functional Testing Framework, Selenium, Playwright, Hyvä, API-functional tests, GraphQL tests, REST tests, _webApiCall, serviceInfo, mftf doctor, suites, extends, skip
---

# Functional testing

[TOC]

Functional tests check complete features from the outside, against a running store. Mage-OS 4.1 ships two frameworks for
them:

- **MFTF** (Magento Functional Testing Framework) drives a real browser through Selenium. Tests are XML files in your
  module's `Test/Mftf` directory. The project's `require-dev` installs it as
  `mage-os/magento2-functional-testing-framework`, in the same version as Mage-OS, for example 4.1.0.
- **API-functional tests** are PHPUnit tests that send REST, SOAP or GraphQL requests to the store. The framework lives
  in `dev/tests/api-functional`.

Both run against an installed store and change its data. Use a dedicated test instance. For a Hyvä storefront,
you can also [test the cart with Playwright](#content-test-a-hyvä-storefront-with-playwright).

## Browser tests with MFTF

### Prepare the store and Selenium

MFTF needs:

- A running Mage-OS store that the test runner reaches at its base URL.
- A Selenium server with Chrome. MFTF connects to `127.0.0.1:4444` unless you set `SELENIUM_HOST` and `SELENIUM_PORT`;
  see [Start Selenium](#content-start-selenium).
- Admin settings that MFTF's Admin tests expect:

  ```bash
  bin/magento config:set admin/security/use_form_key 0
  bin/magento config:set web/seo/use_rewrites 1
  ```

- Two-factor authentication for the Admin user that MFTF logs in with. Admin 2FA is on by default in Mage-OS. MFTF
  generates the one-time codes itself from a shared secret, so configure Google Authenticator for that user with a
  Base32 secret:

  ```bash
  bin/magento config:set twofactorauth/general/force_providers google
  bin/magento security:tfa:google:set-secret admin <base32-secret>
  ```

### Set up the MFTF project

Run this once from the project root:

```bash
vendor/bin/mftf build:project --MAGENTO_BASE_URL=https://app.shop.test/ --MAGENTO_BACKEND_NAME=admin
```

`build:project` creates `dev/tests/acceptance/.env`, the Codeception configuration (`codeception.yml` and
`tests/functional.suite.yml`), `.credentials.example` and `utils/command.php` in `dev/tests/acceptance`. Check `.env`
afterwards: `MAGENTO_BASE_URL` is the storefront URL, `MAGENTO_BACKEND_NAME` the Admin path and `MAGENTO_ADMIN_USERNAME`
the Admin user. Add `SELENIUM_HOST` and `SELENIUM_PORT` if Selenium doesn't run on the same machine.

Secrets go into `dev/tests/acceptance/.credentials`, never into `.env`. Copy `.credentials.example` and fill in the two
values MFTF needs to log in to the Admin:

```text
magento/tfa/OTP_SHARED_SECRET=<base32-secret>
magento/MAGENTO_ADMIN_PASSWORD=<admin-password>
```

Tests that run `bin/magento` commands (the `magentoCLI` action) call `dev/tests/acceptance/utils/command.php` through
the web server, at `<MAGENTO_BASE_URL>dev/tests/acceptance/utils/command.php`. With Apache, copy
`dev/tests/acceptance/.htaccess.sample` to `.htaccess` to allow the request. With nginx and the usual web root `pub/`,
add a `location` that passes this one script to PHP, on the test instance only. In Warden, put it into
`.warden/nginx/mftf-command.conf`:

```text
# MFTF runs bin/magento commands through this script; test instances only
location = /dev/tests/acceptance/utils/command.php {
    root $MAGE_ROOT;
    fastcgi_pass $fastcgi_backend;
    include fastcgi_params;
    fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
}
```

Mount it into the nginx container with `.warden/warden-env.yml`, then run `warden env up`:

```yaml
services:
  nginx:
    volumes:
      - ./.warden/nginx/mftf-command.conf:/etc/nginx/default.d/mftf-command.conf:ro
```

With the `nginx.conf.sample` of Mage-OS, add the same `location` to the `server` block, with
`fastcgi_pass fastcgi_backend;` for the upstream that the sample defines. A request to the script without parameters
then answers with HTTP 412 instead of 403 or 404.

### Start Selenium

The Selenium images run Chrome and the WebDriver server in one container. Start it in the Docker network of the store,
so that the test runner reaches it by name, and map the store's host name to the address the store answers on. In a
Warden environment, that's the Traefik address that the PHP container resolves the host name to:

```bash
docker run -d --name selenium --network <env-name>_default --shm-size=2g \
    --add-host app.shop.test:"$(warden env exec -T php-fpm getent hosts app.shop.test | awk '{print $1}')" \
    -e SE_NODE_MAX_SESSIONS=2 -e SE_NODE_OVERRIDE_MAX_SESSIONS=true -e SE_NODE_SESSION_TIMEOUT=60 \
    selenium/standalone-chrome:4.54.0-20261124
```

Then set `SELENIUM_HOST=selenium` and `SELENIUM_PORT=4444` in `dev/tests/acceptance/.env`. The other settings matter:

- Two sessions: a suite opens a browser session for its `before` hook and keeps it while its tests run, so with the
  default of one session, the first test fails with `Can't connect to WebDriver`.
- A short session timeout: `mftf doctor` and `run:test` leave their browser session open after they finish. Selenium
  closes it once the timeout has passed, here after about 100 seconds. Until then, the next run can fail with the same
  message. Restarting the container also frees the sessions.
- With a certificate that Chrome doesn't trust, such as the one of a local development environment, the pages don't
  load. Add `acceptInsecureCerts: true` next to `unhandledPromptBehavior` in the `capabilities` of
  `dev/tests/acceptance/tests/functional.suite.yml`.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, a suite fails at its end with `Unable to find handler for (GET) /wd/hub/sessions`
> ([mageos-magento2#527](https://github.com/mage-os/mageos-magento2/issues/527)). With
> `SELENIUM_CLOSE_ALL_SESSIONS=true`, the default in `.env`, the generated suite class asks Selenium for the list of all
> sessions, which Selenium 4 no longer offers. Set `SELENIUM_CLOSE_ALL_SESSIONS=false`. Upstream MFTF fixed it in 6.0.3
> and 7.0.1.

`vendor/bin/mftf doctor` checks the setup: it requests an Admin API token with the credentials and the one-time code,
connects to Selenium, opens the Admin and the storefront in the browser, and runs a command through `command.php`:

```text
 Requesting API token for admin user through cURL ...
 [OK] Successful
 Connecting to Selenium Server ...
 [OK] Successful
 Loading Admin page ...
 [OK] Successful
 Loading Storefront page ...
 [OK] Successful
 Running Magento CLI ...
 [OK] Successful
```

### Write an MFTF test

MFTF collects the XML files from the `Test/Mftf` directory of every module. The directory has one subdirectory per file
type:

| Directory | Contains |
|-----------|----------|
| `Test/Mftf/Test` | Tests: the steps to run and the checks |
| `Test/Mftf/ActionGroup` | Reusable sequences of steps |
| `Test/Mftf/Section` | Named CSS or XPath selectors for one part of a page |
| `Test/Mftf/Page` | Page URLs and the sections they contain |
| `Test/Mftf/Data` | Test data entities, such as products or configuration values |

This test checks that the cart shows the free shipping hint that the class from
[Unit testing](/docs/{{version}}/unit-testing) computes. The block, view model and template from
[Test controllers](/docs/{{version}}/integration-testing#content-test-controllers) render it in Luma's cart, in an
element with the CSS class `free-shipping-hint`. The test reuses core data entities and action groups. Save it as
`app/code/Vendor/Module/Test/Mftf/Test/StorefrontFreeShippingHintTest.xml`:

```xml no-validate
<?xml version="1.0" encoding="UTF-8"?>
<tests xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:mftf:Test/etc/testSchema.xsd">
    <test name="StorefrontFreeShippingHintTest">
        <annotations>
            <features value="Vendor_Module"/>
            <stories value="Free shipping hint"/>
            <title value="The cart shows how much is missing for free shipping"/>
            <description value="Adds a product below the free shipping minimum to the cart and checks the hint."/>
            <severity value="MAJOR"/>
            <group value="vendor_module"/>
        </annotations>
        <before>
            <magentoCLI command="config:set carriers/freeshipping/active 1" stepKey="enableFreeShipping"/>
            <magentoCLI command="config:set carriers/freeshipping/free_shipping_subtotal 1000" stepKey="setMinimumAmount"/>
            <createData entity="SimpleProduct2" stepKey="createProduct"/>
        </before>
        <after>
            <deleteData createDataKey="createProduct" stepKey="deleteProduct"/>
            <magentoCLI command="config:set carriers/freeshipping/active 0" stepKey="disableFreeShipping"/>
        </after>
        <actionGroup ref="StorefrontOpenProductEntityPageActionGroup" stepKey="openProductPage">
            <argument name="product" value="$createProduct$"/>
        </actionGroup>
        <actionGroup ref="StorefrontAddSimpleProductToShoppingCartActionGroup" stepKey="addProductToCart">
            <argument name="product" value="$createProduct$"/>
        </actionGroup>
        <actionGroup ref="StorefrontCartPageOpenActionGroup" stepKey="openCart"/>
        <see selector="{{StorefrontFreeShippingHintSection.hint}}" userInput="more to get free shipping" stepKey="seeHint"/>
    </test>
</tests>
```

The selector lives in a section file, so a markup change means one edit instead of one per test. Save it as
`app/code/Vendor/Module/Test/Mftf/Section/StorefrontFreeShippingHintSection.xml`:

```xml no-validate
<?xml version="1.0" encoding="UTF-8"?>
<sections xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:noNamespaceSchemaLocation="urn:magento:mftf:Page/etc/SectionObject.xsd">
    <section name="StorefrontFreeShippingHintSection">
        <element name="hint" type="text" selector=".free-shipping-hint"/>
    </section>
</sections>
```

- `createData` creates the product through the REST API before the test, and `deleteData` removes it afterwards.
  `$createProduct$` refers to the created product.
- Every step needs a `stepKey` that is unique within the test.
- `<group>` lets you run all tests of your module together.

> **Note**
> The core storefront sections and action groups expect Luma markup. On Hyvä, keep the setup and Admin steps and
> replace the storefront selectors and actions, or [use Playwright](#content-test-a-hyvä-storefront-with-playwright).

Admin tests run against the M137 Admin theme, which Mage-OS 4 selects by default. It overrides no Admin templates: it
replaces the logo of the login page, adds the `<body>` class `m137-admin-theme` and moves the notification area into
the header.

### Run MFTF tests

```bash
# Generate and run one test
vendor/bin/mftf run:test StorefrontFreeShippingHintTest

# Run all tests of a group
vendor/bin/mftf run:group vendor_module

# Run the tests that failed in the last run again
vendor/bin/mftf run:failed
```

`run:test` and `run:group` first generate PHP test classes from the XML into
`dev/tests/acceptance/tests/functional/Magento/_generated/default`, then run them with Codeception.
`vendor/bin/mftf generate:tests StorefrontFreeShippingHintTest` only generates, which is a quick way to check your XML
without a browser. It also prints notices about naming violations in core test files; they don't stop the generation.

A passing run lists every step, the hooks included. On the test store, `run:test` took about 25 seconds, half of it
for the generation:

```text
StorefrontFreeShippingHintTestCest: Storefront free shipping hint test
[START BEFORE HOOK]
[enableFreeShipping] magento cli "config:set carriers/freeshipping/active 1",60
Value was saved.
[setMinimumAmount] magento cli "config:set carriers/freeshipping/free_shipping_subtotal 1000",60
Value was saved.
[createProduct] create entity "createProduct","hook","SimpleProduct2",[],[]
[END BEFORE HOOK]
[openProductPage] StorefrontOpenProductEntityPageActionGroup
...
[openCart] StorefrontCartPageOpenActionGroup
  [openCartPage] am on page "/checkout/cart"
  [waitForPageLoaded] wait for page load 60
[seeHint] see "more to get free shipping",".free-shipping-hint"
[START AFTER HOOK]
[deleteProduct] delete entity "createProduct","hook"
[disableFreeShipping] magento cli "config:set carriers/freeshipping/active 0",60
Value was saved.
[END AFTER HOOK]
 PASSED

Time: 00:12.917, Memory: 46.50 MB

OK (1 test, 1 assertion)
```

`mftf` exits with 0 when all tests pass and with 1 otherwise.

### Debug a failing test

A failed step names the step key, the action and the reason:

```text
There was 1 failure:
1) StorefrontFreeShippingHintTestCest: Storefront free shipping hint test
 Test  tests/functional/Magento/_generated/default/StorefrontFreeShippingHintTestCest.php:StorefrontFreeShippingHintTest
 Step  See "more to get free shipping",".free-shipping-hint-missing"
 Fail  Element located either by name, CSS or XPath element with '.free-shipping-hint-missing' was not found.
```

- MFTF saves a screenshot and the HTML of the page at the failed step to `dev/tests/acceptance/tests/_output`, as
  `<test>.fail.png` and `<test>.fail.html`. The HTML shows whether the element is missing or only has another selector.
- `tests/_output/failed` lists the failed tests; `vendor/bin/mftf run:failed` runs them again.
- The generated PHP class in `tests/functional/Magento/_generated` shows what MFTF made of the XML, with all action
  groups and merges resolved.

Typical failures:

| Message | Cause |
|---------|-------|
| `Cannot retrieve API token with credentials. and 2FA settings: ... "message":"Invalid code."` | The `OTP_SHARED_SECRET` in `.credentials` isn't the secret set for the Admin user. |
| `Can't connect to WebDriver at http://<host>:4444/wd/hub` | Selenium isn't reachable, or all its sessions are taken; see [Start Selenium](#content-start-selenium). |
| `Failed to load page at url` in `mftf doctor` | The browser can't reach the store or doesn't trust its certificate. |
| The test runs old steps after you changed the XML | Run it with `run:test`, which generates again. `run:test --skip-generate` (`-k`) and `run:failed` reuse the generated classes. |

### Reuse, change and skip core tests

MFTF merges XML files by the `name` of their element, across modules. A test file in your module with the name of a
core test changes that test. This one skips `AdminLoginSuccessfulTest` of `Magento_Backend`, for example because your
module changes the Admin login. Save it as `app/code/Vendor/Module/Test/Mftf/Test/AdminLoginSuccessfulTest.xml`:

```xml no-validate
<?xml version="1.0" encoding="UTF-8"?>
<tests xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:mftf:Test/etc/testSchema.xsd">
    <test name="AdminLoginSuccessfulTest">
        <annotations>
            <skip>
                <issueId value="VENDOR-123"/>
            </skip>
        </annotations>
    </test>
</tests>
```

```text
This test is skipped due to the following issues:
VENDOR-123
OK, but incomplete, skipped, or useless tests!
Tests: 1, Assertions: 0, Skipped: 1.
```

`extends` creates a new test from an existing one. Steps and hooks with the same `stepKey` replace the parent's, the
rest is inherited. A child that has its own `<annotations>` doesn't inherit the parent's group, so name it again. This
test checks that the hint disappears once the cart reaches the minimum. Save it as
`app/code/Vendor/Module/Test/Mftf/Test/StorefrontFreeShippingHintReachedTest.xml`:

```xml no-validate
<?xml version="1.0" encoding="UTF-8"?>
<tests xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:mftf:Test/etc/testSchema.xsd">
    <test name="StorefrontFreeShippingHintReachedTest" extends="StorefrontFreeShippingHintTest">
        <annotations>
            <title value="The cart shows no hint once the minimum is reached"/>
            <group value="vendor_module"/>
        </annotations>
        <before>
            <magentoCLI command="config:set carriers/freeshipping/free_shipping_subtotal 50" stepKey="setMinimumAmount"/>
        </before>
        <dontSeeElement selector="{{StorefrontFreeShippingHintSection.hint}}" stepKey="seeHint"/>
    </test>
</tests>
```

A suite runs `before` and `after` steps once around a set of tests, for example to change configuration that all of
them need. `app/code/Vendor/Module/Test/Mftf/Suite/VendorModuleSuite.xml`:

```xml no-validate
<?xml version="1.0" encoding="UTF-8"?>
<suites xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:mftf:Suite/etc/suiteSchema.xsd">
    <suite name="VendorModuleSuite">
        <before>
            <magentoCLI command="cache:flush full_page" stepKey="flushFullPageCache"/>
        </before>
        <after>
            <magentoCLI command="cache:flush full_page" stepKey="flushFullPageCacheAgain"/>
        </after>
        <include>
            <group name="vendor_module"/>
        </include>
    </suite>
</suites>
```

`vendor/bin/mftf run:group VendorModuleSuite` runs the suite: the `before` steps, both tests of the group
`vendor_module`, then the `after` steps. Tests that belong to a suite are generated into
`_generated/VendorModuleSuite` instead of `_generated/default`.

### Run MFTF in CI

A CI job needs the store with your module installed and reachable over HTTPS or HTTP, a Selenium container as above, and
`command.php` reachable through the web server. Write `.env` and `.credentials` from the job's variables and secrets
after `vendor/bin/mftf build:project`, set the Admin settings and the 2FA secret from
[Prepare the store and Selenium](#content-prepare-the-store-and-selenium), run `vendor/bin/mftf doctor`, then run your
group or suite. Keep the job to your own tests: the core MFTF tests take many hours. Publish
`dev/tests/acceptance/tests/_output` as an artifact, so the screenshots of failed tests are kept.

## Test a Hyvä storefront with Playwright

This guest test adds one product and checks that the mini cart shows the right item. It exercises the cart request,
the customer section update and the Alpine.js component together. It ran on Mage-OS 4.1.0 with Hyvä 1.5.7.

Use an English store view with the mini cart enabled and **After Adding a Product Redirect to Shopping Cart** set
to **No**. Pick an in-stock simple product with no required options or minimum quantity above one. Set
`PRODUCT_URL` to its URL on the test store. The example uses a product from the
[generated catalog](/docs/{{version}}/performance-testing#content-generate-a-realistic-catalog).

Install [Playwright Test](https://playwright.dev/docs/intro) in its own directory, separate from the Grunt and
Tailwind packages. Run these commands on the machine that can open the test URL and trusts its TLS certificate.

```bash
mkdir -p dev/tests/storefront
cd dev/tests/storefront
npm init -y
npm install --save-dev @playwright/test
npx playwright install chromium
export PRODUCT_URL=https://app.shop.test/simple-product-1.html
```

Save this test in `dev/tests/storefront/cart.spec.js`.

```javascript
const { test, expect } = require('@playwright/test');

test('a guest can add a product to the mini cart', async ({ page }) => {
    await page.goto(process.env.PRODUCT_URL);
    const name = await page.locator('main h1').first().innerText();
    const toggle = page.getByRole('button', { name: /Toggle minicart/ });

    await expect(toggle).toHaveAccessibleName(/Cart is empty/);
    await page.getByRole('button', { name: 'Add to Cart', exact: true }).click();
    await expect(toggle).toHaveAccessibleName(/1 item$/);
    await toggle.click();

    const cart = page.getByRole('dialog', { name: 'My Cart' });
    await expect(cart).toBeVisible();
    await expect(cart.getByRole('listitem')).toHaveCount(1);
    await expect(cart.getByRole('listitem')).toContainText(name);
});
```

From `dev/tests/storefront`, run the test.

```bash
npx playwright test cart.spec.js
```

Expect `1 passed`. Each test gets a fresh browser context with an empty cart. The guest quotes stay in the test
database. The [assertions](https://playwright.dev/docs/test-assertions) wait for the UI to update, so the test
works across the add-to-cart redirect without a fixed delay. Adapt the accessible names if your theme or locale
changes them. For a failure, run again with `--debug` and inspect the cart request and the
`customer/section/load` response in the browser.

Commit the tests, `package.json` and `package-lock.json`. Leave `node_modules/`, `test-results/` and
`playwright-report/` out of Git. In CI, use `npm ci`, install Chromium and its system dependencies with
`npx playwright install --with-deps chromium`, set `PRODUCT_URL` and run `npx playwright test`. The same setup
can [test an Alpine.js component](/docs/{{version}}/javascript-testing#content-test-an-alpinejs-component-on-hyvä).

## Web API tests

API-functional tests are PHPUnit tests that call the store's REST, SOAP or GraphQL API over HTTP. Use them for the
endpoints and GraphQL resolvers of your module, for example the endpoint from
[Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint).

> **Warning**
> API-functional tests use the store that is configured in `app/etc/env.php`: the test process creates fixture data in
> its database, and the requests go to its web server. Run them on a dedicated test instance.

### Configure the suite

`dev/tests/api-functional` contains one PHPUnit configuration per API: `phpunit_rest.xml.dist`,
`phpunit_graphql.xml.dist` and `phpunit_soap.xml.dist`. Copy the one you need without the `.dist` suffix and set the
store's URL:

```xml
<const name="TESTS_BASE_URL" value="https://app.shop.test"/>
```

The framework doesn't read `TESTS_WEBSERVICE_USER` and `TESTS_WEBSERVICE_APIKEY` from the template, so they can stay
as they are: REST and SOAP tests create an OAuth integration in the database and sign their requests with its token.
Leave `TESTS_MAGENTO_INSTALLATION` at `disabled`: when enabled, the framework installs Mage-OS with
`config/install-config-mysql.php` into the configured store.

### Write an API test

Put API tests into your module's `Test/Api` directory. REST tests extend `Magento\TestFramework\TestCase\WebapiAbstract`
and call `_webApiCall()`. GraphQL tests extend `Magento\TestFramework\TestCase\GraphQlAbstract`, which adds
`graphQlQuery()` and `graphQlMutation()`. The data fixture attributes from
[Integration testing](/docs/{{version}}/integration-testing) work here too.

This REST test reads a summary through the `GET` route of
[Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint), which also has a test for its `PUT` route.
Save it as `app/code/Vendor/Module/Test/Api/ProductSummaryTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Api;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Framework\Webapi\Rest\Request;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\TestCase\WebapiAbstract;

class ProductSummaryTest extends WebapiAbstract
{
    #[DataFixture(
        ProductFixture::class,
        ['sku' => 'vendor-summary-get', 'name' => 'Summary test', 'price' => 19.99],
        as: 'product'
    )]
    public function testReturnsTheSummaryOfAProduct(): void
    {
        $serviceInfo = [
            'rest' => [
                'resourcePath' => '/V1/vendor-module/product-summaries/vendor-summary-get',
                'httpMethod' => Request::HTTP_METHOD_GET,
            ],
        ];

        $response = $this->_webApiCall($serviceInfo);

        self::assertSame(['sku' => 'vendor-summary-get', 'name' => 'Summary test', 'price' => 19.99], $response);
    }

    public function testAnswers404ForAnUnknownSku(): void
    {
        $this->expectExceptionCode(404);

        $this->_webApiCall([
            'rest' => [
                'resourcePath' => '/V1/vendor-module/product-summaries/vendor-unknown-sku',
                'httpMethod' => Request::HTTP_METHOD_GET,
            ],
        ]);
    }
}
```

- `$serviceInfo` describes the call. The `rest` key holds the path after `/rest` and the HTTP method; a SOAP test reads
  the `soap` key of the same array instead.
- The second argument of `_webApiCall()` is the request body as an array, for `POST` and `PUT` routes.
- Without a `token` in the `rest` key, the framework signs the request with the OAuth token of an integration that it
  creates with access to all resources. To call a route as a customer, put a customer token there:
  `'token' => $customerToken`.
- `_webApiCall()` returns the decoded JSON response. For an error response, it throws an exception whose code is the
  HTTP status, so `expectExceptionCode(404)` checks the status.

This GraphQL test creates a customer, logs in through the API and reads the customer's own data. Replace the query with
one for your module's fields:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Api;

use Magento\Customer\Test\Fixture\Customer as CustomerFixture;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\TestCase\GraphQlAbstract;

class CustomerAccountTest extends GraphQlAbstract
{
    #[DataFixture(
        CustomerFixture::class,
        ['email' => 'jane.doe@example.com', 'password' => 'Test-Password-123', 'firstname' => 'Jane'],
        as: 'customer'
    )]
    public function testCustomerReadsOwnFirstName(): void
    {
        $tokenResponse = $this->graphQlMutation(
            'mutation { generateCustomerToken(email: "jane.doe@example.com", password: "Test-Password-123") { token } }'
        );
        $token = $tokenResponse['generateCustomerToken']['token'];

        $response = $this->graphQlQuery(
            '{ customer { firstname } }',
            [],
            '',
            ['Authorization' => 'Bearer ' . $token]
        );

        self::assertSame('Jane', $response['customer']['firstname']);
    }
}
```

### Run API tests

Run the tests from `dev/tests/api-functional` and pass the configuration and the path to your tests:

```bash
cd dev/tests/api-functional
../../../vendor/bin/phpunit -c phpunit_graphql.xml ../../../app/code/Vendor/Module/Test/Api
```

The REST configuration already includes `app/code/*/*/Test/Api` in its test suite. The GraphQL configuration only
includes the core tests, so always pass the path. Without a path, PHPUnit runs the whole core API suite. For REST, use
`-c phpunit_rest.xml`. A passing run takes a few seconds:

```text
PHPUnit 12.5.45 by Sebastian Bergmann and contributors.

Runtime:       PHP 8.4.27
Configuration: /var/www/html/dev/tests/api-functional/phpunit_rest.xml

..                                                                  2 / 2 (100%)

Time: 00:01.603, Memory: 115.50 MB

OK (2 tests, 2 assertions)
```

### What the run leaves in the store

The data fixtures are removed after each test, as in integration tests. The integration is not: every REST or SOAP run
adds one more, named like `Integration0.03682900 1796900743`, with access to all resources and an active access token.
GraphQL runs create none. List and delete them with n98-magerun2, which Mage-OS 4 installs:

```bash
vendor/bin/n98-magerun2 integration:list
vendor/bin/n98-magerun2 integration:delete <id>
```

```text
Successfully deleted integration Integration0.03682900 1796900743 with ID: 1
```

The configuration that MFTF needs, such as `admin/security/use_form_key 0`, also stays. That's another reason to run
both frameworks on a test instance that you can reset.

## Related pages

- [Unit testing](/docs/{{version}}/unit-testing)
- [Integration testing](/docs/{{version}}/integration-testing)
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [Admin theme switcher and the M137 Admin theme](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher)
