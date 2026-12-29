---
description: Set up and run Mage-OS 4 integration tests with PHPUnit 12, and test plugins, controllers, store views, cron jobs and queues with fixtures.
keywords: Mage-OS, integration testing, PHPUnit 12, install-config-mysql.php, TESTS_CLEANUP, DataFixture, DbIsolation, AppArea, Config, fixtures, AbstractController, AbstractBackendController, PluginList, compiled interceptors, ClearQueueProcessor
---

# Integration testing

[TOC]

Integration tests run your code inside a real Mage-OS application: real dependency injection, real configuration and a
real database. Use them for repositories, plugins, observers, `di.xml` wiring and anything else that a
[unit test](/docs/{{version}}/unit-testing) can only fake. The framework lives in `dev/tests/integration`. On the first
run it installs a separate Mage-OS instance into a dedicated test database, then runs the tests against that instance.

## Prepare the test environment

### Create a test database

> **Warning**
> The framework installs Mage-OS into this database and wipes it on every clean run. Never point it at the database of
> a store you want to keep.

Create an empty database and a user that can access only this database. Create the user with `CREATE USER` first:
MySQL 8 rejects the old `GRANT ... IDENTIFIED BY` syntax. The same statements work on MariaDB.

```bash
mysql -u root -p -e "
CREATE DATABASE magento_integration_tests;
CREATE USER 'magento_tests'@'%' IDENTIFIED BY 'change-me';
GRANT ALL PRIVILEGES ON magento_integration_tests.* TO 'magento_tests'@'%';
"
```

The host `'%'` allows connections from other hosts, which you need when PHP runs in a different container than the
database. Use `'localhost'` when both run on the same machine. On MariaDB 11, call the client `mariadb`: `mysql` still
works there, but prints a deprecation warning.

### Configure the test installation

Copy the template and edit the copy:

```bash
cp dev/tests/integration/etc/install-config-mysql.php.dist dev/tests/integration/etc/install-config-mysql.php
```

Every key is an option of `bin/magento setup:install`. The Mage-OS 4.2 template contains the database, search engine,
admin and RabbitMQ settings:

```php
<?php

declare(strict_types=1);

return [
    'db-host' => 'db',
    'db-user' => 'magento_tests',
    'db-password' => 'change-me',
    'db-name' => 'magento_integration_tests',
    'db-prefix' => '',
    'backend-frontname' => 'backend',
    'search-engine' => 'opensearch',
    'opensearch-host' => 'opensearch',
    'opensearch-port' => 9200,
    'opensearch-index-prefix' => 'integration_tests',
    'admin-user' => \Magento\TestFramework\Bootstrap::ADMIN_NAME,
    'admin-password' => \Magento\TestFramework\Bootstrap::ADMIN_PASSWORD,
    'admin-email' => \Magento\TestFramework\Bootstrap::ADMIN_EMAIL,
    'admin-firstname' => \Magento\TestFramework\Bootstrap::ADMIN_FIRSTNAME,
    'admin-lastname' => \Magento\TestFramework\Bootstrap::ADMIN_LASTNAME,
    'amqp-host' => 'rabbitmq',
    'amqp-port' => '5672',
    'amqp-user' => 'guest',
    'amqp-password' => 'guest',
    'consumers-wait-for-messages' => '0',
];
```

- Use host names that the PHP process can reach. `db`, `opensearch` and `rabbitmq` are typical service names in a
  Docker setup; on a single machine they're usually `localhost`.
- The installation needs a running search engine. `opensearch-index-prefix` keeps the test indexes apart from the
  indexes of your development store when both use the same OpenSearch server. OpenSearch with authentication also
  takes `opensearch-enable-auth`, `opensearch-username` and `opensearch-password`.
- If you don't run RabbitMQ, delete the four `amqp-*` keys. When `amqp-host` is set, the installer checks the
  connection and stops if RabbitMQ isn't reachable.
- Keep the `admin-*` values: tests that log in to the Admin use these constants.
- You can add any other `setup:install` option as a key.

Two more templates in `dev/tests/integration/etc` work the same way (copy them without `.dist` to change them):
`config-global.php.dist` sets configuration values in the test installation, and
`post-install-setup-command-config.php.dist` lists `bin/magento` setup commands to run after the installation.

### Adjust the PHPUnit configuration

The PHPUnit configuration is `dev/tests/integration/phpunit.xml.dist`. To change it, copy it to `phpunit.xml` in the
same directory: PHPUnit prefers `phpunit.xml`, and your copy isn't overwritten when you update Mage-OS.

The most important setting is the `TESTS_CLEANUP` constant:

```xml
<const name="TESTS_CLEANUP" value="disabled"/>
```

- `enabled` (the default) uninstalls the test instance before every run, which empties the test database and its
  caches, then installs it again. It keeps the test instance's generated code; see
  [Plugins and compiled interceptors](#content-plugins-and-compiled-interceptors). It's slower; use it in CI.
- `disabled` reuses the installed test instance, so runs start in seconds. Use it while you write tests.

Other constants in the same file:

| Constant | Default | Meaning |
|----------|---------|---------|
| `TESTS_INSTALL_CONFIG_FILE` | `etc/install-config-mysql.php` | The installation options; `.dist` is added when the file doesn't exist. |
| `TESTS_GLOBAL_CONFIG_FILE` | `etc/config-global.php` | Configuration values for the test installation. |
| `TESTS_POST_INSTALL_SETUP_COMMAND_CONFIG_FILE` | `etc/post-install-setup-command-config.php` | Setup commands to run after the installation. |
| `TESTS_MAGENTO_MODE` | `developer` | The mode of the test instance: `default`, `developer` or `production`. |
| `TESTS_MEM_USAGE_LIMIT`, `TESTS_MEM_LEAK_LIMIT` | not set | Memory thresholds that make a run fail. |
| `TESTS_EXTRA_VERBOSE_LOG` | `1` | Logs every CLI command that the bootstrap runs to `var/log/debug.log` and `var/log/system.log` of the project, not of the sandbox. The `setup:install` line contains the test database password. |

With cleanup disabled, the test instance keeps its database and its caches, so it doesn't notice changes to your
module's configuration, schema or patches. Delete the sandbox directory to force a fresh installation on the next run:

```bash
rm -rf dev/tests/integration/tmp/sandbox-*
```

The sandbox name contains a hash of `install-config-mysql.php`, so changing that file also starts a new sandbox. The
test instance writes its logs to `dev/tests/integration/tmp/sandbox-*/var/log`.

## Where integration tests live

Put the tests in your module's `Test/Integration` directory, for example
`app/code/Vendor/Module/Test/Integration/Model/FreeShippingHintTest.php` with the namespace
`Vendor\Module\Test\Integration\Model`.

The default test suite in `phpunit.xml.dist` includes `dev/tests/integration/testsuite` (the core tests) and
`app/code/*/*/Test/Integration`, so tests in `app/code` need no configuration. Modules installed with Composer aren't
part of any suite. Pass their path to PHPUnit, or add a suite to your `phpunit.xml`:

```xml
<testsuite name="Acme Integration Tests">
    <directory>../../../vendor/acme/*/Test/Integration</directory>
</testsuite>
```

Target your own vendor directory. Many `vendor/mage-os` packages ship their own `Test/Integration` directories, and a
pattern such as `vendor/*/*/Test/Integration` runs all of them.

## Run integration tests

Run PHPUnit from `dev/tests/integration`, because PHPUnit reads `phpunit.xml` or `phpunit.xml.dist` from the current
directory. If you develop with Docker, run the commands inside the PHP container.

```bash
cd dev/tests/integration

# All tests of one module
../../../vendor/bin/phpunit ../../../app/code/Vendor/Module/Test/Integration

# One test class
../../../vendor/bin/phpunit ../../../app/code/Vendor/Module/Test/Integration/Model/FreeShippingHintTest.php

# One test method
../../../vendor/bin/phpunit --filter testReadsTheMinimumFromStoreConfiguration ../../../app/code/Vendor/Module/Test/Integration

# A suite from your phpunit.xml
../../../vendor/bin/phpunit --testsuite "Acme Integration Tests"
```

Without a path or `--testsuite`, PHPUnit runs the complete core suite, which takes hours. So does
`bin/magento dev:tests:run integration`. A run that installs the test instance takes much longer than one that reuses
it; with `TESTS_CLEANUP` enabled, every run installs it.

### What a run looks like

While the framework installs the test instance, PHPUnit prints nothing. On the test store for this page (Mage-OS 4.0.0
in Warden, MariaDB 11.8, OpenSearch 3, 16 CPU cores), the installation took 20 to 30 seconds. Then PHPUnit prints its
header and runs the tests:

```text
PHPUnit 12.5.45 by Sebastian Bergmann and contributors.

Runtime:       PHP 8.4.27
Configuration: /var/www/html/dev/tests/integration/phpunit.xml

...                                                                 3 / 3 (100%)

Time: 00:02.351, Memory: 159.50 MB

OK (3 tests, 3 assertions)

=== Memory Usage System Stats ===
Memory usage (OS):    221.99M (139.18% of 159.50M reported by PHP)
Estimated memory leak: 62.49M (28.15% of used memory)
```

`Time:` counts only the tests, not the installation. With `TESTS_CLEANUP` disabled, the same run took less than two
seconds in total. To follow the installation while it runs, watch the project's `var/log/debug.log`.

For the run, the framework copies the test modules from `dev/tests/integration/_files/Magento` to
`app/code/Magento/TestModule*` and deletes them again when PHPUnit ends. An empty `app/code/Magento` directory stays
behind; don't commit it.

> **Warning**
> In Mage-OS 4.2.0, the test modules disappear during the run as soon as a test forks a process, for example by
> deploying static content with several jobs. Later tests then fail with errors such as "The
> .../TestModuleFakePaymentMethod/etc/config.xml file doesn't exist",
> depending on their order. Run the tests that fork in a separate PHPUnit run.
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/683)
> is unreleased.

### Run the tests in CI

For core pull requests against
[`main`](https://github.com/mage-os/mageos-magento2/pull/766) and
[`release/5.x`](https://github.com/mage-os/mageos-magento2/pull/768),
GitHub Actions cancels an active **Integration Tests (Using Nx)** run when
another run of that workflow starts for the same pull request, even for the
same commit. Before retrying, look for the replacement run on the **Checks**
tab. Pull requests in the same stack do not cancel each other's runs.

For an extension on GitHub,
[Graycore's reusable workflow](/docs/{{version}}/check-an-extension-with-github-actions)
sets up the project and services and runs the module's `Test/Integration` suite
for each selected release.

A CI job needs what a developer needs: a Mage-OS project with your module, a database server, OpenSearch and, if
`install-config-mysql.php` names it, RabbitMQ. The job then creates the test database and user, writes
`install-config-mysql.php` as shown above and runs PHPUnit with the path to your tests. Leave `TESTS_CLEANUP` at
`enabled` there: every job starts with an empty database anyway.

For a module that lives in its own repository, create a Mage-OS project in the job (see
[Installation guide](/docs/{{version}}/installation-guide)), require the module from the checked-out directory as in
[Develop an extension in a path repository](/docs/{{version}}/recommended-development-workflows#content-develop-an-extension-in-a-path-repository),
and pass PHPUnit the module's directory under `vendor/`.

To keep runs fast and apart from your development store:

- Run only your own tests. The core suite takes hours.
- Locally, keep `TESTS_CLEANUP` disabled: two seconds instead of half a minute per run on the test store.
- Give the test instance its own RabbitMQ virtual host with the `amqp-virtualhost` key in `install-config-mysql.php`.
  Otherwise it uses the queues of your development store, and a consumer of the development store can take the test's
  messages. Create the virtual host first, for example with `rabbitmqctl add_vhost integration_tests` and
  `rabbitmqctl set_permissions -p integration_tests guest ".*" ".*" ".*"`.

## Write an integration test

This test checks the `FreeShippingHint` class from [Unit testing](/docs/{{version}}/unit-testing), this time with real
configuration and a real product instead of test doubles:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Model;

use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\TestFramework\Fixture\AppArea;
use Magento\TestFramework\Fixture\Config;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Fixture\DataFixtureStorageManager;
use Magento\TestFramework\Fixture\DbIsolation;
use Magento\TestFramework\Helper\Bootstrap;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Model\FreeShippingHint;

#[
    AppArea('frontend'),
    DbIsolation(true),
]
class FreeShippingHintTest extends TestCase
{
    private FreeShippingHint $hint;

    protected function setUp(): void
    {
        $this->hint = Bootstrap::getObjectManager()->get(FreeShippingHint::class);
    }

    #[
        Config('carriers/freeshipping/active', '1', 'store', 'default'),
        Config('carriers/freeshipping/free_shipping_subtotal', '50', 'store', 'default'),
    ]
    public function testReadsTheMinimumFromStoreConfiguration(): void
    {
        self::assertSame(30.0, $this->hint->getRemainingAmount(20.0, 'default'));
    }

    #[Config('carriers/freeshipping/active', '0', 'store', 'default')]
    public function testReturnsNullWhenFreeShippingIsDisabled(): void
    {
        self::assertNull($this->hint->getRemainingAmount(20.0, 'default'));
    }

    #[
        Config('carriers/freeshipping/active', '1', 'store', 'default'),
        Config('carriers/freeshipping/free_shipping_subtotal', '50', 'store', 'default'),
        DataFixture(ProductFixture::class, ['price' => 20], as: 'product'),
    ]
    public function testUsesThePriceOfASavedProduct(): void
    {
        $sku = DataFixtureStorageManager::getStorage()->get('product')->getSku();
        $product = Bootstrap::getObjectManager()->get(ProductRepositoryInterface::class)->get($sku);

        self::assertSame(30.0, $this->hint->getRemainingAmount((float) $product->getPrice(), 'default'));
    }
}
```

- `Bootstrap::getObjectManager()` returns the object manager of the test instance. Integration tests use it to get real
  objects with all their dependencies: `get()` returns the shared instance, `create()` a new one.
- To replace a dependency, for example the client of an external service, register a test double as its shared
  instance: `Bootstrap::getObjectManager()->addSharedInstance($double, ClientInterface::class, true)`. With `true`, the
  double replaces the interface's preference, so objects created afterwards that ask for `ClientInterface` get it. Undo
  it in `tearDown()` with `removeSharedInstance(ClientInterface::class, true)`.
- The test instance doesn't send emails: `TransportBuilder` is replaced by
  `Magento\TestFramework\Mail\Template\TransportBuilderMock`, and its `getSentMessage()` returns the last message.
- `Config` sets a configuration value for one test and restores it afterwards. The arguments are the path, the value,
  the scope type (`default`, `website` or `store`) and the scope code.
- `DataFixture` creates data before the test. `as: 'product'` stores the result, so the test can read it with
  `DataFixtureStorageManager::getStorage()->get('product')`. Fixture defaults use unique names (the product fixture's
  SKU is `simple-product%uniqid%`), so fixtures don't collide with existing data.
- `DbIsolation(true)` wraps each test in a database transaction and rolls it back afterwards. A test with data fixtures
  gets a transaction even without the attribute. With `DbIsolation(false)`, the framework removes the fixture data
  itself after the test instead. Inside the transaction, DDL statements fail with "DDL statements are not allowed in
  transactions", so code that creates, truncates or renames tables (a full reindex, switching an indexer's mode) needs
  `DbIsolation(false)`.
- After installing, the framework switches every indexer to Update on Save, so saves in a test update the indexes
  immediately. [Test the indexer](/docs/{{version}}/indexers#content-test-the-indexer) shows an indexer test.

## Test plugins and observers

A unit test of a plugin class can't tell whether `di.xml` applies it. An integration test can: it checks the declaration
and calls the plugged class through the object manager, so the call goes through the generated interceptor. This plugin
adds the free shipping hint to the cart data that Luma's mini cart reads from `customer/section/load`.

`Plugin/AddFreeShippingHintToCartSection.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Checkout\CustomerData\Cart;
use Vendor\Module\Model\FreeShippingHint;

class AddFreeShippingHintToCartSection
{
    public function __construct(
        private readonly FreeShippingHint $freeShippingHint
    ) {
    }

    public function afterGetSectionData(Cart $subject, array $result): array
    {
        $result['free_shipping_hint'] = $this->freeShippingHint->getMessage((float) ($result['subtotalAmount'] ?? 0));

        return $result;
    }
}
```

The section is loaded by a storefront request, so the plugin is declared in `etc/frontend/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Checkout\CustomerData\Cart">
        <plugin name="vendor_module_free_shipping_hint" type="Vendor\Module\Plugin\AddFreeShippingHintToCartSection"/>
    </type>
</config>
```

`Test/Integration/Plugin/AddFreeShippingHintToCartSectionTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Plugin;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Checkout\CustomerData\Cart;
use Magento\Checkout\Model\Session as CheckoutSession;
use Magento\Framework\Interception\PluginList\PluginList;
use Magento\Quote\Test\Fixture\AddProductToCart as AddProductToCartFixture;
use Magento\Quote\Test\Fixture\GuestCart as GuestCartFixture;
use Magento\TestFramework\Fixture\AppArea;
use Magento\TestFramework\Fixture\Config;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Fixture\DataFixtureStorageManager;
use Magento\TestFramework\Helper\Bootstrap;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Plugin\AddFreeShippingHintToCartSection;

#[AppArea('frontend')]
class AddFreeShippingHintToCartSectionTest extends TestCase
{
    public function testPluginIsDeclaredForTheFrontend(): void
    {
        $plugins = Bootstrap::getObjectManager()->get(PluginList::class)->get(Cart::class, []);

        self::assertSame(
            AddFreeShippingHintToCartSection::class,
            $plugins['vendor_module_free_shipping_hint']['instance'] ?? null
        );
    }

    #[
        Config('carriers/freeshipping/active', '1', 'store', 'default'),
        Config('carriers/freeshipping/free_shipping_subtotal', '50', 'store', 'default'),
        DataFixture(ProductFixture::class, ['price' => 20], as: 'product'),
        DataFixture(GuestCartFixture::class, as: 'cart'),
        DataFixture(AddProductToCartFixture::class, ['cart_id' => '$cart.id$', 'product_id' => '$product.id$']),
    ]
    public function testCartSectionContainsTheHint(): void
    {
        $objectManager = Bootstrap::getObjectManager();
        $cartId = DataFixtureStorageManager::getStorage()->get('cart')->getId();
        $objectManager->get(CheckoutSession::class)->setQuoteId($cartId);

        $sectionData = $objectManager->get(Cart::class)->getSectionData();

        self::assertSame('Add $30.00 more to get free shipping.', $sectionData['free_shipping_hint']);
    }
}
```

- `AppArea('frontend')` loads the configuration of the frontend area. Without it, `etc/frontend/di.xml` doesn't apply,
  and both tests fail.
- `PluginList::get()` returns the plugins of a class by name, with their `instance` and `sortOrder`. The first test
  fails when the plugin's name, class or area changes.
- The second test proves that the plugin runs. Setting the quote ID on the checkout session makes the cart fixture the
  current cart.

Observers work the same way: `Magento\Framework\Event\ConfigInterface::getObservers('<event-name>')` returns the
observers of an event by name, and a test that triggers the event checks the observer's effect.

### Plugins and compiled interceptors

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a plugin or an extension attribute that you add after the test instance was installed
> isn't picked up, even with `TESTS_CLEANUP` enabled. The cleanup keeps the test instance's generated code
> ([mageos-magento2#525](https://github.com/mage-os/mageos-magento2/issues/525)), and the compiled interceptors of
> `creatuity/magento2-interceptors` keep their plugin lists in the project's `generated/metadata/staticcache`, which
> the test instance shares
> ([creatuity/magento2-interceptors#34](https://github.com/creatuity/magento2-interceptors/issues/34)).
> Run the commands below after you add or remove a plugin or an extension attribute.

Run this from the project root:

```bash
bin/magento cache:clean compiled_plugins
rm -rf dev/tests/integration/tmp/sandbox-*/generated/code \
    dev/tests/integration/tmp/sandbox-*/var/cache
```

`cache:clean compiled_plugins` empties `generated/metadata/staticcache`; `cache:flush` doesn't. If the project's own
`generated/code` has an interceptor for the plugged class, delete it as well, for example
`generated/code/Magento/Checkout/CustomerData/Cart/Interceptor.php` for the plugin above: Composer's autoloader finds
the project's interceptor before the test instance's.

The plugin lists are shared in the other direction too: after a test run, the development store reads lists that
contain the plugins of the framework's test modules and of modules that are disabled in the project. Run
`bin/magento cache:clean compiled_plugins` after a test run as well.

## Test controllers

Controller tests send a request through the complete application, including routing, layout and templates. Extend
`Magento\TestFramework\TestCase\AbstractController`, call `dispatch()` with a path and check `getResponse()`. The
storefront test below needs a block that renders the hint on the cart page. The view model passes the cart subtotal
to the class from [Unit testing](/docs/{{version}}/unit-testing).

`ViewModel/FreeShippingHint.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Checkout\Model\Session as CheckoutSession;
use Magento\Framework\View\Element\Block\ArgumentInterface;
use Vendor\Module\Model\FreeShippingHint as FreeShippingHintModel;

class FreeShippingHint implements ArgumentInterface
{
    public function __construct(
        private readonly FreeShippingHintModel $freeShippingHint,
        private readonly CheckoutSession $checkoutSession
    ) {
    }

    public function getMessage(): ?string
    {
        $subtotal = (float) $this->checkoutSession->getQuote()->getSubtotal();

        return $this->freeShippingHint->getMessage($subtotal);
    }
}
```

`view/frontend/layout/checkout_cart_index.xml` adds the block above the cart items. Luma shows the container only when
the cart has items:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="checkout.cart.form.before">
            <block name="vendor_module.free_shipping_hint"
                   template="Vendor_Module::cart/free-shipping-hint.phtml">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\Module\ViewModel\FreeShippingHint</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/cart/free-shipping-hint.phtml`:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\Escaper $escaper
 */

/** @var \Vendor\Module\ViewModel\FreeShippingHint $viewModel */
$viewModel = $block->getData('view_model');
$message = $viewModel->getMessage();
?>
<?php if ($message !== null): ?>
    <div class="message info free-shipping-hint"><?= $escaper->escapeHtml($message) ?></div>
<?php endif; ?>
```

`Test/Integration/Controller/CartPageTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Controller;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Checkout\Model\Session as CheckoutSession;
use Magento\Quote\Test\Fixture\AddProductToCart as AddProductToCartFixture;
use Magento\Quote\Test\Fixture\GuestCart as GuestCartFixture;
use Magento\TestFramework\Fixture\AppArea;
use Magento\TestFramework\Fixture\Config;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Fixture\DataFixtureStorageManager;
use Magento\TestFramework\TestCase\AbstractController;

#[AppArea('frontend')]
class CartPageTest extends AbstractController
{
    #[
        Config('carriers/freeshipping/active', '1', 'store', 'default'),
        Config('carriers/freeshipping/free_shipping_subtotal', '50', 'store', 'default'),
        DataFixture(ProductFixture::class, ['price' => 20], as: 'product'),
        DataFixture(GuestCartFixture::class, as: 'cart'),
        DataFixture(AddProductToCartFixture::class, ['cart_id' => '$cart.id$', 'product_id' => '$product.id$']),
    ]
    public function testCartPageShowsTheHint(): void
    {
        $cartId = DataFixtureStorageManager::getStorage()->get('cart')->getId();
        $this->_objectManager->get(CheckoutSession::class)->setQuoteId($cartId);

        $this->dispatch('checkout/cart/index');

        self::assertSame(200, $this->getResponse()->getHttpResponseCode());
        self::assertStringContainsString(
            '<div class="message info free-shipping-hint">Add $30.00 more to get free shipping.</div>',
            $this->getResponse()->getBody()
        );
    }

    public function testEmptyCartShowsNoHint(): void
    {
        $this->dispatch('checkout/cart/index');

        self::assertStringNotContainsString('free-shipping-hint', $this->getResponse()->getBody());
    }
}
```

`AbstractController` also offers `assertRedirect()`, `assert404NotFound()` and `assertSessionMessages()`.

For Admin pages, extend `Magento\TestFramework\TestCase\AbstractBackendController`. Its `setUp()` logs in the admin user
from the `admin-*` values of `install-config-mysql.php` and turns off the secret keys in Admin URLs. Admin paths start
with the `backend-frontname` of the installation, `backend`. This test checks the core carrier settings that
`FreeShippingHint` reads:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Controller;

use Magento\TestFramework\Fixture\AppArea;
use Magento\TestFramework\TestCase\AbstractBackendController;

#[AppArea('adminhtml')]
class CarrierSettingsTest extends AbstractBackendController
{
    protected $resource = 'Magento_Shipping::carriers';
    protected $uri = 'backend/admin/system_config/edit/section/carriers';
    protected $expectedNoAccessResponseCode = 302;

    public function testShowsTheFreeShippingMinimum(): void
    {
        $this->dispatch($this->uri);

        self::assertSame(200, $this->getResponse()->getHttpResponseCode());
        self::assertStringContainsString(
            'carriers_freeshipping_free_shipping_subtotal',
            $this->getResponse()->getBody()
        );
    }
}
```

With `$resource` and `$uri` set, the class inherits two more tests. `testAclHasAccess` dispatches `$uri` and expects
neither 404 nor 403. `testAclNoAccess` denies `$resource` to the admin user and expects
`$expectedNoAccessResponseCode`, by default 403. Configuration pages redirect a user who may not see a section instead,
hence 302 here. The run lists all three tests:

```text
Carrier Settings (Vendor\Module\Test\Integration\Controller\CarrierSettings)
 ✔ Acl has access
 ✔ Acl no access
 ✔ Shows the free shipping minimum
```

## Test several websites and store views

The `Store` fixtures create websites, store groups and store views for one test, and `Config` sets values for each of
them. Give the store view a fixed code when a `Config` attribute needs it:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Model;

use Magento\Store\Test\Fixture\Group as GroupFixture;
use Magento\Store\Test\Fixture\Store as StoreFixture;
use Magento\Store\Test\Fixture\Website as WebsiteFixture;
use Magento\TestFramework\Fixture\Config;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Helper\Bootstrap;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Model\FreeShippingHint;

class FreeShippingHintMultiStoreTest extends TestCase
{
    #[
        DataFixture(WebsiteFixture::class, as: 'website'),
        DataFixture(GroupFixture::class, ['website_id' => '$website.id$'], as: 'group'),
        DataFixture(StoreFixture::class, ['store_group_id' => '$group.id$', 'code' => 'vendor_b2b'], as: 'store'),
        Config('carriers/freeshipping/active', '1', 'store', 'default'),
        Config('carriers/freeshipping/free_shipping_subtotal', '50', 'store', 'default'),
        Config('carriers/freeshipping/active', '1', 'store', 'vendor_b2b'),
        Config('carriers/freeshipping/free_shipping_subtotal', '200', 'store', 'vendor_b2b'),
    ]
    public function testEachStoreViewUsesItsOwnMinimum(): void
    {
        $hint = Bootstrap::getObjectManager()->get(FreeShippingHint::class);

        self::assertSame(30.0, $hint->getRemainingAmount(20.0, 'default'));
        self::assertSame(180.0, $hint->getRemainingAmount(20.0, 'vendor_b2b'));
    }
}
```

A `Config` value can name a store view that a data fixture of the same test creates. After the test, the website, the
store group, the store view and the values are gone again.

## Test cron jobs and queue consumers

A cron job is a class with a method, so a test can run it the way cron does: read the job from the cron
configuration, create the class and call the method. This test checks the job from
[Cron jobs](/docs/{{version}}/cron-jobs):

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Cron;

use Magento\Cron\Model\ConfigInterface;
use Magento\TestFramework\Fixture\AppArea;
use Magento\TestFramework\Helper\Bootstrap;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Cron\CleanupItems;

#[AppArea('crontab')]
class CleanupItemsTest extends TestCase
{
    public function testJobIsScheduledAndRuns(): void
    {
        $objectManager = Bootstrap::getObjectManager();
        $job = $objectManager->get(ConfigInterface::class)->getJobs()['default']['vendor_module_cleanup_items'] ?? null;

        self::assertSame(CleanupItems::class, $job['instance'] ?? null);
        self::assertSame('15 3 * * *', $job['schedule']);

        $objectManager->create($job['instance'])->{$job['method']}();
        // Assert the effect of the job here, for example that the expired rows are gone.
    }
}
```

`AppArea('crontab')` loads `etc/crontab/di.xml` and `etc/crontab/events.xml`, like a real cron run.

For queues, test the handler like any other class, and test the wiring separately: that your code publishes the right
message to the right queue. This test checks the observer from [Message queues](/docs/{{version}}/message-queues),
which publishes a message after every product save:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notify\Test\Integration;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Framework\MessageQueue\Consumer\ConfigInterface as ConsumerConfig;
use Magento\Framework\MessageQueue\QueueRepository;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Fixture\DbIsolation;
use Magento\TestFramework\Helper\Bootstrap;
use Magento\TestFramework\MessageQueue\ClearQueueProcessor;
use PHPUnit\Framework\TestCase;

class ProductSavedNotificationTest extends TestCase
{
    private const CONSUMER = 'vendor_notify.notification';

    public static function setUpBeforeClass(): void
    {
        Bootstrap::getObjectManager()->get(ClearQueueProcessor::class)->execute(self::CONSUMER);
    }

    #[
        DbIsolation(false),
        DataFixture(ProductFixture::class, ['sku' => 'vendor-notify-test']),
    ]
    public function testSavingAProductQueuesANotification(): void
    {
        $objectManager = Bootstrap::getObjectManager();
        $consumer = $objectManager->get(ConsumerConfig::class)->getConsumer(self::CONSUMER);
        $queue = $objectManager->get(QueueRepository::class)->get($consumer->getConnection(), $consumer->getQueue());

        $message = $queue->dequeue();
        self::assertNotNull($message, 'The queue is empty.');
        $queue->acknowledge($message);

        self::assertSame('{"sku":"vendor-notify-test","text":"Product saved"}', $message->getBody());
    }
}
```

- `ClearQueueProcessor` removes messages that earlier runs left in the queue. It runs in `setUpBeforeClass()` because
  the framework applies the data fixtures before `setUp()`, which would remove the fixture's message.
- `DbIsolation(false)` is required here. The observer listens to `catalog_product_save_commit_after`, and in a test
  wrapped in a transaction the commit never happens: with `DbIsolation(true)`, the queue stays empty.
- The test reads the connection and the queue from the consumer configuration, so it works with the database queue and
  with RabbitMQ.
- To run the real consumer inside the test, call
  `$objectManager->get(Magento\Framework\MessageQueue\ConsumerFactory::class)->get(self::CONSUMER)->process(1)`. It
  processes one message. The consumer creates its handler with `create()`, so a double registered with
  `addSharedInstance()` doesn't replace it.

## Attributes reference

The attributes are in the `Magento\TestFramework\Fixture` namespace and work on test classes and test methods.

| Attribute | What it does |
|-----------|--------------|
| `DataFixture(string $type, array $data = [], ?string $as = null, ?string $scope = null, int $count = 1)` | Creates data before the test. `$type` is a fixture class or a legacy fixture file. Repeatable. With `count: 3, as: 'product'`, the results are stored as `product1`, `product2` and `product3`. |
| `DataFixtureBeforeTransaction` | Same arguments as `DataFixture`, but applied before the test's database transaction starts. |
| `DbIsolation(bool $state = true)` | Runs the test in a database transaction that is rolled back afterwards. |
| `AppIsolation(bool $state = true)` | Reinitializes the application after the test. Use it for tests that change global state. |
| `AppArea(string $area)` | Runs the test in an application area, for example `frontend`, `adminhtml` or `graphql`. |
| `Config(string $path, mixed $value, string $scopeType = 'default', ?string $scopeValue = null)` | Sets a configuration value for the test. Repeatable. |
| `Cache(string $type, bool $status)` | Enables or disables a cache type for the test, for example `Cache('full_page', true)`. Repeatable. |

The framework still reads its older docblock annotations (`@magentoDataFixture`, `@magentoDbIsolation`,
`@magentoAppIsolation`, `@magentoAppArea`, `@magentoConfigFixture`, `@magentoCache`), and many core tests use them. Use
attributes in new tests, and don't set the same option both ways in one test: the framework rejects, for example, two
database isolation settings for the same test.

PHPUnit's own annotations are a different matter. PHPUnit 12 ignores `@dataProvider`, `@depends` and the other PHPUnit
annotations completely, so use `#[DataProvider('name')]` with a `public static` provider, as shown in
[Unit testing](/docs/{{version}}/unit-testing). Return plain values from providers and create objects in the test
method: providers run before any fixture is applied.

## Data fixtures

### Fixture classes

Core modules ship fixture classes in their `Test/Fixture` directories, for example:

- `Magento\Catalog\Test\Fixture\Product` and `Magento\Catalog\Test\Fixture\Category`
- `Magento\Customer\Test\Fixture\Customer`
- `Magento\Quote\Test\Fixture\GuestCart` and `Magento\Quote\Test\Fixture\AddProductToCart`
- `Magento\Cms\Test\Fixture\Block` and `Magento\Cms\Test\Fixture\Page`
- `Magento\Store\Test\Fixture\Website`, `Magento\Store\Test\Fixture\Group` and `Magento\Store\Test\Fixture\Store`

The docblock and the `DEFAULT_DATA` constant of each class show which `$data` keys it accepts. Later fixtures can use
the results of earlier ones with `$alias.property$` placeholders. This fragment creates a product and a guest cart that
contains it twice:

```php
use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Quote\Test\Fixture\AddProductToCart as AddProductToCartFixture;
use Magento\Quote\Test\Fixture\GuestCart as GuestCartFixture;

#[
    DataFixture(ProductFixture::class, as: 'product'),
    DataFixture(GuestCartFixture::class, as: 'cart'),
    DataFixture(
        AddProductToCartFixture::class,
        ['cart_id' => '$cart.id$', 'product_id' => '$product.id$', 'qty' => 2]
    ),
]
```

### Write your own fixture class

A fixture class implements `Magento\TestFramework\Fixture\DataFixtureInterface`, whose
`apply(array $data = []): ?DataObject` creates the data and returns it. Implement
`Magento\TestFramework\Fixture\RevertibleDataFixtureInterface` instead when the data must be deleted again: it adds
`revert(DataObject $data): void`. Put the class in your module's `Test/Fixture` directory and create the data through
repositories. `vendor/mage-os/module-cms/Test/Fixture/Block.php` is a compact example to start from.

### Legacy fixture files and rollback scripts

Older tests create data with PHP files, for example
`dev/tests/integration/testsuite/Magento/Catalog/_files/product_simple.php`. After the test, the framework runs the file
with the `_rollback` suffix from the same directory (`product_simple_rollback.php`) to delete that data. A rollback
script cleans up; it isn't a fixture. `DataFixture` still accepts fixture files:

```php
#[
    DataFixture('Magento/Catalog/_files/product_simple.php'),
    DataFixture('Vendor_Module::Test/Integration/_files/free_shipping_product.php'),
]
```

A plain path is relative to `dev/tests/integration/testsuite`. The `Vendor_Module::` form is relative to the module's
directory. Write new fixtures as classes: you can reuse them with different data, they return what they created, and
`revert()` replaces the separate rollback file.

## Troubleshooting

- **Errors about missing `Magento\TestFramework` classes:** PHPUnit didn't load the integration configuration and its
  bootstrap. Run it from `dev/tests/integration`.
- **`SQLSTATE[HY000] [2002]` during the installation:** PHP can't reach `db-host`. With Docker, use the database service
  name and run PHPUnit inside the PHP container.
- **The installation stops at the search engine or RabbitMQ:** check `opensearch-host` and `opensearch-port`, or remove
  the `amqp-*` keys if you don't run RabbitMQ.
- **Your changes have no effect, or a new module is missing, for example `Consumer 'vendor_notify.notification' is not
  declared.`:** with `TESTS_CLEANUP` disabled, delete `dev/tests/integration/tmp/sandbox-*`.
- **A new plugin doesn't run:** see [Plugins and compiled interceptors](#content-plugins-and-compiled-interceptors).

### Memory use in controller tests

By default, the framework reinitializes the application after each test in a
subclass of `Magento\TestFramework\TestCase\AbstractController`. Other tests
can request the same isolation with `#[AppIsolation]`.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, PHP keeps each web API error processor and its
> dependencies in memory until the process ends, even after the application
> resets. If a long suite hits the memory limit, run smaller groups of tests
> in separate PHP processes. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/760)
> is unreleased.

With the fix, the shutdown callback holds a weak reference to
`Magento\Framework\Webapi\ErrorProcessor`. PHP can free a processor once
nothing else references it. The active processor still handles fatal errors.

## Related pages

- [Unit testing](/docs/{{version}}/unit-testing)
- [Functional testing](/docs/{{version}}/functional-testing): web API endpoints over HTTP, and browser tests
- [Static testing](/docs/{{version}}/static-testing)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
