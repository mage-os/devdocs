---
description: Reference for events.xml in Mage-OS. Register observers per area, the observer attributes, ObserverInterface, and disabling core observers.
keywords: Mage-OS, events.xml, observer, ObserverInterface, event dispatch, areas, disable observer, shared
---

# events.xml

[TOC]

`etc/events.xml` registers observers: classes that run when code dispatches an event with
`Magento\Framework\Event\ManagerInterface::dispatch()`. The files are read by
`Magento\Framework\Event\Config\Reader` and cached in the `config` cache, so run `bin/magento cache:flush`
after a change.

## Location and merging

| File | Observers run in |
|------|------------------|
| `<module>/etc/events.xml` | All areas. `bin/magento` commands load only this file, unless a command sets an area itself |
| `<module>/etc/frontend/events.xml` | Storefront |
| `<module>/etc/adminhtml/events.xml` | Admin |
| `<module>/etc/webapi_rest/events.xml` | REST API |
| `<module>/etc/webapi_soap/events.xml` | SOAP API |
| `<module>/etc/graphql/events.xml` | GraphQL API |
| `<module>/etc/crontab/events.xml` | Cron (`bin/magento cron:run`) |

An area file is loaded in addition to the global file when that area runs. Files are merged by event `name`
and observer `name`, so a module that repeats an existing event and observer name changes that observer. Put
such an override in the same area file as the original and make your module load after the original one
(`<sequence>` in `module.xml`).

There is no `sortOrder`. The observers of one event run in the order in which the files are merged: module load order,
the global file before the area file. Don't write observers that depend on that order.

Schema: `urn:magento:framework:Event/etc/events.xsd`.

## Example

`etc/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="sales_order_place_after">
        <observer name="vendor_module_notify_warehouse" instance="Vendor\Module\Observer\NotifyWarehouse"/>
    </event>
</config>
```

`Magento\Sales\Model\Order::place()` dispatches `sales_order_place_after` with the order under the key
`order`. To find other events and their data keys, including the events that every model and controller dispatches
(`<prefix>_save_after`, `<prefix>_save_commit_after`, `controller_action_predispatch_<full action name>`), see
[Find the right event](/docs/{{version}}/events#content-find-the-right-event). The observer:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Magento\Sales\Api\Data\OrderInterface;
use Vendor\Module\Model\WarehouseNotifier;

class NotifyWarehouse implements ObserverInterface
{
    public function __construct(
        private readonly WarehouseNotifier $warehouseNotifier
    ) {
    }

    public function execute(Observer $observer): void
    {
        /** @var OrderInterface $order */
        $order = $observer->getEvent()->getData('order');
        $this->warehouseNotifier->notify($order);
    }
}
```

Observers run synchronously, inside the request or transaction that dispatched the event. Keep them fast and
move slow work, such as calls to external systems, to a message queue or a cron job. The event manager doesn't catch
exceptions: an exception in an observer aborts the code that dispatched the event, and inside a save it rolls the
transaction back. Catch and log errors that shouldn't stop the process. For calls to external systems, observe
`<prefix>_save_commit_after`, which runs after the transaction is committed.

## Reference

### config

Root element. Contains any number of `<event>` elements. Each event name may appear only once per file.

### event

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Event name as passed to `dispatch()`. Letters, digits and underscores only; matched case-insensitively. |

Contains one or more `<observer>` elements with unique names.

### observer

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Observer name, unique within the event. Prefix it with your module name so you don't replace another module's observer by accident. |
| `instance` | yes, for a new observer | Class that implements `Magento\Framework\Event\ObserverInterface`. Leave it out only when you change an existing observer, for example to disable it. |
| `disabled` | no | `true` switches the observer off. Only the literal value `true` is recognized. |
| `shared` | no | `false` creates a new observer instance for every dispatch. Default: one shared instance. Only the literal value `false` is recognized. |

There is no `method` attribute: Mage-OS always calls `execute(Observer $observer)` of the
`ObserverInterface`. A `method` attribute fails schema validation in developer mode. An observer class that
doesn't implement the interface throws a `LogicException` in developer mode and is skipped with a log entry
in the other modes.

## List the observers of an event

The n98-magerun2 that Mage-OS installs lists the observers of an event in one area. Pass the event name and the area
(`global`, `frontend`, `adminhtml`, `crontab`, `webapi_rest`, `webapi_soap` or `graphql`):

```bash
vendor/bin/n98-magerun2 dev:module:observer:list customer_login global
vendor/bin/n98-magerun2 dev:module:observer:list customer_login frontend
```

```text
+----------------+---------------+-------------------------------------------------------+
| Event          | Observer name | Fires                                                 |
+----------------+---------------+-------------------------------------------------------+
| customer_login | FlushFormKey  | Magento\PageCache\Observer\FlushFormKey::FlushFormKey |
+----------------+---------------+-------------------------------------------------------+

+----------------+--------------------+------------------------------------------------------------------------+
| Event          | Observer name      | Fires                                                                  |
+----------------+--------------------+------------------------------------------------------------------------+
| customer_login | customer_log_login | Magento\Customer\Observer\LogLastLoginAtObserver::customer_log_login   |
| customer_login | catalog            | Magento\Catalog\Observer\Compare\BindCustomerLoginObserver::catalog    |
| customer_login | loadCustomerQuote  | Magento\Checkout\Observer\LoadCustomerQuoteObserver::loadCustomerQuote |
| customer_login | reports            | Magento\Reports\Observer\CustomerLoginObserver::reports                |
| customer_login | wishlist           | Magento\Wishlist\Observer\CustomerLogin::wishlist                      |
+----------------+--------------------+------------------------------------------------------------------------+
```

The output is from Mage-OS 4.0.0 with n98-magerun2 10.1.0; Mage-OS 4.1.0 and 4.2.0 register the same observers for this
event.
The command reads one file kind per call: `frontend` lists the observers from the `etc/frontend/events.xml` files only.
On the storefront, the `global` observers run as well, so a customer login runs all six. The observer name is the one
to repeat when you change or disable an observer. The "Fires" column appends the observer name to the class; Mage-OS
always calls `execute()`. Pass both arguments: without the area, the command asks for one, and in a script it stops
with a `TypeError`.

> **Warning**
> In n98-magerun2 10.2.0 and earlier, `dev:module:observer:list` doesn't show whether an observer is switched off with
> `disabled="true"` ([n98-magerun2#2236](https://github.com/netz98/n98-magerun2/issues/2236)). It lists the observer
> without a marker, and when the observer is declared in `etc/events.xml` and switched off in an area file such as
> `etc/frontend/events.xml`, the `global` listing still shows it and the area listing leaves it out. Check the
> `events.xml` files of the modules that load later before you rely on an entry.

## Disable a core observer

Repeat the event and the observer name with `disabled="true"`. For example, `Magento_Customer` registers the
`customer_visitor` observer for `controller_action_predispatch` in `etc/frontend/events.xml`, so the override
goes into your `etc/frontend/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="controller_action_predispatch">
        <observer name="customer_visitor" disabled="true"/>
    </event>
</config>
```

Check what the observer does before you switch it off; this one, for example, tracks storefront visitors.

## Dispatch your own event

Inject `Magento\Framework\Event\ManagerInterface` and pass the data as an array:

```php
$this->eventManager->dispatch('vendor_module_item_save_after', ['item' => $item]);
```

Observers read it with `$observer->getEvent()->getData('item')`. Prefix your event names with your module
name.

## Related pages

- [Events and observers](/docs/{{version}}/events)
- [Plugins](/docs/{{version}}/plugins)
- [di.xml](/docs/{{version}}/di_xml)
- [crontab.xml](/docs/{{version}}/crontab_xml)
