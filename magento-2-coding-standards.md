---
description: Check Mage-OS code with the Magento2 standard from mage-os/magento-coding-standard, fix the rules people hit most, and set up PHPStan and your IDE.
keywords: Mage-OS coding standard, Magento2 standard, mage-os/magento-coding-standard, phpcs, phpcbf, PSR-12, XssTemplate, Superglobal, PHPStan, PhpStorm, dev:urn-catalog:generate
---

# Coding standards

[TOC]

Mage-OS code follows the Magento2 coding standard, a PHP_CodeSniffer standard that combines PSR-1, most PSR-2 and
PSR-12 formatting rules and Magento-specific rules for security, templates and framework usage. Run it on every module
you write. [Static testing](/docs/{{version}}/static-testing) covers the configuration file, PHPMD and the core
static test suite.

## Run the Magento2 standard

The standard comes from the `mage-os/magento-coding-standard` package, which is in the `require-dev` section of a Mage-OS
project, together with `dealerdirect/phpcodesniffer-composer-installer`. That Composer plugin registers the standards
with PHP_CodeSniffer when the packages are installed, so you only pass the standard's name:

```bash
vendor/bin/phpcs --standard=Magento2 app/code/Vendor/Module
```

`vendor/bin/phpcs -i` lists the installed standards. Pass the path of the module you check, for example
`extensions/module-example` for an extension in its own repository. The standard checks PHP, `.phtml`, `.graphqls`,
LESS, XML, HTML and JavaScript files.

Many violations, such as whitespace and brace placement, can be fixed automatically:

```bash
vendor/bin/phpcbf --standard=Magento2 app/code/Vendor/Module
```

The standard reports errors and warnings. Add `-n` to see errors only, for example to clean up old code step by step.

## Formatting

- Indent with four spaces, no tabs. Keep lines under 120 characters.
- Put the opening brace of classes and methods on the next line, and the opening brace of control structures (`if`,
  `foreach`, ...) on the same line.
- Use camelCase for method names, end interface names with `Interface`, and don't use PHP reserved words such as `List`
  as a class or namespace name.
- Put one class per file, in the path its namespace defines (PSR-4).
- Once a file has a PHPDoc block, the standard expects one on every method that follows, with an `@param` tag for each
  argument (`Magento2.Annotation.MethodArguments`).

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Exception\LocalizedException;

class PriceCalculator
{
    public function __construct(
        private readonly TaxRateProvider $taxRateProvider
    ) {
    }

    public function getGrossPrice(float $netPrice, int $storeId): float
    {
        if ($netPrice < 0) {
            throw new LocalizedException(__('The price can\'t be negative.'));
        }

        return round($netPrice * (1 + $this->taxRateProvider->getRate($storeId)), 2);
    }
}
```

## Where code goes

- Project modules: `app/code/<Vendor>/<Module>/`. Project themes: `app/design/frontend/<Vendor>/<theme>/` and
  `app/design/adminhtml/<Vendor>/<theme>/`. Language packages: `app/i18n/<Vendor>/<package>/`.
- `lib/` is in the project root, not under `app/`: `lib/internal/` holds libraries and `lib/web/` the JavaScript and
  CSS libraries of the core.
- Composer packages, including Mage-OS itself, are in `vendor/`. Never change files there.
- Inside a module, keep the usual directories: `Api/` and `Api/Data/` for service contracts, `Block/`, `Controller/`,
  `Model/` and `Model/ResourceModel/`, `Observer/`, `Plugin/`, `ViewModel/`, `Setup/Patch/Data/` and
  `Setup/Patch/Schema/`, `etc/`, `i18n/`, `view/` and `Test/`.

See [Directory structure](/docs/{{version}}/directory-structure) for the whole project.

## Rules people hit most

| Rule | What it reports | Fix |
|------|-----------------|-----|
| `Magento2.Security.XssTemplate` | Unescaped output in templates | Escape with `$escaper`. Mark output that is already safe with `/* @noEscape */`. |
| `Magento2.Templates.ThisInTemplate` | `$this` and helpers in templates | Use `$block`, and move logic into a view model. |
| `Magento2.Legacy.EscapeMethodsOnBlockClass` | `$block->escapeHtml()` and similar | Use `$escaper->escapeHtml()`. |
| `Magento2.Security.Superglobal` | `$_GET`, `$_POST`, `$_SERVER` and the other superglobals | Use the request object. |
| `Magento2.Security.LanguageConstruct` | `exit`, `die`, `echo`, `print` and backticks | Return a result, throw an exception, or use a logger. |
| `Magento2.Security.InsecureFunction` | `eval()`, `exec()`, `shell_exec()`, `serialize()`, `unserialize()` and others | Use the replacement it names, such as `Magento\Framework\Serialize\SerializerInterface`. |
| `Magento2.Functions.DiscouragedFunction` | PHP functions with a framework replacement, such as `file_get_contents()` | Use the replacement it names, such as `Magento\Framework\Filesystem\DriverInterface::fileGetContents()`. |
| `Magento2.Exceptions.DirectThrow` | `throw new \Exception()` | Throw a specific exception, such as `LocalizedException`. |
| `Magento2.Methods.DeprecatedModelMethod` | `load()`, `save()` and `delete()` on models | Use a repository or the resource model. |
| `Magento2.SQL.RawQuery` | SQL written as a string | Build the query with `$connection->select()`. |
| `Magento2.Performance.ForeachArrayMerge` | `array_merge()` inside a loop | Collect the arrays and merge them once after the loop. |
| `Magento2.PHP.LiteralNamespaces` | Class names written as strings | Use `::class`. |
| `Magento2.CodeAnalysis.EmptyBlock` | Empty `if`, `catch` and other blocks | Remove the block, or handle or log the case. |
| `Magento2.Legacy.InstallUpgrade` | `InstallSchema`, `UpgradeData` and other setup scripts | Use `db_schema.xml` and patches. |

If a rule doesn't apply to one line, disable that rule for that line only, with the reason:

```php
// phpcs:ignore Magento2.Functions.DiscouragedFunction -- reads a file outside the Mage-OS filesystem
$contents = file_get_contents($path);
```

## PHPStan

A Mage-OS project also requires `phpstan/phpstan` (1.x) in `require-dev`, and ships the configuration that the core
static tests use, at level 1: `dev/tests/static/testsuite/Magento/Test/Php/_files/phpstan/phpstan.neon`. It teaches
PHPStan the magic getters and setters of `Magento\Framework\DataObject`. Use it for your modules:

```bash
vendor/bin/phpstan analyse --level 1 --memory-limit=4G \
    --configuration dev/tests/static/testsuite/Magento/Test/Php/_files/phpstan/phpstan.neon \
    app/code/Vendor/Module
```

Raise the level for new code. [Static testing](/docs/{{version}}/static-testing) explains the options.

## IDE setup

In PhpStorm, set `vendor/bin/phpcs` of the project as the PHP_CodeSniffer path, enable the PHP_CodeSniffer inspection
with the `Magento2` standard, and set `vendor/bin/phpstan` with the configuration above for PHPStan, so that violations
show up while you type. To get validation and completion in XML files, generate the URN catalog that maps the
`urn:magento:` schema locations to the XSD files: `bin/magento dev:urn-catalog:generate --ide=phpstorm .idea/misc.xml`.
The command also supports `--ide=vscode`.
