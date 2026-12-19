---
description: Dispatch your own events and observe core events in Mage-OS with events.xml and ObserverInterface. Read event data, disable observers, avoid pitfalls.
keywords: Mage-OS, events, observers, events.xml, ObserverInterface, event manager, dispatch, model events, disable observer
---

# Events and observers

[TOC]

Code dispatches an event by name through `Magento\Framework\Event\ManagerInterface::dispatch()`. Every observer
registered for that name in an `events.xml` file then runs, one after the other, in the same request. Use an
observer to react to something that happened, such as a placed order or a new customer account, without
touching the code that dispatches the event. To change the arguments or the return value of a method, use a
[plugin](/docs/{{version}}/plugins) instead.

## Observe a core event

The storefront registration controller `Magento\Customer\Controller\Account\CreatePost` dispatches
`customer_register_success` right after it created the account:

```php
$this->_eventManager->dispatch(
    'customer_register_success',
    ['account_controller' => $this, 'customer' => $customer]
);
```

The keys of the array (`account_controller`, `customer`) are the data an observer can read. The following
example logs every new storefront account.

### Register the observer

The event is only dispatched on the storefront, so register the observer in `etc/frontend/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="customer_register_success">
        <observer name="vendor_module_log_registration" instance="Vendor\Module\Observer\LogRegistration"/>
    </event>
</config>
```

Where you put the file decides where the observer runs:

| File | Observer runs in |
|------|------------------|
| `etc/events.xml` | Every area |
| `etc/frontend/events.xml` | Storefront |
| `etc/adminhtml/events.xml` | Admin |
| `etc/webapi_rest/events.xml`, `etc/webapi_soap/events.xml`, `etc/graphql/events.xml`, `etc/crontab/events.xml` | REST, SOAP, GraphQL, cron |

Give the observer a name that starts with your module name; a second observer with the same name for the same
event replaces the first one. An observer has only the attributes `name`, `instance`, `disabled` and `shared`.
There is no attribute for the execution order (`sortOrder` or `sequence`) and no `method` attribute, so don't
write observers that depend on each other. The [events.xml reference](/docs/{{version}}/events_xml) describes
every attribute.

The configuration is cached. Run `bin/magento cache:flush` after you change an `events.xml` file.

### Write the observer

An observer implements `Magento\Framework\Event\ObserverInterface`. Mage-OS always calls its `execute()`
method. `Observer/LogRegistration.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Customer\Api\Data\CustomerInterface;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Psr\Log\LoggerInterface;

class LogRegistration implements ObserverInterface
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(Observer $observer): void
    {
        /** @var CustomerInterface $customer */
        $customer = $observer->getEvent()->getData('customer');

        $this->logger->info(sprintf(
            'New storefront customer account %d in website %d',
            (int) $customer->getId(),
            (int) $customer->getWebsiteId()
        ));
    }
}
```

After a registration on the storefront, `var/log/system.log` has a line such as
`main.INFO: New storefront customer account 5 in website 1 [] []`.

### Read event data

The event manager passes each key of the dispatched array to the observer:

- `$observer->getEvent()->getData('customer')` returns the value of the key `customer`.
  `$observer->getData('customer')` returns the same value.
- `$observer->getEvent()->getName()` returns the event name, for example when one observer handles several
  events.

Objects are passed by reference, so an observer can change them. Scalar values and arrays are copies. To let observers
change a value, wrap it in a `Magento\Framework\DataObject` and read it back after the dispatch, as the sales emails do
with their `transportObject`:

```php
$transport = new \Magento\Framework\DataObject(['label' => $label]);
$this->eventManager->dispatch('vendor_module_item_label', ['item' => $item, 'transport' => $transport]);
$label = (string) $transport->getData('label');
```

## Dispatch your own event

Inject `Magento\Framework\Event\ManagerInterface` and pass the data as an associative array:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Event\ManagerInterface;
use Vendor\Module\Api\Data\ItemInterface;

class ItemImportService
{
    public function __construct(
        private readonly ManagerInterface $eventManager
    ) {
    }

    public function import(ItemInterface $item): void
    {
        // ... save the item ...

        $this->eventManager->dispatch('vendor_module_item_import_after', ['item' => $item]);
    }
}
```

Other modules observe `vendor_module_item_import_after` and read the item with
`$observer->getEvent()->getData('item')`.

- Start the event name with your module name. Use lowercase letters, digits and underscores only:
  `dispatch()` lowercases the name, and `events.xml` accepts only `[a-zA-Z0-9_]`.
- Don't use `event` as a data key. The observer already holds the event object under that key, and your
  value would replace it.
- Document the event name and its data keys for the developers who observe it.

## Find the right event

There is no complete list of events, because many names are built at runtime. Search the code instead:

```bash
grep -rn -- "->dispatch(" vendor/mage-os/module-checkout/ vendor/mage-os/module-quote/
```

To see which observers an installation has registered for an event, use n98-magerun2, which Mage-OS installs. Name the
area: without it, the command asks for one, and in a script it stops with an error:

```bash
vendor/bin/n98-magerun2 dev:module:observer:list customer_register_success frontend
```

[List the observers of an event](/docs/{{version}}/events_xml#content-list-the-observers-of-an-event) shows its output
and what it leaves out.

Besides the explicit `dispatch()` calls, three groups of events exist for every request or model.

**Model events.** Every model that extends `Magento\Framework\Model\AbstractModel` dispatches events around
`load`, `save` and `delete` that are named after its `$_eventPrefix` property. These events pass the model
under its `$_eventObject` name and under `data_object`:

| Event | When |
|-------|------|
| `<prefix>_load_before`, `<prefix>_load_after` | Around loading the model |
| `<prefix>_save_before`, `<prefix>_save_after` | Around saving, inside the database transaction |
| `<prefix>_save_commit_after` | After the transaction is committed |
| `<prefix>_delete_before`, `<prefix>_delete_after`, `<prefix>_delete_commit_after` | Around deleting |

For example, `Magento\Sales\Model\Order` has the prefix `sales_order` and the object name `order`, so
`sales_order_save_after` passes the order under `order`. `Magento\Catalog\Model\Product` uses
`catalog_product` and `product`. The generic `model_save_after` and its siblings fire for every model and pass
it under `object`; avoid them, because they run on every save.

**Controller events.** `Magento\Framework\App\FrontController` dispatches `controller_action_predispatch`,
`controller_action_predispatch_<route>` and `controller_action_predispatch_<full action name>` before a
controller runs, and the matching `controller_action_postdispatch_*` events afterwards. The full action name
is route, controller and action joined by underscores, for example
`controller_action_predispatch_checkout_cart_add`. The data keys are `controller_action` and `request`.

**Frequently used events in Mage-OS 4.2.0:**

| Event | Dispatched by | Data keys |
|-------|---------------|-----------|
| `customer_register_success` | `Magento\Customer\Controller\Account\CreatePost` (storefront registration form only) | `account_controller`, `customer` |
| `customer_save_after_data_object` | `Magento\Customer\Model\ResourceModel\CustomerRepository::save()` (every customer save, any area) | `customer_data_object`, `orig_customer_data_object`, `delegate_data` |
| `sales_order_place_after` | `Magento\Sales\Model\Order::place()` | `order` |
| `checkout_submit_all_after` | `Magento\Quote\Model\QuoteManagement::placeOrder()` | `order`, `quote` |
| `catalog_controller_product_view` | `Magento\Catalog\Helper\Product\View` (product page) | `product` |
| `checkout_cart_product_add_after` | `Magento\Checkout\Model\Cart::addProduct()` (storefront add to cart) | `quote_item`, `product` |
| `sales_order_invoice_pay` | `Magento\Sales\Model\Order\Invoice::pay()` | `invoice` |
| `sales_order_shipment_save_after` | Model event of `Magento\Sales\Model\Order\Shipment` | `shipment`, `data_object` |
| `catalog_product_save_after` | Model event of `Magento\Catalog\Model\Product` | `product`, `data_object` |
| `layout_generate_blocks_after` | `Magento\Framework\View\Layout\Builder` (every page with a layout) | `full_action_name`, `layout` |

## Disable or replace a core observer

Repeat the event and the observer name in the same area file as the original. `Magento_Customer` registers
the observer `customer_visitor` for `controller_action_predispatch` in `etc/frontend/events.xml`, so your
module's `etc/frontend/events.xml` switches it off like this:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="controller_action_predispatch">
        <observer name="customer_visitor" disabled="true"/>
    </event>
</config>
```

To replace the observer instead, keep the name and set your own `instance`. Either way, add the original module
(here `Magento_Customer`) to `<sequence>` in your `etc/module.xml`, so your file is merged after it. Check what
an observer does before you switch it off; this one tracks storefront visitors.

## Handle repeated saves

An order can be saved several times in one request and again when it is invoiced or shipped. On Mage-OS 4.1.0,
changing the customer note on one order and saving it twice through `OrderRepositoryInterface` fired
`sales_order_save_after` twice and `sales_order_save_commit_after` twice. Moving to the commit event avoids
acting on a rollback. It doesn't make a save event fire only once.

For a checkout notification, consider
[the checkout events](/docs/{{version}}/add-a-server-side-analytics-provider#content-observe-events-that-fire-after-the-commit).
For an export that must run once per order, record a work item with a unique key on the order ID and export type.
A second insert for the same key should leave the existing work item in place. Retry failed work with the same
identifier at the receiving service. A flag on the observer can't protect against another PHP process.

## Test an observer

For `LogRegistration`, create a customer stub with an ID and a website ID. Wrap it in the same event object
the event manager supplies. This is the body of a PHPUnit test method.

```php
$customer = $this->createStub(\Magento\Customer\Api\Data\CustomerInterface::class);
$customer->method('getId')->willReturn(5);
$customer->method('getWebsiteId')->willReturn(1);
$logger = $this->createMock(\Psr\Log\LoggerInterface::class);
$logger->expects(self::once())->method('info')->with('New storefront customer account 5 in website 1');

$event = new \Magento\Framework\Event(['customer' => $customer]);
$observer = new \Magento\Framework\Event\Observer(['event' => $event]);
(new \Vendor\Module\Observer\LogRegistration($logger))->execute($observer);
```

This tests the PHP class. To cover `etc/frontend/events.xml`, run an integration test in the `frontend` area,
trigger the registration and check its effect. See the
[observer and queue test](/docs/{{version}}/integration-testing#content-test-cron-jobs-and-queue-consumers)
for an example that exercises both the event and the registration.

## Pitfalls

- **Never dispatch a core event yourself.** Core already dispatches `customer_register_success` once per
  registration. Dispatching it again from your own code runs every observer twice, including those of
  `Magento_Persistent` and `MageOS_PasskeyAuth`. Dispatch an event with your own name instead.
- **Keep observers fast.** Observers run synchronously, inside the request and, for `<prefix>_save_after`,
  inside the database transaction. A slow call to an external system delays the checkout or the save. Publish
  a message with `Magento\Framework\MessageQueue\PublisherInterface::publish()` instead and do the work in a
  queue consumer: the topic goes into `etc/communication.xml`, the queue setup into `etc/queue_publisher.xml`,
  `etc/queue_topology.xml` and `etc/queue_consumer.xml`. Consumers run through the `consumers_runner` cron job
  or `bin/magento queue:consumers:start <consumer>`. If the work needs the saved data, observe
  `<prefix>_save_commit_after`, so the consumer never sees a rolled-back save.
  [Message queues](/docs/{{version}}/message-queues) builds such a publisher and consumer step by step.
- **Observers are shared instances.** Mage-OS creates one instance of an observer class and reuses it for every
  dispatch in the process, unless the observer has `shared="false"`. Don't keep state in its properties.
- **Exceptions reach the caller.** The event manager doesn't catch them. An exception in an observer of
  `sales_order_place_after`, for example from an email template that doesn't exist, aborts the order. Catch and
  log errors that shouldn't stop the process.
- **The customer has no `getName()`.** In `customer_register_success`, `customer` is a
  `Magento\Customer\Api\Data\CustomerInterface`. It has `getFirstname()`, `getLastname()` and `getEmail()`, but
  calling `getName()` is a fatal error. Inject `Magento\Customer\Api\CustomerNameGenerationInterface` and call
  `getCustomerName($customer)` for the full name.
- **Pick the right event.** `customer_register_success` only fires for the storefront form. Accounts created
  in the Admin, through REST or through GraphQL don't dispatch it; observe `customer_save_after_data_object`
  to catch those too.

## Related pages

- [events.xml](/docs/{{version}}/events_xml)
- [Plugins](/docs/{{version}}/plugins)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [Logging](/docs/{{version}}/logging)
- [Add a server-side analytics provider](/docs/{{version}}/add-a-server-side-analytics-provider): which order events
  fire after the database commit
