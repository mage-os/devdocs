---
description: Test Mage-OS 4 in the browser with MFTF and test web APIs with the API-functional suite in dev/tests/api-functional.
keywords: Mage-OS, functional testing, MFTF, Magento Functional Testing Framework, Selenium, API-functional tests, GraphQL tests, REST tests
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

Both run against an installed store and change its data. Use a dedicated test instance, never a store whose data you
need.

## Browser tests with MFTF

### Prepare the store and Selenium

MFTF needs:

- A running Mage-OS store that the test runner reaches at its base URL.
- A Selenium server with Chrome. MFTF connects to `127.0.0.1:4444` unless you set `SELENIUM_HOST` and `SELENIUM_PORT`.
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
add a `location` that passes this one script to PHP.

`vendor/bin/mftf doctor` checks the setup: it requests an Admin API token with the credentials and the one-time code,
connects to Selenium, opens the Admin and the storefront in the browser, and runs a command through `command.php`.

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
[Unit testing](/docs/{{version}}/unit-testing) computes. That page builds only the class: the test assumes that your
module also renders its text in the cart, in an element with the CSS class `free-shipping-hint`. The test reuses core
data entities and action groups. Save it as `app/code/Vendor/Module/Test/Mftf/Test/StorefrontFreeShippingHintTest.xml`:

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
> The core storefront sections and action groups are written for the Luma theme's markup. On a Hyvä storefront, write
> your own sections and action groups for storefront steps. Hyvä doesn't change the Admin.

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
Output and screenshots of failed tests are written to `dev/tests/acceptance/tests/_output`.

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

The framework doesn't read `TESTS_WEBSERVICE_USER` and `TESTS_WEBSERVICE_APIKEY` from the template, so they can stay as
they are: REST and SOAP tests create an OAuth integration in the database and sign their requests with its token. Leave
`TESTS_MAGENTO_INSTALLATION` at `disabled`: when enabled, the framework installs Mage-OS with
`config/install-config-mysql.php` into the configured store.

### Write an API test

Put API tests into your module's `Test/Api` directory. REST tests extend `Magento\TestFramework\TestCase\WebapiAbstract`
and call `_webApiCall()`. GraphQL tests extend `Magento\TestFramework\TestCase\GraphQlAbstract`, which adds
`graphQlQuery()` and `graphQlMutation()`. The data fixture attributes from
[Integration testing](/docs/{{version}}/integration-testing) work here too.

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
includes the core tests, so always pass the path. Without a path, PHPUnit runs the whole core API suite.

## Related pages

- [Unit testing](/docs/{{version}}/unit-testing)
- [Integration testing](/docs/{{version}}/integration-testing)
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [Admin theme switcher and the M137 Admin theme](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher)
