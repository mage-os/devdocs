---
description: Check Mage-OS 4 modules with PHP_CodeSniffer and the Magento2 standard, PHPStan and PHPMD, using the configurations the core uses.
keywords: Mage-OS, static testing, PHP_CodeSniffer, phpcs, phpcbf, Magento2 coding standard, mage-os/magento-coding-standard, PHPStan, PHPMD, dev:tests:run static
---

# Static testing

[TOC]

Static analysis checks code without running it, so it's the cheapest test you can add to a pull request. A Mage-OS 4.0
project already installs the tools: the project's `require-dev` contains `mage-os/magento-coding-standard` (the Magento2
standard for PHP_CodeSniffer), `phpstan/phpstan`, `phpmd/phpmd` and `friendsofphp/php-cs-fixer`. The configurations that
the core uses ship in `dev/tests/static`.

Run all commands from the project root. If you develop with Docker, run them inside the PHP container.

## PHP_CodeSniffer with the Magento2 standard

```bash
vendor/bin/phpcs --standard=Magento2 app/code/Vendor/Module
```

The Magento2 standard checks PHP, PHTML, XML, GraphQL schema, Less, HTML and JavaScript files. It reports errors and
warnings; add `-n` to show errors only. For a module that you develop outside `app/code`, pass the directory that contains
its source.

Many findings, such as whitespace and import order, can be fixed automatically:

```bash
vendor/bin/phpcbf --standard=Magento2 app/code/Vendor/Module
```

Composer registers the standards when it installs the packages. `vendor/bin/phpcs -i` lists them: `Magento2`,
`Magento2Framework` and `PHPCompatibility` must be among them.

To avoid repeating the options, put a `phpcs.xml.dist` file into the project root. `vendor/bin/phpcs` without arguments
then checks the listed directories:

```xml
<?xml version="1.0"?>
<ruleset name="Project">
    <description>Coding standard for the project's own modules</description>
    <file>app/code/Vendor</file>
    <rule ref="Magento2"/>
</ruleset>
```

The Magento2 standard includes PHPCompatibility sniffs, but its configuration targets PHP 8.1 and 8.2. To check your code
against the PHP versions Mage-OS 4.0 supports, run the PHPCompatibility standard on its own:

```bash
vendor/bin/phpcs --standard=PHPCompatibility --runtime-set testVersion 8.3- app/code/Vendor/Module
```

For the rules behind the standard, see [Coding standards](/docs/{{version}}/magento-2-coding-standards).

## PHPStan

The core static test suite runs PHPStan 1 at level 1 with the configuration in
`dev/tests/static/testsuite/Magento/Test/Php/_files/phpstan/phpstan.neon`. That configuration loads a Mage-OS extension
that teaches PHPStan the magic getters and setters of `Magento\Framework\DataObject`. Use the same settings for your
module:

```bash
vendor/bin/phpstan analyse --level 1 --memory-limit=4G \
    --configuration dev/tests/static/testsuite/Magento/Test/Php/_files/phpstan/phpstan.neon \
    app/code/Vendor/Module
```

Level 1 is a low bar. Raise `--level` for your own modules as they get cleaner.

## PHPMD

PHPMD finds overly complex, unused and badly named code. The core static test suite uses the ruleset in
`dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml`. It combines PHPMD's code size, unused code, design
and naming rules with Magento rules such as `AllPurposeAction` and `CookieAndSessionMisuse`. The Magento rules live in
`dev/tests/static/framework`, which the ruleset adds to PHP's include path.

```bash
vendor/bin/phpmd app/code/Vendor/Module text dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml
```

To accept a finding on purpose, add `@SuppressWarnings(PHPMD.RuleName)` to the docblock of the class or method, as the
core does with `@SuppressWarnings(PHPMD.CouplingBetweenObjects)`.

## PHP-CS-Fixer

The project root contains `.php-cs-fixer.dist.php`, a PSR-2 based rule set that also covers `.phtml` files. To see what
it would change in your module without changing anything:

```bash
vendor/bin/php-cs-fixer fix --dry-run --diff app/code/Vendor/Module
```

## The core static test suite

`bin/magento dev:tests:run static` runs the PHPUnit suite in `dev/tests/static`: Less, HTML, GraphQL, XML and PHP code
style checks, plus code integrity tests. `dev:tests:run static-all` adds the legacy tests and the JavaScript exemplar
tests, and `dev:tests:run legacy` runs only the legacy tests.

The suite is built for the Mage-OS source repository, and two of its properties matter in a project:

- The PHP checks (PHP_CodeSniffer, PHPMD and PHPStan) only analyze changed files. They read the list from files named
  `changed_files*` in `dev/tests/static/testsuite/Magento/Test/_files`. Without such a file, they analyze the uncommitted
  changes that `git diff --name-only` and `git diff --cached --name-only` report. The reports go to
  `dev/tests/static/report`.
- The integrity tests check the whole code base, including third-party modules, so they can fail on code you don't own.

In a project's CI pipeline, run the tools directly on your own modules, as shown above. It's faster, and the results only
contain your code.
