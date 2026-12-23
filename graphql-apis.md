---
description: Use the Mage-OS GraphQL API for products, customers and checkout, cache queries, and add your own queries, mutations and batch resolvers with tests.
keywords: Mage-OS GraphQL, products query, price_range, custom_attributesV2, generateCustomerToken, createCustomerV2, createGuestCart, placeOrder, GraphQL mutation, input type, user_errors, GraphQL caching, X-Magento-Cache-Id, graphql_query_resolver_result, BatchResolverInterface, schema.graphqls, ResolverInterface, GraphQlAbstract
---

# GraphQL APIs

[TOC]

Mage-OS serves GraphQL at `https://example.com/graphql`. GraphQL is built for storefronts: catalog, cart, checkout and
customer accounts. Back-office tasks such as managing products or orders go through [REST](/docs/{{version}}/rest-apis);
the [Web API overview](/docs/{{version}}/web-api-overview) compares the APIs.

## Browse the schema

Open the [interactive GraphQL reference](/graphql/index.html) to search by query, mutation or type.
Select [products](/graphql/index.html#Query.products) and follow `ProductAttributeFilterInput` to see
the available filters. For [placeOrder](/graphql/index.html#Mutation.placeOrder), follow `PlaceOrderInput`
to find the required `cart_id`. A type ending in `!` is non-null and square brackets denote a list.

The reference uses a snapshot of a clean Mage-OS 4.2.0 installation. It includes deprecated fields and
their replacements where specified. It sends no requests to your store. Extensions and product attributes
can change the schema. Use [introspection](#content-query-limits) on your
development installation to check the fields your storefront can use.

## Send a request

Send a POST request with a JSON body that contains `query` and, optionally, `variables`. The
`Content-Type: application/json` header is required; without it the request fails with HTTP 415 and
`Request content type must be application/json`.

```bash
curl -s -X POST "https://example.com/graphql" \
  -H "Content-Type: application/json" \
  -d '{"query": "query ($sku: String) { products(filter: {sku: {eq: $sku}}) { items { uid sku name } } }", "variables": {"sku": "TEST-001"}}'
```

The response lists the matching products under `data.products.items`, each with its `uid`, `sku` and `name`.

Queries can also be sent with GET, which is the only way to get cached responses. Mutations must use POST; a mutation
sent with GET fails with HTTP 405 and `Mutation requests allowed only for POST requests`.

```bash
curl -s -G "https://example.com/graphql" \
  --data-urlencode 'query=query ($sku: String) { products(filter: {sku: {eq: $sku}}) { items { uid sku name } } }' \
  --data-urlencode 'variables={"sku": "TEST-001"}'
```

**Unreleased.** On `main`, queries can also be
[sent with QUERY](https://github.com/mage-os/mageos-magento2/pull/480), the HTTP method of RFC 10008. It takes the same
JSON body and `Content-Type` as POST, so a long query doesn't have to fit into the URL. Mutations fail with HTTP 405, as
with GET. In Mage-OS 4.0.0 to 4.2.0, a QUERY request returns HTTP 200 with an empty body.

```bash
curl -s -X QUERY "https://example.com/graphql" \
  -H "Content-Type: application/json" \
  -d '{"query": "{ storeConfig { store_code } }"}'
```

```text
{"data":{"storeConfig":{"store_code":"default"}}}
```

These request headers change the context of a query:

| Header | Effect |
|---|---|
| `Authorization: Bearer <token>` | Runs the request as the customer the token belongs to |
| `Store: <store_code>` | Uses that store view instead of the default store view |
| `Content-Currency: <currency_code>` | Returns prices in that currency, for example `EUR`. It must be one of the store view's allowed currencies; otherwise the request fails with `Please correct the target currency`. |

## Query products

The `products` query needs a `search` argument, a `filter` argument, or both. Without them the response contains the
error `'search' or 'filter' input argument is required.`

A full-text search with prices and paging:

```graphql
{
  products(search: "shirt", pageSize: 10, currentPage: 1) {
    total_count
    items {
      uid
      sku
      name
      price_range {
        minimum_price {
          regular_price {
            value
            currency
          }
          final_price {
            value
            currency
          }
        }
      }
    }
    page_info {
      current_page
      page_size
      total_pages
    }
  }
}
```

A filter on several SKUs, sorted by name, with the SKUs passed as a variable:

```graphql
query ProductsBySku($skus: [String]) {
  products(filter: { sku: { in: $skus } }, sort: { name: ASC }) {
    items {
      uid
      sku
      name
    }
  }
}
```

```json
{"skus": ["TEST-001", "TEST-002"]}
```

- Use `uid` to identify products; `id` is deprecated. Use `price_range` for prices; `price` is deprecated.
  `final_price` is the price after discounts.
- `filter` accepts `sku`, `category_uid`, and the attributes that are used in layered navigation or are both searchable
  and visible in advanced search. `sku` and select attributes take `eq` or `in`, text attributes such as `name` take
  `match`, and `price` takes `from` and `to`.
- `sort` accepts `relevance`, `position` and attributes marked as used for sorting in product listings (`name` and
  `price` by default).
- `pageSize` defaults to 20. There is no upper limit unless you enable **GraphQl Input Limits** under
  **Stores > Configuration > Services > Magento Web API** (`graphql/validation/input_limit_enabled` and
  `graphql/validation/maximum_page_size`).

### Custom attributes

Product attributes that you create, such as `vendor_material`, become fields of `ProductInterface` when at least one
of these properties is on: **Comparable on Storefront**, **Use in Layered Navigation**, **Use in Search Results
Layered Navigation**, **Visible on Catalog Pages on Storefront**, **Used in Product Listing** or **Used for Sorting in
Product Listing**. Setting `web_api/graphql/include_dynamic_attributes_as_entity_type_fields` (default `1`) to `0`
turns this off. Run `bin/magento cache:flush` after you add an attribute. These fields are deprecated, and a select
attribute returns the option ID, not its label. `custom_attributesV2` returns the label too:

```graphql
{
  products(filter: { sku: { eq: "TEST-001" } }) {
    items {
      sku
      vendor_material
      custom_attributesV2(filters: { is_visible_on_front: true }) {
        items {
          code
          ... on AttributeValue {
            value
          }
          ... on AttributeSelectedOptions {
            selected_options {
              label
              value
            }
          }
        }
      }
    }
  }
}
```

```json
{"data":{"products":{"items":[{"sku":"TEST-001","vendor_material":281,"custom_attributesV2":{"items":[{"code":"vendor_material","selected_options":[{"label":"Wool","value":"281"}]}]}}]}}}
```

`items` is a list of `AttributeValueInterface`. An interface in the schema has a `@typeResolver(class: "...")`
directive that names a class implementing `Magento\Framework\GraphQl\Query\Resolver\TypeResolverInterface`. Its
`resolveType(array $data)` method returns the name of the concrete type for each resolved value, here
`AttributeSelectedOptions` for select attributes and `AttributeValue` for the others
(`Magento\EavGraphQl\Model\TypeResolver\AttributeValue`). Clients select the fields of each type with inline
fragments (`... on AttributeValue`), as above. Declare an interface with `@typeResolver` in your own schema only when a
field returns different types; for one type, a plain `type` is enough.

## Query limits

Every query is checked against a maximum depth of 20 and a maximum complexity of 1000. A query above a limit fails
with `Max query depth should be 20 but got 21.` or `Max query complexity should be 1000 but got <n>.` The limits are
the `queryDepth` and `queryComplexity` arguments of `Magento\Framework\GraphQl\Query\QueryComplexityLimiter` in the
`etc/di.xml` of `Magento_GraphQl`; a `<type>` with other values in your module's `etc/di.xml` changes them. The
**GraphQl Input Limits** group also limits the number of aliases (`graphql/validation/alias_limit_enabled`, on by
default with 10 aliases: `Max Aliases in query should be 10 but got 11.`) and the query length
(`graphql/validation/query_length_limit_enabled`, on by default with 1,048,576 characters).

None of these limits is checked in developer mode, so test large queries in default or production mode: a query
with a depth of 29 runs in developer mode and fails with `Max query depth should be 20 but got 29.` in default mode.

Introspection queries, which return the whole schema, are allowed. To turn them off in production, set
`'graphql' => ['disable_introspection' => true]` in `app/etc/env.php`.

## Customer accounts

Create an account with `createCustomerV2`; `createCustomer` is deprecated:

```graphql
mutation {
  createCustomerV2(
    input: {
      firstname: "Jane"
      lastname: "Doe"
      email: "jane.doe@example.com"
      password: "A-strong-passw0rd"
    }
  ) {
    customer {
      firstname
      lastname
      email
    }
  }
}
```

Get a customer token:

```graphql
mutation {
  generateCustomerToken(email: "jane.doe@example.com", password: "A-strong-passw0rd") {
    token
  }
}
```

Catalog and CMS queries need no token. Queries and mutations for the customer's own data, such as `customer`, need the
token in the `Authorization` header:

```bash
curl -s -X POST "https://example.com/graphql" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $CUSTOMER_TOKEN" \
  -d '{"query": "{ customer { firstname lastname email } }"}'
```

`mutation { revokeCustomerToken { result } }`, sent with the token, signs the customer out. After that, every request
that still sends the token fails with HTTP 401 and `User token has been revoked`. If reCAPTCHA is enabled for customer
login or account creation, these mutations also need an `X-ReCaptcha` header.

## Carts and checkout

A storefront builds the cart and places the order with mutations. A guest checkout takes four requests. Send them with
the masked cart ID as the variable `cartId`:

1. Create a cart. Its `id` is the masked cart ID that the other cart mutations take:

   ```graphql
   mutation {
     createGuestCart {
       cart {
         id
       }
     }
   }
   ```

2. Add products. Problems with single items come back in `user_errors`, not in `errors`, for example
   `{"code": "PRODUCT_NOT_FOUND", "message": "Could not find a product with SKU \"MISSING-SKU\""}`:

   ```graphql
   mutation ($cartId: String!) {
     addProductsToCart(cartId: $cartId, cartItems: [{ sku: "TEST-001", quantity: 2 }]) {
       cart {
         items {
           uid
           product {
             sku
           }
           quantity
         }
       }
       user_errors {
         code
         message
       }
     }
   }
   ```

3. Set the guest's email address and the addresses. The response lists the shipping methods for the address, such as
   `{"carrier_code": "flatrate", "method_code": "flatrate", "amount": {"value": 10, "currency": "USD"}}`:

   ```graphql
   mutation ($cartId: String!) {
     setGuestEmailOnCart(input: { cart_id: $cartId, email: "jane.doe@example.com" }) {
       cart {
         email
       }
     }
     setShippingAddressesOnCart(
       input: {
         cart_id: $cartId
         shipping_addresses: [
           {
             address: {
               firstname: "Jane"
               lastname: "Doe"
               street: ["Example Street 1"]
               city: "Berlin"
               postcode: "10115"
               country_code: "DE"
               telephone: "0123456789"
             }
           }
         ]
       }
     ) {
       cart {
         shipping_addresses {
           available_shipping_methods {
             carrier_code
             method_code
             amount {
               value
               currency
             }
           }
         }
       }
     }
     setBillingAddressOnCart(input: { cart_id: $cartId, billing_address: { same_as_shipping: true } }) {
       cart {
         billing_address {
           city
         }
       }
     }
   }
   ```

4. Set the shipping and payment methods and place the order. Mutations in one request run one after the other, in
   the order of the request:

   ```graphql
   mutation ($cartId: String!) {
     setShippingMethodsOnCart(
       input: { cart_id: $cartId, shipping_methods: [{ carrier_code: "flatrate", method_code: "flatrate" }] }
     ) {
       cart {
         prices {
           grand_total {
             value
             currency
           }
         }
       }
     }
     setPaymentMethodOnCart(input: { cart_id: $cartId, payment_method: { code: "checkmo" } }) {
       cart {
         selected_payment_method {
           code
         }
       }
     }
     placeOrder(input: { cart_id: $cartId }) {
       orderV2 {
         number
       }
       errors {
         code
         message
       }
     }
   }
   ```

   ```json
   {"data":{"setShippingMethodsOnCart":{"cart":{"prices":{"grand_total":{"value":47,"currency":"USD"}}}},"setPaymentMethodOnCart":{"cart":{"selected_payment_method":{"code":"checkmo"}}},"placeOrder":{"orderV2":{"number":"000000003"},"errors":null}}}
   ```

A logged-in customer sends the customer token with every request, gets the cart ID from `{ customerCart { id } }`
instead of `createGuestCart`, and leaves out `setGuestEmailOnCart`. `createEmptyCart` and
`setPaymentMethodAndPlaceOrder` are deprecated, and so is `order` in the `placeOrder` response; use `orderV2`.

## Errors

Errors are returned in an `errors` array next to `data`. Fields that resolved without an error are still returned in
`data`. Each error has a `message` and a category in `extensions.category`: `graphql-input`,
`graphql-no-such-entity`, `graphql-authentication`, `graphql-authorization` or `graphql-already-exists`.

```json
{
  "errors": [
    {
      "message": "The product \"MISSING-SKU\" does not exist.",
      "extensions": {
        "category": "graphql-no-such-entity"
      },
      "locations": [
        {
          "line": 2,
          "column": 3
        }
      ],
      "path": [
        "vendorProductSummary"
      ]
    }
  ],
  "data": {
    "vendorProductSummary": null
  }
}
```

## Caching

Mage-OS caches GraphQL responses in the full page cache, that is, in Varnish or the built-in cache:

- Only GET requests are cached. POST requests and mutations never are, and neither are QUERY requests on `main`.
- Each query field decides with the `@cache` directive. A field with `@cache(cacheIdentity: "...")` adds cache tags to
  the response, so the response is purged when one of the tagged entities changes. A field with
  `@cache(cacheable: false)`, such as `customer`, makes the whole response uncacheable.
- Mage-OS sends cacheable responses to the cache with a public `Cache-Control` header and their cache tags in
  `X-Magento-Tags`. The Varnish configuration of Mage-OS removes `X-Magento-Tags` and sends the client
  `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`; its `X-Magento-Cache-Debug` header shows `HIT` or
  `MISS`. The full page cache type must be enabled.
- Query responses carry an `X-Magento-Cache-Id` header that identifies the context: store, currency, customer group,
  customer tax rate and login state. Store the latest value and send it back as a request header on later GET
  requests. Varnish adds it, together with the `Store` and `Content-Currency` headers, to the cache key, so customers
  in different groups get different cached responses. The Varnish configuration of Mage-OS 4.2 passes authenticated
  GraphQL requests without an `X-Magento-Cache-Id` header to the backend uncached.

## Add your own query

A module adds to the schema with an `etc/schema.graphqls` file, described on
[schema.graphqls](/docs/{{version}}/schema_graphqls). Mage-OS merges the files of all enabled modules into one schema.
This example adds a `vendorProductSummary` query to a module `Vendor_Module`:

```text
app/code/Vendor/Module/
├── etc/
│   ├── module.xml
│   └── schema.graphqls
├── Model/
│   └── Resolver/
│       ├── ProductSummary.php
│       └── ProductSummary/
│           └── Identity.php
└── registration.php
```

`registration.php` registers the module as usual; see
[Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-register-the-module). `etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Catalog"/>
            <module name="Magento_GraphQl"/>
        </sequence>
    </module>
</config>
```

### Declare the schema

`etc/schema.graphqls` adds a field to the `Query` type and declares the type it returns. The directives connect the
schema to PHP:

- `@resolver(class: "...")` names the class that returns the data. Escape backslashes in class names.
- `@cache(cacheIdentity: "...")` names the class that turns the result into cache tags.
- `@doc(description: "...")` documents a field for GraphQL clients.

```graphql
type Query {
    vendorProductSummary(
        sku: String! @doc(description: "The SKU of the product.")
    ): VendorProductSummary
        @resolver(class: "Vendor\\Module\\Model\\Resolver\\ProductSummary")
        @cache(cacheIdentity: "Vendor\\Module\\Model\\Resolver\\ProductSummary\\Identity")
        @doc(description: "Return a short summary of an enabled product.")
}

type VendorProductSummary @doc(description: "A short summary of a product.") {
    sku: String! @doc(description: "The product SKU.")
    name: String @doc(description: "The product name in the current store view.")
    type_id: String @doc(description: "The product type, such as simple or configurable.")
}
```

### Write the resolver

A resolver implements `Magento\Framework\GraphQl\Query\ResolverInterface`. Its only method has this signature in
Mage-OS 4.2:

```php
public function resolve(
    Field $field,
    $context,
    ResolveInfo $info,
    ?array $value = null,
    ?array $args = null
);
```

`$args` holds the query arguments, `$value` the result of the parent field, and `$context` the request context. Keep
`$context` untyped in your class, as in the interface. Return an array whose keys match the field names of the type;
extra keys, such as `entity_id` below, aren't sent to the client but are passed to the identity class.

`$context` implements `Magento\GraphQl\Model\Query\ContextInterface`. `$context->getUserId()` returns the customer ID
of the token, `$context->getExtensionAttributes()->getIsCustomer()` whether the request carries a customer token, and
`$context->getExtensionAttributes()->getStore()` the store view of the request. A resolver for customer-only data
throws `Magento\Framework\GraphQl\Exception\GraphQlAuthorizationException` when `getIsCustomer()` is false; the
client then gets an error with the category `graphql-authorization`.

`Model/Resolver/ProductSummary.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver;

use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Catalog\Model\Product\Visibility;
use Magento\Framework\Exception\NoSuchEntityException;
use Magento\Framework\GraphQl\Config\Element\Field;
use Magento\Framework\GraphQl\Exception\GraphQlInputException;
use Magento\Framework\GraphQl\Exception\GraphQlNoSuchEntityException;
use Magento\Framework\GraphQl\Query\ResolverInterface;
use Magento\Framework\GraphQl\Schema\Type\ResolveInfo;

class ProductSummary implements ResolverInterface
{
    public function __construct(
        private readonly ProductRepositoryInterface $productRepository
    ) {
    }

    /**
     * @inheritdoc
     */
    public function resolve(
        Field $field,
        $context,
        ResolveInfo $info,
        ?array $value = null,
        ?array $args = null
    ): array {
        $sku = trim((string) ($args['sku'] ?? ''));
        if ($sku === '') {
            throw new GraphQlInputException(__('Specify the "sku" argument.'));
        }

        try {
            $product = $this->productRepository->get($sku);
        } catch (NoSuchEntityException $exception) {
            throw new GraphQlNoSuchEntityException(__('The product "%1" does not exist.', $sku), $exception);
        }

        if ((int) $product->getVisibility() === Visibility::VISIBILITY_NOT_VISIBLE) {
            throw new GraphQlNoSuchEntityException(__('The product "%1" does not exist.', $sku));
        }

        return [
            'entity_id' => (int) $product->getId(),
            'sku' => $product->getSku(),
            'name' => $product->getName(),
            'type_id' => $product->getTypeId(),
        ];
    }
}
```

The product is loaded in the store view of the request, so `name` is the store view's value. In the GraphQL area,
`Magento_CatalogGraphQl` adds a plugin to `ProductRepositoryInterface::get()`
(`Magento\CatalogGraphQl\Plugin\AvailableProductsFilter`). It throws a `NoSuchEntityException` for a disabled product
and for a product that isn't assigned to the website of the request, so `get()` returns only products the storefront
may show. The plugin doesn't check the visibility, so the resolver rejects products that are
**Not Visible Individually** itself. It covers only `get()`, not `getById()` or `getList()`.

### Add cache tags

The identity class implements `Magento\Framework\GraphQl\Query\Resolver\IdentityInterface`. It returns the cache tags
for the resolved data. `cat_p_<id>` is the tag that Mage-OS cleans when a product is saved, so a cached response is
purged when its product changes.

`Model/Resolver/ProductSummary/Identity.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver\ProductSummary;

use Magento\Catalog\Model\Product;
use Magento\Framework\GraphQl\Query\Resolver\IdentityInterface;

class Identity implements IdentityInterface
{
    /**
     * @inheritdoc
     */
    public function getIdentities(array $resolvedData): array
    {
        if (empty($resolvedData['entity_id'])) {
            return [];
        }

        return [Product::CACHE_TAG . '_' . $resolvedData['entity_id']];
    }
}
```

Data that must never be cached, such as anything specific to the logged-in customer, gets `@cache(cacheable: false)`
instead of an identity.

### Enable and test

```bash
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
bin/magento cache:flush
```

Run `bin/magento cache:flush` again after every change to `schema.graphqls`. Then send the query:

```bash
curl -s -X POST "https://example.com/graphql" \
  -H "Content-Type: application/json" \
  -d '{"query": "{ vendorProductSummary(sku: \"TEST-001\") { sku name type_id } }"}'
```

The response holds the product's SKU, its name in the store view and its type under `data.vendorProductSummary`. For
a SKU that doesn't exist, `data.vendorProductSummary` is `null` and `errors` holds the message shown under
[Errors](/docs/{{version}}/graphql-apis#content-errors).

### Add a field to an existing type

To add a field to every product type, extend `ProductInterface` in your `schema.graphqls`. Mage-OS copies interface
fields to all types that implement the interface, such as `SimpleProduct` and `ConfigurableProduct`:

```graphql
interface ProductInterface {
    vendor_badge: String
        @doc(description: "A badge label for product listings.")
        @resolver(class: "Vendor\\Module\\Model\\Resolver\\ProductBadge")
}
```

The resolver receives the product model in `$value['model']`. `Model/Resolver/ProductBadge.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Framework\GraphQl\Config\Element\Field;
use Magento\Framework\GraphQl\Query\ResolverInterface;
use Magento\Framework\GraphQl\Schema\Type\ResolveInfo;

class ProductBadge implements ResolverInterface
{
    /**
     * @inheritdoc
     */
    public function resolve(
        Field $field,
        $context,
        ResolveInfo $info,
        ?array $value = null,
        ?array $args = null
    ): ?string {
        $product = $value['model'] ?? null;
        if (!$product instanceof ProductInterface) {
            return null;
        }

        return $product->getTypeId() === 'configurable' ? 'More options' : null;
    }
}
```

Fields added this way are cached together with the `products` query, which already tags the response with its
products.

## Add a mutation

Mutations are fields of the `Mutation` type. A mutation usually takes one `input` argument and returns an output type
that reports problems the user can fix in a `user_errors` list, as `addProductsToCart` does. This example lets a
logged-in customer subscribe to the back-in-stock email of `Magento_ProductAlert`, which has no GraphQL mutation in
Mage-OS 4.1. Add `<module name="Magento_ProductAlert"/>` to the `<sequence>` in `etc/module.xml`, and add the mutation
and its types to `etc/schema.graphqls`:

```graphql
type Mutation {
    vendorSubscribeToStockAlert(
        input: VendorSubscribeToStockAlertInput! @doc(description: "The product to watch.")
    ): VendorSubscribeToStockAlertOutput
        @resolver(class: "Vendor\\Module\\Model\\Resolver\\SubscribeToStockAlert")
        @doc(description: "Email the customer when an out-of-stock product is back in stock.")
}

input VendorSubscribeToStockAlertInput @doc(description: "The product to watch.") {
    sku: String! @doc(description: "The SKU of the product.")
}

type VendorSubscribeToStockAlertOutput @doc(description: "The result of a stock alert subscription.") {
    subscribed: Boolean! @doc(description: "Whether the customer is now subscribed.")
    user_errors: [VendorStockAlertUserError!]! @doc(description: "Problems the customer can fix.")
}

type VendorStockAlertUserError @doc(description: "A problem with the input.") {
    code: VendorStockAlertErrorCode! @doc(description: "The error code.")
    message: String! @doc(description: "A message for the customer.")
}

enum VendorStockAlertErrorCode @doc(description: "Why the subscription was refused.") {
    PRODUCT_NOT_FOUND
    PRODUCT_IN_STOCK
}
```

- An `input` type holds the fields of an argument. Mage-OS checks the input against the schema before the resolver
  runs: a request without `sku` fails with `Field VendorSubscribeToStockAlertInput.sku of required type String! was
  not provided.`, and an unknown field such as `qty` with
  `Field "qty" is not defined by type "VendorSubscribeToStockAlertInput".` These errors have no `extensions.category`.
- An `enum` allows only the listed values. The resolver returns a value as a string, such as `'PRODUCT_IN_STOCK'`.

`Model/Resolver/SubscribeToStockAlert.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver;

use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Framework\Exception\NoSuchEntityException;
use Magento\Framework\GraphQl\Config\Element\Field;
use Magento\Framework\GraphQl\Exception\GraphQlAuthorizationException;
use Magento\Framework\GraphQl\Exception\GraphQlInputException;
use Magento\Framework\GraphQl\Query\ResolverInterface;
use Magento\Framework\GraphQl\Schema\Type\ResolveInfo;
use Magento\ProductAlert\Model\ResourceModel\Stock as StockAlertResource;
use Magento\ProductAlert\Model\StockFactory as StockAlertFactory;

class SubscribeToStockAlert implements ResolverInterface
{
    public function __construct(
        private readonly ProductRepositoryInterface $productRepository,
        private readonly StockAlertFactory $stockAlertFactory,
        private readonly StockAlertResource $stockAlertResource
    ) {
    }

    /**
     * @inheritdoc
     */
    public function resolve(
        Field $field,
        $context,
        ResolveInfo $info,
        ?array $value = null,
        ?array $args = null
    ): array {
        if (!$context->getExtensionAttributes()->getIsCustomer()) {
            throw new GraphQlAuthorizationException(__('The current customer isn\'t authorized.'));
        }

        $sku = trim((string) ($args['input']['sku'] ?? ''));
        if ($sku === '') {
            throw new GraphQlInputException(__('Specify the "sku" input field.'));
        }

        $store = $context->getExtensionAttributes()->getStore();
        try {
            $product = $this->productRepository->get($sku);
        } catch (NoSuchEntityException) {
            return $this->refuse('PRODUCT_NOT_FOUND', (string) __('The product "%1" does not exist.', $sku));
        }

        if ($product->isSalable()) {
            return $this->refuse('PRODUCT_IN_STOCK', (string) __('The product "%1" is in stock.', $sku));
        }

        $alert = $this->stockAlertFactory->create();
        $alert->setCustomerId((int) $context->getUserId())
            ->setProductId((int) $product->getId())
            ->setWebsiteId((int) $store->getWebsiteId())
            ->setStoreId((int) $store->getId());
        $this->stockAlertResource->save($alert);

        return ['subscribed' => true, 'user_errors' => []];
    }

    /**
     * Return a refusal with one user error.
     *
     * @param string $code
     * @param string $message
     * @return array
     */
    private function refuse(string $code, string $message): array
    {
        return ['subscribed' => false, 'user_errors' => [['code' => $code, 'message' => $message]]];
    }
}
```

The resolver sorts problems into three kinds:

- A caller who may not use the mutation at all, here a guest: `GraphQlAuthorizationException`. The client gets
  `data.vendorSubscribeToStockAlert: null` and an error with the category `graphql-authorization`.
- Input that passes the schema but can't be processed, such as an empty SKU: `GraphQlInputException`, category
  `graphql-input`.
- Conditions the customer can act on, such as a product that is in stock: a normal result with an entry in
  `user_errors`. A frontend shows its `message` and decides by its `code`, without parsing `errors`.

The store view from `$context` decides the website the alert belongs to, and `$context->getUserId()` is the customer.
Saving an alert again for the same customer, product and website updates the existing row, so clients can repeat the
mutation safely. Run `bin/magento cache:flush`, then send the mutation with a customer token:

```bash
curl -s -X POST "https://example.com/graphql" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $CUSTOMER_TOKEN" \
  -d '{"query": "mutation ($sku: String!) { vendorSubscribeToStockAlert(input: {sku: $sku}) { subscribed user_errors { code message } } }", "variables": {"sku": "TEST-002"}}'
```

```json
{"data":{"vendorSubscribeToStockAlert":{"subscribed":true,"user_errors":[]}}}
```

For a product that is in stock, the response is:

```json
{"data":{"vendorSubscribeToStockAlert":{"subscribed":false,"user_errors":[{"code":"PRODUCT_IN_STOCK","message":"The product \"TEST-001\" is in stock."}]}}}
```

The `catalog_product_alert` cron job sends the emails, and only while **Stores > Configuration > Catalog > Catalog >
Product Alerts > Allow Alert When Product Comes Back in Stock** (`catalog/productalert/allow_stock`) is **Yes**; it
defaults to **No**.

## Performance

### Batch resolvers

A resolver on a field of `ProductInterface` runs once for each product in the response. If it queries the database,
a list of 20 products costs 20 queries. A batch resolver gets all calls at once instead: it implements
`Magento\Framework\GraphQl\Query\Resolver\BatchResolverInterface`, and Mage-OS calls its `resolve()` method once with
one request per product. This field returns the quantity ordered in the last 30 days. Add it to the `ProductInterface`
block of `etc/schema.graphqls`:

```graphql
interface ProductInterface {
    vendor_units_sold: Float
        @doc(description: "The quantity ordered in the last 30 days.")
        @resolver(class: "Vendor\\Module\\Model\\Resolver\\UnitsSold")
}
```

`Model/Resolver/UnitsSold.php` reads all products in one query; see
[Database access and ORM](/docs/{{version}}/database-access-and-orm) for the select builder:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver;

use Magento\Framework\App\ResourceConnection;
use Magento\Framework\GraphQl\Config\Element\Field;
use Magento\Framework\GraphQl\Query\Resolver\BatchResolverInterface;
use Magento\Framework\GraphQl\Query\Resolver\BatchResponse;
use Magento\Framework\GraphQl\Query\Resolver\ContextInterface;

class UnitsSold implements BatchResolverInterface
{
    public function __construct(
        private readonly ResourceConnection $resourceConnection
    ) {
    }

    /**
     * @inheritdoc
     */
    public function resolve(ContextInterface $context, Field $field, array $requests): BatchResponse
    {
        $productIds = [];
        foreach ($requests as $request) {
            $productIds[] = (int) $request->getValue()['model']->getId();
        }

        $connection = $this->resourceConnection->getConnection();
        $select = $connection->select()
            ->from($this->resourceConnection->getTableName('sales_order_item'), [
                'product_id',
                'units' => new \Zend_Db_Expr('SUM(qty_ordered)'),
            ])
            ->where('product_id IN (?)', array_unique($productIds))
            ->where('parent_item_id IS NULL')
            ->where('created_at >= ?', date('Y-m-d H:i:s', strtotime('-30 days')))
            ->group('product_id');
        $units = $connection->fetchPairs($select);

        $response = new BatchResponse();
        foreach ($requests as $request) {
            $productId = (int) $request->getValue()['model']->getId();
            $response->addResponse($request, (float) ($units[$productId] ?? 0));
        }

        return $response;
    }
}
```

`$request->getValue()` is the parent value that a normal resolver gets as `$value`, and `addResponse()` assigns each
request its result. In a `products` query for four products, `resolve()` ran once with four requests.

```text diagram=batch-resolver
Four vendor_units_sold requests    #21   #34   #47       #62
                                    ↓     ↓     ↓         ↓
One query grouped by product ID     12     8   no row     5
                                    ↓     ↓     ↓         ↓
addResponse() by product ID         12     8     0         5
```

Many core resolvers use deferred values for the same purpose: `resolve()` only records the ID it needs and returns
`Magento\Framework\GraphQl\Query\Resolver\ValueFactory::create($callback)`. GraphQL runs the callbacks after it has
called the resolver for every item, so the first callback can load the data of all recorded IDs at once.
`Magento\ConfigurableProductGraphQl\Model\Resolver\ConfigurableVariant` works this way. For a new field, a batch
resolver is simpler.

### Cache resolver results

The full page cache stores whole GET responses. The `graphql_query_resolver_result` cache type (**GraphQL Query
Resolver Results**, from `Magento_GraphQlResolverCache`) stores the results of single resolvers instead, also for POST
requests, but only in queries, not in mutations. Core uses it for CMS pages and blocks, product media galleries, the
customer and the newsletter status. A resolver is cached once `etc/graphql/di.xml` registers it with an identity class
and the factors its cache key depends on:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\GraphQlResolverCache\Model\Resolver\Result\ResolverIdentityClassProvider">
        <arguments>
            <argument name="cacheableResolverClassNameIdentityMap" xsi:type="array">
                <item name="Vendor\Module\Model\Resolver\ProductSummary" xsi:type="string">Vendor\Module\Model\Resolver\ProductSummary\ResolverCacheIdentity</item>
            </argument>
        </arguments>
    </type>
    <type name="Magento\GraphQlResolverCache\Model\Resolver\Result\CacheKey\Calculator\Provider">
        <arguments>
            <argument name="factorProviders" xsi:type="array">
                <item name="Vendor\Module\Model\Resolver\ProductSummary" xsi:type="array">
                    <item name="store" xsi:type="string">Magento\StoreGraphQl\Model\Resolver\CacheKey\FactorProvider\Store</item>
                </item>
            </argument>
        </arguments>
    </type>
</config>
```

The identity class returns the tags that remove an entry. It implements
`Magento\GraphQlResolverCache\Model\Resolver\Result\Cache\IdentityInterface`, whose `getIdentities()` differs from the
interface of the `@cache` directive. `Model/Resolver/ProductSummary/ResolverCacheIdentity.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver\ProductSummary;

use Magento\Catalog\Model\Product;
use Magento\GraphQlResolverCache\Model\Resolver\Result\Cache\IdentityInterface;

class ResolverCacheIdentity implements IdentityInterface
{
    /**
     * @inheritdoc
     */
    public function getIdentities($resolvedData, ?array $parentResolvedData = null): array
    {
        if (empty($resolvedData['entity_id'])) {
            return [];
        }

        return [Product::CACHE_TAG . '_' . $resolvedData['entity_id']];
    }
}
```

- The cache key is built from the resolver class, the arguments and the factors. Add a factor for everything the
  result depends on: `name` differs per store view, so the store is a factor. Core ships factors for the store and the
  currency (`Magento\StoreGraphQl\Model\Resolver\CacheKey\FactorProvider`) and for the customer group, tax rate,
  login state, customer ID and website (`Magento\CustomerGraphQl\Model\Resolver\CacheKey\FactorProvider`).
- A registered resolver without a `factorProviders` entry fails with `Internal server error`; in developer mode,
  `extensions.debugMessage` says `GraphQL Resolver Cache key factors are not determined for ...`.
- Saving the product cleans its `cat_p_<id>` tag, which removes the entry. Four POST requests for the same SKU in two
  store views ran the resolver twice; after a product save, it ran again.

## Test a resolver

API-functional tests send real GraphQL requests to a running store. They extend
`Magento\TestFramework\TestCase\GraphQlAbstract` and run with the test framework in `dev/tests/api-functional`.
`Test/Api/ProductSummaryTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Api;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Fixture\DataFixtureStorageManager;
use Magento\TestFramework\TestCase\GraphQlAbstract;

class ProductSummaryTest extends GraphQlAbstract
{
    #[DataFixture(ProductFixture::class, ['sku' => 'vendor-summary-test', 'name' => 'Summary test'], as: 'product')]
    public function testReturnsTheSummary(): void
    {
        $product = DataFixtureStorageManager::getStorage()->get('product');

        $response = $this->graphQlQuery(
            sprintf('{ vendorProductSummary(sku: "%s") { sku name type_id } }', $product->getSku())
        );

        self::assertSame(
            ['sku' => 'vendor-summary-test', 'name' => 'Summary test', 'type_id' => 'simple'],
            $response['vendorProductSummary']
        );
    }

    public function testUnknownSkuReturnsAnError(): void
    {
        $this->expectExceptionMessage('The product "vendor-missing" does not exist.');

        $this->graphQlQuery('{ vendorProductSummary(sku: "vendor-missing") { sku } }');
    }
}
```

`DataFixture` creates a product before the test and deletes it afterwards. `graphQlQuery()` returns `data` and throws
an exception with the error message when the response has `errors`.

To run the test, copy `dev/tests/api-functional/phpunit_graphql.xml.dist` to `phpunit_graphql.xml` in the same
directory and change three things: set `TESTS_BASE_URL` to the store URL, such as `https://app.shop.test`, set
`TESTS_WEBSERVICE_APIKEY` to the password of the admin user in `TESTS_WEBSERVICE_USER`, and replace
`<directory>testsuite/Magento/GraphQl</directory>` with the directory of your tests,
`<directory>../../../app/code/Vendor/Module/Test/Api</directory>`. Then run:

```bash
cd dev/tests/api-functional
../../../vendor/bin/phpunit -c phpunit_graphql.xml --testsuite "Magento GraphQL web API functional tests real suite"
```

```text
OK (2 tests, 2 assertions)
```

The file sets `TESTS_MAGENTO_INSTALLATION` to `disabled`, so the tests run against the installed store and write
their fixtures to its database. Run them on a development or test store only. On a Warden store, run the commands in
the `php-fpm` container.

## Related pages

- [Getting started with Daffodil](/docs/{{version}}/daffodil-getting-started) uses the catalog and URL queries
  in an Angular storefront.
- [schema.graphqls](/docs/{{version}}/schema_graphqls): the schema file and its directives.
- [Cache management](/docs/{{version}}/cache-management): cache types and the cache tags that purge responses.
- [Web API overview](/docs/{{version}}/web-api-overview): how GraphQL, REST and SOAP compare.
- [REST APIs](/docs/{{version}}/rest-apis)
- [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views): which store
  view a request runs in.
- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine): the `products` query goes through the
  search engine.
