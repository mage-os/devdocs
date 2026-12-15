---
description: Check Mage-OS 4 modules and themes with PHP_CodeSniffer, PHPStan with a baseline, PHPMD, PHP-CS-Fixer and ESLint, and run them in CI.
keywords: Mage-OS, static testing, PHP_CodeSniffer, phpcs, phpcbf, Magento2 coding standard, mage-os/magento-coding-standard, PHPStan, PHPMD, dev:tests:run static, severity, phpstan baseline, ESLint, Hyvä templates, Composer scripts
---

# Static testing

[TOC]

Static analysis checks code without running it, so it's the cheapest test you can add to a pull request. A Mage-OS 4.2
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
(`testVersion` in its `ruleset.xml`). Mage-OS 4.2 supports PHP 8.3, 8.4 and 8.5. To check your code against these
versions, run the PHPCompatibility standard on its own:

```bash
vendor/bin/phpcs --standard=PHPCompatibility --runtime-set testVersion 8.3- app/code/Vendor/Module
```

For the rules behind the standard, see [Coding standards](/docs/{{version}}/coding-standards).

### Errors, warnings and severity

Every rule of the Magento2 standard reports either errors or warnings and has a severity from 5 to 10. All errors have
severity 10: syntax errors, silenced errors with `@`, unescaped output in templates
(`Magento2.Security.XssTemplate.FoundUnescaped`), discouraged dependencies and similar. The warnings range from
missing PHPDoc blocks (severity 5) and formatting such as long lines (6) to discouraged functions like
`file_get_contents()` (8) and raw SQL queries (9). PHP_CodeSniffer shows severity 5 and higher by default.
`--warning-severity` and `--error-severity` raise the threshold.

On the sample modules of these docs plus a test module with an unescaped template, an `@`, a discouraged function and
some formatting problems, the thresholds gave:

| Option | Errors | Warnings | Exit code |
|--------|-------:|---------:|----------:|
| none | 2 | 43 | 2 |
| `--warning-severity=6` | 2 | 7 | 2 |
| `--warning-severity=8` | 2 | 1 | 1 |
| `-n` (no warnings) | 2 | 0 | 1 |

`phpcs` exits with 0 when it finds nothing, 1 when it finds problems and 2 when some of them can be fixed with
`phpcbf`, so a CI job fails on any finding. A sensible rule for a project: fail on everything for new modules, and for
existing code start with `--warning-severity=8`, which keeps the errors and the warnings that point to real problems,
then lower the threshold as the code gets cleaner. The sample modules of these docs leave out PHPDoc blocks to keep
them short; checked as they are, they give only severity 5 and 6 warnings.

### Themes and Hyvä templates

Pass a theme's directory the same way, for example `app/design/frontend/Vendor/theme`. A theme mostly gives Less
findings, so a summary per rule is easier to read than the full report:

```bash
vendor/bin/phpcs --standard=Magento2 -q --report=source app/design/frontend/Vendor/theme
```

```text
PHP CODE SNIFFER VIOLATION SOURCE SUMMARY
--------------------------------------------------------------------------------
    STANDARD  CATEGORY            SNIFF                                    COUNT
--------------------------------------------------------------------------------
[ ] Magento2  Less                Colon spacing after newline              260
[ ] Magento2  Less                Semicolon spacing not at end             34
[ ] Generic   Files               Line length too long                     21
[x] Squiz     Control structures  Control signature space after close par  6
[x] Magento2  Legacy              Escape methods on block class found      5
...
A TOTAL OF 335 SNIFF VIOLATIONS WERE FOUND IN 11 SOURCES
```

That's the output for the Luma theme itself (`vendor/mage-os/theme-frontend-luma`). A Hyvä theme has no Less files; its
styles are Tailwind CSS, which the standard doesn't check. In Hyvä templates, the standard checks the PHP parts as in
any `.phtml` file: escaping, PHPDoc and line length. A test template with Alpine.js attributes (`x-data`, `x-show`,
`@click`, `:aria-expanded`), Tailwind classes and an inline `<script>` that registers an Alpine component got findings
only for an unescaped `<?= ?>` and a long line. The JavaScript inside `<script>` is checked neither by PHP_CodeSniffer
nor by ESLint.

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

### Generated classes and higher levels

The bootstrap of that configuration generates factories and extension attribute interfaces on demand into
`dev/tests/static/tmp/generated/code`, the way the unit test bootstrap does. PHPStan therefore knows
`ProductInterfaceFactory` and `ProductExtensionInterface` without `setup:di:compile`. Proxies aren't generated: a type
such as `Magento\Checkout\Model\Session\Proxy` in a constructor fails at every level with
`has unknown class Magento\Checkout\Model\Session\Proxy as its type`. Type the parameter with the class itself and
configure the proxy in `di.xml`, see [di.xml](/docs/{{version}}/di_xml).

What the higher levels add shows on the sample modules of these docs: level 5 reports methods that aren't on the
declared interface (`ResponseInterface::getBody()` in a controller test), level 6 missing value types of arrays
(`array` instead of `array<string, mixed>`), level 8 calls on values that can be `null`.

### A project configuration with a baseline

To raise the level without fixing every old finding first, put a `phpstan.neon.dist` into the project root that
includes the core configuration and a baseline:

```text
includes:
    - dev/tests/static/testsuite/Magento/Test/Php/_files/phpstan/phpstan.neon
    - phpstan-baseline.neon

parameters:
    level: 6
    paths:
        - app/code/Vendor
```

Create the baseline once, before you add its line to `includes`:

```bash
vendor/bin/phpstan analyse --memory-limit=4G --generate-baseline
```

```text
Note: Using configuration file /var/www/html/phpstan.neon.dist.
 [OK] Baseline generated with 8 errors.
```

`phpstan-baseline.neon` lists the existing findings, and `vendor/bin/phpstan analyse --memory-limit=4G` then reports
only new ones. Commit both files. PHPStan exits with 0 without findings and with 1 otherwise. PHPStan 1.12 also prints
a notice that a newer major version exists; the project's `composer.json` requires `phpstan/phpstan` `^1.9`.

## PHPMD

PHPMD finds overly complex, unused and badly named code. The core static test suite uses the ruleset in
`dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml`. It combines PHPMD's code size, unused code,
design and naming rules with Magento rules such as `AllPurposeAction` and `CookieAndSessionMisuse`. The Magento rules
live in `dev/tests/static/framework`, which the ruleset adds to PHP's include path.

```bash
vendor/bin/phpmd analyze app/code/Vendor/Module --format text \
    --ruleset dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml
```

Mage-OS 4.2 installs PHPMD 3, which uses the `analyze` command. The older form
`vendor/bin/phpmd <path> text <ruleset>` still works, but prints a deprecation notice.

Each finding is one line with the file, the line and the rule. PHPMD prints a progress bar to stderr before them:

```text
/var/www/html/app/code/Vendor/Module/Plugin/AddFreeShippingHintToCartSection.php:17  UnusedFormalParameter  Avoid unused parameters such as '$subject'.
```

PHPMD exits with 2 when it finds violations and with 1 when it fails. `--ignore-violations-on-exit` makes it exit with
0 anyway, for a job that only reports.

To accept a finding on purpose, add `@SuppressWarnings(PHPMD.RuleName)` to the docblock of the class or method, as the
core does with `@SuppressWarnings(PHPMD.CouplingBetweenObjects)`. Plugin methods are the common case: an `after` or
`before` method that doesn't use `$subject` gets the finding above, and the core marks such methods with
`@SuppressWarnings(PHPMD.UnusedFormalParameter)`.

## PHP-CS-Fixer

The project root contains `.php-cs-fixer.dist.php`, a PSR-2 based rule set that also covers `.phtml` files. To see what
it would change in your module without changing anything:

```bash
vendor/bin/php-cs-fixer fix --dry-run --diff app/code/Vendor/Module
```

It prints a diff per file and a summary, here for a file with an `array()` and an `if` without braces:

```text
@@ -5,12 +5,14 @@
-        $result = array();
+        $result = [];
...
-        if ($data == false) return null;
+        if ($data == false) {
+            return null;
+        }

Found 1 of 3 files that can be fixed in 0.013 seconds, 24.00 MB memory used
```

With `--dry-run`, it exits with 8 when files need fixing and with 0 when they don't. Without `--dry-run`, it changes the
files.

## Rector

The coding standard ships a Rector configuration, `vendor/mage-os/magento-coding-standard/rector.php`, with rules for
PHP 8.0 and 8.1, such as `StringableForToStringRector`, and three Magento rules for `null` arguments. To see what it
would change in your module:

```bash
vendor/bin/rector process --dry-run --config vendor/mage-os/magento-coding-standard/rector.php app/code/Vendor/Module
```

## ESLint

The JavaScript rules of the coding standard are an ESLint configuration in
`vendor/mage-os/magento-coding-standard/eslint`. Its npm package comes in through the project's `package.json`, the copy
of `package.json.sample` that [JavaScript testing](/docs/{{version}}/javascript-testing#content-set-up-grunt) creates.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `npx grunt static` stops with `Invalid Options: - Unknown options: useEslintrc`, and
> `package.json.sample` links the ESLint plugin from `vendor/magento/magento-coding-standard`, a directory that doesn't
> exist in Mage-OS ([mageos-magento2#526](https://github.com/mage-os/mageos-magento2/issues/526)). Run ESLint
> directly as shown below.

Change the path in the project's `package.json` to the Mage-OS package and run `npm install` again:

```text
"magento-coding-standard-eslint-plugin": "file:vendor/mage-os/magento-coding-standard/eslint"
```

Then add `eslint.config.mjs` to the project root, so ESLint uses the standard's configuration for the project's files:

```javascript
import magentoConfig from './vendor/mage-os/magento-coding-standard/eslint/eslint.config.mjs';

export default magentoConfig;
```

Run it on a module's `view` directory or on a theme. The example module needs `--no-ignore`, explained below:

```bash
npx eslint --no-ignore app/code/Vendor/Module/view
```

```text
/var/www/html/app/code/Vendor/Module/view/frontend/web/js/hint.js
  1:20  error  Use the function form of 'use strict'            strict
  2:5   error  Expected blank line after variable declarations  newline-after-var
  2:19  error  eval can be harmful                              no-eval
  4:19  error  Missing semicolon                                semi

✖ 4 problems (4 errors, 0 warnings)
  2 errors and 0 warnings potentially fixable with the `--fix` option.
```

ESLint exits with 1 when it finds errors. `--fix` corrects what it can. The configuration ignores every `.js` file below
a directory named `vendor`, and it compares the names without regard to case. So without `--no-ignore`, ESLint skips
`app/code/Vendor` and stops with `all of the files matching the glob pattern "app/code/Vendor/Module/view" are
ignored`. That only hits a vendor that is really named `Vendor`, as in these docs. The rules are written for RequireJS
and jQuery code. For the Alpine.js components of a Hyvä theme, see
[Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).

## Run all tools in CI

Composer scripts give every developer and the CI job the same commands. With the `phpcs.xml.dist` and
`phpstan.neon.dist` from above in the project root, add to the project's `composer.json`:

```json
"scripts": {
    "check:phpcs": "phpcs -q --warning-severity=8",
    "check:phpstan": "phpstan analyse --memory-limit=4G --no-progress",
    "check:phpmd": "phpmd analyze app/code/Vendor --format text --ruleset dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml",
    "check:cs-fixer": "php-cs-fixer fix --dry-run --diff app/code/Vendor",
    "check": ["@check:phpcs", "@check:phpstan", "@check:phpmd", "@check:cs-fixer"]
}
```

`composer check` runs the four tools in this order and stops at the first one that fails, with its exit code:

```text
/var/www/html/app/code/Vendor/Module/Plugin/AddFreeShippingHintToCartSection.php:17  UnusedFormalParameter  Avoid unused parameters such as '$subject'.
Script phpmd analyze app/code/Vendor --format text --ruleset dev/tests/static/testsuite/Magento/Test/Php/_files/phpmd/ruleset.xml handling the check:phpmd event returned with error code 2
Script @check:phpmd was called via check
```

A CI job runs `composer install` and `composer check`, plus `npx eslint` if the project has JavaScript of its own.

## Other checks

- `bin/magento setup:di:compile` generates the code for every class, so it stops on a `di.xml` that names a class that
  doesn't exist and on constructor errors. Run it in CI, even if you deploy in another way.
- `bin/magento dev:urn-catalog:generate .idea/misc.xml` writes a catalog of the `urn:magento:...` schema locations for
  PhpStorm, so the IDE validates XML files against the Mage-OS schemas. `--ide=vscode` writes the format of VS Code.
- `composer validate` checks `composer.json`, and `composer audit` reports installed packages with known security
  advisories. To run the audit for an extension in CI, see
  [Audit the dependencies](/docs/{{version}}/check-an-extension-with-github-actions#content-audit-the-dependencies).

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
