---
description: webapi.xml reference for Mage-OS. Expose service contract methods as REST and SOAP routes, protect them with ACL, self or anonymous, and force parameters.
keywords: Mage-OS, webapi.xml, REST API, SOAP, route, service contract, ACL resource, self, anonymous, customer_id, force
---

# webapi.xml

[TOC]

`webapi.xml` publishes methods of service contract interfaces as REST and SOAP endpoints. Each `route` maps an HTTP
method and a URL to one interface method and declares who may call it.
`Magento\Webapi\Model\Config\Reader` reads the files of all modules; the result is cached in the `config_webservice`
cache type, so run `bin/magento cache:clean config_webservice` after a change. Until then, a new route answers HTTP 404
with `Request does not match any route.`

## Location and merging

- Path: `<module>/etc/webapi.xml`. The file is global; there are no area-specific variants.
- Routes merge by `url` and `method` together, `resource` by `ref` and `parameter` by `name`. A module that is loaded
  later can therefore redefine an existing route by repeating its `url` and `method`.
- Schema: `urn:magento:module:Magento_Webapi:etc/webapi.xsd`.

How a route maps to the service contract:

- REST clients call `https://example.com/rest/<store_code>/V1/...`; without a store code, the default store view is
  used. The first segment of `url` (`V1`) is the service version.
- `:name` segments of the URL become method parameters with the same name: `:questionId` fills `$questionId`.
- Keys of the JSON request body fill the parameters with the same name, for example `{"question": {...}}` fills
  `$question`.
- The return value is converted to JSON (or SOAP) based on the declared types. The Web API reads the
  `@param` and `@return` annotations of the interface, so write them with fully qualified class names. If one method of
  an interface used in `webapi.xml` has no `@return`, every REST request fails with HTTP 500
  (`Method's return type must be specified using @return annotation`).
- `service` `class` names an interface. Map it to its implementation with a `preference` in
  [di.xml](/docs/{{version}}/di_xml). Data interfaces in the request need a preference too; without one, the request
  fails with `Cannot instantiate interface Vendor\Module\Api\Data\QuestionInterface`.

## Example

The routes of an FAQ module. `etc/webapi.xml`:

```xml
<?xml version="1.0"?>
<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Webapi:etc/webapi.xsd">
    <route url="/V1/vendor-faq/questions/:questionId" method="GET">
        <service class="Vendor\Module\Api\QuestionRepositoryInterface" method="getById"/>
        <resources>
            <resource ref="anonymous"/>
        </resources>
    </route>
    <route url="/V1/vendor-faq/questions" method="POST" secure="true">
        <service class="Vendor\Module\Api\QuestionRepositoryInterface" method="save"/>
        <resources>
            <resource ref="Vendor_Module::faq_questions"/>
        </resources>
    </route>
    <route url="/V1/vendor-faq/questions/:questionId" method="DELETE">
        <service class="Vendor\Module\Api\QuestionRepositoryInterface" method="deleteById"/>
        <resources>
            <resource ref="Vendor_Module::faq_questions"/>
        </resources>
    </route>
    <route url="/V1/vendor-faq/mine/questions" method="GET">
        <service class="Vendor\Module\Api\CustomerQuestionsInterface" method="getList"/>
        <resources>
            <resource ref="self"/>
        </resources>
        <data>
            <parameter name="customerId" force="true">%customer_id%</parameter>
        </data>
    </route>
</routes>
```

- Anyone can read a question; creating and deleting one needs the ACL resource `Vendor_Module::faq_questions` from
  [acl.xml](/docs/{{version}}/acl_xml). The POST route accepts HTTPS requests only.
- `/V1/vendor-faq/mine/questions` is for logged-in customers. `%customer_id%` is replaced with the ID of the customer
  who owns the token, and `force="true"` ignores any `customerId` the client sends.

The repository interface, `Api/QuestionRepositoryInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Vendor\Module\Api\Data\QuestionInterface;

interface QuestionRepositoryInterface
{
    /**
     * @param int $questionId
     * @return \Vendor\Module\Api\Data\QuestionInterface
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     */
    public function getById(int $questionId): QuestionInterface;

    /**
     * @param \Vendor\Module\Api\Data\QuestionInterface $question
     * @return \Vendor\Module\Api\Data\QuestionInterface
     * @throws \Magento\Framework\Exception\CouldNotSaveException
     */
    public function save(QuestionInterface $question): QuestionInterface;

    /**
     * @param int $questionId
     * @return bool
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     * @throws \Magento\Framework\Exception\CouldNotDeleteException
     */
    public function deleteById(int $questionId): bool;
}
```

The interface of the `mine` route, `Api/CustomerQuestionsInterface.php`. The `@return` tag with `[]` makes the Web API
return a JSON array of questions:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

interface CustomerQuestionsInterface
{
    /**
     * @param int $customerId
     * @return \Vendor\Module\Api\Data\QuestionInterface[]
     */
    public function getList(int $customerId): array;
}
```

`QuestionInterface` is a data interface with getters and setters (`getQuestionId()`, `setQuestionId()`, ...), as
described in [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models). Map the interfaces to their
implementations in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\QuestionRepositoryInterface" type="Vendor\Module\Model\QuestionRepository"/>
    <preference for="Vendor\Module\Api\CustomerQuestionsInterface" type="Vendor\Module\Model\CustomerQuestions"/>
    <preference for="Vendor\Module\Api\Data\QuestionInterface" type="Vendor\Module\Model\Question"/>
</config>
```

## Reference

### routes

The root element. Contains any number of `route` elements.

### route

Child of `routes`. Contains `service`, `resources` and `data`, in this order.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `url` | yes | Path after `/rest/<store_code>`, starting with the version, for example `/V1/vendor-faq/questions/:questionId`. Segments starting with `:` are parameters. |
| `method` | yes | `GET`, `POST`, `PUT` or `DELETE`. `PATCH` isn't supported. |
| `secure` | no | `true` rejects requests that don't use HTTPS with HTTP 400 "Operation allowed only in HTTPS". Behind a proxy that terminates TLS, a request counts as HTTPS if it carries the offloader header (`X-Forwarded-Proto: https` by default). Default `false`. |
| `soapOperation` | no | SOAP operation name, if it differs from the method name. Core uses it for the `/V1/customers/me` routes (`getSelf`, `saveSelf`, `getMyDefaultBillingAddress`, `getMyDefaultShippingAddress`), which call the same methods as the Admin routes. |

### service

Child of `route`. The schema makes it optional, but every route needs one.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `class` | yes | Service contract interface, for example `Vendor\Module\Api\QuestionRepositoryInterface`. |
| `method` | yes | Public method of that interface. |

### resources and resource

`resources` is a child of `route` and contains one or more `resource` elements. A caller needs all listed resources.

| Attribute (of `resource`) | Required | Description |
|-----------|----------|-------------|
| `ref` | yes | An ACL resource id from `acl.xml`, such as `Vendor_Module::faq_questions`, or one of two special values: `self` allows a customer authenticated with a customer token (admin tokens of a role with **Resource Access: All** pass the check too, but then `%customer_id%` is empty), `anonymous` allows every caller without authentication. [Routes for customers and guests](/docs/{{version}}/create-a-web-api-endpoint#content-routes-for-customers-and-guests) shows both with their checks. |

> **Warning**
> `anonymous` routes are public. Never use `anonymous` or
> `self` for methods that take a customer or cart ID from the request; force the ID with a `data` parameter instead.

### data and parameter

`data` is an optional child of `route` and contains `parameter` elements, which set method parameters on the server
side.

| Attribute (of `data`) | Required | Description |
|-----------|----------|-------------|
| `input-array-size-limit` | no | Non-negative integer: maximum number of items in input arrays for this route. |

| Attribute (of `parameter`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Parameter name. Use dots for nested values: `customer.id` sets `id` inside the `customer` parameter. |
| `force` | no | `true`: always use this value, even if the request contains one. `false` (default): use it only when the request doesn't send the parameter. |

The text of `parameter` is the value: a literal, or one of these placeholders:

| Placeholder | Replaced with | Declared in |
|-------------|---------------|-------------|
| `%customer_id%` | ID of the customer who owns the token | `Magento_Webapi` |
| `%customer_group_id%` | That customer's group ID | `Magento_Customer` |
| `%customer_website_id%` | That customer's website ID | `Magento_Customer` |
| `%customer_store_id%` | That customer's store ID | `Magento_Customer` |
| `%cart_id%` | ID of that customer's active cart | `Magento_Quote` |

## Call the routes

Get a customer token, then call the `self` route with it:

```bash
TOKEN=$(curl -s -X POST https://example.com/rest/V1/integration/customer/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "jane@example.com", "password": "secret-password"}' | tr -d '"')

curl -s https://example.com/rest/default/V1/vendor-faq/mine/questions \
  -H "Authorization: Bearer $TOKEN"
```

The token request returns the token as a JSON string, which `tr` strips of its quotes. The second request returns a
JSON array with one object per question of that customer, with the keys of `QuestionInterface` in snake case, such as
`question_id`.

Routes protected by an ACL resource need an admin user token or an integration (System > Extensions > Integrations)
whose role allows that resource. With `Magento_TwoFactorAuth` enabled, as it is by default, the admin token endpoint
doesn't return a token, and an integration's access token works as a bearer token only after you allow it; both are
described in [Authentication](/docs/{{version}}/web-api-overview#content-authentication).

The [Web API overview](/docs/{{version}}/web-api-overview) also covers search criteria for `getList()` routes, the
schema of all routes (`/rest/all/schema?services=all`), SOAP service names and the asynchronous and bulk endpoints,
which [webapi_async.xml](/docs/{{version}}/webapi_async_xml) configures.
[Errors and HTTP status codes](/docs/{{version}}/rest-apis#content-errors-and-http-status-codes) lists the status codes
and their typical causes.

## Related pages

- [REST APIs](/docs/{{version}}/rest-apis)
- [Service contracts](/docs/{{version}}/service-contracts)
- [acl.xml](/docs/{{version}}/acl_xml)
- [di.xml](/docs/{{version}}/di_xml)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
