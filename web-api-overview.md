---
description: Choose between REST, GraphQL and SOAP in Mage-OS, get the right token, and learn the conventions, versions, limits, CORS and async APIs.
keywords: Mage-OS web API, REST, GraphQL, SOAP, admin token, integration token, customer token, two-factor authentication, bearer token, searchCriteria, API versioning, rate limiting, backpressure, CORS, webhooks, Swagger, bulk API
---

# Web API overview

[TOC]

Mage-OS exposes its service contracts over REST and SOAP, and its storefront over GraphQL. This page covers which API
to pick, how to authenticate, and the conventions all REST calls share. For hands-on examples, see
[REST APIs](/docs/{{version}}/rest-apis), [GraphQL APIs](/docs/{{version}}/graphql-apis) and
[Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint).

## Choose an API

| API | Endpoint | Use it for |
|---|---|---|
| REST | `/rest/<store_code>/V1/...` | Integrations with ERP, PIM, shipping or middleware systems: managing products, stock, customers and orders, and bulk imports through the asynchronous endpoints. |
| GraphQL | `/graphql` | Storefronts: headless frontends, mobile apps and storefront widgets. It covers catalog browsing, cart, checkout and the customer account. GET queries can be cached by Varnish. |
| SOAP | `/soap/<store_code>` | Existing integrations that require a WSDL. It exposes the same services as REST. |

REST and SOAP are both generated from the `etc/webapi.xml` files of the installed modules, so every REST route is
also a SOAP operation. GraphQL has its own schema and no mutations for managing the catalog or orders, so back-office
integrations use REST.

## Authentication

Send the token in the `Authorization` header of every request:

```text
Authorization: Bearer <token>
```

Which token you need depends on who is calling:

| Caller | How to get a token | What the token may access |
|---|---|---|
| Admin user | `POST /V1/integration/admin/token`, or a two-factor endpoint when admin 2FA is on (the default) | The ACL resources of the user's admin role |
| Integration | Create and activate an integration under **System > Extensions > Integrations** | The resources selected on the integration's **API** tab |
| Customer | `POST /V1/integration/customer/token`, or the GraphQL mutation `generateCustomerToken` | Routes with the `self` resource, such as `GET /V1/customers/me` |
| Guest | No token | Routes with the `anonymous` resource, such as `POST /V1/guest-carts` |

Admin and customer tokens are JSON Web Tokens. Both expire after 60 minutes. Change this under **Stores >
Configuration > Services > Magento Web API > JWT Authentication** with **Admin User JWT Expires In** and **Customer JWT
Expires In**, in minutes (`webapi/jwtauth/admin_expiration` and `webapi/jwtauth/customer_expiration`). The **OAuth >
Access Token Expiration** settings don't apply to these tokens.

To accept other credentials, such as access tokens of an external identity provider, see
[Add a custom authorization provider](/docs/{{version}}/add-a-custom-authorization-provider).

### Admin tokens and two-factor authentication

> **Note**
> Admin tokens are meant for people and scripts acting as an admin user. For system-to-system integrations, use an
> integration token: it has its own permissions and needs no one-time password.

Without two-factor authentication, an admin token is one call. The response body is the token as a JSON string:

```bash
curl -X POST "https://example.com/rest/V1/integration/admin/token" \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password"}'
```

`Magento_TwoFactorAuth` is enabled by default and replaces this route. With 2FA on, the call checks the password but
never returns a token. It fails with HTTP 400:

- If the user has already set up 2FA: `Please use the 2fa provider-specific endpoints to obtain a token.`
- If not, Mage-OS emails the user a setup link and returns
  `You are required to configure personal Two-Factor Authorization in order to login. Please check your email.`
- If no provider is selected under **Stores > Configuration > Security > 2FA > Providers to use**
  (`twofactorauth/general/force_providers`, empty on a new installation):
  `Please ask an administrator with sufficient access to configure 2FA first`.

Request the token from the endpoint of the user's 2FA provider instead:

| Provider | Endpoint | Request body |
|---|---|---|
| Google Authenticator | `POST /V1/tfa/provider/google/authenticate` | `username`, `password`, `otp` |
| Duo Security | `POST /V1/tfa/provider/duo_security/authenticate` | `username`, `password`, `passcode` |
| U2F/WebAuthn key | `POST /V1/tfa/provider/u2fkey/authentication-challenge`, then `POST /V1/tfa/provider/u2fkey/verify` | `username`, `password`; the second call adds `publicKeyCredentialJson` |

```bash
curl -X POST "https://example.com/rest/V1/tfa/provider/google/authenticate" \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password", "otp": "123456"}'
```

A user who hasn't set up 2FA can do it over the API with the `tfaToken` from the setup email, the last part of its
link (`.../tfa/tfa/index/tfat/<tfaToken>/`): `POST /V1/tfa/provider/google/configure` (body: `tfaToken`) returns
`secret_code` and `qr_code_base64` for the authenticator app, and `POST /V1/tfa/provider/google/activate` (body:
`tfaToken`, `otp`) confirms it.

> **Warning**
> On a local development instance you can turn 2FA off, so that `/V1/integration/admin/token` returns a token again, as
> described in
> [Turn off 2FA on a development machine](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine).
> Never do this on a production store.

### Integration tokens

1. Go to **System > Extensions > Integrations > Add New Integration**, enter a name, and enter your own admin password
   under **Current User Identity Verification**. On the **API** tab, set **Resource Access** to **Custom** and select
   only the resources the integration needs.
2. Save the integration, click **Activate** in the grid and confirm with **Allow**. Mage-OS shows the integration's
   consumer key, consumer secret, access token and access token secret.
3. Either sign every request with OAuth 1.0a using all four values and the `HMAC-SHA256` signature method
   (`HMAC-SHA1` is rejected), or allow the access token to be used on its own.
   The setting is **Stores > Configuration > Services > OAuth > Consumer Settings > Allow OAuth Access Tokens to be
   used as standalone Bearer tokens** (`oauth/consumer/enable_integration_as_bearer`). It defaults to **No**:

   ```bash
   bin/magento config:set oauth/consumer/enable_integration_as_bearer 1
   ```

   After that, send the access token as `Authorization: Bearer <access token>`. While the setting is off, such a
   request is treated as a guest request and fails with HTTP 401.

### Customer tokens

```bash
curl -X POST "https://example.com/rest/V1/integration/customer/token" \
  -H "Content-Type: application/json" \
  -d '{"username": "customer@example.com", "password": "customer-password"}'
```

Use the token for the customer's own data, for example `GET /V1/customers/me` or `GET /V1/carts/mine`, and revoke it
with `POST /V1/integration/customer/revoke-customer-token`. Mage-OS also supports passwordless sign-in once passkeys
are enabled for customers (they're off by default): the `MageOS_PasskeyAuth` routes
`POST /V1/passkey/authentication/options` and `POST /V1/passkey/authentication/verify` sign the customer in, and the
second one returns a regular customer token in `token`. Passkeys for Admin users are a 2FA provider only: there is no
`/V1/tfa/provider/...` route for them, so an Admin user whose only provider is the passkey can't get an admin token
over REST. Use an integration token for scripts.

If reCAPTCHA is enabled for customer login or account creation, those requests must also send an `X-ReCaptcha` header.

### Guest access

Routes declared with the `anonymous` resource need no token, for example `POST /V1/integration/customer/token`,
`POST /V1/customers` and `POST /V1/guest-carts`. Guest access to the catalog, CMS and store read routes is controlled by
**Stores > Configuration > Services > Magento Web API > Web API Security > Allow Anonymous Guest Access**
(`webapi/webapisecurity/allow_insecure`, default **No**). Leave it off and use GraphQL for storefront reads.

## Store codes in the URL

REST URLs can name a store view: `/rest/<store_code>/V1/...`. The store code decides the scope of reads and writes:

| URL | Scope |
|---|---|
| `/rest/V1/...` | The default store view |
| `/rest/default/V1/...` | The store view with the code `default` (use any store view code) |
| `/rest/all/V1/...` | The admin scope (store ID `0`), where default values live |

> **Warning**
> Writes run in the scope of the URL. `PUT /rest/V1/products/<sku>` saves store-view attributes such as
> `name` as an override for the default store view. Use `/rest/all/V1/...` to change default values; new products
> created through `all` are also assigned to all websites.

SOAP uses the same codes: `/soap/<store_code>`.

## Search criteria

List services such as `GET /V1/products`, `GET /V1/orders` and `GET /V1/customers/search` require a `searchCriteria`
parameter. Without it they fail with HTTP 400 and `"%fieldName" is required. Enter and try again.`, where
`parameters.fieldName` is `searchCriteria`.

```text
searchCriteria[filter_groups][<group>][filters][<filter>][field]=<field>
searchCriteria[filter_groups][<group>][filters][<filter>][value]=<value>
searchCriteria[filter_groups][<group>][filters][<filter>][condition_type]=<condition>
searchCriteria[sortOrders][<n>][field]=<field>
searchCriteria[sortOrders][<n>][direction]=ASC|DESC
searchCriteria[pageSize]=<items per page>
searchCriteria[currentPage]=<page, starting at 1>
```

- Filters in the same group are combined with OR; groups are combined with AND.
- `condition_type` defaults to `eq`. Others include `neq`, `like` (use `%` as the wildcard), `gt`, `gteq`, `lt`,
  `lteq`, `in` and `nin` (the value is a comma-separated list, such as `TEST-001,TEST-002`), `null` and `notnull`, and
  `finset` for a value in a comma-separated column.
- Keys work in snake_case and camelCase (`filter_groups` or `filterGroups`).
- Always set `pageSize`. Unless **Web Api Input Limits** are enabled under **Stores > Configuration > Services >
  Magento Web API** (`webapi/validation/input_limit_enabled`, with `maximum_page_size`, `default_page_size` and
  `complex_array_limit`), a request without it returns every match.
- A `currentPage` after the last page returns an empty `items` array. Older Magento releases returned the last page
  again, so page until you have `total_count` items.

Products updated since November 1st, 50 per page, newest first:

```bash
curl -G "https://example.com/rest/all/V1/products" \
  -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][field]=updated_at" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][value]=2026-11-01 00:00:00" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][condition_type]=gteq" \
  --data-urlencode "searchCriteria[sortOrders][0][field]=updated_at" \
  --data-urlencode "searchCriteria[sortOrders][0][direction]=DESC" \
  --data-urlencode "searchCriteria[pageSize]=50" \
  --data-urlencode "searchCriteria[currentPage]=1"
```

The response contains `items`, `search_criteria` and `total_count`.

The `fields` parameter trims any REST response to the fields you list, with square brackets for nested fields:
`fields=items[sku,name],total_count` returns only the SKU and name of each product and the total count.

## Errors

Most REST errors include a `message` with optional `parameters`. A fatal PHP
error handled at shutdown has a different response format. See
[REST APIs](/docs/{{version}}/rest-apis#content-errors-and-http-status-codes)
for the HTTP status codes and where to find each type of error report.

## API versions

Every REST route of the core modules has `V1` in its URL, and every SOAP service name ends in `V1`, as in
`catalogProductRepositoryV1`. The version is part of each route in `etc/webapi.xml`, not a setting of the API: there is
no `V2` of a core route, and no header or parameter selects another format.

The routes are generated from service contracts, the interfaces marked `@api`. By the rules on
[Service contracts](/docs/{{version}}/service-contracts#content-rules), an existing method keeps its signature; a module
changes its API by adding methods, interfaces or fields. For clients, this means:

- Responses can gain fields. Every installed module can add `extension_attributes`, and a release can add a field to a
  data interface. Ignore fields you don't know, and don't depend on the order of the keys.
- Requests stay valid. A new field in a data interface is optional for existing callers.

A module that has to change one of its own routes in an incompatible way declares a new route, such as
`/V2/vendor-module/...`, mapped to a new method or interface, and keeps the `V1` route until its next major version.
See
[Best practices for extension development](/docs/{{version}}/best-practices-for-extension-development#content-public-api-and-backward-compatibility).

## Explore the schema

Every installation documents its own REST API, including the routes of installed extensions:

- **Swagger UI** at `https://example.com/swagger`. It is only served in developer mode and returns 404 in production
  mode, unless the `enabledInProduction` argument of `Magento\Swagger\Model\Config` is set to `true` in a
  `di.xml`, for example on a staging system. It loads the schema for the `all` scope; add `?store=<store_code>` for
  another store view. The schema lists only the operations the caller may use, so click **Authorize** and paste an
  admin or integration token to see them all.
- **JSON schema** at `/rest/<store_code>/schema?services=all`, also in production mode. Send a token to get more than
  the guest operations:

  ```bash
  curl -H "Authorization: Bearer $TOKEN" "https://example.com/rest/all/schema?services=all"
  ```

## SOAP

Each service has its own WSDL. The URL names the store code and one or more services, separated by commas:

```text
https://example.com/soap/<store_code>?wsdl&services=<service1>,<service2>
https://example.com/soap/default?wsdl&services=catalogProductRepositoryV1
```

`https://example.com/soap/default?wsdl_list=1` lists all services with their WSDL URLs, as JSON. The service name is
built from the module and interface name plus the version: `Magento\Catalog\Api\ProductRepositoryInterface` in
version `V1` is `catalogProductRepositoryV1`. SOAP accepts the same Bearer tokens as REST, also when fetching the WSDL.
Errors come back as SOAP faults, so PHP's `SoapClient` throws a `SoapFault`:

```php
<?php

declare(strict_types=1);

$token = (string) getenv('MAGEOS_TOKEN');
$client = new SoapClient(
    'https://example.com/soap/default?wsdl&services=catalogProductRepositoryV1',
    [
        'soap_version' => SOAP_1_2,
        'stream_context' => stream_context_create([
            'http' => ['header' => 'Authorization: Bearer ' . $token],
        ]),
    ]
);

try {
    $response = $client->catalogProductRepositoryV1Get(['sku' => 'TEST-001']);
    print_r($response);
} catch (SoapFault $fault) {
    echo 'SOAP fault: ' . $fault->getMessage() . PHP_EOL;
}
```

## Asynchronous and bulk requests

Mage-OS ships `Magento_WebapiAsync`, which queues write requests instead of running them during the HTTP request.
[webapi_async.xml](/docs/{{version}}/webapi_async_xml) declares custom async routes, and
[Message queue XML](/docs/{{version}}/message_queue_xml) the queues behind them:

- **Asynchronous:** insert `async` after the store code, for example `POST /rest/all/async/V1/products`, with the same
  body as the synchronous call.
- **Bulk:** insert `async/bulk` and send a JSON array of request bodies, for example
  `POST /rest/all/async/bulk/V1/products`. Routes with parameters get bulk URLs too, with `by<Parameter>` in place of
  the parameter, for example `PUT /rest/all/async/bulk/V1/products/bySku`.
- Only `POST`, `PUT` and `DELETE` routes are available; `GET` is not.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, bulk routes with a parameter, such as `PUT /rest/all/async/bulk/V1/products/bySku`,
> reject every request with HTTP 400 and `Request body must be an array`
> ([mageos-magento2#443](https://github.com/mage-os/mageos-magento2/issues/443)). Send those changes one by one to the
> asynchronous endpoint instead, for example `PUT /rest/all/async/V1/products/<sku>`. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/457) is unreleased.

Without the fix, a query string in the URL of a bulk request causes the same error, on every bulk route.

Both return HTTP 202 with a `bulk_uuid`, one `request_items` entry per request (`accepted` or `rejected`) and an
`errors` flag. The `async.operations.all` message queue consumer processes the operations. Cron starts consumers
through the `consumers_runner` job, or you run it yourself:

```bash
bin/magento queue:consumers:start async.operations.all
```

Check the result with `GET /V1/bulk/<bulk_uuid>/status` or `GET /V1/bulk/<bulk_uuid>/detailed-status`.

[Message queues](/docs/{{version}}/message-queues#content-make-a-web-api-route-asynchronous) shows how your own route
becomes asynchronous and how to follow a bulk.

## Protect public routes

Routes with the `anonymous` resource, `/graphql` and the token routes are open to everyone. Mage-OS limits them in these
ways:

| Protection | What it does | Default |
|---|---|---|
| Order rate limit | Limits the REST and GraphQL calls that place an order, per customer and per guest IP address, and answers further calls with HTTP 429 `Too Many Requests`. Set it under **Stores > Configuration > Sales > Sales > Rate limiting** (`sales/backpressure/*`). | Off |
| Token lockout | After **Maximum Login Failures to Lock Out Account** failed attempts (`oauth/authentication_lock/max_failures_count`, 6) the admin and customer token routes refuse the user name for **Lockout Time (seconds)** (`oauth/authentication_lock/timeout`, 1800), even with the right password. They answer HTTP 401 with `The account sign-in was incorrect or your account is disabled temporarily. Please wait and try again later.` The settings are under **Stores > Configuration > Services > OAuth > Authentication Locks**. | On |
| Input limits | **Web Api Input Limits** cap REST page sizes and array lengths. GraphQL checks query depth, complexity, aliases and query length, and **GraphQl Input Limits** add a page size limit. See [Search criteria](/docs/{{version}}/web-api-overview#content-search-criteria) and [GraphQL query limits](/docs/{{version}}/graphql-apis#content-query-limits). | REST limits and the GraphQL page size limit off; the other GraphQL limits on, except in developer mode |
| reCAPTCHA | Requires an `X-ReCaptcha` header on the REST and GraphQL calls for the forms where reCAPTCHA is enabled, such as customer login and account creation. | Off |

The order rate limit counts requests in Redis or Valkey, configured in `app/etc/env.php`. Without that configuration,
the limit isn't applied even when it is switched on, and `var/log/system.log` gets
`Backpressure sliding window not applied. Invalid request logger type:` on every order. This configures it with the
Valkey server `valkey` and database 3, and allows a guest one order per minute:

```bash
bin/magento setup:config:set --backpressure-logger=redis --backpressure-logger-redis-server=valkey \
  --backpressure-logger-redis-db=3
bin/magento config:set sales/backpressure/enabled 1
bin/magento config:set sales/backpressure/guest_limit 1
bin/magento config:set sales/backpressure/period 60
bin/magento cache:flush
```

A second guest order within the minute fails:

```json
{"message":"Too Many Requests"}
```

Nothing else limits the request rate, so put a rate limit for `/graphql` and the anonymous REST routes, such as
`POST /V1/guest-carts`, in front of the store: in the web server, the CDN or a web application firewall.

### CORS for browser clients

Mage-OS sends no CORS headers. A preflight `OPTIONS` request to `/graphql` gets HTTP 204 without
`Access-Control-Allow-*` headers, REST answers `OPTIONS` with HTTP 405 and `The OPTIONS HTTP method is not supported.`,
and no response has `Access-Control-Allow-Origin`. A browser therefore blocks calls from a page on another origin, such
as a headless frontend on `pwa.example.com` that calls `shop.example.com`. Serve the frontend and the API from the same
origin, for example through a reverse proxy that forwards `/graphql`, or have the web server add the CORS headers for
the origins you allow, including `Authorization`, `Content-Type`, `Store` and `X-Magento-Cache-Id` in
`Access-Control-Allow-Headers`.

## Outbound events

Mage-OS has no webhooks: it doesn't notify other systems when data changes, and the event services of Adobe Commerce
aren't part of it. An integration has two ways to learn about changes:

- **Poll** the list routes with a `searchCriteria` filter on `updated_at`, as in the example under
  [Search criteria](/docs/{{version}}/web-api-overview#content-search-criteria). Orders, products and customers have the
  field. Store the time of the last run and ask for everything since then.
- **Push** with a module: an observer or a plugin on the repository publishes a message to a queue, and a consumer
  sends it to the other system, with retries if the call fails. [Message queues](/docs/{{version}}/message-queues) shows
  both parts.

## Related pages

- [REST APIs](/docs/{{version}}/rest-apis): curl examples for products and customers, errors and status codes.
- [GraphQL APIs](/docs/{{version}}/graphql-apis): queries, caching and your own resolvers.
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint): expose a service contract over REST.
- [webapi.xml](/docs/{{version}}/webapi_xml) and [webapi_async.xml](/docs/{{version}}/webapi_async_xml): the route
  files.
- [Service contracts](/docs/{{version}}/service-contracts): the interfaces behind REST and SOAP.
- [Add a custom authorization provider](/docs/{{version}}/add-a-custom-authorization-provider): how callers are
  identified and checked, and how to add your own credentials.
- [Add a two-factor authentication provider](/docs/{{version}}/add-a-two-factor-authentication-provider): admin tokens
  from a provider of your own.
- [Message queues](/docs/{{version}}/message-queues): consumers for asynchronous routes and outbound messages.
