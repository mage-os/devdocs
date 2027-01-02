---
description: Call the Mage-OS REST API with curl for products, categories, images, stock, prices, customers, carts and orders, and handle errors and status codes.
keywords: Mage-OS REST API, curl, products API, categories API, product images base64, MSI source items, salable quantity, base prices, tier prices, guest cart, place order, orders API, invoice, shipment, extension_attributes, multiselect, custom_attributes, fields parameter, searchCriteria, HTTP status codes
---

# REST APIs

[TOC]

This page shows the REST calls you need most often, using `curl`. Authentication options, store codes and the
`searchCriteria` syntax are explained in the [Web API overview](/docs/{{version}}/web-api-overview). To
expose your own service over REST, see [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint). The
calls and responses on this page were run on Mage-OS 4.0.0; Mage-OS 4.1.0 and 4.2.0 don't change them.

## Before you start

- REST URLs have the form `https://example.com/rest/<store_code>/V1/<route>`. The store code is optional. The catalog
  examples below use `all` so that writes change the default values instead of creating store-view overrides.
- Send `Content-Type: application/json` with every request that has a body. Without it, curl's `-d` sends
  `application/x-www-form-urlencoded`, which Mage-OS rejects with HTTP 400 and
  `Server cannot understand Content-Type HTTP header media type application/x-www-form-urlencoded`.
- Responses are JSON. Add `Accept: application/xml` to get XML instead.
- Explore all routes of your installation, including those of installed extensions, in the Swagger UI at `/swagger`
  (developer mode only).
- The examples use the products `TEST-001`, `TEST-002` and `TEST-003`. Create them with the call under
  [Create a product](/docs/{{version}}/rest-apis#content-create-a-product), changing `sku`, `name` and `url_key`.
  IDs in the examples, such as category `33` or order `81`, come from the responses of earlier calls; use the ones
  your installation returns.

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

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, sorting by `price` through a store view, such as `/rest/V1/products` or
> `/rest/default/V1/products`, leaves out the products that aren't in the price index (disabled products, products of
> other websites, and out-of-stock products unless **Display Out of Stock Products** is on), and lowers `total_count` to
> match ([mageos-magento2#521](https://github.com/mage-os/mageos-magento2/issues/521)). Sort by price through
> `/rest/all/V1/products`, which returns all matches. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/782) is unreleased.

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
curl -s -X DELETE "$BASE/all/V1/products/TEST-003" -H "Authorization: Bearer $TOKEN"
```

### Multiselect attributes

Send the option IDs of a multiselect attribute as a comma-separated string. This works in every release, for products,
categories, customers and customer addresses:

```bash
curl -s -X PUT "$BASE/all/V1/products/TEST-001" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"product": {"custom_attributes": [{"attribute_code": "vendor_materials", "value": "281,282"}]}}'
```

Responses return the same format. `GET /V1/products/attributes/:attributeCode/options` lists the option IDs of a product
attribute. Products accept unknown option IDs without an error, so check them before you send them.

> **Note**
> Mage-OS 4.0.0 to 4.2.0 reject an array of option IDs, such as `["281", "282"]`, with HTTP 400 and
> `The "array" value's type is invalid. The "string" type was expected.`
> ([magento2#21364](https://github.com/magento/magento2/issues/21364)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/605) is unreleased.

With the fix:

- Arrays work for attributes with the backend model `Magento\Eav\Model\Entity\Attribute\Backend\ArrayBackend`. Product
  attributes created in the Admin have it. In a data patch,
  [set it yourself](/docs/{{version}}/create-attributes-with-data-patches#content-source-backend-and-frontend-models).
  Other multiselect attributes still only take a string.
- The array is stored as a comma-separated string, and responses still return that string.
- A nested array fails with HTTP 400 and `The value of attribute "vendor_materials" is invalid.`
- In a request to a store view, `[]` stores an empty value, as `""` does in every release.
- In a request to a store view, `false` removes the value of the store view, so the default value applies again.
  Mage-OS 4.0.0 to 4.2.0 store an empty value instead. To reset the value in every release, send `null`.
- The deprecated GraphQL query `customAttributeMetadata` returns `AnyType` instead of `String` as the `attribute_type`
  of these attributes.

## Categories

Create a category with `POST /V1/categories`. `parent_id` `2` is **Default Category**, the root category of a new
installation:

```bash
curl -s -X POST "$BASE/all/V1/categories" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"category": {"parent_id": 2, "name": "Test category", "is_active": true}}'
```

The response (shortened) holds the new category's `id`:

```json
{
    "id": 33,
    "parent_id": 2,
    "name": "Test category",
    "is_active": true,
    "level": 2,
    "path": "1/2/33",
    "include_in_menu": true
}
```

Assign a product with `POST /V1/categories/:categoryId/products`; the response is `true`. The category ID in the URL
isn't used: the body needs `category_id`, or the call fails with HTTP 404 and `No such entity with %fieldName =
%fieldValue`.

```bash
curl -s -X POST "$BASE/all/V1/categories/33/products" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"productLink": {"sku": "TEST-001", "position": 1, "category_id": "33"}}'
```

- `GET /V1/categories` returns the category tree. `rootCategoryId` and `depth` limit it, for example
  `rootCategoryId=2&depth=1` for the top-level categories.
- `GET /V1/categories/:categoryId/products` lists the SKUs in a category, and
  `DELETE /V1/categories/:categoryId/products/:sku` removes one.
- The category routes require the `Magento_Catalog::categories` resource.

## Extension attributes and the fields parameter

Data that is not a field of the service contract's data interface, such as a product's websites and categories or the
fields that extensions add, travels in `extension_attributes`, in requests and responses alike. This request assigns a
product to a website and a category:

```bash
curl -s -X PUT "$BASE/all/V1/products/TEST-002" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "product": {
      "extension_attributes": {
        "website_ids": [1],
        "category_links": [{"category_id": "33", "position": 2}]
      }
    }
  }'
```

`category_links` adds or moves category assignments. Categories that the list leaves out keep the product; remove it
from them with `DELETE /V1/categories/:categoryId/products/:sku`. Which extension attributes an entity has depends on
the installed modules; the Swagger UI and the `extension_attributes.xml` files list them.

Add `fields` to a GET request to get only the fields you need, with nested fields in square brackets:

```bash
curl -s -G "$BASE/all/V1/products/TEST-002" -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "fields=sku,extension_attributes[website_ids,category_links]"
```

```json
{"sku":"TEST-002","extension_attributes":{"website_ids":[1],"category_links":[{"position":2,"category_id":"33"}]}}
```

For lists, name the fields of each item under `items`, for example `fields=items[sku,name],total_count`.

## Product images

Upload an image with `POST /V1/products/:sku/media`. The file travels base64-encoded in `content`, and `types` sets the
image roles (`image`, `small_image`, `thumbnail`, `swatch_image`). A product image doesn't fit on the curl command
line once it is encoded, so write the body to a file and send that file:

```bash
IMAGE=$(base64 < front.png | tr -d '\n')
printf '{"entry": {"media_type": "image", "label": "Front view", "position": 1, "disabled": false,
  "types": ["image", "small_image", "thumbnail"],
  "content": {"base64_encoded_data": "%s", "type": "image/png", "name": "front.png"}}}' "$IMAGE" > entry.json

curl -s -X POST "$BASE/all/V1/products/TEST-002/media" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d @entry.json
```

The response is the ID of the new gallery entry as a JSON string, such as `"101"`. Mage-OS stores the file under
`pub/media/catalog/product/f/r/front.png`, or as `front_1.png` if that name is taken.

- `GET /V1/products/:sku/media` lists the entries, each with its file content in base64.
  `PUT /V1/products/:sku/media/:entryId` and `DELETE /V1/products/:sku/media/:entryId` change or remove one.
- The same entries can go into `media_gallery_entries` of the product body when you create a product with
  `POST /V1/products`.
- In an update, `media_gallery_entries` stands for the whole gallery: existing images that the list leaves out are
  deleted, unless the list also adds a new image, and the roles of all images are reset to the `types` in the list. To
  add or change one image, use the media routes.

## Stock and prices

Mage-OS ships Multi-Source Inventory (MSI). Stock is kept per source in source items; an installation with one
warehouse has the source `default`. Set quantities with `POST /V1/inventory/source-items`:

```bash
curl -s -X POST "$BASE/V1/inventory/source-items" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "sourceItems": [
      {"sku": "TEST-001", "source_code": "default", "quantity": 25, "status": 1},
      {"sku": "TEST-002", "source_code": "default", "quantity": 0, "status": 0}
    ]
  }'
```

- The call creates or updates the source items and returns an empty array, `[]`. `status` `1` means in stock.
- It doesn't check that the SKU exists: a mistyped SKU creates a source item for a product that isn't there. An
  unknown `source_code` fails with HTTP 400 and `Could not save Source Item`.
- Send `source_code` exactly as `GET /V1/inventory/sources` returns it. See
  [Upper and lower case in source codes](#content-upper-and-lower-case-in-source-codes).
- `GET /V1/inventory/source-items` with `searchCriteria`, for example on `sku`, reads them.
- The routes require `Magento_InventoryApi::stock_source_item_assign` to write and `Magento_InventoryApi::source` to
  read.

The quantity a customer can still buy is the salable quantity: the quantity of all sources of a stock minus the
reservations of orders that haven't shipped yet. Read it for a stock; `GET /V1/inventory/stock-resolver/website/base`
returns the stock of the website with the code `base` (stock `1`, **Default Stock**, on a new installation):

```bash
curl -s "$BASE/V1/inventory/get-product-salable-quantity/TEST-001/1" -H "Authorization: Bearer $TOKEN"
```

The response is a number, such as `25`. An order lowers the salable quantity at once, through a reservation; the
source quantity drops only when the order ships. `GET /V1/inventory/is-product-salable/:sku/:stockId` returns `true`
or `false`. Both routes require `Magento_InventorySalesApi::stock`.

Change the prices of many products in one call with `POST /V1/products/base-prices`. `store_id` `0` sets the default
price:

```bash
curl -s -X POST "$BASE/V1/products/base-prices" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"prices": [{"sku": "TEST-001", "price": 18.5, "store_id": 0}, {"sku": "TEST-002", "price": 9.0, "store_id": 0}]}'
```

The response lists the rows that failed and is `[]` when all were saved. Valid rows are saved even when others fail,
and the status stays 200:

```json
[{"message":"Invalid attribute %fieldName = %fieldValue.","parameters":["SKU","MISSING-SKU"]}]
```

Tier prices work the same way. `POST /V1/products/tier-prices` adds or updates them, `PUT /V1/products/tier-prices`
replaces all tier prices of the SKUs in the request, and `POST /V1/products/tier-prices-information` with
`{"skus": [...]}` reads them. `price_type` is `fixed` for a price or `discount` for a percentage, and
`customer_group` takes the group's name or `ALL GROUPS`:

```bash
curl -s -X POST "$BASE/V1/products/tier-prices" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "prices": [
      {"sku": "TEST-001", "price": 16.5, "price_type": "fixed", "website_id": 0, "customer_group": "ALL GROUPS", "quantity": 10},
      {"sku": "TEST-001", "price": 10, "price_type": "discount", "website_id": 0, "customer_group": "Wholesale", "quantity": 1}
    ]
  }'
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, adding or deleting a tier price fails with HTTP 500 if the group's name has letters such as
> `Ä` and you write them in the other case, for example `ärzte` for the group `Ärzte`. Use the name as it is saved. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/685) is unreleased.

The price routes require `Magento_Catalog::catalog`.

### Upper and lower case in source codes

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a source item sent with `Warehouse_Bravo` for the source `warehouse_bravo` is stored as
> `Warehouse_Bravo` ([magento2#38488](https://github.com/magento/magento2/issues/38488)). In a store with several
> sources, the product grid in the Admin then fails with HTTP 400, and so do the product pickers of grouped and bundle
> products. The [fix on `main`](https://github.com/mage-os/mageos-inventory/pull/25) is unreleased.

On these releases, a quantity sent for `Default` also never reaches the salable quantity of **Default Stock**, and a
transfer from `default` to `Default` with `POST /V1/inventory/bulk-product-source-transfer` sets the quantity to 0.

This query lists the affected source items:

```sql
SELECT item.sku, item.source_code AS stored_code, source.source_code AS correct_code
FROM inventory_source_item AS item
JOIN inventory_source AS source ON source.source_code = item.source_code
WHERE CAST(item.source_code AS BINARY) <> CAST(source.source_code AS BINARY);
```

To repair one, delete it with `POST /V1/inventory/source-items-delete` and save it again with the correct code. Saving
it without deleting it first keeps the wrong spelling. Between the two calls, the source has no stock of the product.

With the fix, the routes that save, delete, assign, unassign or transfer source items use the spelling of the source,
and `setup:upgrade` corrects the existing rows. Two things are left to do or to watch:

- Run the query before you upgrade and note the SKUs whose correct code is `default`. `setup:upgrade` corrects their
  code, but the salable quantity of **Default Stock** keeps the old value. Save the quantity of these products again.
- `POST /V1/inventory/low-quantity-notification` and `POST /V1/inventory/stock-source-links` still store the code as
  sent ([mageos-inventory#28](https://github.com/mage-os/mageos-inventory/issues/28)). Use the exact spelling there.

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

## Carts and checkout

Storefronts usually build carts with [GraphQL](/docs/{{version}}/graphql-apis#content-carts-and-checkout). Over REST, a
guest order takes five calls without a token. `POST /V1/guest-carts` returns a masked cart ID, which the other routes
take as `:cartId`:

```bash
CART=$(curl -s -X POST "$BASE/V1/guest-carts" | tr -d '"')

curl -s -X POST "$BASE/V1/guest-carts/$CART/items" \
  -H "Content-Type: application/json" \
  -d '{"cartItem": {"sku": "TEST-001", "qty": 2}}'
```

```json
{"item_id":161,"sku":"TEST-001","qty":2,"name":"Test product","price":18.5,"product_type":"simple","quote_id":"81"}
```

List the shipping methods for the destination:

```bash
curl -s -X POST "$BASE/V1/guest-carts/$CART/estimate-shipping-methods" \
  -H "Content-Type: application/json" \
  -d '{"address": {"country_id": "DE", "postcode": "10115"}}'
```

```json
[{"carrier_code":"flatrate","method_code":"flatrate","carrier_title":"Flat Rate","method_title":"Fixed","amount":10,"base_amount":10,"available":true,"error_message":"","price_excl_tax":10,"price_incl_tax":10}]
```

Set the addresses and the shipping method. The response contains the available payment methods and the totals:

```bash
curl -s -X POST "$BASE/V1/guest-carts/$CART/shipping-information" \
  -H "Content-Type: application/json" \
  -d '{
    "addressInformation": {
      "shipping_address": {
        "firstname": "Jane", "lastname": "Doe", "street": ["Example Street 1"], "city": "Berlin",
        "postcode": "10115", "country_id": "DE", "telephone": "0123456789", "email": "jane.doe@example.com"
      },
      "billing_address": {
        "firstname": "Jane", "lastname": "Doe", "street": ["Example Street 1"], "city": "Berlin",
        "postcode": "10115", "country_id": "DE", "telephone": "0123456789", "email": "jane.doe@example.com"
      },
      "shipping_carrier_code": "flatrate",
      "shipping_method_code": "flatrate"
    }
  }'
```

```json
{
    "payment_methods": [{"code": "checkmo", "title": "Check / Money order"}],
    "totals": {"grand_total": 47, "subtotal": 37, "shipping_amount": 10, "quote_currency_code": "USD"}
}
```

Place the order with a payment method. The response is the order's entity ID as a JSON string, such as `"81"`:

```bash
curl -s -X POST "$BASE/V1/guest-carts/$CART/payment-information" \
  -H "Content-Type: application/json" \
  -d '{"email": "jane.doe@example.com", "paymentMethod": {"method": "checkmo"}}'
```

A customer runs the same sequence with a customer token and `mine` in place of `guest-carts/:cartId`, and without
`email`:

| Step | Guest | Customer |
|---|---|---|
| Create a cart | `POST /V1/guest-carts` | `POST /V1/carts/mine` |
| Add an item | `POST /V1/guest-carts/:cartId/items` | `POST /V1/carts/mine/items` |
| List shipping methods | `POST /V1/guest-carts/:cartId/estimate-shipping-methods` | `POST /V1/carts/mine/estimate-shipping-methods` |
| Set addresses and shipping method | `POST /V1/guest-carts/:cartId/shipping-information` | `POST /V1/carts/mine/shipping-information` |
| Place the order | `POST /V1/guest-carts/:cartId/payment-information` | `POST /V1/carts/mine/payment-information` |

## Orders

List orders with `GET /V1/orders` and `searchCriteria`. This request returns the pending orders since December 1st,
oldest first, with only the fields an export needs:

```bash
curl -s -G "$BASE/V1/orders" -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][field]=status" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][value]=pending" \
  --data-urlencode "searchCriteria[filter_groups][1][filters][0][field]=created_at" \
  --data-urlencode "searchCriteria[filter_groups][1][filters][0][value]=2026-12-01 00:00:00" \
  --data-urlencode "searchCriteria[filter_groups][1][filters][0][condition_type]=gteq" \
  --data-urlencode "searchCriteria[sortOrders][0][field]=created_at" \
  --data-urlencode "searchCriteria[sortOrders][0][direction]=ASC" \
  --data-urlencode "searchCriteria[pageSize]=50" \
  --data-urlencode "searchCriteria[currentPage]=1" \
  --data-urlencode "fields=items[entity_id,increment_id,status,grand_total,customer_email],total_count"
```

```json
{"items":[{"customer_email":"jane.doe@example.com","entity_id":81,"grand_total":47,"increment_id":"000000001","status":"pending"},{"customer_email":"jane.doe@example.com","entity_id":82,"grand_total":23.5,"increment_id":"000000002","status":"pending"}],"total_count":2}
```

Read one order by its entity ID, not its increment ID, with `GET /V1/orders/:id`. The examples below use order `81`
from the guest checkout above and order `82`, which a customer placed. The order lines are in `items`; their
`item_id` is the `order_item_id` that partial invoices and shipments take. The order routes:

| Route | Does | ACL resource |
|---|---|---|
| `GET /V1/orders`, `GET /V1/orders/:id` | List and read orders | `Magento_Sales::actions_view` |
| `POST /V1/order/:orderId/invoice` | Invoice the order | `Magento_Sales::invoice` |
| `POST /V1/order/:orderId/ship` | Ship the order, with tracking numbers | `Magento_Sales::ship` |
| `POST /V1/orders/:id/comments` | Add a comment to the order history | `Magento_Sales::comment` |
| `POST /V1/orders/:id/cancel` | Cancel the order | `Magento_Sales::cancel` |
| `POST /V1/order/:orderId/refund` | Create an offline credit memo | `Magento_Sales::creditmemo` |

Invoice the whole order and capture the payment; the response is the invoice ID, such as `"1"`. Without `items`, all
order lines are invoiced:

```bash
curl -s -X POST "$BASE/V1/order/81/invoice" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"capture": true, "notify": false}'
```

Ship it with a tracking number; the response is the shipment ID. `notify: true` emails the customer:

```bash
curl -s -X POST "$BASE/V1/order/81/ship" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "items": [{"order_item_id": 161, "qty": 2}],
    "tracks": [{"track_number": "TRACK-0001", "title": "DHL", "carrier_code": "custom"}],
    "notify": false
  }'
```

The order is now `complete`. A second invoice or shipment fails with HTTP 400 and a validation message, such as
`Shipment Document Validation Error(s):` followed by `The order does not allow a shipment to be created.`

> **Note**
> `complete` and `closed` don't always mean that everything is paid. Check `total_due` before your integration relies
> on them. While an invoice is pending, created in the Admin with **Not Capture**, the order should stay in
> `processing`. In Mage-OS 4.0.0 to 4.2.0, it doesn't when less than 1.00 is due. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/820) is unreleased. Refunds, and invoices created
> through the REST API, still ignore the pending invoice at any amount, see
> [#832](https://github.com/mage-os/mageos-magento2/issues/832).

Add a comment that the customer doesn't see, for example the order number in your ERP; the response is `true`:

```bash
curl -s -X POST "$BASE/V1/orders/82/comments" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"statusHistory": {"comment": "Exported to the ERP as SO-1001.", "is_customer_notified": 0, "is_visible_on_front": 0}}'
```

Cancel an order that hasn't been invoiced or shipped:

```bash
curl -s -X POST "$BASE/V1/orders/82/cancel" -H "Authorization: Bearer $TOKEN"
```

The response is `true`. For an order that can't be canceled, such as a complete one, it is `false`, still with HTTP
200, so check the body.

## Errors and HTTP status codes

Most REST errors return a JSON body with a `message`. Use the values in
`parameters` to fill placeholders such as `%1` or `%fieldName`.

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
| 500 | An unexpected exception or a fatal PHP error. |

If a production store returns HTTP 500 with a report ID, the message tells
you where to look on the server.

- For `Internal Error. Details are available in Magento log file.`, search for
  the `webapi-...` report ID in `var/log/exception.log`. See
  [Logging](/docs/{{version}}/logging).
- For `Server internal error. See details in report api/<id>`, open
  `var/report/api/<id>`. The web API shutdown handler writes this report for
  a fatal PHP error. In JSON, the message is in `messages.error[0].message`.

> **Note**
> A 401 for a token that works on other routes means the token's admin role or integration lacks the ACL resource of
> this route. The resource of every route is in the module's `etc/webapi.xml`; see
> [webapi.xml](/docs/{{version}}/webapi_xml).

## Related pages

- [Web API overview](/docs/{{version}}/web-api-overview): authentication, store codes and `searchCriteria`.
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint): expose your own service over REST.
- [webapi.xml](/docs/{{version}}/webapi_xml): routes and their ACL resources.
- [GraphQL APIs](/docs/{{version}}/graphql-apis): the API for storefronts, including carts and checkout.
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml): how modules add fields to
  `extension_attributes`.
