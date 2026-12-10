---
description: Use the Mage-OS GraphQL API to query products, create customers and tokens, cache GET queries, and add your own queries with schema.graphqls and resolvers.
keywords: Mage-OS GraphQL, products query, price_range, generateCustomerToken, createCustomerV2, GraphQL caching, X-Magento-Cache-Id, schema.graphqls, ResolverInterface
---

# GraphQL APIs

[TOC]

Mage-OS serves GraphQL at `https://example.com/graphql`. GraphQL is built for storefronts: catalog, cart, checkout and
customer accounts. Back-office tasks such as managing products or orders go through [REST](/docs/{{version}}/rest-apis);
the [Web API overview](/docs/{{version}}/web-api-overview) compares the APIs.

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

## Query limits

Every query is checked against a maximum depth of 20 and a maximum complexity of 1000. A query above a limit fails
with `Max query depth should be 20 but got 21.` or `Max query complexity should be 1000 but got <n>.` The limits are
the `queryDepth` and `queryComplexity` arguments of `Magento\Framework\GraphQl\Query\QueryComplexityLimiter` in the
`etc/di.xml` of `Magento_GraphQl`; a `<type>` with other values in your module's `etc/di.xml` changes them. The
**GraphQl Input Limits** group also limits the number of aliases (`graphql/validation/alias_limit_enabled`) and the
query length (`graphql/validation/query_length_limit_enabled`).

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

- Only GET requests are cached. POST requests and mutations never are.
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
  in different groups get different cached responses. The Varnish configuration of Mage-OS 4.1 passes authenticated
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
Mage-OS 4.1:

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
use Magento\Catalog\Model\Product\Attribute\Source\Status;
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

        if ((int) $product->getStatus() !== Status::STATUS_ENABLED) {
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

The product is loaded in the store view of the request, so `name` is the store view's value. A resolver for a real
storefront would also check that the product is assigned to the current website and visible.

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
[Errors](#content-errors).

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

## Related pages

- [schema.graphqls](/docs/{{version}}/schema_graphqls): the schema file and its directives.
- [Cache management](/docs/{{version}}/cache-management): cache types and the cache tags that purge responses.
- [Web API overview](/docs/{{version}}/web-api-overview): how GraphQL, REST and SOAP compare.
- [REST APIs](/docs/{{version}}/rest-apis)
- [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views): which store
  view a request runs in.
- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine): the `products` query goes through the
  search engine.
