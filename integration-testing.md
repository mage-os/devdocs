---
description: Set up and run Mage-OS 4 integration tests with PHPUnit 12, a test database, OpenSearch, data fixtures and the test framework's attributes.
keywords: Mage-OS, integration testing, PHPUnit 12, install-config-mysql.php, TESTS_CLEANUP, DataFixture, DbIsolation, AppArea, Config, fixtures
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

Every key is an option of `bin/magento setup:install`. The Mage-OS 4.1 template contains the database, search engine,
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

- `enabled` (the default) uninstalls the test instance before every run, which empties the test database and removes
  its generated code and caches, then installs it again. It's slower but always clean; use it in CI.
- `disabled` reuses the installed test instance, so runs start in seconds. Use it while you write tests.

Other constants in the same file:

| Constant | Default | Meaning |
|----------|---------|---------|
| `TESTS_INSTALL_CONFIG_FILE` | `etc/install-config-mysql.php` | The installation options; `.dist` is added when the file doesn't exist. |
| `TESTS_GLOBAL_CONFIG_FILE` | `etc/config-global.php` | Configuration values for the test installation. |
| `TESTS_POST_INSTALL_SETUP_COMMAND_CONFIG_FILE` | `etc/post-install-setup-command-config.php` | Setup commands to run after the installation. |
| `TESTS_MAGENTO_MODE` | `developer` | The mode of the test instance: `default`, `developer` or `production`. |
| `TESTS_MEM_USAGE_LIMIT`, `TESTS_MEM_LEAK_LIMIT` | not set | Memory thresholds that make a run fail. |
| `TESTS_EXTRA_VERBOSE_LOG` | `1` | Prints every CLI command that the bootstrap and the tests run. |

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
  itself after the test instead.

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
- **Your changes have no effect:** with `TESTS_CLEANUP` disabled, delete `dev/tests/integration/tmp/sandbox-*`.

## Related pages

- [Unit testing](/docs/{{version}}/unit-testing)
- [Functional testing](/docs/{{version}}/functional-testing): web API endpoints over HTTP, and browser tests
- [Static testing](/docs/{{version}}/static-testing)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
