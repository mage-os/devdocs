---
description: Check Mage-OS 4 modules with PHP_CodeSniffer and the Magento2 standard, PHPStan and PHPMD, using the configurations the core uses.
keywords: Mage-OS, static testing, PHP_CodeSniffer, phpcs, phpcbf, Magento2 coding standard, mage-os/magento-coding-standard, PHPStan, PHPMD, dev:tests:run static
---

# Static testing

[TOC]

Static analysis checks code without running it, so it's the cheapest test you can add to a pull request. A Mage-OS 4.1
project already installs the tools: the project's `require-dev` contains `mage-os/magento-coding-standard` (the Magento2
standard for PHP_CodeSniffer), `phpstan/phpstan`, `phpmd/phpmd` and `friendsofphp/php-cs-fixer`, and the coding standard
brings `rector/rector`. The configurations that the core uses ship in `dev/tests/static`.

Run all commands from the project root. If you develop with Docker, run them inside the PHP container.

## PHP_CodeSniffer with the Magento2 standard

```bash
vendor/bin/phpcs --standard=Magento2 app/code/Vendor/Module
```

The Magento2 standard checks PHP, PHTML, XML, GraphQL schema, Less and HTML files. Its ruleset also passes `.js` files
to PHP_CodeSniffer, but reads them as PHP, so they produce no findings: a file with `eval()` and a synchronous Ajax call
passed without a warning. The JavaScript rules ship as an ESLint configuration, see
[Coding standards](/docs/{{version}}/coding-standards). PHP_CodeSniffer reports errors and warnings; add `-n` to show
errors only. For a module that you develop outside `app/code`, pass the directory that contains its source.
PHP_CodeSniffer 3.13 prints a list of `DEPRECATED` notices about the standard's GraphQL and Less sniffs before the
report. They don't affect the result.

Many findings, such as whitespace and brace placement, can be fixed automatically. `phpcbf` changes the files in place
and lists how many problems it fixed and how many are left:

```bash
vendor/bin/phpcbf --standard=Magento2 app/code/Vendor/Module
```

To accept a finding on purpose, name its sniff in a `// phpcs:ignore` comment on the line before it or at the end of
the line, as the core does with `// phpcs:ignore Magento2.Performance.ForeachArrayMerge`. `-s` adds the sniff name to
every finding of the report. Suppress single findings with a reason, never a whole file or a whole standard.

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

The Magento2 standard includes PHPCompatibility sniffs, but its configuration targets PHP 8.1 and 8.2
(`testVersion` in its `ruleset.xml`). Mage-OS 4.1 supports PHP 8.3, 8.4 and 8.5. To check your code against these
versions, run the PHPCompatibility standard on its own:

```bash
vendor/bin/phpcs --standard=PHPCompatibility --runtime-set testVersion 8.3- app/code/Vendor/Module
```

For the rules behind the standard, see [Coding standards](/docs/{{version}}/coding-standards).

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
`dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml`. It combines PHPMD's code size, unused code,
design and naming rules with Magento rules such as `AllPurposeAction` and `CookieAndSessionMisuse`. The Magento rules
live in `dev/tests/static/framework`, which the ruleset adds to PHP's include path.

```bash
vendor/bin/phpmd analyze app/code/Vendor/Module --format text \
    --ruleset dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml
```

Mage-OS 4.1 installs PHPMD 3, which uses the `analyze` command. The older form
`vendor/bin/phpmd <path> text <ruleset>` still works, but prints a deprecation notice.

To accept a finding on purpose, add `@SuppressWarnings(PHPMD.RuleName)` to the docblock of the class or method, as the
core does with `@SuppressWarnings(PHPMD.CouplingBetweenObjects)`.

## PHP-CS-Fixer

The project root contains `.php-cs-fixer.dist.php`, a PSR-2 based rule set that also covers `.phtml` files. To see what
it would change in your module without changing anything:

```bash
vendor/bin/php-cs-fixer fix --dry-run --diff app/code/Vendor/Module
```

## Rector

The coding standard ships a Rector configuration, `vendor/mage-os/magento-coding-standard/rector.php`, with rules for
PHP 8.0 and 8.1, such as `StringableForToStringRector`, and three Magento rules for `null` arguments. To see what it
would change in your module:

```bash
vendor/bin/rector process --dry-run --config vendor/mage-os/magento-coding-standard/rector.php app/code/Vendor/Module
```

## Other checks

- `bin/magento setup:di:compile` generates the code for every class, so it stops on a `di.xml` that names a class that
  doesn't exist and on constructor errors. Run it in CI, even if you deploy in another way.
- `bin/magento dev:urn-catalog:generate .idea/misc.xml` writes a catalog of the `urn:magento:...` schema locations for
  PhpStorm, so the IDE validates XML files against the Mage-OS schemas. `--ide=vscode` writes the format of VS Code.
- `composer validate` checks `composer.json`, and `composer audit` reports installed packages with known security
  advisories.

## The core static test suite

`bin/magento dev:tests:run static` runs the PHPUnit suite in `dev/tests/static`: Less, HTML, GraphQL, XML and PHP code
style checks, plus code integrity tests. `dev:tests:run static-all` adds the legacy tests and the JavaScript exemplar
tests, and `dev:tests:run legacy` runs only the legacy tests.

The suite is built for the Mage-OS source repository. In a project installed with Composer, it fails without any code
of yours: on an unchanged Mage-OS 4.0.0 project, it reports about 50 failures and 10 errors.

- The PHPStan and Less checks stop with `The following patterns didn't return any result`, because their exclude lists
  name files of the source repository.
- The integrity tests check the whole code base, including core and third-party modules, so they fail on code you don't
  own.
- The PHP checks (PHP_CodeSniffer, PHPMD and PHPStan) only analyze changed files. They read the list from files named
  `changed_files*` in `dev/tests/static/testsuite/Magento/Test/_files`. Without such a file, they analyze the
  uncommitted changes that `git diff --name-only` and `git diff --cached --name-only` report, so new files that Git
  doesn't track yet are skipped. Files outside registered modules and themes are skipped too. The reports go to
  `dev/tests/static/report`.

In a project's CI pipeline, run the tools directly on your own modules, as shown above. It's faster, and the results
only contain your code.

## Related pages

- [Coding standards](/docs/{{version}}/coding-standards)
- [Unit testing](/docs/{{version}}/unit-testing)
- [Integration testing](/docs/{{version}}/integration-testing)
