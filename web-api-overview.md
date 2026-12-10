---
description: Choose between REST, GraphQL and SOAP in Mage-OS, get the right token (including with admin 2FA), and use store codes, searchCriteria and bulk APIs.
keywords: Mage-OS web API, REST, GraphQL, SOAP, admin token, integration token, customer token, two-factor authentication, bearer token, searchCriteria, Swagger, bulk API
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

> **Note**
> Admin tokens are meant for people and scripts acting as an admin user. For system-to-system integrations, use an
> integration token: it has its own permissions and needs no one-time password.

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

REST errors have the same format on every route: a `message` whose placeholders are filled from `parameters`, and an
HTTP status code. [REST APIs](/docs/{{version}}/rest-apis#content-errors-and-http-status-codes) lists the codes and
when each occurs.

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
> In Mage-OS 4.0.0 and 4.1.0, bulk routes with a parameter, such as `PUT /rest/all/async/bulk/V1/products/bySku`,
> reject every request with HTTP 400 and `Request body must be an array`
> ([mageos-magento2#443](https://github.com/mage-os/mageos-magento2/issues/443)). Send those changes one by one to the
> asynchronous endpoint instead, for example `PUT /rest/all/async/V1/products/<sku>`.

Both return HTTP 202 with a `bulk_uuid`, one `request_items` entry per request (`accepted` or `rejected`) and an
`errors` flag. The `async.operations.all` message queue consumer processes the operations. Cron starts consumers
through the `consumers_runner` job, or you run it yourself:

```bash
bin/magento queue:consumers:start async.operations.all
```

Check the result with `GET /V1/bulk/<bulk_uuid>/status` or `GET /V1/bulk/<bulk_uuid>/detailed-status`.

[Message queues](/docs/{{version}}/message-queues#content-make-a-web-api-route-asynchronous) shows how your own route
becomes asynchronous and how to follow a bulk.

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
