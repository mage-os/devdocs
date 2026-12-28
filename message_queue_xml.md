---
description: Reference for the Mage-OS message queue files communication.xml, queue_publisher.xml, queue_topology.xml, queue_consumer.xml and the older queue.xml.
keywords: Mage-OS, message queue, communication.xml, queue_consumer.xml, queue_topology.xml, queue_publisher.xml, queue.xml, RabbitMQ, AMQP, MySQL queue, consumer
---

# Message queue XML

[TOC]

Four files in `etc/` declare a message queue. Each one describes one step of a message's way:

| File | Declares | Schema |
|------|----------|--------|
| `communication.xml` | The topic and the data type of its messages | `urn:magento:framework:Communication/etc/communication.xsd` |
| `queue_publisher.xml` | The connection and exchange that a topic is published to | `urn:magento:framework-message-queue:etc/publisher.xsd` |
| `queue_topology.xml` | The exchange and the bindings that route a topic to queues | `urn:magento:framework-message-queue:etc/topology.xsd` |
| `queue_consumer.xml` | The consumer that reads a queue and the method that handles each message | `urn:magento:framework-message-queue:etc/consumer.xsd` |

Before these four files existed, `queue.xml` declared the same in one file. Mage-OS still reads it, see
[queue.xml](#content-queuexml).

Code publishes a message with `Magento\Framework\MessageQueue\PublisherInterface::publish()`. The message goes to an
exchange, the bindings of the exchange copy it into queues, and a consumer, started by cron or by
`bin/magento queue:consumers:start`, passes each message of its queue to a handler method.

## Location and merging

- Paths: `<module>/etc/communication.xml`, `etc/queue_publisher.xml`, `etc/queue_topology.xml`,
  `etc/queue_consumer.xml` and `etc/queue.xml`. There are no area-specific variants.
- Files merge across modules by topic `name` and handler `name` (`communication.xml`), publisher `topic` and connection
  `name` (`queue_publisher.xml`), exchange `name` and `connection`, binding `id` and argument `name`
  (`queue_topology.xml`), and consumer `name` (`queue_consumer.xml`).
- The configuration is cached in the `config` cache. After a change, run `bin/magento setup:upgrade`: it creates the
  exchanges, queues and bindings, in RabbitMQ or in the database. Restart running consumers, because they keep the
  configuration and code they started with.

## Connections

A message queue uses one of three connections:

| Connection | Broker | Configured in `app/etc/env.php` |
|------------|--------|---------------------------------|
| `amqp` | RabbitMQ | `queue` > `amqp` |
| `stomp` | Apache ActiveMQ | `queue` > `stomp` |
| `db` | Tables `queue`, `queue_message` and `queue_message_status` in the Mage-OS database | Always available |

When a file doesn't name a connection, Mage-OS uses `queue` > `default_connection` from `env.php`, otherwise `stomp` or
`amqp` if one is configured, otherwise `db`. Core files don't name a connection, so the same module runs with and
without RabbitMQ. Do the same unless your queue must use one broker. A consumer whose connection isn't configured is
skipped by cron. Setting up RabbitMQ is described in
[Deploying to production](/docs/{{version}}/production-deployment).

## Example

A module publishes the ID of an FAQ question after the question was saved, and a consumer handles it later.

`etc/communication.xml` declares the topic and its message type:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Communication/etc/communication.xsd">
    <topic name="vendor_faq.question.saved" request="int"/>
</config>
```

`etc/queue_publisher.xml` publishes the topic to the exchange `magento` of the default connection:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/publisher.xsd">
    <publisher topic="vendor_faq.question.saved"/>
</config>
```

`etc/queue_topology.xml` binds the topic to a queue of the same name:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/topology.xsd">
    <exchange name="magento">
        <binding id="vendorFaqQuestionSaved" topic="vendor_faq.question.saved"
                 destination="vendor_faq.question.saved"/>
    </exchange>
</config>
```

`etc/queue_consumer.xml` declares the consumer of the queue:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/consumer.xsd">
    <consumer name="vendor_faq.question.saved" queue="vendor_faq.question.saved" maxMessages="100"
              handler="Vendor\Module\Model\Queue\QuestionSavedConsumer::process"/>
</config>
```

The handler receives the message in the type that `communication.xml` declares:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Queue;

use Psr\Log\LoggerInterface;

class QuestionSavedConsumer
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function process(int $questionId): void
    {
        $this->logger->info(sprintf('Vendor FAQ: question %d was saved', $questionId));
    }
}
```

The code that saves a question publishes the message:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\MessageQueue\PublisherInterface;

class QuestionSavedNotifier
{
    public function __construct(
        private readonly PublisherInterface $publisher
    ) {
    }

    public function notify(int $questionId): void
    {
        $this->publisher->publish('vendor_faq.question.saved', $questionId);
    }
}
```

After `bin/magento setup:upgrade`, RabbitMQ had a queue `vendor_faq.question.saved`, bound to the exchange `magento`
with the routing key `vendor_faq.question.saved`. Three published messages waited in the queue until the consumer ran:

```bash
bin/magento queue:consumers:list
bin/magento queue:consumers:start vendor_faq.question.saved --max-messages=3
```

```text
[2026-12-09T12:36:31.512038+00:00] main.INFO: Vendor FAQ: question 7 was saved [] []
[2026-12-09T12:36:31.513761+00:00] main.CRITICAL: Message has been rejected: Question 13 failed. [] []
[2026-12-09T12:36:31.515266+00:00] main.INFO: Vendor FAQ: question 42 was saved [] []
```

A test version of the handler threw an exception for question 13. The consumer logs the exception message in
`var/log/system.log` and rejects the message: it's removed from the RabbitMQ queue and not retried. On the `db`
connection, the message gets the status `6` (error) in `queue_message_status`; handled messages get `4` (complete).
Catch the exceptions you can recover from in the handler, and publish the message again if it must be retried.

## communication.xml

The root element `config` contains `topic` elements.

### topic

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Topic name, unique. Core uses dots: `sales.rule.update.coupon.usage`. Prefix it with your vendor. |
| `request` | yes, unless `schema` is set | Data type of the message: a scalar type (`string`, `int`, `bool`, `float`), an array of one (`string[]`), or a data interface such as `Magento\AsynchronousOperations\Api\Data\OperationInterface`. |
| `response` | no | Data type of the reply. With `response`, the topic is synchronous: the publisher waits for the consumer's reply. No core topic is synchronous. |
| `is_synchronous` | no | `false` makes a topic with `response` asynchronous. A topic with only `request` is always asynchronous. |
| `schema` | no | `Vendor\Module\Api\ServiceInterface::method`: takes `request` and `response` from the method signature, instead of the two attributes. |

A `topic` can contain `handler` elements:

| Attribute (of `handler`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Handler name, unique within the topic. |
| `type` | yes | Class of the handler. |
| `method` | yes | Public method that receives the message. |
| `disabled` | no | `true` removes a handler, for example one that another module declared. |

A consumer without a `handler` attribute in `queue_consumer.xml` uses the handlers of the topic in
`communication.xml`.

## queue_publisher.xml

The root element `config` contains one or more `publisher` elements.

### publisher

| Attribute | Required | Description |
|-----------|----------|-------------|
| `topic` | yes | Topic from `communication.xml`. Unique. |
| `queue` | no | Queue that the `stomp` connection publishes to directly. Default: the topic name. The `amqp` and `db` connections ignore it. |
| `disabled` | no | `true` disables publishing of the topic. |

A `publisher` contains up to one enabled `connection` element per connection name. Without one, the topic is published
to the exchange `magento` of the default connection.

| Attribute (of `connection`) | Required | Description |
|-----------|----------|-------------|
| `name` | no | `amqp`, `stomp` or `db`. Default: the default connection. |
| `exchange` | no | Exchange to publish to. Default: `magento`. |
| `disabled` | no | `true` disables this connection. |

## queue_topology.xml

The root element `config` contains `exchange` elements.

### exchange

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Exchange name. Core modules all use `magento`. |
| `type` | no | `topic`, the only allowed value and the default. |
| `connection` | no | Connection of the exchange. Default: the default connection. |
| `durable` | no | Whether the exchange survives a broker restart. Default: `true`. |
| `autoDelete` | no | Whether the broker deletes the exchange when no queue is bound. Default: `false`. |
| `internal` | no | Whether only other exchanges can publish to it. Default: `false`. |

An `exchange` contains `binding` elements and an optional `arguments` element with exchange arguments for the broker.

### binding

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Binding ID, unique within the exchange. Files merge bindings by it. |
| `topic` | yes, after merging | Topic, or a pattern with `*` (one word) or `#` (any number of words) such as `vendor_faq.#`. Used as the routing key. |
| `destination` | yes, after merging | Name of the queue that receives the messages. `setup:upgrade` creates it. |
| `destinationType` | no | `queue`, the only allowed value and the default. |
| `disabled` | no | `true` removes the binding. |

A `binding` can contain an `arguments` element. `arguments` contains `argument` elements with a `name` and an
`xsi:type` of `string`, `number`, `boolean` or `array`; an `array` contains `item` elements of the same form.

## queue_consumer.xml

The root element `config` contains `consumer` elements.

### consumer

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Consumer name, unique. `bin/magento queue:consumers:start <name>` starts it. |
| `queue` | no | Queue to read. Default: the consumer name. |
| `handler` | no | `Vendor\Module\Class::method` that receives each message. Default: the handlers of the topic in `communication.xml`. |
| `connection` | no | Connection of the queue. Default: the default connection. |
| `consumerInstance` | no | Consumer class. Default: `Magento\Framework\MessageQueue\Consumer`. `Magento_AsynchronousOperations` uses `Magento\AsynchronousOperations\Model\MassConsumer` for bulk operations. |
| `maxMessages` | no | Overrides a positive `cron_consumers_runner` > `max_messages` in `env.php` (default 10000). Cron logs a warning if the override is higher. With `max_messages` set to `0`, cron omits the limit even if this attribute is set. For manual starts, pass `--max-messages` on the command line. |
| `maxIdleTime` | no | Seconds without a message after which the consumer exits. Only when the command includes a message limit. |
| `sleep` | no | Seconds between two checks for new messages. Default: 1. Only with a message limit, and only for the `db` and `stomp` connections: `amqp` delivers messages without polling. |
| `onlySpawnWhenMessageAvailable` | no | Use `"1"` to start only when the queue has messages or `"0"` to skip the check. The [Mage-OS 4.1.0 XML converter](https://github.com/mage-os/mageos-magento2/blob/4.1.0/lib/internal/Magento/Framework/MessageQueue/Consumer/Config/Xml/Converter.php#L77-L78) reads both `"true"` and `"false"` as true. Omit the attribute to use `queue` > `only_spawn_when_message_available` in `env.php` (default `true`). |

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a consumer on the `amqp` connection ignores `maxIdleTime` and waits for messages until it
> has handled its message limit or is stopped
> ([mageos-magento2#520](https://github.com/mage-os/mageos-magento2/issues/520)). A test consumer with
> `maxIdleTime="5"` still waited after 30 seconds; the same consumer on the `db`
> connection exited after 6 seconds. To exit when the queue is empty, use a
> positive `--max-messages` limit and set `consumers_wait_for_messages` to `0`. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/619) is unreleased.

With a message limit, `queue` > `consumers_wait_for_messages` in `env.php` controls how long a RabbitMQ consumer waits
for the next message. The default `1` waits indefinitely; with the fix on `main`, a positive `maxIdleTime` limits the
wait. With `0` the consumer exits after about one second without a message. Without `--max-messages`, the standard
consumer subscribes directly to the queue and ignores `consumers_wait_for_messages`, `maxIdleTime` and `sleep`.

`bin/magento cron:run` starts the consumers through the job `consumers_runner`. Which consumers it starts and how
many messages each one handles is set in `cron_consumers_runner` in `env.php`, see
[Settings without a command](/docs/{{version}}/basic-configuration#content-settings-without-a-command).

## queue.xml

`queue.xml` is the older format: one `broker` element per topic declares the exchange, the queue, the consumer and its
handler in one place. Its schema is marked as deprecated, but ten core modules still ship one, and Mage-OS reads it
together with the four newer files. A test module with only `communication.xml` and this `queue.xml` got a consumer
in `queue:consumers:list`, a queue in RabbitMQ, and handled a published message:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework-message-queue:etc/queue.xsd">
    <broker topic="vendor_faq.question.saved" exchange="magento" type="amqp">
        <queue name="vendor_faq.question.saved" consumer="vendor_faq.question.saved"
               handler="Vendor\Module\Model\Queue\QuestionSavedConsumer::process"/>
    </broker>
</config>
```

Use the four newer files for new code.

### broker

| Attribute | Required | Description |
|-----------|----------|-------------|
| `topic` | yes | Topic from `communication.xml`. Unique. |
| `exchange` | no | Exchange to publish to. |
| `type` | no | Connection name, such as `amqp` or `db`. |

### queue

Child of `broker`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Queue name, unique. |
| `consumer` | yes | Consumer name. |
| `handler` | no | `Vendor\Module\Class::method` that receives each message. |
| `consumerInstance` | no | Consumer class. |
| `maxMessages` | no | Number of messages after which the consumer exits. |

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with RabbitMQ 4.2 and with the `db` connection.
Mage-OS 4.1.0 doesn't change the message queue framework. Mage-OS 4.2.0 changes only how a consumer handles a PHP
error in a handler and which locks the lock cleanup deletes, not how the XML files are read.

## Related pages

- [Message queues](/docs/{{version}}/message-queues)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Basic configuration](/docs/{{version}}/basic-configuration)
- [crontab.xml](/docs/{{version}}/crontab_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
- [module.xml](/docs/{{version}}/module_xml)
