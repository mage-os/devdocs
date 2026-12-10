---
description: Check Mage-OS code with the Magento2 standard and ESLint, fix the rules people hit most, follow the naming conventions, and set up PHPStan.
keywords: Mage-OS coding standard, Magento2 standard, mage-os/magento-coding-standard, phpcs, phpcbf, PSR-12, XssTemplate, Superglobal, ESLint, naming conventions, LESS, Hyvä templates, PHPStan, PhpStorm, dev:urn-catalog:generate
---

# Coding standards

[TOC]

Mage-OS code follows the Magento2 coding standard, a PHP_CodeSniffer standard that combines PSR-1, most PSR-2 and
PSR-12 formatting rules and Magento-specific rules for security, templates and framework usage. Run it on every module
you write. [Static testing](/docs/{{version}}/static-testing) covers the configuration file, PHPMD and the core
static test suite.

## Run the Magento2 standard

The standard comes from the `mage-os/magento-coding-standard` package, which is in the `require-dev` section of a
Mage-OS project, together with `dealerdirect/phpcodesniffer-composer-installer`. That Composer plugin registers the
standards with PHP_CodeSniffer when the packages are installed, so you only pass the standard's name:

```bash
vendor/bin/phpcs --standard=Magento2 app/code/Vendor/Module
```

`vendor/bin/phpcs -i` lists the installed standards. Pass the path of the module you check, for example
`extensions/module-example` for an extension in its own repository. The standard checks PHP, `.phtml`, `.graphqls`,
LESS, XML and HTML files. PHP_CodeSniffer 3.13 prints deprecation notices for the GraphQL and LESS sniffs before the
report; they don't change the result. JavaScript isn't checked by PHP_CodeSniffer; see
[Check JavaScript with ESLint](#content-check-javascript-with-eslint).

Many violations, such as whitespace and brace placement, can be fixed automatically:

```bash
vendor/bin/phpcbf --standard=Magento2 app/code/Vendor/Module
```

The standard reports errors and warnings. Add `-n` to see errors only, for example to clean up old code step by step.
Unescaped output in templates is an error, so `-n` still shows it. Add `-s` to print the sniff code after each
message, such as `(Magento2.Security.XssTemplate.FoundUnescaped)` after "Unescaped output detected." The first three
parts of the code are the rule name that the table below and `phpcs:ignore` use.

## Formatting

- Indent with four spaces, no tabs. Keep lines at most 120 characters long.
- Put the opening brace of classes and methods on the next line, and the opening brace of control structures (`if`,
  `foreach`, ...) on the same line.
- Use camelCase for method names, end interface names with `Interface`, and don't use reserved words such as
  `Object`, `String` or `Match` in class or namespace names (`Magento2.NamingConvention.ReservedWords`).
- Put one class per file, in the path its namespace defines (PSR-4).
- Give every method a PHPDoc block, even when all types are declared, with an `@param` tag for each argument. A missing
  block is a warning (`Magento2.Annotation.MethodAnnotationStructure`), and so is a missing `@param` tag
  (`Magento2.Annotation.MethodArguments`). The samples on the other pages of these docs leave the blocks out to stay
  short.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Exception\LocalizedException;

class PriceCalculator
{
    /**
     * @param TaxRateProvider $taxRateProvider
     */
    public function __construct(
        private readonly TaxRateProvider $taxRateProvider
    ) {
    }

    /**
     * Returns the price including tax, rounded to two decimals.
     *
     * @param float $netPrice
     * @param int $storeId
     * @return float
     * @throws LocalizedException
     */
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

Inside a module, keep the usual directories: `Api/` and `Api/Data/` for service contracts, `Block/`, `Controller/`,
`Model/` and `Model/ResourceModel/`, `Observer/`, `Plugin/`, `ViewModel/`, `Setup/Patch/Data/` and
`Setup/Patch/Schema/`, `etc/`, `i18n/`, `view/` and `Test/`. Never change files in `vendor/`. Where modules, themes and
language packages go in a project is described on [Directory structure](/docs/{{version}}/directory-structure).

The standard doesn't check how you design classes: constructor injection, no object manager, interfaces instead of
classes and cheap constructors. These rules are on
[Best practices for extension development](/docs/{{version}}/best-practices-for-extension-development#content-dependency-injection).

## Naming conventions

The standard checks few names: interface names, reserved words and LESS class names. The other names follow from how
Mage-OS merges configuration. Two modules that use the same table, event or block name collide, and an observer,
plugin or cron job declared with the name of an existing one, for the same event, class or cron group, changes that
one. Start every name you add with your vendor and module, in the form the table shows:

| Name | Convention | Example | Details |
|------|------------|---------|---------|
| Module | `Vendor_Module`; `Magento_` and `MageOS_` belong to the core | `Vendor_Module` | [Create and package an extension](/docs/{{version}}/create-and-package-an-extension) |
| Composer package | Lowercase; `module-`, `theme-frontend-`, `theme-adminhtml-` or `language-` before the name | `vendor/module-example`, `vendor/theme-frontend-example`, `vendor/language-de_de` | [Create and package an extension](/docs/{{version}}/create-and-package-an-extension#content-composerjson) |
| Namespace and class | `Vendor\Module\`; the file path follows the namespace (PSR-4); interfaces end in `Interface`, data interfaces live in `Api/Data/` | `Vendor\Module\Api\Data\ItemInterface` | [Service contracts](/docs/{{version}}/service-contracts) |
| Database table and column | Lowercase with underscores | `vendor_module_item`, `store_id` | [db_schema.xml](/docs/{{version}}/db_schema_xml) |
| Constraint and index `referenceId` | The table and column names in uppercase | `VENDOR_MODULE_ITEM_SKU_STORE_ID` | [db_schema.xml](/docs/{{version}}/db_schema_xml) |
| Configuration path | `<section>/<group>/<field>`, lowercase with underscores | `vendor_module/general/enabled` | [system.xml](/docs/{{version}}/system_xml) |
| Event | Lowercase with underscores; `dispatch()` lowercases the name | `vendor_module_item_save_after` | [Events](/docs/{{version}}/events) |
| Observer, plugin and cron job | Lowercase with underscores; other modules disable or replace the declaration by its name | `vendor_module_add_label` | [Events](/docs/{{version}}/events), [Plugins](/docs/{{version}}/plugins), [Cron jobs](/docs/{{version}}/cron-jobs) |
| Route ID and front name | Lowercase with underscores | `vendor_module` | [routes.xml](/docs/{{version}}/routes_xml) |
| Layout handle | `<route id>_<controller>_<action>`; the route ID, not the front name | `vendor_module_item_view` | [Layout XML](/docs/{{version}}/layout_xml) |
| Block and container | Lowercase, words separated by dots | `vendor.module.returns.note` | [Layout XML](/docs/{{version}}/layout_xml) |
| ACL resource | `Vendor_Module::<name>` | `Vendor_Module::items` | [acl.xml](/docs/{{version}}/acl_xml) |

## Rules people hit most

| Rule | Type | What it reports | Fix |
|------|------|-----------------|-----|
| `Magento2.Security.XssTemplate` | Error; warning for output marked with another annotation than `/* @noEscape */`, such as `/* @escapeNotVerified */` | Unescaped output in templates | Escape with `$escaper`. Mark output that is already safe with `/* @noEscape */`. |
| `Magento2.Templates.ThisInTemplate` | Warning | `$this` and `$this->helper()` in templates | Use `$block`, and move logic into a view model. |
| `Magento2.Legacy.EscapeMethodsOnBlockClass` | Warning | `$block->escapeHtml()` and similar | Use `$escaper->escapeHtml()`. |
| `Magento2.Security.Superglobal` | Error; warning for `$_SERVER` and `$_COOKIE` | `$_GET`, `$_POST`, `$_SERVER` and the other superglobals | Use the request object. |
| `Magento2.Security.LanguageConstruct` | Error | `exit`, `die`, `echo`, `print` and backticks | Return a result, throw an exception, or use a logger. |
| `Magento2.Security.InsecureFunction` | Error | `eval()`, `exec()`, `shell_exec()`, `serialize()`, `unserialize()`, `md5()` and others | Use the replacement it names, such as `Magento\Framework\Serialize\SerializerInterface`. |
| `Magento2.Functions.DiscouragedFunction` | Warning | PHP functions with a framework replacement, such as `file_get_contents()` or `is_file()` | Use the framework replacement, such as `Magento\Framework\Filesystem\DriverInterface::fileGetContents()`. The message names it for some functions only. |
| `Magento2.Exceptions.DirectThrow` | Warning | `throw new \Exception()` | Throw a specific exception, such as `LocalizedException`. |
| `Magento2.Methods.DeprecatedModelMethod` | Warning | `load()`, `save()` and `delete()` called through a model's `getResource()` | Inject the resource model, or use a repository. |
| `Magento2.SQL.RawQuery` | Warning | SQL written as a string | Build the query with `$connection->select()`. |
| `Magento2.Performance.ForeachArrayMerge` | Warning | `array_merge()` inside a loop | Collect the arrays and merge them once after the loop. |
| `Magento2.PHP.LiteralNamespaces` | Warning | Class names written as strings | Use `::class`. |
| `Magento2.CodeAnalysis.EmptyBlock` | Warning | Empty `if`, `catch` and other blocks | Remove the block, or handle or log the case. |
| `Magento2.PHP.FinalImplementation` | Error | `final` classes and methods | Remove `final`. Plugins and proxies extend your classes. |
| `Magento2.Legacy.InstallUpgrade` | Error | `InstallSchema`, `UpgradeData` and other setup scripts | Use `db_schema.xml` and patches. |

If a rule doesn't apply to one line, disable that rule for that line only, with the reason:

```php
// phpcs:ignore Magento2.Functions.DiscouragedFunction -- reads a file outside the Mage-OS filesystem
$contents = file_get_contents($path);
```

## Templates

The standard checks `.phtml` templates the same way for Luma and Hyvä:

- Escape all output with `$escaper` (`Magento2.Security.XssTemplate`). Mark output that is already safe, such as the
  tag that `$secureRenderer->renderTag()` returns, with `/* @noEscape */`.
- Write `<?=` instead of `<?php echo` (`Magento2.PHP.ShortEchoSyntax`).
- Get data from `$block` and view models, not from `$this`, helpers (`Magento2.Templates.ThisInTemplate`) or the
  object manager (`Magento2.Templates.ObjectManager`). Call only public methods of the block
  (`Magento2.Legacy.PhtmlTemplate`).
- Leave out `type="text/javascript"` on `<script>` tags (`Magento2.Legacy.PhtmlTemplate`).

The standard checks the PHP output in `<script>` tags and Alpine.js attributes such as `x-data` and `x-html`, but not
the JavaScript itself, and it doesn't report an inline script that the Content Security Policy blocks. On Luma,
render scripts with `$secureRenderer`, as described in
[Content Security Policy](/docs/{{version}}/content-security-policy#content-inline-scripts-and-styles). On Hyvä,
register Alpine.js components as described in [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).
Expect line length warnings (`Generic.Files.LineLength.TooLong`) for long Tailwind CSS class lists in Hyvä templates.
They are the only message the standard reports for the Hyvä templates of `MageOS_RMA`.

## LESS

The `Magento2.Less` rules check the `.less` files of Luma themes and modules, such as
`view/frontend/web/css/source/_module.less`. They report warnings for ID selectors, colors that aren't variables or
aren't lowercase, units on `0` values, and class names with underscores instead of dashes:

```text
  8 | WARNING | CSS class names should be separated with "-" (dash) instead of "_" (underscore) (Magento2.Less.ClassNaming.NotAllowedSymbol)
 12 | WARNING | Id selector is used (Magento2.Less.AvoidId.IdSelectorUsage)
 13 | WARNING | A variable should be used for a CSS colour (Magento2.Less.ColourDefinition.NotInVariable)
```

Hyvä themes use Tailwind CSS instead of LESS. The standard doesn't check `.css` files.

## Check JavaScript with ESLint

The JavaScript rules are an ESLint 9 configuration in `vendor/mage-os/magento-coding-standard/eslint/`. ESLint isn't
installed with Composer. Install it once with npm in the package directory; it needs Node.js 18.18 or later. If you
develop with Docker, run the commands in the PHP container. Run `npm install` again after Composer updated the
package, because Composer replaces the directory:

```bash
(cd vendor/mage-os/magento-coding-standard && npm install)
```

npm installs ESLint 9.22 into `vendor/mage-os/magento-coding-standard/node_modules/`. Then run ESLint from the project
root with the package's configuration. ESLint only checks files below the directory you run it from, so the package's
own `npm run eslint` script can't check files of your project.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the ESLint configuration skips every `.js` file below a directory named `vendor` in any
> letter case, so it also skips `app/code/Vendor/` (TODO-ISSUE). ESLint then reports that all files are ignored and
> exits with code 2. Pass `--no-ignore` for such a path, as below, and point it at the module's `view/` directory so
> that ESLint doesn't check a `node_modules/` directory.

```bash
vendor/mage-os/magento-coding-standard/node_modules/.bin/eslint \
    -c vendor/mage-os/magento-coding-standard/eslint/eslint.config.mjs \
    --no-ignore app/code/Vendor/Module/view
```

```text
/var/www/html/app/code/Vendor/Module/view/frontend/web/js/greeting.js
  5:41  error  Strings must use singlequote                                                           quotes
  7:9   error  Instead of .click(fn) use .on("click", fn). Instead of .click() use .trigger("click")  magento-coding-standard-eslint-plugin/jquery-no-input-event-shorthand
  8:13  error  Unexpected alert                                                                       no-alert
  8:27  error  Missing semicolon                                                                      semi

✖ 4 problems (4 errors, 0 warnings)
  2 errors and 0 warnings potentially fixable with the `--fix` option.
```

`--fix` corrects the fixable ones, here the quotes and the semicolon.

The configuration is written for the RequireJS modules of Luma:

- Every file is parsed as a classic script, so `import` and `export` are parse errors.
- Start the outermost function, such as the `define()` callback, with `'use strict';` (`strict`).
- `var`, `let` and `const` are all allowed. Combine the declarations of one kind in one statement per scope
  (`one-var`), put `var` declarations at the top of the function (`vars-on-top`), and leave a blank line after each
  declaration statement (`newline-after-var`).
- Use single quotes, semicolons, four-space indentation, braces around every block (`curly`) and `===` instead of
  `==` (`eqeqeq`). Lines are at most 120 characters long.
- `alert()`, `eval()` and the deprecated jQuery methods, such as `.click(fn)`, `.bind()` and `.size()`, are errors.

Hyvä's Alpine.js components usually live in `<script>` tags in `.phtml` templates, which neither ESLint nor
PHP_CodeSniffer checks.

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
