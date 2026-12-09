---
description: The bin/magento commands you need most in Mage-OS, and how to write and register your own command with Symfony Console.
keywords: Mage-OS, bin/magento, CLI, cache:clean, cache:flush, config:set, indexer, setup:upgrade, deploy:mode, module:enable, Symfony Console, CommandListInterface
---

# CLI commands

[TOC]

`bin/magento` is the command-line tool of Mage-OS, built on Symfony Console. Run it from the Mage-OS root
directory as the user that owns the files, not as root, so that generated files get the right owner.

```bash
bin/magento list              # all commands
bin/magento list indexer      # the commands of one namespace
bin/magento help config:set   # arguments and options of a command
```

## Cache

| Command | Effect |
|---------|--------|
| `bin/magento cache:status` | Lists the cache types and whether they're enabled. |
| `bin/magento cache:enable [type ...]` | Enables the given cache types, or all of them. |
| `bin/magento cache:disable [type ...]` | Disables the given cache types, or all of them. |
| `bin/magento cache:clean [type ...]` | Removes the entries of the given cache types, or of all types. Disabled types are skipped. |
| `bin/magento cache:flush [type ...]` | Empties the whole cache storage the given types use, including the entries of disabled types and of all other types in the same storage. |

Use `cache:clean` in daily work, for example `bin/magento cache:clean config layout full_page` after changing XML
configuration or layouts. `cache:flush` is the bigger hammer. On Valkey or Redis it deletes only the keys with the
cache prefix of the installation (`id_prefix` in `app/etc/env.php`), so other applications that share the database
keep their entries.

## Configuration

`config:set` writes a value to `core_config_data`, the same as saving it in **Stores > Configuration**:

```bash
bin/magento config:set general/locale/code de_DE --scope=stores --scope-code=default
bin/magento config:set web/seo/use_rewrites 1
bin/magento config:show general/locale/code --scope=stores --scope-code=default
```

- `--scope` is `default` (the default), `websites` or `stores`. With `websites` or `stores`, `--scope-code` is
  required: the website code (`base` on a new installation) or the store view code (`default`). See
  [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views) for how the
  scopes relate.
- `--lock-env` (`-e`) writes the value to `app/etc/env.php` instead, and `--lock-config` (`-c`) to
  `app/etc/config.php`. Either way the field becomes read-only in the Admin.
- `config:show` without a path prints all saved values.
- [Basic configuration](/docs/{{version}}/basic-configuration#content-which-value-wins) explains which value wins when
  a setting is in the database, `config.php`, `env.php` and an environment variable.
- `config:set` cleans the configuration cache itself. Pages that are already in the full page cache keep the old
  output until you run `bin/magento cache:clean full_page`.

## Indexers

| Command | Effect |
|---------|--------|
| `bin/magento indexer:info` | Lists the indexer IDs and titles. |
| `bin/magento indexer:status [id ...]` | Shows status, mode and backlog of the indexers. |
| `bin/magento indexer:reindex [id ...]` | Rebuilds the given indexes, or all of them. |
| `bin/magento indexer:reset [id ...]` | Marks indexes as invalid. The cron job `indexer_reindex_all_invalid` then rebuilds them. |
| `bin/magento indexer:set-mode {realtime\|schedule} [id ...]` | `realtime` is "Update on Save", `schedule` is "Update by Schedule". |
| `bin/magento indexer:show-mode [id ...]` | Shows the mode of the indexers. |
| `bin/magento indexer:set-status {valid\|invalid\|suspended} [id ...]` | Sets the status directly. `suspended` pauses the indexer, for example during a large import. |

```bash
bin/magento indexer:set-mode schedule
bin/magento indexer:reindex catalog_product_price catalogsearch_fulltext
```

In `schedule` mode the cron job `indexer_update_all_views` processes the changes, so cron must be running. See
[Indexers](/docs/{{version}}/indexers) and [Cron jobs](/docs/{{version}}/cron-jobs).

## Setup and deployment

| Command | Effect |
|---------|--------|
| `bin/magento setup:upgrade` | Updates the database schema, runs new data and schema patches and records module versions. Run it after installing, updating or enabling modules. |
| `bin/magento setup:db:status` | Tells you whether `setup:upgrade` is needed. |
| `bin/magento setup:di:compile` | Generates interceptors, factories, proxies and the compiled DI configuration in `generated/`. Required in production mode. |
| `bin/magento setup:static-content:deploy [locale ...]` | Writes the static files of all themes to `pub/static/`. Options: `-j` for parallel jobs, `--area`, `--theme`. |
| `bin/magento deploy:mode:show` | Shows the current mode. |
| `bin/magento deploy:mode:set {developer\|production\|default}` | Switches the mode. Switching to `production` also compiles and deploys static content, unless you add `--skip-compilation`. |
| `bin/magento maintenance:enable [--ip=<address>]` | Shows the maintenance page (HTTP 503) to every visitor except the given IP addresses. In developer mode, visitors get the error "Unable to proceed: the maintenance mode is enabled." with HTTP 500 instead. |
| `bin/magento maintenance:disable` | Ends maintenance mode. `maintenance:status` shows it. |

- `setup:upgrade` deletes generated code. In production mode, run `setup:di:compile` afterwards, or add
  `--keep-generated` when your deployment already compiled the code.
- `setup:static-content:deploy` refuses to run in developer and default mode, where static files are generated on
  demand, unless you add `-f`.

[Production deployment](/docs/{{version}}/production-deployment) puts these commands in the right order.

## Modules

| Command | Effect |
|---------|--------|
| `bin/magento module:status [Vendor_Module]` | Lists enabled and disabled modules, or the status of one module. |
| `bin/magento module:enable Vendor_Module [...]` | Enables modules in `app/etc/config.php`. |
| `bin/magento module:disable Vendor_Module [...]` | Disables modules. Fails if an enabled module depends on them, unless you add `--force`. |
| `bin/magento module:uninstall Vendor_Module` | Removes a module installed with Composer, and its data with `--remove-data`. For a module in `app/code/`, `--non-composer` only reverts its data patches that implement `PatchRevertableInterface`: disable the module and delete its directory yourself. |

After `module:enable` or `module:disable`, run `bin/magento setup:upgrade`. Add `-c` (`--clear-static-content`)
to delete generated static files at the same time.

## Other everyday commands

| Command | Effect |
|---------|--------|
| `bin/magento cron:install` / `cron:remove` | Adds or removes the Mage-OS entries in the crontab of the current user. |
| `bin/magento cron:run [--group=<group>]` | Runs the due cron jobs once. |
| `bin/magento admin:user:create` | Creates an Admin user. Pass `--admin-user`, `--admin-password`, `--admin-email`, `--admin-firstname` and `--admin-lastname`, or answer the prompts. |
| `bin/magento info:adminuri` | Prints the Admin path. |
| `bin/magento queue:consumers:list` / `queue:consumers:start <name>` | Lists message queue consumers, or runs one. |
| `bin/magento app:config:dump` / `app:config:import` | Exports configuration to `app/etc/config.php` and `env.php`, or imports it from there. |

## Write your own command

A command is a class that extends `Symfony\Component\Console\Command\Command` (Symfony Console 7.4 in Mage-OS
4.0). It sets its name, arguments and options in `configure()`, does its work in `execute()`, and returns an exit
code: `Command::SUCCESS` (0), `Command::FAILURE` (1) or `Command::INVALID` (2).

`Console/Command/DisableItemsCommand.php` disables the items with the given SKUs, using the repository from
[Database access and ORM](/docs/{{version}}/database-access-and-orm):

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console\Command;

use Magento\Framework\Api\SearchCriteriaBuilder;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputArgument;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Input\InputOption;
use Symfony\Component\Console\Output\OutputInterface;
use Vendor\Module\Api\ItemRepositoryInterface;

class DisableItemsCommand extends Command
{
    private const ARGUMENT_SKUS = 'skus';
    private const OPTION_DRY_RUN = 'dry-run';

    public function __construct(
        private readonly ItemRepositoryInterface $itemRepository,
        private readonly SearchCriteriaBuilder $searchCriteriaBuilder
    ) {
        parent::__construct();
    }

    protected function configure(): void
    {
        $this->setName('vendor:item:disable')
            ->setDescription('Disables items by SKU')
            ->addArgument(
                self::ARGUMENT_SKUS,
                InputArgument::REQUIRED | InputArgument::IS_ARRAY,
                'One or more SKUs'
            )
            ->addOption(
                self::OPTION_DRY_RUN,
                null,
                InputOption::VALUE_NONE,
                'Only list the items that would be disabled'
            );
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $dryRun = (bool)$input->getOption(self::OPTION_DRY_RUN);
        $searchCriteria = $this->searchCriteriaBuilder
            ->addFilter('sku', $input->getArgument(self::ARGUMENT_SKUS), 'in')
            ->create();
        $items = $this->itemRepository->getList($searchCriteria)->getItems();

        if ($items === []) {
            $output->writeln('<error>No items found.</error>');

            return Command::FAILURE;
        }

        foreach ($items as $item) {
            if (!$dryRun) {
                $item->setIsActive(false);
                $this->itemRepository->save($item);
            }
            $output->writeln(sprintf('%s %s', $dryRun ? 'Would disable' : 'Disabled', $item->getSku()));
        }

        return Command::SUCCESS;
    }
}
```

Mage-OS doesn't discover commands on its own. Register the class in the `commands` argument of
`Magento\Framework\Console\CommandListInterface` in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Console\CommandListInterface">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="vendor_item_disable" xsi:type="object">Vendor\Module\Console\Command\DisableItemsCommand</item>
            </argument>
        </arguments>
    </type>
    <type name="Vendor\Module\Console\Command\DisableItemsCommand">
        <arguments>
            <argument name="itemRepository" xsi:type="object">Vendor\Module\Api\ItemRepositoryInterface\Proxy</argument>
        </arguments>
    </type>
</config>
```

Every `bin/magento` call creates all registered commands with their constructor dependencies, even when it runs a
different command. Keep constructors and `configure()` cheap, and inject heavy services, like repositories or
anything that opens connections, as proxies: `<Class>\Proxy` is generated automatically and creates the real object
only when a method is first called.

Then clear the configuration cache (in production mode, run `bin/magento setup:di:compile`) and run the command:

```bash
bin/magento cache:clean config
bin/magento vendor:item:disable SHIRT-RED SHIRT-BLUE --dry-run
```

> **Note**
> Commands run without an application area. If code you call needs one, for example because it renders a
> template or sends an email, wrap the call in `Magento\Framework\App\State::emulateAreaCode()`, for example with
> `Magento\Framework\App\Area::AREA_ADMINHTML`.

## Related pages

- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [di.xml](/docs/{{version}}/di_xml)
- [Indexers](/docs/{{version}}/indexers)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [Production deployment](/docs/{{version}}/production-deployment)
- [Logging](/docs/{{version}}/logging)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
- [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)
