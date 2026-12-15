---
description: Create a Mage-OS extension with composer.json, registration.php and module.xml, enable it, and ship it as a versioned Composer package.
keywords: Mage-OS extension, module, composer.json, magento2-module, registration.php, module.xml, sequence, module:enable, setup:upgrade, Composer, VCS repository, semantic versioning
---

# Create and package an extension

[TOC]

An extension is a module, theme or language package that you install with Composer instead of copying it into the
project. This page builds a minimal module, `Vendor_Example`, enables it, adds a few features the upgrade-safe way, and
publishes it as a Composer package that installs on Mage-OS and on Magento Open Source. For controllers, models and
database tables, continue with [Module development](/docs/{{version}}/module-development). Themes and language packages
are packaged the same way, with `ComponentRegistrar::THEME` or `ComponentRegistrar::LANGUAGE` in `registration.php`;
see [Theme development](/docs/{{version}}/theme-development) and [Internationalization](/docs/{{version}}/i18n).

## Files of a minimal extension

```text
module-example/
├── composer.json
├── registration.php
├── Console/
│   └── Command/
│       └── HelloCommand.php
├── Plugin/
│   └── AddFreeShippingLabel.php
├── etc/
│   ├── di.xml
│   ├── frontend/
│   │   └── di.xml
│   └── module.xml
└── view/
    └── frontend/
        ├── layout/
        │   └── catalog_product_view.xml
        └── templates/
            └── product/
                └── returns-note.phtml
```

Only `composer.json`, `registration.php` and `etc/module.xml` are required. The repository root is the module root, so
`Console/Command/HelloCommand.php` holds the class `Vendor\Example\Console\Command\HelloCommand`.

## composer.json

```json
{
    "name": "vendor/module-example",
    "description": "Example extension for Mage-OS",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "magento/framework": "^103.0",
        "magento/module-catalog": "^104.0"
    },
    "autoload": {
        "files": [
            "registration.php"
        ],
        "psr-4": {
            "Vendor\\Example\\": ""
        }
    }
}
```

- `type` is `magento2-module` for modules. Themes use `magento2-theme`, language packages `magento2-language`.
- `autoload.files` makes Composer load `registration.php`, which registers the module with Mage-OS.
- `autoload.psr-4` maps the namespace `Vendor\Example\` to the package root.
- `require` lists every package whose classes, layout handles or configuration your code uses.
- There is no `version` field. Composer takes the version from your Git tags (see below).
- `license` is `proprietary` for a package you don't publish. For an open-source licence, see
  [Publish a public package on Packagist](#content-publish-a-public-package-on-packagist).

### Require magento/* package names

Composer checks your version constraint against the version in the Mage-OS
package's `replace` entry. In Mage-OS 4.2.0, `mage-os/module-catalog` replaces
`magento/module-catalog` 104.0.9 and `mage-os/framework` replaces
`magento/framework` 103.0.9.

- Require `magento/*` names with ranges such as `^103.0` or `^104.0`. The extension then installs on Mage-OS and on
  Magento Open Source.
- Require a `mage-os/*` package only for code that exists only in Mage-OS, such as `mage-os/module-passkey-auth`. That
  makes the extension Mage-OS only.

To find the `magento/*` version a Mage-OS package stands for, look at `replace` in its `composer.json` in
`vendor/mage-os/`.

## registration.php

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Example', __DIR__);
```

`register()` takes the component type, the component name and the path. The name must match the one in
`etc/module.xml`. For a module in `app/code/Vendor/Example/`, Mage-OS finds `registration.php` itself, using the
patterns in `app/etc/registration_globlist.php`.

## etc/module.xml

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Example">
        <sequence>
            <module name="Magento_Catalog"/>
        </sequence>
    </module>
</config>
```

`<sequence>` loads your module after `Magento_Catalog`, so your configuration, `di.xml` and layout files are merged
after the catalog's and can change them. Add every module whose files you extend, and require its package in
`composer.json` as well. The `setup_version` attribute is optional; leave it out when you use declarative schema and
patches, unless you ship an uninstall class (see [Remove an extension](#content-remove-an-extension)).

## Install and enable it

Keep the extension in its own Git repository and require it in your development project through a Composer path
repository. With `"symlink": true`, the package in `vendor/` is a symlink to your working copy, so edits are live:

```bash
composer config repositories.vendor-example '{"type": "path", "url": "extensions/module-example", "options": {"symlink": true}}'
composer require vendor/module-example:@dev
bin/magento module:enable Vendor_Example
bin/magento setup:upgrade
```

A path repository installs the branch that is checked out in your working copy, as version `dev-<branch>`, so the
require needs the `@dev` flag. `module:enable` adds the module to `app/etc/config.php`. `setup:upgrade` applies its
database schema and patches. Check the result with `bin/magento module:status Vendor_Example`:

```text
Vendor_Example : Module is enabled
```

A module that belongs to one project only can live in `app/code/Vendor/Example/` instead. It doesn't need a
`composer.json`, and you skip the two `composer` commands.

## Add features

Never edit files in `vendor/`. Use the extension point that fits the change:

| To | Use | Details |
|----|-----|---------|
| Change the arguments or the result of a public method | A plugin | [Plugins](/docs/{{version}}/plugins) |
| React when something happens, such as an order being placed | An observer | [Events](/docs/{{version}}/events) |
| Add, move or remove blocks on a page | Layout XML | [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates) |
| Replace a class everywhere | A preference (last resort) | [di.xml](/docs/{{version}}/di_xml) |
| Add database tables or columns | Declarative schema | [db_schema.xml](/docs/{{version}}/db_schema_xml) |
| Set defaults for configuration values | `etc/config.xml` | [Module development](/docs/{{version}}/module-development#content-add-a-configuration-value) |
| Add Admin settings | `etc/adminhtml/system.xml` | [system.xml](/docs/{{version}}/system_xml) |
| Protect Admin pages, settings and API routes | `etc/acl.xml` | [acl.xml](/docs/{{version}}/acl_xml) |
| Run tasks on a schedule | Cron jobs | [Cron jobs](/docs/{{version}}/cron-jobs) |
| Add a `bin/magento` command | A console command | [CLI commands](/docs/{{version}}/cli-commands) |

### Add a block to the product page

The layout file name is the layout handle: `catalog_product_view.xml` applies to product pages. `product.info.main`
and `product.info.price` on that page are containers, not blocks, so reference them with `<referenceContainer>`.

`view/frontend/layout/catalog_product_view.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="product.info.main">
            <block class="Magento\Framework\View\Element\Template"
                   name="vendor.example.returns.note"
                   template="Vendor_Example::product/returns-note.phtml"
                   after="product.info.price"/>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/product/returns-note.phtml`:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
?>
<p class="vendor-example-returns-note"><?= $escaper->escapeHtml(__('Free returns within 30 days.')) ?></p>
```

Run `bin/magento cache:flush` after you add or change a layout file. Until then, the cached product page doesn't show
the block. Themes can move or remove containers, so check the layout of the theme you target. Put logic into a view
model instead of the template, as described in
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates).

### Change core behavior with a plugin

A subclass of a core class changes nothing by itself, because Mage-OS keeps creating the original class. To change what
a public method returns, write a plugin. Declared in `etc/frontend/di.xml`, it only applies to the storefront:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Catalog\Model\Product">
        <plugin name="vendor_example_add_free_shipping_label" type="Vendor\Example\Plugin\AddFreeShippingLabel"/>
    </type>
</config>
```

`Plugin/AddFreeShippingLabel.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Example\Plugin;

use Magento\Catalog\Model\Product;

class AddFreeShippingLabel
{
    public function afterGetName(Product $subject, ?string $result): ?string
    {
        if ($result === null) {
            return null;
        }

        return $result . ' - ' . __('Free shipping');
    }
}
```

The sample changes the name wherever the storefront reads it, including the name that is copied into the cart item
when a customer adds the product to the cart, and from there into the order. `getName()` is also called many times per
page. Use the sample to try out plugins, not as a pattern for a shop.

Mage-OS compiles plugins into the generated interceptor classes (module `Creatuity_Interception`), so `cache:flush`
alone doesn't pick up a new plugin, unlike in Magento Open Source. In developer mode, after you add, change or remove a
plugin declaration, delete the generated code and flush the cache:

```bash
rm -rf generated/code/* generated/metadata/*
bin/magento cache:flush
```

In production mode, run `bin/magento setup:di:compile` instead.

If no plugin or event fits, a preference in `etc/di.xml` replaces a class or interface implementation everywhere. Only
one preference per type can win, so two extensions that replace the same class conflict. Implementing an interface
marked `@api` is safer than extending a class:

```xml
<preference for="Magento\Contact\Model\MailInterface" type="Vendor\Example\Model\ContactMail"/>
```

### Add a CLI command

`Console/Command/HelloCommand.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Example\Console\Command;

use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputArgument;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;

class HelloCommand extends Command
{
    protected function configure(): void
    {
        $this->setName('vendor:example:hello')
            ->setDescription('Prints a greeting')
            ->addArgument('name', InputArgument::OPTIONAL, 'Who to greet', 'world');
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $output->writeln(sprintf('Hello, %s!', $input->getArgument('name')));

        return Command::SUCCESS;
    }
}
```

Mage-OS 4.2 uses Symfony Console 7.4, where `execute()` must return an exit code: `Command::SUCCESS`,
`Command::FAILURE` or `Command::INVALID`. Register the command in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Console\CommandListInterface">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="vendor_example_hello" xsi:type="object">Vendor\Example\Console\Command\HelloCommand</item>
            </argument>
        </arguments>
    </type>
</config>
```

```bash
bin/magento cache:clean config
bin/magento vendor:example:hello Alice
```

```text
Hello, Alice!
```

Until you clean the `config` cache, `bin/magento` doesn't know the new command.

[CLI commands](/docs/{{version}}/cli-commands) covers dependencies, options and proxies.

## Distribute it with Composer

### Tag versions

Composer reads versions from Git tags. Follow semantic versioning, so that projects can update safely:

- Patch release (`1.3.1`): bug fixes only.
- Minor release (`1.4.0`): new features; existing behavior keeps working.
- Major release (`2.0.0`): changes that can break code or setups that depend on your extension, for example a changed
  `@api` interface, a renamed configuration path or a removed event.

```bash
git tag 1.4.0
git push origin 1.4.0
```

### Install from a Git repository

In the shop project, add the repository once and require a version range:

```bash
composer config repositories.vendor-example vcs git@github.com:vendor/module-example.git
composer require vendor/module-example:^1.4
bin/magento module:enable Vendor_Example
bin/magento setup:upgrade
```

`^1.4` allows every `1.x` release from `1.4.0` on, so `composer update vendor/module-example` installs fixes and
features but never `2.0.0`. `~1.4.0` allows only patch releases of `1.4`.

Run these commands in development. For a shop in production mode, commit `composer.json`, `composer.lock` and
`app/etc/config.php`, and let the build run `setup:di:compile` and `setup:static-content:deploy`, as described in
[Module development](/docs/{{version}}/module-development#content-in-production-mode).

### Use a private Composer repository

With more than a few packages, serve them from one Composer repository instead of listing every Git repository, for
example with Satis or Private Packagist. Mage-OS itself is installed the same way, from `https://repo.mage-os.org/`.
Add the repository and its credentials once per project:

```bash
composer config repositories.vendor composer https://composer.example.com/
composer config http-basic.composer.example.com USERNAME TOKEN
```

The second command stores the credentials in `auth.json` in the project root. Don't commit that file.

### Publish a public package on Packagist

[Packagist.org](https://packagist.org) is Composer's default repository, so a package published there installs without
a `repositories` entry: `composer require vendor/module-example:^1.4`. Prepare the repository before you submit it:

- Set `license` to the [SPDX identifier](https://spdx.org/licenses/) of the licence you chose, such as `OSL-3.0` or
  `MIT`, and add the licence text to the repository, for example as `LICENSE.txt`. The Mage-OS packages declare
  `["OSL-3.0", "AFL-3.0"]`.
- Leave out the `version` field. Packagist reads the versions from your Git tags, as described in
  [Tag versions](#content-tag-versions).
- Keep files that a shop doesn't need, such as tests, out of the download with `export-ignore` lines in
  `.gitattributes`. `git archive`, which GitHub uses for its download archives, and `composer archive` leave those
  paths out.

`.gitattributes`:

```text
/Test export-ignore
/.gitattributes export-ignore
```

Check the package in its repository. `--strict` turns warnings into errors: a missing `license`, a `license` that isn't
an SPDX identifier, and a `version` field. `composer archive` packs the files the way a download contains them:

```bash
composer validate --strict
composer archive --format=zip --dir=/tmp/archive
unzip -Z1 /tmp/archive/*.zip
```

```text
./composer.json is valid
Creating the archive into "/tmp/archive".
Created: /tmp/archive/vendor-module-example-5dd4e064699121df06f70acbe922262a99229a17-2420aa.zip
LICENSE.txt
composer.json
etc/module.xml
registration.php
```

`Test/` and `.gitattributes` aren't in the archive. Then push the repository to a public Git host such as GitHub, and
submit its URL on Packagist. Packagist's own guide covers the account, the submission and the hook that picks up new
tags: [How to submit packages](https://packagist.org/about#how-to-submit-packages) and
[How to update packages](https://packagist.org/about#how-to-update-packages).

### Before you tag a release

Before you tag the module, use
[GitHub Actions](/docs/{{version}}/check-an-extension-with-github-actions)
to compile it and run its tests on each release you support.

- `composer validate` reports no errors.
- The [coding standard](/docs/{{version}}/coding-standards) and [static tests](/docs/{{version}}/static-testing)
  pass.
- [Unit tests](/docs/{{version}}/unit-testing) and [integration tests](/docs/{{version}}/integration-testing) pass.
- `bin/magento setup:upgrade` and `bin/magento setup:di:compile` run without errors on a project with the supported
  Mage-OS version.

## Remove an extension

What stays behind depends on the order of the steps. Back up the database first, then disable the module before you
remove its code:

```bash
bin/magento module:disable Vendor_Example
bin/magento setup:upgrade
composer remove vendor/module-example
bin/magento setup:upgrade
```

- `module:disable` sets the module to `0` in `app/etc/config.php`, so its code no longer runs.
- The first `setup:upgrade` drops the tables and columns that the module declared in `db_schema.xml` and listed in
  `db_schema_whitelist.json`, with their data, as the warning on [db_schema.xml](/docs/{{version}}/db_schema_xml)
  describes. If you run `composer remove` first, the whitelist is gone with the code, and the tables stay.
- `composer remove` deletes the package from `vendor/`. `bin/magento module:status Vendor_Example` then answers
  "Module does not exist", and the second `setup:upgrade` removes the module from `app/etc/config.php`.
- A path repository stays in `composer.json` until you remove it with
  `composer config --unset repositories.vendor-example`.

For a module in `app/code/`, delete its directory instead of running `composer remove`.

The database keeps the rows the module wrote outside its own tables. Delete them yourself, or let the module do it as
described below:

| What | Where | What happens if it stays |
|------|-------|--------------------------|
| The applied data and schema patches | `patch_list`, one row per patch class | When the module is installed again, its patches don't run again. In the test, the module's table came back empty. |
| Configuration values | `core_config_data`, under the module's paths | Nothing, until the module is installed again and finds its old values. |
| Data that patches wrote to core tables, such as product attributes | For attributes, `eav_attribute` | See [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches#content-remove-an-attribute). |

### Remove an extension with module:uninstall

`bin/magento module:uninstall` removes a module that was installed with Composer in one command. It turns on
maintenance mode, runs `composer remove`, and removes the module from `app/etc/config.php` and from the `setup_module`
table. With `-n` it doesn't ask before it removes anything.

```bash
bin/magento module:uninstall --remove-data Vendor_Example
```

```text
Enabling maintenance mode
You are removing data without a database backup.
Removing data of Vendor_Example
Removing Vendor_Example from module registry in database
Removing Vendor_Example from module list in deployment configuration
Removing code from Magento codebase:
Disabling maintenance mode
```

`--remove-data` calls `revert()` of every data patch of the module that implements `PatchRevertableInterface` and
deletes its `patch_list` row, and runs the module's `Setup/Uninstall.php`. It doesn't drop the tables from
`db_schema.xml` and doesn't delete configuration values: write that into the uninstall class.

`Setup/Uninstall.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Example\Setup;

use Magento\Framework\Setup\ModuleContextInterface;
use Magento\Framework\Setup\SchemaSetupInterface;
use Magento\Framework\Setup\UninstallInterface;

class Uninstall implements UninstallInterface
{
    public function uninstall(SchemaSetupInterface $setup, ModuleContextInterface $context): void
    {
        $connection = $setup->getConnection();
        $connection->dropTable($setup->getTable('vendor_example_note'));
        $connection->delete($setup->getTable('core_config_data'), ['path LIKE ?' => 'vendor_example/%']);
    }
}
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `module:uninstall --remove-data` runs `Setup/Uninstall.php` only for a module with a
> `setup_version` in `etc/module.xml`, because it looks for uninstall classes through the `setup_module` table
> ([mageos-magento2#523](https://github.com/mage-os/mageos-magento2/issues/523)). Without `setup_version`, it skips
> the class without a message, and "Removing data of Vendor_Example" is missing from the output. Set
> `setup_version="1.0.0"` on the `<module>` element if you ship an uninstall class.

A module in `app/code/` is removed with `module:uninstall --non-composer`, which only reverts the revertable data
patches; see [CLI commands](/docs/{{version}}/cli-commands).

## Related pages

- [Best practices for extension development](/docs/{{version}}/best-practices-for-extension-development)
- [Module development](/docs/{{version}}/module-development)
- [Plugins](/docs/{{version}}/plugins)
- [di.xml](/docs/{{version}}/di_xml)
- [Migrate a Magento Open Source project to Mage-OS](/docs/{{version}}/migrate-magento-open-source-to-mage-os)
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
