---
description: Call the Mage-OS REST API with curl. Get a token, read, search, create and update products and customers, and handle errors and HTTP status codes.
keywords: Mage-OS REST API, curl, products API, customers API, searchCriteria, bearer token, HTTP status codes, web API errors
---

# REST APIs

[TOC]

This page shows the REST calls you need most often, using `curl`. Authentication options, store codes and the
`searchCriteria` syntax are explained in the [Web API overview](/docs/{{version}}/web-api-overview). To
expose your own service over REST, see [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint).

## Before you start

- REST URLs have the form `https://example.com/rest/<store_code>/V1/<route>`. The store code is optional. The catalog
  examples below use `all` so that writes change the default values instead of creating store-view overrides.
- Send `Content-Type: application/json` with every request that has a body. Without it, curl's `-d` sends
  `application/x-www-form-urlencoded`, which Mage-OS rejects with HTTP 400 and
  `Server cannot understand Content-Type HTTP header media type application/x-www-form-urlencoded`.
- Responses are JSON. Add `Accept: application/xml` to get XML instead.
- Explore all routes of your installation, including those of installed extensions, in the Swagger UI at `/swagger`
  (developer mode only).

## Get a token

Admin two-factor authentication is on by default. Then the admin token endpoint below doesn't return a token but
fails with HTTP 400, so `$TOKEN` holds the error message. Use the endpoint of the user's 2FA provider instead, for
example `POST /V1/tfa/provider/google/authenticate` with an additional `"otp"` field, or the access token of an
integration. Both are described in [Authentication](/docs/{{version}}/web-api-overview#content-authentication).

Without 2FA, store the base URL and a token in shell variables. The admin token endpoint returns the token as a JSON
string, so strip the quotes:

```bash
BASE="https://example.com/rest"
TOKEN=$(curl -s -X POST "$BASE/V1/integration/admin/token" \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password"}' | tr -d '"')
```

## Create a product

```bash
curl -s -X POST "$BASE/all/V1/products" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "product": {
      "sku": "TEST-001",
      "name": "Test product",
      "attribute_set_id": 4,
      "type_id": "simple",
      "price": 19.99,
      "status": 1,
      "visibility": 4,
      "weight": 1,
      "custom_attributes": [
        {"attribute_code": "url_key", "value": "test-product"}
      ]
    }
  }'
```

- The body wraps the product in `"product"` because the route calls
  `Magento\Catalog\Api\ProductRepositoryInterface::save($product)`: top-level JSON keys are the parameter names of the
  service method. A flat body fails with HTTP 400 and `"%fieldName" is required. Enter and try again.`
  (`fieldName`: `product`).
- `attribute_set_id` `4` is the default attribute set of a new installation. List yours with
  `GET /V1/products/attribute-sets/sets/list`, which also takes `searchCriteria`.
- `status` `1` means enabled; `visibility` `4` means "Catalog, Search".
- Products created through `/rest/all/` are assigned to all websites. Through a store code, they are assigned to the
  website of that store view.
- The response is the saved product, in the same format as `GET /V1/products/:sku`.
- If a product with the SKU already exists, the call doesn't fail: it updates that product.
- The fields of `Magento\Catalog\Api\Data\ProductInterface`, such as `sku`, `name`, `price`, `status`,
  `visibility`, `type_id`, `attribute_set_id` and `weight`, are top-level keys. Every other attribute, such as
  `url_key`, `description` or one of your own, goes into `custom_attributes`.

## Read a product by SKU

Products are addressed by SKU, not by entity ID: `GET /V1/products/:sku`. The route requires the
`Magento_Catalog::products` resource.

```bash
curl -s "$BASE/all/V1/products/TEST-001" -H "Authorization: Bearer $TOKEN"
```

The response (shortened):

```json
{
    "id": 1,
    "sku": "TEST-001",
    "name": "Test product",
    "attribute_set_id": 4,
    "price": 19.99,
    "status": 1,
    "visibility": 4,
    "type_id": "simple",
    "extension_attributes": {
        "website_ids": [1]
    },
    "custom_attributes": [
        {"attribute_code": "url_key", "value": "test-product"}
    ]
}
```

EAV attributes, including your own, are listed in `custom_attributes`. Use a store code in the URL, for example
`$BASE/default/V1/products/TEST-001`, to get the values of that store view. URL-encode SKUs that contain spaces or
other special characters.

## List and search products

`GET /V1/products` requires `searchCriteria`. This request returns the first 20 products whose name contains "shirt":

```bash
curl -s -G "$BASE/all/V1/products" -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][field]=name" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][value]=%shirt%" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][condition_type]=like" \
  --data-urlencode "searchCriteria[pageSize]=20" \
  --data-urlencode "searchCriteria[currentPage]=1"
```

The response has the shape `{"items": [...], "search_criteria": {...}, "total_count": 42}`. Increase `currentPage`
until you have fetched `total_count` items; a page after the last one returns an empty `items` array. Older Magento
releases returned the last page again instead, so stop on `total_count`, not on a repeated page. `-G` makes curl append
the `--data-urlencode` values to the URL as a query string.

## Update a product

`PUT /V1/products/:sku` takes the SKU from the URL, and only the fields you send are changed:

```bash
curl -s -X PUT "$BASE/all/V1/products/TEST-001" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"product": {"price": 17.99}}'
```

Send the request to `/rest/all/` to change the default value. Send it to a store view code, for example
`/rest/default/V1/products/TEST-001` with `{"product": {"name": "Testprodukt"}}`, to save a store-view override.

Delete a product with `DELETE /V1/products/:sku`; the response is `true`:

```bash
curl -s -X DELETE "$BASE/all/V1/products/TEST-001" -H "Authorization: Bearer $TOKEN"
```

## Customers

Create a customer account with `POST /V1/customers`. The route is anonymous, so a storefront can call it without a
token. The body has two parameters, `customer` and `password`:

```bash
curl -s -X POST "$BASE/V1/customers" \
  -H "Content-Type: application/json" \
  -d '{
    "customer": {
      "email": "jane.doe@example.com",
      "firstname": "Jane",
      "lastname": "Doe"
    },
    "password": "A-strong-passw0rd"
  }'
```

The response is the new customer, including its `id`. An email address that is already registered fails with
`A customer with the same email address already exists in an associated website.`

Search customers with `GET /V1/customers/search`. It requires the `Magento_Customer::customer` resource:

```bash
curl -s -G "$BASE/V1/customers/search" -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][field]=email" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][value]=jane.doe@example.com" \
  --data-urlencode "searchCriteria[pageSize]=1"
```

Read one customer by ID with `GET /V1/customers/:customerId`. A customer reads their own account with
`GET /V1/customers/me` and a customer token.

To update a customer, send `PUT /V1/customers/:customerId` with the fields to change, for example
`{"customer": {"firstname": "Janet"}}`. Fields you leave out, including the addresses, keep their values. The route
requires the `Magento_Customer::manage` resource.

## Errors and HTTP status codes

Errors return a JSON body with a message. Placeholders such as `%1` or `%fieldName` are filled from `parameters`:

```json
{
    "message": "The product with SKU \"%1\" does not exist.",
    "parameters": [
        "MISSING-SKU"
    ]
}
```

In developer mode the body also contains a `trace`.

| Status | Typical cause |
|---|---|
| 200 | Success. Create calls also return 200, with the saved entity. |
| 202 | The request was queued by an asynchronous or bulk endpoint. |
| 400 | Invalid input: a missing `Content-Type: application/json` header, a body without its wrapper such as `"product"`, a missing `searchCriteria`, an unknown store code in the URL, or a validation error. |
| 401 | No token, an expired or revoked token, wrong credentials, or a token without the route's ACL resource: `The consumer isn't authorized to access %resources.` |
| 404 | The entity doesn't exist, or no route matches the URL and HTTP method: `Request does not match any route.` |
| 405 | An HTTP method the REST API doesn't support, such as `PATCH`: `The PATCH HTTP method is not supported.` |
| 429 | `Too Many Requests`: the rate limit for placing orders was reached. It is off by default; the settings are under `sales/backpressure`. |
| 500 | An unexpected error. In production mode the message is replaced by `Internal Error. Details are available in Magento log file. Report ID: ...`; look up the report ID in `var/log/exception.log` (see [Logging](/docs/{{version}}/logging)). |

> **Note**
> A 401 for a token that works on other routes means the token's admin role or integration lacks the ACL resource of
> this route. The resource of every route is in the module's `etc/webapi.xml`; see
> [webapi.xml](/docs/{{version}}/webapi_xml).

## Related pages

- [Web API overview](/docs/{{version}}/web-api-overview): authentication, store codes and `searchCriteria`.
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint): expose your own service over REST.
- [webapi.xml](/docs/{{version}}/webapi_xml): routes and their ACL resources.
- [GraphQL APIs](/docs/{{version}}/graphql-apis): the API for storefronts.
