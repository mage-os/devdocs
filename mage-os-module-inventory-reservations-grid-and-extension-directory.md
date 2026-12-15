---
description: Two Mage-OS Admin modules, a grid with cleanup for stock reservations and an Extension Directory browser, with settings, ACL and tested extension examples.
keywords: Mage-OS, MageOS_InventoryReservationsGrid, MageOS_ExtensionDirectory, inventory reservations, MSI, extension directory, PackageMaven, Admin
---

# MageOS_InventoryReservationsGrid and MageOS_ExtensionDirectory

[TOC]

Two small Admin modules share this page. Neither has CLI commands, cron jobs or database tables of its own, and neither
has a storefront part, so Luma and Hyvä are not a factor. [Core features](/docs/{{version}}/core-features) lists the
other modules Mage-OS adds.

| Module | Package | Version in 4.0.0 to 4.2.0 | What it adds |
|--------|---------|----------------------------|--------------|
| `MageOS_InventoryReservationsGrid` | `mage-os/module-inventory-reservations-grid` | 1.0.5 | An Admin grid of the rows in `inventory_reservation`, a button that removes balanced reservations, and an optional mass delete |
| `MageOS_ExtensionDirectory` | `mage-os/module-extension-directory` | 1.1.0 | A page in the Admin that browses the Mage-OS Extension Directory, with the shop's installed modules and Magento version taken into account, and a dashboard tip |

Both are enabled after installation. `bin/magento module:status` lists them under the enabled modules.

## MageOS_InventoryReservationsGrid

### What it does

Magento's inventory (MSI) records every stock movement of an order as a row in `inventory_reservation`: a negative
quantity when the order is placed, and a positive quantity of the same size when it ships or is cancelled. Rows that
add up to zero are balanced, and a Magento cron job removes them. For example, a customer orders two units of
one SKU. You ship one and cancel the other.

```text diagram=stock-balance
                       Change   Balance
Order two units           −2       −2
Ship one unit             +1       −1
Cancel the other          +1        0  → eligible for cleanup
```

This module adds a grid for that table and two actions.

- **Clean Reservations** calls Magento's own `CleanupReservationsInterface`, the same cleanup as the core cron job
  `inventory_cleanup_reservations` (daily at midnight). It removes balanced reservations only.
- **Delete** (mass action) removes the selected rows even if they are not balanced. This can leave the salable quantity
  wrong, so it is off by default.

The grid is at **Stores > Inventory > Reservations** (route `catalog_inventory/reservation/index`, title
"Reservations"). Its columns are Reservation ID, Stock, SKU, Quantity and Metadata (the JSON of the movement, with
`event_type`, `object_type`, `object_id`). It has a keyword search and filters on every column.

### Configuration

| Admin field | Path | Default | Scope |
|-------------|------|---------|-------|
| Reservation > Allow Delete Mass Action | `cataloginventory/reservation/allow_delete` | `0` | default |

It is under **Stores > Configuration > Catalog > Inventory > Reservation**. Without the setting turned on, the mass
action does not appear: with a row selected, the grid showed no "Actions" menu. The setting only says "allowed". A user
also needs the ACL resource `MageOS_InventoryReservationsGrid::delete`.

```bash
bin/magento config:set cataloginventory/reservation/allow_delete 1
bin/magento cache:flush
```

To keep the mass action off for everyone, lock the value in `app/etc/env.php`. This ran on the test store and wrote the
value as a plain string, which also overrides a value saved in the Admin:

```bash
bin/magento config:set --lock-env cataloginventory/reservation/allow_delete 0
```

### ACL

The resources are nested, and a role needs the parents of a resource to use it:

```text
MageOS_InventoryReservationsGrid::reservation     Reservations (under Catalog > Inventory)
  MageOS_InventoryReservationsGrid::view          open the grid
    MageOS_InventoryReservationsGrid::clean       the Clean Reservations button
      MageOS_InventoryReservationsGrid::delete    the mass delete action
```

### Tested behaviour

On the test store four reservations were created (`product_dynamic_1` -3, `product_dynamic_2` -2 and +2,
`product_dynamic_3` -1; the balancing +2 was inserted with SQL, because the Mage-OS plugin
`ClampCompensationReservationsPlugin` dropped it when it was appended through `AppendReservationsInterface` without a
source code).

- **Clean Reservations** asks "Are you sure you want to do this?", then removes the balanced pair (`product_dynamic_2`
  -2 and +2). The two unbalanced rows stayed. The page shows no success message.
- With `allow_delete` set to `1`, selecting a row shows the Actions menu with "Delete". It asks "Are you sure to delete
  selected Reservations? (1 record)" and then shows "A total of 1 record(s) have been deleted."
- The grid and the actions work on the M137 Admin theme.

### How to extend it

`Api\ReservationDeletionValidatorInterface` (`execute(): bool`) decides whether deletion is allowed. The default
implementation returns true only when `cataloginventory/reservation/allow_delete` is on and the user has the
`delete` resource. Both the mass delete controller and the grid component use it, so a plugin on it controls both. The
interface isn't marked `@api`, but it is the only extension point the module defines. The module dispatches no events.

Example: a plugin that blocks deletion when a flag is set. This ran in a throwaway module `Docs_ReservationDemo`.

`etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Docs_ReservationDemo">
        <sequence>
            <module name="MageOS_InventoryReservationsGrid"/>
        </sequence>
    </module>
</config>
```

`etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\InventoryReservationsGrid\Api\ReservationDeletionValidatorInterface">
        <plugin name="docs_reservation_demo_freeze" type="Docs\ReservationDemo\Plugin\FreezeDeletion"/>
    </type>
</config>
```

`Plugin/FreezeDeletion.php`:

```php
<?php

declare(strict_types=1);

namespace Docs\ReservationDemo\Plugin;

use MageOS\InventoryReservationsGrid\Api\ReservationDeletionValidatorInterface;
use Magento\Framework\App\Config\ScopeConfigInterface;

class FreezeDeletion
{
    private const PATH_FREEZE = 'docs/reservations/freeze';

    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function afterExecute(ReservationDeletionValidatorInterface $subject, bool $result): bool
    {
        return $result && !$this->scopeConfig->isSetFlag(self::PATH_FREEZE);
    }
}
```

After `module:enable Docs_ReservationDemo`, `setup:upgrade`, deleting `generated/code` and `generated/metadata`
(compiled plugins, see [bundled interceptor module](/docs/{{version}}/mage-os-bundled-third-party-modules)) and
`vendor/bin/n98-magerun2 config:store:set docs/reservations/freeze 1`, the grid showed no Actions menu with a row
selected, and a direct POST to `catalog_inventory/reservation/massDelete` deleted nothing. With the flag back at `0`
the menu returned. The XML files validate against the framework schemas and the PHP file passes `php -l`.

The cleanup itself can be replaced with a preference for
`Magento\InventoryReservationsApi\Model\CleanupReservationsInterface`. It is a core SPI marked `@api`, and the Clean
button and the core cron job both call it.

Other pieces: layout handle `catalog_inventory_reservation_index`, UI component `catalog_inventory_reservation_listing`
with the data source `catalog_inventory_reservation_listing_data_source`, and the grid collection
`MageOS\InventoryReservationsGrid\Model\ResourceModel\Reservation\Collection`.

### How to turn it off or remove it

- **Keep the grid, remove the risk:** leave `allow_delete` at `0` (or lock it, see above).
- **Disable the module:** `bin/magento module:disable MageOS_InventoryReservationsGrid` and `setup:upgrade`. The grid
  route answered 404 afterwards. The module owns no tables, so nothing is dropped: `inventory_reservation` kept its rows
  and the `allow_delete` value stayed in `core_config_data`. The core cleanup cron job is unaffected.

### Known problems

- **Mass delete removes whatever you select.** The action deletes the selected rows, balanced or not. That is intended:
  the Clean button removes only compensated reservations, and **Allow Delete Mass Action** exists so that an admin can
  also delete uncompensated ones. An unbalanced row was deleted in the test. Use it with care.
- Deleting a reservation doesn't re-index stock. After a mass delete the Admin showed the message "One or more
  indexers are invalid", which was not caused by the module. Check the salable quantity afterwards.
- The Clean button shows no message when it finishes or when nothing was removed.

## MageOS_ExtensionDirectory

### What it does

It shows the [Mage-OS Extension Directory](https://directory.mage-os.org) inside the Admin: a searchable list of about
1,100 open-source Magento modules with category filters and quality, compatibility and popularity badges. The list is a
bundled JavaScript interface, and the data is a JSON feed from `directory.mage-os.org` (built from PackageMaven test
results, Packagist and GitHub). The module adds the shop's side: it reads the installed packages from `composer.lock`
(never by running a command) and the Magento version, which drive "Installed" and "Update available" filters and "Tested
with Mage-OS" badges.

It never installs anything. You shortlist modules, and the page builds a list for whoever maintains the store. In
developer mode the list is a `composer require` command. This ran on the test store:

```text
composer require elgentos/regenerate-catalog-urls:^0.4.10
```

With **Show Install Commands** set to `never`, the same shortlist became a list of module names with links, without any
command.

The page is at **System > Extensions > Extension Directory** (route `mageos_directory/directory/index`, title "Mage-OS
Extension Directory"). The dashboard also shows a panel "Discover Mage-OS extensions" with a "Browse the directory" link
to administrators with full access. "Hide this tip" posts to `mageos_directory/cta/dismiss`, sets the setting to `0` and
shows "The directory tip is hidden." The test store showed the panel until it was hidden.

### Configuration

All three settings are in the core section **Stores > Configuration > Advanced > Admin** (section `admin`, default scope
only), with the permission of that section.

| Admin field | Path | Default | Values |
|-------------|------|---------|--------|
| Dashboard > Show Extension Directory Tip | `admin/dashboard/mageos_extension_directory_tip` | `1` | Yes, No |
| Extension Directory > Mode | `admin/mageos_extension_directory/mode` | `direct` | `direct`, `proxy` |
| Extension Directory > Show Install Commands | `admin/mageos_extension_directory/install_commands` | `developer` | `developer`, `always`, `never` |

```bash
bin/magento config:set admin/mageos_extension_directory/mode proxy
bin/magento config:set admin/mageos_extension_directory/install_commands never
bin/magento cache:flush
```

**Direct** means that the browser of the administrator requests `https://directory.mage-os.org/api/v1/feed.json`. This
was the only external request when the page opened on the test store. **Proxy** means that the store fetches the feed,
keeps it in the Magento cache for one hour and serves it from `mageos_directory/feed/index`. The browser then requested
nothing outside the store, so Proxy is the choice for networks or privacy rules that block the directory host. In Proxy
mode the response had status 200, `Content-Type: application/json`, `Cache-Control: max-age=0, no-store, private` and an
`X-MageOS-Directory-Data-As-Of` header with the time of the fetch. When a refresh fails, the cached copy is served with
`X-MageOS-Directory-Stale: 1`. On 4.2.0 the proxy controller returned the
same cached body and HTTP 200 after a simulated upstream outage. With
no usable cache entry, the same request returned 503.

The module also whitelists `directory.mage-os.org` in the Content Security Policy for `connect-src` and `frame-src`
(`etc/csp_whitelist.xml`). The frame is for the detail view of a module, which opens the directory site in a modal.

### Admin menu, ACL and routes

| What | Value |
|------|-------|
| Menu | System > Extensions > Extension Directory |
| ACL for the page and the feed | `MageOS_ExtensionDirectory::directory` ("Mage-OS Extension Directory") |
| ACL for hiding the tip | `Magento_Config::config_admin` |
| Routes | `mageos_directory/directory/index`, `mageos_directory/feed/index` (GET, Proxy mode), `mageos_directory/cta/dismiss` (POST) |
| Layout handles | `mageos_directory_directory_index`, `adminhtml_dashboard_index` (the tip) |

Roles other than the full-access role need the `MageOS_ExtensionDirectory::directory` resource to see the page. The
dashboard tip appears only for a user who is allowed everything (`Magento_Backend::all`).

A dashboard-only role received HTTP 403 for both the page and the proxy
feed on 4.2.0. With access, searching for `Varnish` showed an update from
the installed Elgentos 2.0.7 to 2.2.0 in the directory snapshot. Clicking
a module title opened its directory page in the modal. Even in Proxy
mode, opening a detail page requires access to the directory host.

### How to extend it

The module has no events, no interface marked `@api` and no web API. The classes you can reach with DI are
`MageOS\ExtensionDirectory\Model\Config` (settings and the directory host), `Model\Feed\FeedProvider` (fetches and
caches the feed) and `Model\ComposerLock\InstalledPackages` (the installed map). The directory host is a constant
(`Config::BASE_URL`) returned by `Config::getBaseUrl()`, and both the feed fetch and the page use that method. A plugin
on it points the module at a mirror of the feed. This ran in a throwaway module `Docs_DirectoryDemo` with Mode set to
`proxy`.

`etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Docs_DirectoryDemo">
        <sequence>
            <module name="MageOS_ExtensionDirectory"/>
        </sequence>
    </module>
</config>
```

`etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\ExtensionDirectory\Model\Config">
        <plugin name="docs_directory_demo_mirror" type="Docs\DirectoryDemo\Plugin\MirrorBaseUrl"/>
    </type>
</config>
```

`Plugin/MirrorBaseUrl.php`:

```php
<?php

declare(strict_types=1);

namespace Docs\DirectoryDemo\Plugin;

use MageOS\ExtensionDirectory\Model\Config;

class MirrorBaseUrl
{
    private const MIRROR = 'https://example.test/directory-mirror';

    public function afterGetBaseUrl(Config $subject, string $result): string
    {
        return self::MIRROR;
    }
}
```

The mirror served `/api/v1/manifest.json` and `/api/v1/feed.json`, copied from the real host (the test used a copy of
the store's own host in place of `example.test` and a marker in the `generatedAt` field of the feed). After a
`cache:flush`, `mageos_directory/feed/index` returned the mirror's feed, with `"generatedAt": "mirror-test"`. The feed
must have `"schemaVersion": 1`, otherwise the module treats the fetch as failed. For Direct mode, the mirror host also
needs `connect-src` and `frame-src` entries in your own `etc/csp_whitelist.xml`. That was not tested. The XML files
validate against the framework schemas and the PHP file passes `php -l`.

### How to turn it off or remove it

- **Hide the tip:** "Hide this tip" on the dashboard, or `config:set admin/dashboard/mageos_extension_directory_tip 0`.
- **Stop browsers contacting the directory host:** set Mode to `proxy`, or disable the module.
- **Disable the module:** `bin/magento module:disable MageOS_ExtensionDirectory` and `setup:upgrade`. Nothing depends on
  it, and the module has no tables. Afterwards the route answered 404 and the dashboard tip was gone. The three settings
  stayed in `core_config_data` and apply again after `module:enable`.

### Known problems

- The module's own text says that outside developer mode the Admin shows no Composer commands. That is the default
  (`developer`). Setting `always` shows the command in production too.

