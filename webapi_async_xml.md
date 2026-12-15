---
description: webapi_async.xml reference for Mage-OS. Add short URLs for asynchronous REST routes and hide service methods from the asynchronous API schema.
keywords: Mage-OS, webapi_async.xml, asynchronous web API, bulk API, route alias, synchronousInvocationOnly, input-array-size-limit, Magento_WebapiAsync
---

# webapi_async.xml

[TOC]

`etc/webapi_async.xml` customizes the asynchronous REST API of `Magento_WebapiAsync`, which queues write requests
under `/rest/<store>/async/...` and `/rest/<store>/async/bulk/...` (see
[Asynchronous and bulk requests](/docs/{{version}}/web-api-overview#content-asynchronous-and-bulk-requests)). It
doesn't create asynchronous routes: every POST, PUT and DELETE route of [webapi.xml](/docs/{{version}}/webapi_xml) has
one already. The file adds an alias URL for an asynchronous route and marks service methods as synchronous only.
`Magento\WebapiAsync\Model\ServiceConfig` reads the files.

## Location and merging

- Path: `<module>/etc/webapi_async.xml`. There are no area-specific variants.
- Files merge by `class` and `method` of a service and by `url` and `method` of a route. A route URL and method can
  therefore have only one alias: on the test store, a module that declared an alias for `async/V1/products` and
  `POST` replaced the core alias `asyncProducts`, which then answered "Specified request cannot be processed."
- The merged file is cached in the `config` cache, and the generated service lists in `config_webservice`. Run
  `bin/magento cache:clean config config_webservice` after a change.
- Schema: `urn:magento:module:Magento_WebapiAsync:etc/webapi_async.xsd`.

## Example

`etc/webapi_async.xml` that hides the asynchronous product delete from the schema, and adds the alias
`vendor/categories` for the asynchronous category creation:

```xml
<?xml version="1.0"?>
<services xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_WebapiAsync:etc/webapi_async.xsd">
    <service class="Magento\Catalog\Api\ProductRepositoryInterface" method="deleteById">
        <synchronousInvocationOnly>true</synchronousInvocationOnly>
    </service>
    <route url="async/V1/categories" method="POST" alias="vendor/categories">
        <data input-array-size-limit="50"/>
    </route>
</services>
```

With an Admin token, on the test store:

```bash
curl -s "https://example.com/rest/all/async/schema?services=catalogProductRepositoryV1" \
     -H "Authorization: Bearer $TOKEN"
curl -s -X POST "https://example.com/rest/all/vendor/categories" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' -d '{}'
```

- The asynchronous schema listed `/V1/products` (POST) and `/V1/products/{sku}` (PUT, DELETE) before the change, and
  no DELETE after it. `DELETE /rest/all/async/V1/products/<sku>` was still accepted and returned a `bulk_uuid`:
  `synchronousInvocationOnly` only changes the schema.
- `POST /rest/all/vendor/categories` reached the asynchronous category endpoint: with an empty body it answered
  `"%fieldName" is required` for `category`, like `POST /rest/all/async/V1/categories`. A path without a route, such as
  the alias before the change, answers "Specified request cannot be processed."

## Reference

### services

The root element. Contains `service` and `route` elements in any order.

### service

| Attribute | Required | Description |
|-----------|----------|-------------|
| `class` | yes | Service interface, as in `webapi.xml`. |
| `method` | yes | Service method. |

Contains an optional `synchronousInvocationOnly` element. `true`, or an empty element, removes the method from the
schema of the asynchronous API (`/rest/<store>/async/schema`). The asynchronous endpoint itself keeps working.

### route

An alias URL. A request to the alias is passed on to `url`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `url` | yes | Path of the asynchronous route, after the store code, such as `async/V1/products` or `async/bulk/V1/products/bySku`. |
| `method` | yes | `GET`, `PUT`, `POST` or `DELETE`. |
| `alias` | yes | Path that clients call instead, after `/rest/<store>/`. Core aliases: `asyncProducts` (POST, `Magento_WebapiAsync`) and `async/bulk/V1/products` (PUT, `Magento_Catalog`). |

A `route` can contain one `data` element with the attribute `input-array-size-limit`: the maximum number of items of
an array of objects in the request to this route, used instead of the default limit when input limits are enabled
(`webapi/validation/input_limit_enabled`).

Everything on this page was run on Mage-OS 4.0.0 in developer mode with RabbitMQ, except the effect of
`input-array-size-limit`: a product request with 60 `custom_attributes` passed an alias route with the limit 50, also
with input limits enabled, so the limit couldn't be shown with that request. Mage-OS 4.1.0 and 4.2.0 don't change
`Magento_WebapiAsync`.

## Related pages

- [Web API overview](/docs/{{version}}/web-api-overview)
- [webapi.xml](/docs/{{version}}/webapi_xml)
- [Message queue XML](/docs/{version}/message_queue_xml)
- [Message queues](/docs/{{version}}/message-queues)
