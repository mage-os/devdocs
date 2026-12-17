---
description: MageOS_RMA in Mage-OS 4.2.0 adds return requests for customers, guests and the Admin, with settings, CLI commands, events, REST and GraphQL APIs.
keywords: Mage-OS, MageOS_RMA, RMA, returns, return merchandise authorization, withdrawal, rma:list, rma:cleanup, GraphQL, REST
---

# MageOS_RMA (returns)

[TOC]

`MageOS_RMA` (package `mage-os/module-rma`, version 2.6.2 in Mage-OS 4.2.0, 2.6.1 in 4.1.0 and 2.5.1
in 4.0.0) adds return requests,
called RMAs, to the store. A customer or guest asks for a return from the order page, an administrator can create one in
the Admin, and a headless frontend can use GraphQL. Each RMA has a status, a reason, a preferred resolution, items with
a quantity and a condition, and a comment thread with file attachments. [Core features](/docs/{{version}}/core-features)
lists the other modules Mage-OS adds.

This page was written on Mage-OS 4.0.0 with version 2.5.1. Version 2.6 adds store view values for the lookup entities,
three events, a service contract for creating returns and extension points in the create forms. Those parts were read
from the 2.6.1 source, and the events were checked on a store upgraded to Mage-OS 4.1.0. Version 2.6.1 also stores
uploaded attachments under random temporary names. Files that were uploaded before the update but not yet submitted
have to be uploaded again. Version 2.6.2, in Mage-OS 4.2.0, adds the order number to the Admin RMA grid and
translates the item condition in the Admin RMA view.

Version 2.7.0 was released after Mage-OS 4.2.0 and adds a
[cleanup for temporary uploads](/docs/{{version}}/mage-os-module-rma#content-cron-jobs). It doesn't change the
database tables. The Mage-OS 4.2.0 product package requires exactly 2.6.2, so
`composer require mage-os/module-rma:2.7.0` fails. To install 2.7.0 on a 4.2.0 store, use an inline alias:

```bash
composer require --no-update "mage-os/module-rma:2.7.0 as 2.6.2"
composer update mage-os/module-rma mage-os/product-community-edition
bin/magento cache:flush
```

Composer then reports `Upgrading mage-os/module-rma (2.6.2 => 2.7.0)`. Remove the alias from `composer.json` before you
update to a Mage-OS release that requires 2.7.0 or later.

## What the module does and whether it is active

- After installation the module is enabled (`bin/magento module:status MageOS_RMA` prints `Module is enabled`), its
  tables exist and the default statuses, reasons, resolution types and item conditions are in the database.
- The feature itself is off: `rma/general/enabled` is `0`. While it is off, the storefront shows no "Withdraw from
  purchase" button. The Admin menu, the CLI commands and the REST API stay available.
- On the storefront, the feature must be on for the order's website, the order
  status must be allowed (default `complete`) and at least one item must have
  returnable quantity. The
  [REST API can bypass these checks](https://github.com/mage-os/module-rma/issues/71).
  Virtual and downloadable products and the child items of configurable and
  bundle products are excluded. Cancelled quantities and quantities already
  requested in other RMAs reduce the quantity available.
- The return period starts at shipment. Unshipped units have no deadline, but a
  refund before shipment reduces their available quantity. For example, if one
  of two units shipped and the other was refunded before shipment, only the
  shipped unit can still qualify. This holds even with
  `rma/general/return_period` set to `0` (no time limit). With a positive limit,
  shipped units expire after that many days. Expired items appear greyed out
  with the text "Return period expired on ...".

```text diagram=return-period
One order line, two units       Day 7       Day 31      Day 31
Return period                 30 days      30 days     No limit
Shipped on day 0              Eligible     Expired     Eligible
Refunded before shipment      Excluded     Excluded    Excluded
Units available to return         1            0           1
```

Default data after `setup:upgrade`:

| Table | Codes |
|-------|-------|
| `rma_status` | `new_request`, `need_details`, `approved`, `rejected`, `shipped_by_customer`, `received_by_admin`, `canceled_by_customer`, `resolved` |
| `rma_reason` | `wrong_product_description`, `wrong_product_delivered`, `wrong_product_ordered`, `did_not_meet_expectations`, `no_longer_needed`, `defective`, `damaged_during_shipping`, `late_delivery` |
| `rma_resolution_type` | `repair`, `return`, `exchange` |
| `rma_item_condition` | `damaged`, `opened`, `unopened` |

The seven statuses other than `need_details` are protected: the Admin doesn't let you delete them. You can add your own
statuses, reasons, resolution types and conditions, and give each one a label per store view. Since 2.6.0 you can
also turn each one on or off and change its sort order per store view, in the section **Store View Specific Status and
Sort Order** of its edit form. The customer and guest forms use the values of the current store view. The Admin always
uses the defaults.

## Configuration

All settings are under **Stores > Configuration > Sales > RMA - Return Management**
(`admin/system_config/edit/section/rma`). The section is available at default, website and store scope as marked below.
The defaults come from `etc/config.xml` and were read back from a running store.

| Admin field | Path | Default | Scope |
|-------------|------|---------|-------|
| General > Enable RMA | `rma/general/enabled` | `0` | default, website |
| General > Increment ID Prefix | `rma/general/increment_id_prefix` | `RMA-` | default, website |
| General > Return Period (Days) | `rma/general/return_period` | `30` | default, website |
| Policy > Auto-Approve Returns | `rma/policy/auto_approve` | `0` | default, website |
| Policy > Allowed Order Statuses | `rma/policy/allowed_order_statuses` | `complete` | default, website |
| Email Notifications > Email Sender | `rma/email/sender_identity` | `general` | all |
| Email Notifications > New RMA Email Template (Customer) | `rma/email/customer_new_template` | `rma_email_customer_new_template` | all |
| Email Notifications > Status Change Email Template (Customer) | `rma/email/customer_status_change_template` | `rma_email_customer_status_change_template` | all |
| Email Notifications > New RMA Email Template (Admin) | `rma/email/admin_new_template` | `rma_email_admin_new_template` | all |
| Email Notifications > Admin Notification Email | `rma/email/admin_notify_email` | empty | all |
| Attachments > Allowed File Extensions | `rma/attachments/allowed_extensions` | `jpg,jpeg,png,gif,webp,mp4,mov,pdf,doc,docx` | default, website |
| Attachments > Maximum File Size (MB) | `rma/attachments/max_file_size` | `10` | default, website |
| Attachments > Maximum Files Per Upload | `rma/attachments/max_files` | `5` | default, website |

Notes:

- Without an admin notification email, no email goes to the shop: `sendAdminNewRmaEmail()` returns when the address is
  empty.
- The increment ID is the prefix plus the entity ID padded to nine digits, for example `RMA-000000001`. The prefix is
  read when the RMA is first saved.
- On the store used for this page, `bin/magento config:show rma/general/return_period` printed nothing while the value
  was only a `config.xml` default. Set a value with `config:set` first, or read it with `ScopeConfigInterface`.
- Statuses, reasons, resolution types and item conditions are managed in the Admin menu, not in the configuration.
- **Maximum Files Per Upload** applies to each return request or comment.
  If you submit three files with a limit of two, the module attaches the first
  two without reporting an error. See
  [Cron jobs](/docs/{{version}}/mage-os-module-rma#content-cron-jobs) for what
  happens to the third file.

Set the feature on from the command line:

```bash
bin/magento config:set rma/general/enabled 1
bin/magento config:set rma/general/return_period 17
bin/magento cache:flush
```

### Admin menu and ACL

The menu entry is **Sales > RMA** with five items. Each item has its own ACL resource, which you can grant per role
under **System > Permissions > User Roles**.

| Menu item | Route | ACL resource |
|-----------|-------|--------------|
| Manage RMA Requests | `rma/rma/index` | `MageOS_RMA::rma_manage` |
| RMA Statuses | `rma/status/index` | `MageOS_RMA::rma_status` |
| RMA Reasons | `rma/reason/index` | `MageOS_RMA::rma_reason` |
| RMA Resolution Types | `rma/resolutionType/index` | `MageOS_RMA::rma_resolution_type` |
| RMA Item Conditions | `rma/itemCondition/index` | `MageOS_RMA::rma_item_condition` |

`MageOS_RMA::rma` is the parent resource and `MageOS_RMA::config` protects the configuration section. The admin route
is `rma`, so the grid is at `/<admin path>/rma/rma/index`. The edit page takes the parameter `entity_id`:
`/<admin path>/rma/rma/edit/entity_id/3`. With `id` instead of `entity_id` the page opens as an empty "New RMA Request"
form.

## CLI commands, cron jobs and database tables

### CLI commands

The module registers three commands, all in the `rma` namespace. They work whether or not the feature is enabled.

| Command | What it does |
|---------|--------------|
| `bin/magento rma:list [--status=CODE] [--from=Y-m-d] [--to=Y-m-d] [--store=ID]` | Prints a table of RMAs, newest first |
| `bin/magento rma:status <increment_id>` | Prints one RMA with its items |
| `bin/magento rma:cleanup --days=N [--dry-run]` | Cancels RMAs that were not updated for N days |

`rma:status` needs the full increment ID:

```bash
bin/magento rma:status RMA-000000001
```

```text
RMA: RMA-000000001
--------------------------------------------------
Entity ID:       1
Increment ID:    RMA-000000001
Order #:         #100000001
Customer Name:   Test Customer
Customer Email:  order_1@example.com
Store ID:        1
Status:          New Request
Reason:          Damaged During Shipping
Resolution Type: Return

Items:
+------------------+-------------------+---------------+--------------+--------------+-----------+
| Product          | SKU               | Qty Requested | Qty Approved | Qty Returned | Condition |
+------------------+-------------------+---------------+--------------+--------------+-----------+
| Simple Product 1 | product_dynamic_1 | 1             | -            | -            | Opened    |
+------------------+-------------------+---------------+--------------+--------------+-----------+
```

(The `Created At` and `Updated At` rows are left out here.) `rma:cleanup` sets the status to `canceled_by_customer` for
every RMA whose `updated_at` is older than the cut-off and whose status is not `resolved`, `rejected` or
`canceled_by_customer`. `--days` is required and must be greater than 0. Run it with `--dry-run` first:

```bash
bin/magento rma:cleanup --days=5 --dry-run
```

```text
[DRY-RUN] Canceling RMA RMA-000000001 (last updated: 2026-11-20 16:53:25)
[DRY-RUN] 1 RMA(s) would be canceled.
```

Nothing runs `rma:cleanup` automatically. See the known problems for its email error.

### Cron jobs

RMA 2.6.2 in Mage-OS 4.2.0 registers no cron jobs. To cancel stale RMAs on a
schedule, call `rma:cleanup` from your own scheduler. The Admin and storefront
use browser polling to refresh comments.

Uploads go to `var/rma/tmp` before you submit a return request or comment.
On save, the module moves the files it attaches to
`var/rma/attachments/<rma_id>/`. In 2.6.2, files over the limit and uploads
from abandoned forms stay in the temporary directory.

[RMA 2.7.0](https://github.com/mage-os/module-rma/releases/tag/2.7.0), which
Mage-OS 4.2.0 doesn't include, cleans up temporary uploads on save and through
a daily cron job. It also requires `magento/module-cron`, which Mage-OS provides.

- On save, `AttachmentService::moveFromTmpAndSave()` deletes uploads beyond
  **Maximum Files Per Upload**. If your integration submits files in batches,
  pass only the current batch to each call.
- The `default` cron group runs `mageos_rma_clean_tmp_attachments` daily at
  03:17 in the default store view's time zone. It deletes temporary uploads
  last modified more than 24 hours ago. An upload can therefore remain for
  nearly two days. The job leaves saved attachments and RMA statuses alone.
  To verify a run, look up the job code in
  [`cron_schedule`](/docs/{{version}}/cron-jobs#content-check-what-ran).
- A submitted temporary name that Magento's path validator rejects, such as
  32 hexadecimal characters followed by `.htaccess`, is skipped. In 2.6.2 it
  fails the save with a `ValidatorException` after the files before it were
  already moved.

### Database tables

`setup:upgrade` creates these tables from `etc/db_schema.xml` (all verified with `SHOW TABLES LIKE 'rma%'`):

| Table | Content |
|-------|---------|
| `rma_entity` | The return: `increment_id`, `order_id`, `customer_id` (null for guests), `store_id`, customer name and email, `status_id`, `reason_id`, `resolution_type_id`, timestamps |
| `rma_item` | Returned items: `rma_id`, `order_item_id`, `qty_requested`, `qty_approved`, `qty_returned`, `condition_id` |
| `rma_comment` | Comments: `rma_id`, `author_type` (`customer` or `admin`), `author_name`, `comment`, `is_visible_to_customer` |
| `rma_attachment` | Uploaded files: `rma_id`, optional `comment_id`, `file_name`, `file_path`, `file_size`, `mime_type` |
| `rma_status`, `rma_reason`, `rma_resolution_type`, `rma_item_condition` | Lookup values: `code`, `label`, `is_active`, `sort_order` |
| `rma_status_label`, `rma_reason_label`, `rma_resolution_type_label`, `rma_item_condition_label` | Values per store view: lookup ID, `store_id`, `label`, and since 2.6.0 `is_active` and `sort_order`. All three are nullable, and `NULL` means the default |

`rma_entity` has foreign keys to `sales_order`, `customer_entity`, `store` and the lookup tables.

## How to extend it

### Events

`RMARepository::save()` dispatches these events. `rma` is the `MageOS\RMA\Api\Data\RMAInterface` object.

| Event | When | Data |
|-------|------|------|
| `rma_created_after` | A new RMA row was saved | `rma` |
| `rma_commit_after` | The customer, guest or GraphQL flow finished creating an RMA with its items and attachments | `rma` |
| `rma_status_change_after` | The status of an existing RMA changed | `rma`, `old_status_id`, `new_status_id` |
| `rma_approved_after` | New status `approved` | `rma`, `old_status_id`, `new_status_id` |
| `rma_rejected_after` | New status `rejected` | same |
| `rma_shipped_by_customer_after` | New status `shipped_by_customer` | same |
| `rma_received_after` | New status `received_by_admin` | same |
| `rma_canceled_after` | New status `canceled_by_customer` | same |
| `rma_resolved_after` | New status `resolved` | same |

Version 2.6.0 adds three events outside `RMARepository`:

| Event | Dispatched by | Data |
|-------|---------------|------|
| `rma_item_create_before` | `RmaSubmitService::saveItems()`, before each item of a submitted request is saved | `item`, `item_data`, `order` |
| `rma_item_create_after` | The same method, after the item was saved | `item`, `item_data`, `order` |
| `rma_email_send_before` | `Service\Email\Sender`, before each RMA email is sent | `rma`, `email_type`, `transport` |

Things to know, from `RMARepository`, `RmaSubmitService` and `Service\Email\Sender`:

- The generic and the specific status event fire in that order. `need_details` and `new_request` have no specific event.
- A new RMA fires only `rma_created_after`, even when auto-approve gives it the status `approved`. So
  `rma_approved_after` does not fire for auto-approved returns (read from the code, not run).
- `rma_commit_after` is dispatched only by `RmaSubmitService::createRma()`, after the database transaction was
  committed. The customer and guest forms, the GraphQL mutations and, since 2.6.0, code that uses
  `RmaManagementInterface` call it, and the module sends the new-RMA emails from it. The Admin form
  (`Controller\Adminhtml\Rma\Save`), the REST API and a direct `RMARepositoryInterface::save()` don't call it, so an RMA
  created there does not trigger those notifications.
- The module itself observes `rma_commit_after` (`MageOS\RMA\Observer\SendNewRmaEmails`) and
  `rma_status_change_after` (`SendStatusChangeEmail`).
- `$rma->getData('is_new')` is set after the save and tells you whether the RMA was just created.
- `item_data` holds the fields posted for the item, including fields the module doesn't know, such as a field another
  module adds to the form. In `rma_item_create_before` the item has no ID yet.
- `email_type` is one of the `SenderInterface::EMAIL_TYPE_*` constants: `customer_new`, `customer_status_change` or
  `admin_new`. `transport` is a `DataObject` with `template_id` and `template_vars`, and the email is sent with what the
  observers leave in it. According to the README, an exception from an observer is logged like a failed send, and the
  email isn't sent.
- On the 4.1.0 test store, a guest return created with the `createGuestReturn` mutation shown below fired
  `rma_item_create_before` (item without an ID), `rma_item_create_after` (item ID 1) and `rma_email_send_before` twice:
  with `customer_new` and `rma_email_customer_new_template`, and with `admin_new` and `rma_email_admin_new_template`.
  The admin email needs **Admin Notification Email** to be set.
- Since 2.6.0, `Service\Email\Sender::__construct()` takes `EventManagerInterface` as its last argument. A subclass that
  calls `parent::__construct()` has to pass it too.

Example 1: write a log line when an RMA is approved. This ran on Mage-OS 4.0.0 in a throwaway module `Docs_RmaDemo`.

`etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Docs_RmaDemo">
        <sequence>
            <module name="MageOS_RMA"/>
        </sequence>
    </module>
</config>
```

`etc/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="rma_approved_after">
        <observer name="docs_rma_demo_log_approved" instance="Docs\RmaDemo\Observer\LogApproved"/>
    </event>
</config>
```

`Observer/LogApproved.php`:

```php
<?php

declare(strict_types=1);

namespace Docs\RmaDemo\Observer;

use MageOS\RMA\Api\Data\RMAInterface;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Psr\Log\LoggerInterface;

class LogApproved implements ObserverInterface
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(Observer $observer): void
    {
        /** @var RMAInterface $rma */
        $rma = $observer->getData('rma');

        $this->logger->info('RMA approved', [
            'increment_id' => $rma->getIncrementId(),
            'old_status_id' => $observer->getData('old_status_id'),
            'new_status_id' => $observer->getData('new_status_id'),
        ]);
    }
}
```

After `bin/magento module:enable Docs_RmaDemo`, `setup:upgrade` and `rm -rf generated/code/* generated/metadata/*`, a
status change to `approved` (a `PUT /V1/rma/3` with `status_id` 3) wrote this line to `var/log/system.log`:

```text
main.INFO: RMA approved {"increment_id":"RMA-000000003","old_status_id":1,"new_status_id":3} []
```

### Plugins and service contracts

The interfaces in `Api/` are marked `@api` and are the stable surface: `RMARepositoryInterface`,
`StatusRepositoryInterface`, `ReasonRepositoryInterface`, `ResolutionTypeRepositoryInterface`,
`ItemConditionRepositoryInterface`, `ItemRepositoryInterface`, `CommentRepositoryInterface`,
`AttachmentRepositoryInterface`, `RmaItemManagementInterface`, `RmaCommentManagementInterface`, since 2.6.0
`RmaManagementInterface`, the data interfaces in `Api/Data/` and `Api\Email\SenderInterface`. `etc/di.xml` binds each
one to its model with a preference. Use a plugin on a repository to add rules around a save. See
[Plugins](/docs/{{version}}/plugins).

To create a return from code, use `RmaManagementInterface::createRma()`, which `etc/di.xml` binds to
`Service\RmaSubmitService`. It runs the eligibility and quantity checks, saves the RMA with its items and attachments in
one transaction and dispatches `rma_commit_after`. `RMARepositoryInterface::save()` does none of that. The interface
has no REST route.

Example 2: a plugin that logs every save. In the same module as above, `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\RMA\Api\RMARepositoryInterface">
        <plugin name="docs_rma_demo_log_save" type="Docs\RmaDemo\Plugin\LogSave"/>
    </type>
</config>
```

`Plugin/LogSave.php`:

```php
<?php

declare(strict_types=1);

namespace Docs\RmaDemo\Plugin;

use MageOS\RMA\Api\Data\RMAInterface;
use MageOS\RMA\Api\RMARepositoryInterface;
use Psr\Log\LoggerInterface;

class LogSave
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function afterSave(RMARepositoryInterface $subject, RMAInterface $result): RMAInterface
    {
        $this->logger->info('RMA saved', [
            'entity_id' => $result->getEntityId(),
            'status_id' => $result->getStatusId(),
            'is_new' => (bool)$result->getData('is_new'),
        ]);

        return $result;
    }
}
```

Log line from the same status change:

```text
main.INFO: RMA saved {"entity_id":3,"status_id":3,"is_new":false} []
```

Both XML files validate against the framework schemas and both PHP files pass `php -l`. Compiled plugins mean you must
delete `generated/code` and `generated/metadata` after changing a plugin. See
[bundled interceptor module](/docs/{{version}}/mage-os-bundled-third-party-modules).

### Layout handles

Storefront handles: `rma_customer_history`, `rma_customer_view`, `rma_customer_create`, `rma_guest_create`,
`sales_order_view` and `sales_guest_view` (the "Withdraw from purchase" button, block `rma.order.return.link`) and
`customer_account` (the account menu link). The create blocks are named `rma.customer.create` and `rma.guest.create`.
Admin handles: `rma_rma_index`, `rma_rma_edit` and the same pair for `rma_status_*`, `rma_reason_*`,
`rma_resolutiontype_*` and `rma_itemcondition_*`. The Admin grids and forms are UI components: `rma_listing`,
`rma_form` and `rma_status_listing`, `rma_reason_form` and so on. See
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates).

Since 2.6.0 the create forms render child blocks at fixed places, so another module can add fields without replacing
the templates. Add the blocks to `rma.customer.create` or `rma.guest.create` in layout XML with one of these aliases:

| Alias | Where it is rendered | Templates |
|-------|----------------------|-----------|
| `additional` | After the form fields, inside the form | Luma and Hyvä |
| `item_columns_head` | After the last header cell of the items table. Output a `<th>`. | Hyvä |
| `item_columns` | After the last cell of each item row. Output a `<td>`. It is inside the Alpine `x-for`, so `item` is in scope. | Hyvä |

On Luma, `MageOS_RMA/js/rma-create` builds the items table. After each render it triggers `rmaItemsRendered` on
`#rma-create-form`, with the items as argument, and every row has a `data-item-id` attribute. Fields named
`items[<order_item_id>][<field>]` reach the `rma_item_create_*` events in `item_data`. The extension points were read
from the 2.6.1 source and README, not run.

### Web API

All REST routes sit under `/V1/rma` and need an Admin (integration) token with the matching ACL resource. Customers
and guests use GraphQL. The routes, from `etc/webapi.xml`:

| Method and route | ACL |
|------------------|-----|
| `GET /V1/rma/:entityId`, `GET /V1/rma/increment-id/:incrementId`, `GET /V1/rma/search` | `MageOS_RMA::rma_manage` |
| `POST /V1/rma`, `PUT /V1/rma/:entityId`, `DELETE /V1/rma/:entityId` | `MageOS_RMA::rma_manage` |
| `GET` and `POST /V1/rma/:rmaId/items`, `DELETE /V1/rma/:rmaId/items/:itemId` | `MageOS_RMA::rma_manage` |
| `GET` and `POST /V1/rma/:rmaId/comments` | `MageOS_RMA::rma_manage` |
| `/V1/rma/status`, `/V1/rma/reason`, `/V1/rma/resolution-type`, `/V1/rma/item-condition` (`GET`, `POST`, `PUT`, `DELETE`, `search`) | `rma_status`, `rma_reason`, `rma_resolution_type`, `rma_item_condition` |

Create an RMA, add an item and a comment (the order must exist; `condition_id` 2 is `opened`):

```bash
TOKEN=$(curl -s -X POST https://app.shop.test/rest/V1/integration/admin/token \
  -H 'Content-Type: application/json' -d '{"username":"admin","password":"..."}' | tr -d '"')

curl -s -X POST https://app.shop.test/rest/V1/rma -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"rma":{"order_id":1,"store_id":1,"customer_email":"order_1@example.com","customer_name":"Test Customer","status_id":1,"reason_id":7,"resolution_type_id":2}}'

curl -s -X POST https://app.shop.test/rest/V1/rma/1/items -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"item":{"order_item_id":1,"qty_requested":1,"condition_id":2}}'
```

The first call returned `{"entity_id":1,"increment_id":"RMA-000000001","order_id":1,...}`. This route doesn't check
the order's eligibility. `PUT /V1/rma/:entityId` needs the required fields again, not only the status.

GraphQL (`etc/schema.graphqls`) has the queries `customerReturns`, `customerReturn`, `guestReturn` and `returnComments`
and the mutations `createCustomerReturn`, `createGuestReturn` and `addReturnComment`. The customer operations need a
customer token. The guest operations identify the order by number and email. This guest mutation and query ran on the
test store:

```graphql
mutation {
  createGuestReturn(input: {
    order_number: "100000004", email: "order_4@example.com",
    reason_id: 2, resolution_type_id: 2,
    items: [{order_item_id: 7, qty_requested: 1, condition_id: 3}]
  }) {
    return { rma_id increment_id status { code label } items { product_sku qty_requested } }
  }
}
```

```json
{"data":{"createGuestReturn":{"return":{"rma_id":4,"increment_id":"RMA-000000004","status":{"code":"new_request","label":"New Request"},"items":[{"product_sku":"product_dynamic_1","qty_requested":1}]}}}}
```

`guestReturn(order_number, email, rma_id)` returned the RMA, and `customerReturns` without a token returned "The current
customer isn't authorized."

### Create a return as a signed-in customer

Send the [customer token](/docs/{{version}}/web-api-overview#content-customer-tokens)
in the `Authorization: Bearer` header. Use the order entity ID and
order item ID from an eligible order. The guest form takes an order
number instead. Replace the lookup IDs with the values from your store.

```graphql
mutation {
  createCustomerReturn(input: {
    order_id: 82, reason_id: 2, resolution_type_id: 2,
    items: [{order_item_id: 162, qty_requested: 1, condition_id: 3}]
  }) {
    return { rma_id increment_id status { code } items { qty_requested } }
  }
}
```

On Mage-OS 4.2.0 with RMA 2.6.2 this returned `new_request` for one of
two shipped units. Use the returned `rma_id` for `customerReturn`,
`addReturnComment` and `returnComments`. The new comment appeared in
the query and in the customer's account. `customerReturns` listed one
return for the buyer and none for a second test customer.

## Luma and Hyvä support

- **Luma:** tested. On the Luma theme a guest looked up an order under **Orders and Returns**, the "Withdraw from
  purchase" button appeared once the feature was on, and the form (items, quantity, condition, reason, preferred
  resolution) created `RMA-000000003`. The button is absent when `rma/general/enabled` is `0`. The Admin grid, the
  edit page and the configuration section loaded on the M137 Admin theme.
- **Hyvä:** the module ships its own templates. The `hyva_*` layout files
  (`hyva_rma_customer_create`, `hyva_rma_customer_history`, `hyva_rma_customer_view`, `hyva_rma_guest_create`,
  `hyva_sales_order_view`, `hyva_sales_guest_view`, `hyva_customer_account`) swap the templates for Alpine.js and
  Tailwind ones under `view/frontend/templates/hyva/`. An observer on `hyva_config_generate_before` registers the module
  with Hyvä's Tailwind configuration.
- **Guest returns on Hyvä.** On Mage-OS 4.1.0 with RMA 2.6.1 and a child of `Hyva/default` 1.5.7, a guest
  opened **Withdraw from purchase** and saw both items of an eligible order. With `Hyva/default-csp` 1.5.7
  and a [strict CSP](/docs/{{version}}/hyva-getting-started#content-test-against-a-strict-csp), the same form
  showed no items. The browser blocked the inline script in `hyva/guest/rma/create.phtml` and Alpine's CSP
  build couldn't evaluate `rmaCreateForm()`. Check that the items appear before you enable returns on that theme.
- **Signed-in customer on Luma.** On 4.2.0, the buyer opened **Withdrawals
  and Returns**, viewed the return created through GraphQL and submitted
  the remaining unit through **Withdraw from purchase**. The form limited
  the quantity to one and opened the second return after submission.
- **Attachment cleanup on Luma.** We tested the code released in RMA 2.7.0
  on Mage-OS 4.2.0 with local storage, before the release.
  A signed-in customer submitted three files with a limit of two. Both saved
  files still downloaded after the cron job removed an expired upload from an
  unsent comment. A fresh upload from the same comment stayed in the temporary
  directory. On 2.7.0 itself we repeated the limit and cron checks from a
  script, without the browser.

## How to turn it off or remove it

- **Turn the feature off** for a website or the whole shop with `bin/magento config:set rma/general/enabled 0` and
  `cache:flush`. Existing RMAs stay in the database and the Admin.
- **Disable the module** with `bin/magento module:disable MageOS_RMA`. No other Mage-OS module depends on it, so the
  command succeeds. Then the `rma` commands, the menu and the routes are gone. Declared dependencies of your own
  module (`<sequence>`) did not stop the command in the test.
- **Disabling and `setup:upgrade` deleted the data.** After `module:disable MageOS_RMA` and `setup:upgrade`, all twelve
  `rma_*` tables were gone, with every RMA in them. After `module:enable MageOS_RMA` and `setup:upgrade` the tables came
  back empty, and also without the default statuses, reasons, resolution types and conditions, because Magento had
  already recorded the data patches as applied. This is how declarative schema treats a disabled module, not a special
  case of this one. To get the default lookup rows back, run
  `DELETE FROM patch_list WHERE patch_name LIKE 'MageOS%RMA%'` and `bin/magento setup:upgrade` again. Back up the
  `rma_*` tables before you disable the module if you want to keep them.

## Known problems

- **`rma:cleanup` cancels RMAs but fails to send the status email.**
  ([module-rma#69](https://github.com/mage-os/module-rma/issues/69)) The command runs without an area code, and the
  observer on `rma_status_change_after` logs
  `RMA: Failed to send status change email {"rma_id":1,"error":"Area code is not set"}` to `var/log/system.log` for
  every cancelled RMA. The status change is saved. The same change through the REST API logged no error.
- **The module's README shows `RMA-000001`.** ([module-rma#72](https://github.com/mage-os/module-rma/issues/72)) The
  real increment ID has nine digits (`RMA-000000001`), and `rma:status` needs exactly that. The README also lists `zip`
  in the default allowed extensions, which `config.xml` doesn't.
- **No new-RMA email for RMAs created in the Admin or through REST.**
  ([module-rma#70](https://github.com/mage-os/module-rma/issues/70)) Only
  `RmaSubmitService::createRma()` dispatches `rma_commit_after`, which triggers the emails. The README says the Admin
  form sends notification emails. On 4.2.0 with RMA 2.6.2, the Admin save
  action and REST each created a return and an item on a completed
  order. Both returns appeared in the grid. Neither sent a new-return
  message to the customer or the shop.
- **The REST API doesn't check eligibility.** ([module-rma#71](https://github.com/mage-os/module-rma/issues/71))
  `POST /V1/rma` accepted an RMA for an order with status `pending`, and `POST /V1/rma/:rmaId/items` accepted
  `qty_requested` 99 for a line with quantity 1.
- **Still open in 2.7.0.** The four issues above were reproduced on 2.6.1 as well, and 2.7.0 doesn't change the code or
  the README lines behind them.
- **Check the recipients.** With `rma/email/admin_notify_email` set,
  Mailpit captured new-return notifications for both the buyer and the
  configured shop address for the signed-in GraphQL and storefront
  submissions on the same store.

