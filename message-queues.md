---
description: Publish and consume messages in Mage-OS, switch between the database, RabbitMQ and STOMP, handle failed messages and follow asynchronous bulk API requests.
keywords: Mage-OS, message queue, PublisherInterface, consumer, queue:consumers:start, communication.xml, queue_consumer.xml, RabbitMQ, AMQP, STOMP, ActiveMQ Artemis, MysqlMq, queue_message_status, consumers_runner, bulk API, bulk_uuid, magento_operation, async.operations.all
---

# Message queues

[TOC]

A message queue moves work out of the current request: code publishes a message, and a consumer, a separate
`bin/magento` process, handles it later. Mage-OS uses queues for mass attribute updates, image resizing, coupon usage,
inventory reservations and the asynchronous web API. This page builds one module, `Vendor_Notify`, from the publisher
to the consumer: after a product save it queues a notification, and a consumer passes it on to an external system.
Every element of the four queue files is described in [Message queue XML](/docs/{{version}}/message_queue_xml).

Everything on this page was run on Mage-OS 4.0.0 in developer mode with RabbitMQ 4.2, with the database connection,
and with ActiveMQ Artemis 2.44.0 for STOMP. Mage-OS 4.1.0 doesn't change the message queue, asynchronous operations or
web API code. Mage-OS 4.2.0 fixes two bugs of the consumer and the queue locks, described in
[When a handler fails](#content-when-a-handler-fails) and in the known issues.

```text
app/code/Vendor/Notify/
├── Api/
│   ├── Data/
│   │   └── NotificationInterface.php
│   └── NotifierInterface.php
├── Model/
│   ├── Notification.php
│   └── Notifier.php
├── Observer/
│   └── PublishProductSaved.php
├── etc/
│   ├── communication.xml
│   ├── di.xml
│   ├── events.xml
│   ├── module.xml
│   ├── queue_consumer.xml
│   ├── queue_publisher.xml
│   ├── queue_topology.xml
│   └── webapi.xml
└── registration.php
```

`registration.php` and `etc/module.xml` are the usual ones, see
[Module development](/docs/{{version}}/module-development).

## How a message travels

```text diagram=message-route
Publish vendor_notify.notification    communication.xml + queue_publisher.xml
    ↓
Exchange magento → queue vendor_notify.notification    queue_topology.xml
    ↓
Consumer → NotifierInterface::send()    queue_consumer.xml
```

| Step | Declared in | In the example |
|------|-------------|----------------|
| Code publishes a message to a topic | `communication.xml` (topic and data type), `queue_publisher.xml` (connection) | `vendor_notify.notification` |
| The exchange copies it into the queues bound to the topic | `queue_topology.xml` | exchange `magento`, queue `vendor_notify.notification` |
| A consumer reads the queue and calls a handler for each message | `queue_consumer.xml` | `Vendor\Notify\Api\NotifierInterface::send` |

The connection decides where the exchange and the queue live: in the Mage-OS database (`db`), in RabbitMQ (`amqp`) or
in a STOMP broker (`stomp`). The module's files are the same for all three.

## Declare the topic and its message type

`etc/communication.xml` names the topic and the type of its messages:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Communication/etc/communication.xsd">
    <topic name="vendor_notify.notification" request="Vendor\Notify\Api\Data\NotificationInterface"/>
</config>
```

`request` is a scalar type such as `string` or `int`, or a data interface. The message is stored as JSON. A data
interface keeps several values in one message and lets the encoder check them: this topic's messages look like
`{"sku":"product_dynamic_1","text":"Product saved"}`, a `string` topic's like `"product_dynamic_1"`. Publishing a value
of another type fails with `Data in topic "vendor_notify.notification" must be of type
"Vendor\Notify\Api\Data\NotificationInterface". "string" given.`, and an undeclared topic with
`Topic "vendor_notify.unknown" is not configured.`

The data interface has a getter and a setter for each value. The encoder builds the JSON from the getters and the
consumer rebuilds the object through the setters:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notify\Api\Data;

interface NotificationInterface
{
    /**
     * @return string
     */
    public function getSku(): string;

    /**
     * @param string $sku
     * @return void
     */
    public function setSku(string $sku): void;

    /**
     * @return string
     */
    public function getText(): string;

    /**
     * @param string $text
     * @return void
     */
    public function setText(string $text): void;
}
```

```php
<?php

declare(strict_types=1);

namespace Vendor\Notify\Model;

use Vendor\Notify\Api\Data\NotificationInterface;

class Notification implements NotificationInterface
{
    private string $sku = '';
    private string $text = '';

    public function getSku(): string
    {
        return $this->sku;
    }

    public function setSku(string $sku): void
    {
        $this->sku = $sku;
    }

    public function getText(): string
    {
        return $this->text;
    }

    public function setText(string $text): void
    {
        $this->text = $text;
    }
}
```

Keep the PHPDoc blocks on these interfaces. The encoder and the web API read the types from the `@return` and `@param`
tags, not from the declared types, and a getter without `@return` fails with `Method's return type must be specified
using @return annotation`.

`etc/di.xml` maps the interfaces to their classes. The second preference is for the handler, shown below:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Notify\Api\Data\NotificationInterface" type="Vendor\Notify\Model\Notification"/>
    <preference for="Vendor\Notify\Api\NotifierInterface" type="Vendor\Notify\Model\Notifier"/>
</config>
```

## Publish a message

Inject `Magento\Framework\MessageQueue\PublisherInterface` and call `publish()` with the topic and the message. It
works the same in a service, a controller or an observer. This observer queues a notification for every saved
product:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notify\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Magento\Framework\MessageQueue\PublisherInterface;
use Vendor\Notify\Api\Data\NotificationInterfaceFactory;

class PublishProductSaved implements ObserverInterface
{
    public function __construct(
        private readonly PublisherInterface $publisher,
        private readonly NotificationInterfaceFactory $notificationFactory
    ) {
    }

    public function execute(Observer $observer): void
    {
        $notification = $this->notificationFactory->create();
        $notification->setSku((string) $observer->getEvent()->getProduct()->getSku());
        $notification->setText('Product saved');

        $this->publisher->publish('vendor_notify.notification', $notification);
    }
}
```

`etc/events.xml` registers it for `catalog_product_save_commit_after`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="catalog_product_save_commit_after">
        <observer name="vendor_notify_publish" instance="Vendor\Notify\Observer\PublishProductSaved"/>
    </event>
</config>
```

`catalog_product_save_after` runs inside the database transaction of the save. A message published there can reach a
RabbitMQ consumer before the transaction is committed, or for a save that is rolled back. The `_save_commit_after`
events run after the commit. See [Events and observers](/docs/{{version}}/events).

`etc/queue_publisher.xml` declares that the topic is published. Without a `connection` element, it goes to the
exchange `magento` of the default connection:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/publisher.xsd">
    <publisher topic="vendor_notify.notification"/>
</config>
```

A topic that is in `communication.xml` but not in `queue_publisher.xml` can't be published:
`publish()` throws `Publisher 'vendor_notify.notification' is not declared.`

## Route the topic to a queue

`etc/queue_topology.xml` binds the topic to a queue. The queue gets the topic's name, as in the core modules:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/topology.xsd">
    <exchange name="magento">
        <binding id="vendorNotifyNotification" topic="vendor_notify.notification"
                 destination="vendor_notify.notification"/>
    </exchange>
</config>
```

A message whose topic has no binding reaches no queue. RabbitMQ drops it without an error. The database connection
writes it to `queue_message` without a status row, and no consumer ever reads it.

## Handle the messages in a consumer

The handler is a public method that takes the message type from `communication.xml`. Here it's the module's service,
so the web API below can call the same method:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notify\Api;

interface NotifierInterface
{
    /**
     * Send a notification to the external system.
     *
     * @param \Vendor\Notify\Api\Data\NotificationInterface $notification
     * @return void
     */
    public function send(\Vendor\Notify\Api\Data\NotificationInterface $notification): void;
}
```

```php
<?php

declare(strict_types=1);

namespace Vendor\Notify\Model;

use Psr\Log\LoggerInterface;
use Vendor\Notify\Api\Data\NotificationInterface;
use Vendor\Notify\Api\NotifierInterface;

class Notifier implements NotifierInterface
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function send(NotificationInterface $notification): void
    {
        // Call the external system here.
        $this->logger->info(sprintf('Vendor_Notify: %s: %s', $notification->getSku(), $notification->getText()));
    }
}
```

`etc/queue_consumer.xml` declares the consumer of the queue and its handler:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/consumer.xsd">
    <consumer name="vendor_notify.notification" queue="vendor_notify.notification"
              handler="Vendor\Notify\Api\NotifierInterface::send"/>
</config>
```

Enable the module and create the queue:

```bash
bin/magento module:enable Vendor_Notify
bin/magento setup:upgrade
bin/magento queue:consumers:list
```

`queue:consumers:list` now lists `vendor_notify.notification` among the core consumers. After a product save in the
Admin or through `PUT /V1/products/<sku>`, the message waits in the queue until the consumer runs:

```bash
bin/magento queue:consumers:start vendor_notify.notification --max-messages=1
```

`var/log/system.log` shows the handled message:

```text
[2026-12-09T14:36:34.218890+00:00] main.INFO: Vendor_Notify: product_dynamic_1: Product saved [] []
```

### Load current data in a handler

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a consumer keeps the products, categories and stock items it loaded for earlier messages,
> so a handler can work with outdated data ([magento2#37870](https://github.com/magento/magento2/issues/37870)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/489) is unreleased.

One consumer process handles many messages, and `ProductRepository`, `CategoryRepository` and `StockRegistryStorage`
cache what they load until the process ends. On the test store, a product was renamed between two messages, and the
handler got the old name for the second one. The category name and the quantity were outdated as well.

Until the fix is released, clear these caches at the start of the handler. Inject the repositories your handler uses
and, for stock items, `Magento\CatalogInventory\Model\StockRegistryStorage`. For products and stock items:

```php
use Magento\Framework\ObjectManager\ResetAfterRequestInterface;

foreach ([$this->productRepository, $this->stockRegistryStorage] as $service) {
    if ($service instanceof ResetAfterRequestInterface) {
        $service->_resetState();
    }
}
```

For a single product, `$this->productRepository->get($sku, false, null, true)` is enough: the last argument skips the
cache.

With the fix, the consumer resets these three after every message, also when the handler fails. It also resets the
handler itself if it implements `ResetAfterRequestInterface`, so clear your own caches in `_resetState()`. To have
another shared service reset, add it to the `services` argument of `Magento\Framework\MessageQueue\MessageStateResetter`
in `etc/di.xml`. Never add a service that holds a connection, such as the database adapter: the consumer still needs it.

### Options of queue:consumers:start

| Option | Effect |
|--------|--------|
| (none) | Handles messages until the process is stopped, also when the queue is empty. |
| `--max-messages=<n>` | Exits after `n` messages. With `queue` > `consumers_wait_for_messages` set to `0` in `env.php`, it also exits as soon as the queue is empty (about one second on RabbitMQ). |
| `--area-code=<area>` | Area the consumer runs in, `global` by default. With `--area-code=adminhtml`, observers from `etc/adminhtml/events.xml` ran in the handler; without it, they didn't. |
| `--single-thread` | Takes a lock on the consumer name and exits with `Consumer with the same name is running` if another process holds it. |
| `--multi-process=<n>` | Lock for process number `n`, so several processes of one consumer can run. Cron uses it for `multiple_processes`. |
| `--batch-size=<n>` | Only for consumers whose `consumerInstance` is `Magento\Framework\MessageQueue\BatchConsumer`, which also needs a merger in `di.xml`. No core consumer uses it. |
| `--pid-file-path=<file>` | Deprecated, works like `--single-thread`. |

Consumers keep the configuration and code they started with. `bin/magento queue:consumers:restart` tells them to
stop; `setup:upgrade` and saving configuration in the Admin do the same. A consumer started with `--max-messages`
exits when it receives its next message and puts that message back into the queue.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a consumer started without `--max-messages` ignores the signal and keeps running the old
> code ([mageos-magento2#503](https://github.com/mage-os/mageos-magento2/issues/503)). Restart such a process yourself
> after every deployment, for example through your process manager.

## Connections: database, RabbitMQ and STOMP

| Connection | Broker | Module | Set up with |
|------------|--------|--------|-------------|
| `db` | Tables in the Mage-OS database | `Magento_MysqlMq` | Always available |
| `amqp` | RabbitMQ | `Magento_Amqp` | `--amqp-host`, `--amqp-port`, `--amqp-user`, `--amqp-password`, `--amqp-virtualhost` |
| `stomp` | ActiveMQ Artemis | `Magento_Stomp` | `--stomp-host`, `--stomp-port`, `--stomp-user`, `--stomp-password`, `--stomp-ssl`, `--stomp-ssl-options` |

Files without a `connection` attribute use the default connection: `queue` > `default_connection` in `env.php` if it
is set, otherwise `stomp` if `queue` > `stomp` is configured, otherwise `amqp` if `queue` > `amqp` is configured,
otherwise `db`. Leave the attribute out, as the core modules do, so that your module runs with and without a broker.

To move all queues to another connection, set the default and clean the `config` cache, which holds the merged queue
configuration. `setup:config:set` doesn't clean it: until then, new messages still went to RabbitMQ.

```bash
bin/magento setup:config:set --queue-default-connection=db
bin/magento cache:clean config
bin/magento queue:consumers:restart
```

Messages that wait in the old broker stay there; let the consumers empty the queues before you switch. Run
`bin/magento setup:upgrade` after switching to `amqp` or `stomp`: it creates the exchanges and queues of the new
default connection.

To keep one module on one connection whatever the default is, name the connection in all three files. The publisher,
the exchange and the consumer must use the same one, or the consumer never sees the messages:

```xml
<publisher topic="vendor_notify.notification">
    <connection name="db"/>
</publisher>
```

```xml
<exchange name="magento" connection="db">
    <binding id="vendorNotifyNotification" topic="vendor_notify.notification"
             destination="vendor_notify.notification"/>
</exchange>
```

```xml
<consumer name="vendor_notify.notification" queue="vendor_notify.notification" connection="db"
          handler="Vendor\Notify\Api\NotifierInterface::send"/>
```

### The database connection

`Magento_MysqlMq` keeps the queues in the table `queue`, the messages in `queue_message`, and one row per message and
queue in `queue_message_status`. Consumers poll the tables for new messages. The `status` column:

| Status | Meaning |
|--------|---------|
| `2` | New, waiting for the consumer |
| `3` | In progress |
| `4` | Complete |
| `5` | Retry required |
| `6` | Error: the handler threw an exception |
| `7` | To be deleted |

> **Note**
> In Mage-OS 4.0.0 to 4.2.0, each read sorts all waiting messages of the queue, so consumers get slower as the backlog
> grows. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/773) is unreleased. It adds an index to
> `queue_message_status`, which `setup:upgrade` creates. On a test store with 100,000 waiting messages, reading one
> message took 0.2 ms instead of 58 ms.

The messages per queue and status:

```sql
SELECT q.name, s.status, COUNT(*) AS messages
FROM queue_message_status s
JOIN queue q ON q.id = s.queue_id
GROUP BY q.name, s.status;
```

The cron job `mysqlmq_clean_messages` (06:30 and 15:30) deletes complete, failed and unread new messages after
10,080 minutes (7 days), and sets messages that are in progress for longer than 1,440 minutes back to retry. Change
the times under **Stores > Configuration > Advanced > System > MySQL Message Queue Cleanup** (`system/mysqlmq/*`,
in minutes, `0` turns the cleanup off for that status).

### RabbitMQ

[Deploying to production](/docs/{{version}}/production-deployment#content-message-queues-rabbitmq) shows how to connect
RabbitMQ. `setup:upgrade` then creates the exchange `magento` (type `topic`, durable), the durable queue, and a
binding with the topic as routing key. With `rabbitmqctl` on the RabbitMQ server:

```bash
rabbitmqctl list_bindings source_name destination_name routing_key | grep vendor_notify
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
```

```text
	vendor_notify.notification	vendor_notify.notification
magento	vendor_notify.notification	vendor_notify.notification
```

The first binding, with an empty source, is RabbitMQ's default exchange, which binds every queue by its name.
`messages_ready` counts the waiting messages, `messages_unacknowledged` the ones a consumer is working on, and
`consumers` the connected consumer processes. With the management plugin enabled, the RabbitMQ web UI (port 15672)
shows the same per queue.

### STOMP and ActiveMQ Artemis

`Magento_Stomp` and the library `mage-os/framework-stomp`, both installed with Mage-OS, connect to a broker that speaks
STOMP, such as Apache ActiveMQ Artemis. Connect the broker on its STOMP port:

```bash
bin/magento setup:config:set --stomp-host=artemis.example.com --stomp-port=61613 \
    --stomp-user=artemis --stomp-password=<artemis-password>
bin/magento setup:upgrade
```

The command writes `queue` > `stomp` to `env.php`. With `queue` > `amqp` configured as well, STOMP becomes the default
connection: on the test store, the next message of the example went to Artemis. Set
`--queue-default-connection=amqp` to keep RabbitMQ as the default, and use `connection="stomp"` for the queues that
belong on Artemis. `setup:upgrade` creates each queue in Artemis by sending it a message `queue-created` that has
already expired, so Artemis's `ExpiryQueue` gets one such message per queue. Pinned to `stomp`, the example module
published, handled and rejected messages like on the two other connections.

## When a handler fails

If the handler throws an exception, or from Mage-OS 4.2.0 a PHP error such as a `TypeError`, the consumer logs it in
`var/log/system.log`, rejects the message and goes on with the next one:

```text
[2026-12-09T14:37:25.629028+00:00] main.CRITICAL: Message has been rejected: External system unavailable [] []
```

A rejected message isn't retried on any connection. The database connection sets its status to `6`. RabbitMQ removes
it from the queue; the queues that `setup:upgrade` creates have no dead-letter exchange. Artemis 2.44 removed it too,
without moving it to its `DLQ`. Catch the errors you can recover from in the handler, and publish the message again
if it must be retried.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the consumer catches only `\Exception`
> ([mageos-magento2#502](https://github.com/mage-os/mageos-magento2/issues/502)). A PHP error in the handler, such as a
> `TypeError`, ends the consumer process. On RabbitMQ, the message goes back into the queue, but the next consumer
> acknowledges it without calling the handler, because the message's row in `queue_lock` is still there; the message
> is lost without a log entry. On the database connection, it stays in status `3` until `mysqlmq_clean_messages` retries
> it a day later. On these releases, convert errors into exceptions in your handler, for example with
> `catch (\Error $e)` and `throw new \RuntimeException($e->getMessage(), 0, $e)`. Mage-OS 4.2.0 catches every
> `\Throwable`.

To find messages that wait or failed:

- **Database:** run the query above. Many rows in status `2` mean that no consumer runs; rows in `6` are failed
  messages.
- **RabbitMQ:** `rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers`. Messages in a queue
  with `0` consumers wait for cron or a process manager.
- **Consumers:** `ps aux | grep queue:consumers:start` shows the running consumer processes.

## Cron and consumers

Without anything else set up, cron runs the consumers. The job `consumers_runner` of the cron group `consumers` runs
every minute. For each consumer, it:

1. Skips the consumer if `cron_consumers_runner` > `consumers` in `env.php` lists other consumers, or if the
   consumer's connection isn't configured.
2. Checks for a message before starting the consumer. Set
   `onlySpawnWhenMessageAvailable="0"` in `queue_consumer.xml` to skip this
   check. In Mage-OS 4.1.0 and 4.2.0, `"false"` still enables it. If you omit the
   attribute, cron uses `queue` > `only_spawn_when_message_available` in
   `env.php` (default `true`).
   `Magento\MessageQueue\Model\CheckIsAvailableMessagesInQueue` counts messages
   in the database, fetches and requeues one on RabbitMQ or reads one on STOMP.
3. Checks the lock for the consumer, or a separate lock per process with
   `multiple_processes`. Cron skips a process whose lock is held.
4. Starts the consumer in the background:

```text
/usr/bin/php /var/www/html/bin/magento queue:consumers:start vendor_notify.notification --single-thread --max-messages=10000
```

On the test store, one run of the `consumers` group started two consumers out of 26: the two whose queues had
messages. By default cron passes `--max-messages=10000`. A consumer's
`maxMessages` in `queue_consumer.xml` overrides a positive
`cron_consumers_runner` > `max_messages` in `env.php`. If you set `max_messages`
to `0`, cron omits `--max-messages` even for a consumer with its own limit. The
standard consumer then runs until stopped. Cron never passes `--area-code`. A
handler that needs an area must emulate it with
`Magento\Framework\App\State::emulateAreaCode()`.

`cron_run`, `max_messages`, `consumers` and `multiple_processes` in `cron_consumers_runner` change this behaviour, see
[Keep message queue consumers running](/docs/{{version}}/performance-best-practices#content-keep-message-queue-consumers-running).
On busy stores or on several servers, run the consumers under a process manager such as systemd or Supervisor
instead, as described in
[Run queue consumers on a worker node](/docs/{{version}}/scalability-options-and-recommendations#content-run-queue-consumers-on-a-worker-node).
[Message queues: RabbitMQ](/docs/{{version}}/production-deployment#content-message-queues-rabbitmq) has a systemd unit
for them.

## Make a web API route asynchronous

`Magento_WebapiAsync` gives every `POST`, `PUT` and `DELETE` route of a [webapi.xml](/docs/{{version}}/webapi_xml) an
asynchronous variant. The module needs no queue files for it. `etc/webapi.xml` of `Vendor_Notify` exposes the
handler as a REST route:

```xml
<?xml version="1.0"?>
<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Webapi:etc/webapi.xsd">
    <route url="/V1/vendor-notify/notifications" method="POST">
        <service class="Vendor\Notify\Api\NotifierInterface" method="send"/>
        <resources>
            <resource ref="Magento_Catalog::products"/>
        </resources>
    </route>
</routes>
```

The same request then works in three ways, here with an Admin token:

```bash
curl -X POST "https://shop.example.com/rest/all/V1/vendor-notify/notifications" \
     -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
     -d '{"notification":{"sku":"product_dynamic_1","text":"Restocked"}}'
curl -X POST "https://shop.example.com/rest/all/async/V1/vendor-notify/notifications" \
     -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
     -d '{"notification":{"sku":"product_dynamic_2","text":"Restocked"}}'
curl -X POST "https://shop.example.com/rest/all/async/bulk/V1/vendor-notify/notifications" \
     -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
     -d '[{"notification":{"sku":"product_dynamic_3","text":"Restocked"}},
          {"notification":{"sku":"FAIL","text":"Restocked"}}]'
```

- The synchronous route called the handler at once and returned `[]` with HTTP 200.
- The asynchronous and the bulk route returned HTTP 202 and queued the work. The bulk route answered:

```json
{
  "bulk_uuid": "b5864935-a5ca-4575-ad70-7a6d4fade47c",
  "request_items": [
    {
      "id": 0,
      "data_hash": "f38b37207c23d38c520bbfeabbcb37c8cce6a6c2055a38fde428379476a59480",
      "status": "accepted"
    },
    {
      "id": 1,
      "data_hash": "feb0a11af363f58bfdedce8d9a88c1aaa5c8a0f217bd1bff0af56b72c2512d99",
      "status": "accepted"
    }
  ],
  "errors": false
}
```

Mage-OS validates the request before it queues it: a bulk request with one item without `notification` was rejected
as a whole with HTTP 400. Each item becomes a message for the topic
`async.vendor.notify.api.notifierinterface.send.post` (`async.`, the service interface, the method and the HTTP
method). The exchange `magento` routes all `async.#` topics
into the queue `async.operations.all`, whose consumer calls the service method with the request's arguments:

```bash
bin/magento queue:consumers:start async.operations.all
```

[webapi_async.xml](/docs/{{version}}/webapi_async_xml) adds short alias URLs for asynchronous routes and hides methods
from the asynchronous schema.
[Asynchronous and bulk requests](/docs/{{version}}/web-api-overview#content-asynchronous-and-bulk-requests)
describes the endpoints from the client's side.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, bulk routes with a path parameter, such as `PUT /rest/all/async/bulk/V1/products/bySku`,
> reject every request with HTTP 400 and `Request body must be an array`
> ([mageos-magento2#443](https://github.com/mage-os/mageos-magento2/issues/443)). Send those requests one by one to
> the asynchronous route, for example `PUT /rest/all/async/V1/products/<sku>`. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/457) is unreleased.

> **Warning**
> An asynchronous stock update resets the fields that the request leaves out
> ([magento2#42057](https://github.com/magento/magento2/issues/42057)). On Mage-OS 4.2.0, a request with only `qty` and
> `is_in_stock` changed `notify_stock_qty` from 7 to 0. Send every stock field you use, or use the synchronous route.

In Mage-OS 4.0.0 to 4.2.0, later messages for the same product in one consumer process escape this, because they start
from the cached stock item. With the [unreleased fix](#content-load-current-data-in-a-handler) for that cache, every
message resets the fields.

## Follow a bulk operation

Each asynchronous or bulk request is a bulk with one operation per item. Read its state with the `bulk_uuid`, with a
token that has the ACL resource `Magento_Logging::system_magento_logging_bulk_operations`:

```bash
curl "https://shop.example.com/rest/all/V1/bulk/b5864935-a5ca-4575-ad70-7a6d4fade47c/status" \
     -H "Authorization: Bearer $TOKEN"
```

Before the consumer ran, both operations had status `4`. Afterwards:

```json
{
  "operations_list": [
    {
      "id": 0,
      "status": 1,
      "result_message": "Service execution success Vendor\\Notify\\Model\\Notifier::send",
      "error_code": null
    },
    {
      "id": 1,
      "status": 3,
      "result_message": "External system unavailable",
      "error_code": 0
    }
  ],
  "user_type": 2,
  "bulk_id": "b5864935-a5ca-4575-ad70-7a6d4fade47c",
  "description": "Topic async.vendor.notify.api.notifierinterface.send.post",
  "start_time": "2026-12-09 14:43:53",
  "user_id": 1,
  "operation_count": 2
}
```

A test version of the handler threw an exception for the SKU `FAIL`. The routes of `Magento_AsynchronousOperations`:

| Route | Returns |
|-------|---------|
| `GET /V1/bulk/<uuid>/status` | The status, message and error code of each operation |
| `GET /V1/bulk/<uuid>/detailed-status` | The same, plus the topic and, for failed operations, the request data (`serialized_data`) |
| `GET /V1/bulk/<uuid>/operation-status/<status>` | The number of operations with that status |
| `GET /V1/bulk` | Operations that match `searchCriteria`, for example all with `status` `3` |

| Operation status | Meaning |
|------------------|---------|
| `1` | Complete |
| `2` | Failed, can be retried: a lock wait, deadlock or lost database connection |
| `3` | Failed, can't be retried: any other exception of the handler |
| `4` | Open: queued, not handled yet |
| `5` | Rejected |

The data is in the tables `magento_bulk` (one row per request, with the user and the operation count) and
`magento_operation` (one row per item, with `status`, `result_message` and `error_code`). In the Admin, **System >
Action Logs > Bulk Actions** lists the bulks of the logged-in user as **Finished Successfully** or
**Finished with Failure**, with their operations under **Details**.

> **Warning**
> On PHP 8.5 in developer mode, the details window of a bulk fails in
> Mage-OS 4.0.0 to 4.2.0 when it's rendered without a `uuid` parameter
> ([magento2#41832](https://github.com/magento/magento2/issues/41832)).
> The **View Details** link always sends one. If your own Admin code renders
> the UI component `bulk_details_form_modal`, pass the `uuid`. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/532)
> is unreleased.

To read the counts of a bulk in your own PHP code, create `Magento\AsynchronousOperations\Model\Operation\Details`
with the `bulkUuid`. It isn't part of the public API (`@api`). In Mage-OS 4.0.0 to 4.2.0, its method
`getFailedNotRetriable()` throws `Warning: Undefined array key "<uuid>"` when it's the first method you call
([magento2#42132](https://github.com/magento/magento2/issues/42132)). Read the count from `getDetails()` instead:

```php
$count = $details->getDetails($bulkUuid)['failed_not_retriable'];
```

The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/627) is unreleased.

Two cron jobs clean up. `bulk_mark_incomplete_operations_as_failed` sets operations that a consumer started more than
12 hours ago and never finished to status `2` with the message `Unknown Error`. `bulk_cleanup` deletes bulks older
than **Stores > Configuration > Advanced > System > Bulk Actions > Days Saved in Log** (`system/bulk/lifetime`,
60 days).

## Related pages

- [Message queue XML](/docs/{{version}}/message_queue_xml)
- [webapi_async.xml](/docs/{{version}}/webapi_async_xml)
- [Web API overview](/docs/{{version}}/web-api-overview)
- [Events and observers](/docs/{{version}}/events)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [Integration testing](/docs/{{version}}/integration-testing): tests for the publisher and the consumer
- [Performance best practices](/docs/{{version}}/performance-best-practices)
- [Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Add a server-side analytics provider](/docs/{{version}}/add-a-server-side-analytics-provider): a consumer that
  sends order events to an analytics service

## Frequently asked questions

### Are failed queue messages retried?

No. When the handler throws an exception, the consumer logs `Message has been rejected` in `var/log/system.log` and
drops the message: the database connection marks it with status `6`, RabbitMQ and ActiveMQ Artemis remove it. Catch
recoverable errors in the handler and publish the message again yourself.

### Why does my consumer still run the old code after a deployment?

Consumers load the code and configuration once, when they start. `bin/magento queue:consumers:restart` and
`setup:upgrade` stop only consumers started with `--max-messages`. Restart
consumers without this option on every deployment.

### Why does my message never reach the consumer?

Check that `queue_topology.xml` binds the topic to the queue of the consumer: RabbitMQ drops a message without a
binding. Then check that the publisher, the exchange and the consumer use the same connection, and run
`bin/magento cache:clean config` after a change of `queue/default_connection` in `env.php`.

### Do I need RabbitMQ to use message queues?

No. Without a broker in `env.php`, all queues use the `db` connection, and the same module works without changes.
RabbitMQ pushes messages to the consumers instead of letting them poll the database every second, and is the better
choice for busy stores and for consumers on a separate server.
