---
description: Build REST endpoints in a Mage-OS module, from read, list and write routes to customer and guest routes and tests, and extend core API responses.
keywords: Mage-OS custom REST endpoint, webapi.xml, acl.xml, service contract, data interface, SearchCriteriaInterface, SearchResultsInterface, InputException, self, anonymous, async, WebapiAbstract, extension attributes, plugin, web API
---

# Create a web API endpoint

[TOC]

In Mage-OS you don't write controllers for REST or SOAP. You define a service contract (PHP interfaces), map a URL to
one of its methods in `etc/webapi.xml`, and protect it with an ACL resource. Mage-OS converts JSON to method arguments
and return values back to JSON. This page builds a module `Vendor_Module` with endpoints that read, search and change
a short product summary, routes for guests and customers, and a test. Then it adds a field to the existing order API.
Everything on this page was run on Mage-OS 4.0.0; Mage-OS 4.1.0 and 4.2.0 don't change the code it uses.

```text
app/code/Vendor/Module/
├── Api/
│   ├── Data/
│   │   ├── ProductSummaryInterface.php
│   │   └── ProductSummarySearchResultsInterface.php
│   ├── ProductSummaryManagementInterface.php
│   ├── ProductSummaryRepositoryInterface.php
│   └── StorefrontProductSummaryInterface.php
├── Model/
│   ├── ProductSummary.php
│   ├── ProductSummaryManagement.php
│   ├── ProductSummaryRepository.php
│   ├── ProductSummarySearchResults.php
│   └── StorefrontProductSummary.php
├── Plugin/
│   └── AddTrackingNumbersToOrders.php
├── Test/
│   └── Api/
│       └── ProductSummaryRepositoryTest.php
├── etc/
│   ├── acl.xml
│   ├── di.xml
│   ├── extension_attributes.xml
│   ├── module.xml
│   ├── webapi.xml
│   └── webapi_rest/
│       └── di.xml
└── registration.php
```

## Register the module

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Module', __DIR__);
```

`etc/module.xml`. The sequence makes sure the Catalog ACL resource and the Sales interfaces are loaded first:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Catalog"/>
            <module name="Magento_Sales"/>
        </sequence>
    </module>
</config>
```

## Define the service contract

The web API builds requests and responses from your interfaces, not from your classes. It reads the types from the
docblocks, so every method needs `@param` and `@return` annotations, and arrays need their element type, for example
`string[]`. Write class names in docblocks fully qualified, as the core modules do.

### Data interface

Each getter becomes a field of the JSON response: `getSku()` becomes `sku`. The setters are used when a data interface
is a request parameter.

`Api/Data/ProductSummaryInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api\Data;

/**
 * Short product data for partner systems.
 *
 * @api
 */
interface ProductSummaryInterface
{
    public const SKU = 'sku';
    public const NAME = 'name';
    public const PRICE = 'price';

    /**
     * @return string
     */
    public function getSku(): string;

    /**
     * @param string $sku
     * @return $this
     */
    public function setSku(string $sku): self;

    /**
     * @return string
     */
    public function getName(): string;

    /**
     * @param string $name
     * @return $this
     */
    public function setName(string $name): self;

    /**
     * @return float
     */
    public function getPrice(): float;

    /**
     * @param float $price
     * @return $this
     */
    public function setPrice(float $price): self;
}
```

### Service interface

The parameter names are part of the API: a URL placeholder `:sku` fills `$sku`, and the JSON key `skus` in a request
body fills `$skus`.

`Api/ProductSummaryManagementInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Vendor\Module\Api\Data\ProductSummaryInterface;

/**
 * Read product summaries.
 *
 * @api
 */
interface ProductSummaryManagementInterface
{
    /**
     * Get the summary of one product.
     *
     * @param string $sku
     * @return \Vendor\Module\Api\Data\ProductSummaryInterface
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     */
    public function getBySku(string $sku): ProductSummaryInterface;

    /**
     * Get the summaries of several products. Unknown SKUs are skipped.
     *
     * @param string[] $skus
     * @return \Vendor\Module\Api\Data\ProductSummaryInterface[]
     */
    public function getBySkus(array $skus): array;
}
```

## Implement the interfaces

The data model stores its values like the core data objects do, by extending
`Magento\Framework\Api\AbstractSimpleObject`.

`Model/ProductSummary.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\AbstractSimpleObject;
use Vendor\Module\Api\Data\ProductSummaryInterface;

class ProductSummary extends AbstractSimpleObject implements ProductSummaryInterface
{
    /**
     * @inheritdoc
     */
    public function getSku(): string
    {
        return (string) $this->_get(self::SKU);
    }

    /**
     * @inheritdoc
     */
    public function setSku(string $sku): self
    {
        return $this->setData(self::SKU, $sku);
    }

    /**
     * @inheritdoc
     */
    public function getName(): string
    {
        return (string) $this->_get(self::NAME);
    }

    /**
     * @inheritdoc
     */
    public function setName(string $name): self
    {
        return $this->setData(self::NAME, $name);
    }

    /**
     * @inheritdoc
     */
    public function getPrice(): float
    {
        return (float) $this->_get(self::PRICE);
    }

    /**
     * @inheritdoc
     */
    public function setPrice(float $price): self
    {
        return $this->setData(self::PRICE, $price);
    }
}
```

The service loads products through the product repository. `ProductSummaryInterfaceFactory` doesn't need a file:
Mage-OS generates the factory, and it creates the class that `di.xml` maps to the interface.

`Model/ProductSummaryManagement.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Framework\Api\SearchCriteriaBuilder;
use Vendor\Module\Api\Data\ProductSummaryInterface;
use Vendor\Module\Api\Data\ProductSummaryInterfaceFactory;
use Vendor\Module\Api\ProductSummaryManagementInterface;

class ProductSummaryManagement implements ProductSummaryManagementInterface
{
    public function __construct(
        private readonly ProductRepositoryInterface $productRepository,
        private readonly SearchCriteriaBuilder $searchCriteriaBuilder,
        private readonly ProductSummaryInterfaceFactory $productSummaryFactory
    ) {
    }

    /**
     * @inheritdoc
     */
    public function getBySku(string $sku): ProductSummaryInterface
    {
        return $this->createSummary($this->productRepository->get($sku));
    }

    /**
     * @inheritdoc
     */
    public function getBySkus(array $skus): array
    {
        if ($skus === []) {
            return [];
        }

        $searchCriteria = $this->searchCriteriaBuilder
            ->addFilter(ProductInterface::SKU, $skus, 'in')
            ->create();

        $summaries = [];
        foreach ($this->productRepository->getList($searchCriteria)->getItems() as $product) {
            $summaries[] = $this->createSummary($product);
        }

        return $summaries;
    }

    /**
     * Map a product to a summary.
     *
     * @param ProductInterface $product
     * @return ProductSummaryInterface
     */
    private function createSummary(ProductInterface $product): ProductSummaryInterface
    {
        return $this->productSummaryFactory->create()
            ->setSku((string) $product->getSku())
            ->setName((string) $product->getName())
            ->setPrice((float) $product->getPrice());
    }
}
```

`getBySku()` lets the `NoSuchEntityException` of the repository through on purpose: the web API turns it into an
HTTP 404 response. `Magento\Framework\Webapi\ErrorProcessor` maps every exception that a service method throws to a
status code:

| Exception | HTTP status |
|---|---|
| `NoSuchEntityException` | 404 |
| `AuthorizationException`, `AuthenticationException` | 401 |
| Any other `LocalizedException`, such as `InputException`, `CouldNotSaveException` or `AlreadyExistsException` | 400, with the exception's message |
| Any other exception | 500, or 400 for `InvalidArgumentException` and database errors. Outside developer mode, the message is replaced by `Internal Error. Details are available in Magento log file. Report ID: webapi-...`. |
| A `TypeError` thrown while the service method runs | 400, with the PHP message, which names your classes. It isn't replaced outside developer mode. |

## Map the interfaces to classes

`etc/di.xml` tells the object manager which class implements each interface. Without these preferences, requests fail
with `Cannot instantiate interface`. See [di.xml](/docs/{{version}}/di_xml) for the other options of this file.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\Data\ProductSummaryInterface"
                type="Vendor\Module\Model\ProductSummary"/>
    <preference for="Vendor\Module\Api\ProductSummaryManagementInterface"
                type="Vendor\Module\Model\ProductSummaryManagement"/>
</config>
```

## Declare an ACL resource

A dedicated resource lets you give a partner access to the summaries only. The core route `GET /V1/products/:sku`
requires `Magento_Catalog::products`, which also allows creating and deleting products.

`etc/acl.xml` adds the resource below **Catalog** in the role and integration permission trees. See
[acl.xml](/docs/{{version}}/acl_xml) for details.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Acl/etc/acl.xsd">
    <acl>
        <resources>
            <resource id="Magento_Backend::admin">
                <resource id="Magento_Catalog::catalog">
                    <resource id="Vendor_Module::product_summary" title="Product Summary API" translate="title"
                              sortOrder="100"/>
                </resource>
            </resource>
        </resources>
    </acl>
</config>
```

## Declare the routes

`etc/webapi.xml` maps each URL and HTTP method to a service method and lists the ACL resources a caller needs. Use
`anonymous` for public routes and `self` for routes that act on the customer of a customer token; see
[Routes for customers and guests](/docs/{{version}}/create-a-web-api-endpoint#content-routes-for-customers-and-guests).
See [webapi.xml](/docs/{{version}}/webapi_xml#content-data-and-parameter) for all elements.

```xml
<?xml version="1.0"?>
<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Webapi:etc/webapi.xsd">
    <route url="/V1/vendor-module/product-summaries/:sku" method="GET">
        <service class="Vendor\Module\Api\ProductSummaryManagementInterface" method="getBySku"/>
        <resources>
            <resource ref="Vendor_Module::product_summary"/>
        </resources>
    </route>
    <route url="/V1/vendor-module/product-summaries" method="POST">
        <service class="Vendor\Module\Api\ProductSummaryManagementInterface" method="getBySkus"/>
        <resources>
            <resource ref="Vendor_Module::product_summary"/>
        </resources>
    </route>
</routes>
```

The batch lookup uses POST so that the SKU list can travel in the body; the core route
`POST /V1/products/base-prices-information` follows the same pattern.

## Enable and call the endpoint

```bash
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
bin/magento cache:flush
```

In production mode, also run `bin/magento setup:di:compile`; see
[Deploying to production](/docs/{{version}}/production-deployment). Run `bin/magento cache:flush` after every later
change to `webapi.xml`, `acl.xml` or the preferences in `di.xml`.

Then give a caller access:

1. Go to **System > Extensions > Integrations**, add an integration, set **Resource Access** to **Custom** on its
   **API** tab and select **Catalog > Product Summary API**. Admin roles with access to all resources include the new
   resource automatically.
2. Activate the integration and use its access token as described in
   [Integration tokens](/docs/{{version}}/web-api-overview#content-integration-tokens).

Read one summary:

```bash
curl -s "https://example.com/rest/V1/vendor-module/product-summaries/TEST-001" \
  -H "Authorization: Bearer $TOKEN"
```

```json
{
    "sku": "TEST-001",
    "name": "Test product",
    "price": 19.99
}
```

Read several summaries. The JSON key `skus` matches the parameter name of `getBySkus()`:

```bash
curl -s -X POST "https://example.com/rest/V1/vendor-module/product-summaries" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"skus": ["TEST-001", "TEST-002"]}'
```

The response is a JSON array of summaries. An unknown SKU in the GET route returns HTTP 404 with
`The product with SKU "%1" does not exist.`; a token without the resource returns HTTP 401 with
`The consumer isn't authorized to access %resources.` The new routes also appear in the Swagger UI at `/swagger` and in
the SOAP service list at `/soap/default?wsdl_list=1`.

## Add a list endpoint

A list endpoint takes a `Magento\Framework\Api\SearchCriteriaInterface` parameter named `searchCriteria`, so callers
filter, sort and page it with the `searchCriteria` query parameters described in the
[Web API overview](/docs/{{version}}/web-api-overview#content-search-criteria). It returns a search results interface
of its own that extends `Magento\Framework\Api\SearchResultsInterface` and documents `getItems()` with the item type.
With the generic interface, whose `getItems()` documents `\Magento\Framework\Api\ExtensibleDataInterface[]`, the
response would contain empty items.

`Api/Data/ProductSummarySearchResultsInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api\Data;

use Magento\Framework\Api\SearchResultsInterface;

/**
 * @api
 */
interface ProductSummarySearchResultsInterface extends SearchResultsInterface
{
    /**
     * @return \Vendor\Module\Api\Data\ProductSummaryInterface[]
     */
    public function getItems();

    /**
     * @param \Vendor\Module\Api\Data\ProductSummaryInterface[] $items
     * @return $this
     */
    public function setItems(array $items);
}
```

The class needs no code of its own. `Model/ProductSummarySearchResults.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\SearchResults;
use Vendor\Module\Api\Data\ProductSummarySearchResultsInterface;

class ProductSummarySearchResults extends SearchResults implements ProductSummarySearchResultsInterface
{
}
```

Core maps its own search results interfaces, such as `Magento\Catalog\Api\Data\ProductSearchResultsInterface`, to
`Magento\Framework\Api\SearchResults` in `di.xml`. That works for core because its repositories declare the return
type only in the docblock. With a native return type, as here, the same preference fails on every request with HTTP 400
and `Vendor\Module\Model\ProductSummaryRepository::getList(): Return value must be of type
Vendor\Module\Api\Data\ProductSummarySearchResultsInterface, Magento\Framework\Api\SearchResults returned`. So
map the interface to the class above.

The list endpoint and the write endpoint in the next section form a repository.
`Api/ProductSummaryRepositoryInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Magento\Framework\Api\SearchCriteriaInterface;
use Vendor\Module\Api\Data\ProductSummaryInterface;
use Vendor\Module\Api\Data\ProductSummarySearchResultsInterface;

/**
 * Search and change product summaries.
 *
 * @api
 */
interface ProductSummaryRepositoryInterface
{
    /**
     * Find the summaries that match the search criteria.
     *
     * @param \Magento\Framework\Api\SearchCriteriaInterface $searchCriteria
     * @return \Vendor\Module\Api\Data\ProductSummarySearchResultsInterface
     */
    public function getList(SearchCriteriaInterface $searchCriteria): ProductSummarySearchResultsInterface;

    /**
     * Change the name and price of a product.
     *
     * @param string $sku
     * @param \Vendor\Module\Api\Data\ProductSummaryInterface $summary
     * @return \Vendor\Module\Api\Data\ProductSummaryInterface
     * @throws \Magento\Framework\Exception\InputException
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     * @throws \Magento\Framework\Exception\CouldNotSaveException
     */
    public function save(string $sku, ProductSummaryInterface $summary): ProductSummaryInterface;
}
```

`getList()` passes the search criteria on to the product repository, so callers can filter and sort on product
fields such as `sku`, `name` and `price`, with the same results as `GET /V1/products`. See the warning about sorting
by price under [List and search products](/docs/{{version}}/rest-apis#content-list-and-search-products).
`Model/ProductSummaryRepository.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Framework\Api\SearchCriteriaInterface;
use Magento\Framework\Exception\InputException;
use Vendor\Module\Api\Data\ProductSummaryInterface;
use Vendor\Module\Api\Data\ProductSummaryInterfaceFactory;
use Vendor\Module\Api\Data\ProductSummarySearchResultsInterface;
use Vendor\Module\Api\Data\ProductSummarySearchResultsInterfaceFactory;
use Vendor\Module\Api\ProductSummaryRepositoryInterface;

class ProductSummaryRepository implements ProductSummaryRepositoryInterface
{
    public function __construct(
        private readonly ProductRepositoryInterface $productRepository,
        private readonly ProductSummaryInterfaceFactory $productSummaryFactory,
        private readonly ProductSummarySearchResultsInterfaceFactory $searchResultsFactory
    ) {
    }

    /**
     * @inheritdoc
     */
    public function getList(SearchCriteriaInterface $searchCriteria): ProductSummarySearchResultsInterface
    {
        $products = $this->productRepository->getList($searchCriteria);

        $summaries = [];
        foreach ($products->getItems() as $product) {
            $summaries[] = $this->createSummary($product);
        }

        $searchResults = $this->searchResultsFactory->create();
        $searchResults->setSearchCriteria($searchCriteria);
        $searchResults->setItems($summaries);
        $searchResults->setTotalCount($products->getTotalCount());

        return $searchResults;
    }

    /**
     * @inheritdoc
     */
    public function save(string $sku, ProductSummaryInterface $summary): ProductSummaryInterface
    {
        $errors = new InputException();
        if (trim($summary->getName()) === '') {
            $errors->addError(__('"%fieldName" is required. Enter and try again.', ['fieldName' => 'name']));
        }
        if ($summary->getPrice() <= 0) {
            $errors->addError(__('The price must be greater than 0.'));
        }
        if ($errors->wasErrorAdded()) {
            throw $errors;
        }

        $product = $this->productRepository->get($sku, true);
        $product->setName(trim($summary->getName()));
        $product->setPrice($summary->getPrice());

        return $this->createSummary($this->productRepository->save($product));
    }

    /**
     * Map a product to a summary.
     *
     * @param ProductInterface $product
     * @return ProductSummaryInterface
     */
    private function createSummary(ProductInterface $product): ProductSummaryInterface
    {
        return $this->productSummaryFactory->create()
            ->setSku((string) $product->getSku())
            ->setName((string) $product->getName())
            ->setPrice((float) $product->getPrice());
    }
}
```

Add the preferences to `etc/di.xml`:

```xml
    <preference for="Vendor\Module\Api\Data\ProductSummarySearchResultsInterface"
                type="Vendor\Module\Model\ProductSummarySearchResults"/>
    <preference for="Vendor\Module\Api\ProductSummaryRepositoryInterface"
                type="Vendor\Module\Model\ProductSummaryRepository"/>
```

Add the route to `etc/webapi.xml`:

```xml
    <route url="/V1/vendor-module/product-summaries" method="GET">
        <service class="Vendor\Module\Api\ProductSummaryRepositoryInterface" method="getList"/>
        <resources>
            <resource ref="Vendor_Module::product_summary"/>
        </resources>
    </route>
```

Run `bin/magento cache:flush`, then search:

```bash
curl -s -G "https://example.com/rest/V1/vendor-module/product-summaries" -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][field]=sku" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][value]=TEST-%" \
  --data-urlencode "searchCriteria[filter_groups][0][filters][0][condition_type]=like" \
  --data-urlencode "searchCriteria[sortOrders][0][field]=name" \
  --data-urlencode "searchCriteria[sortOrders][0][direction]=ASC" \
  --data-urlencode "searchCriteria[pageSize]=2"
```

```json
{
    "items": [
        {"sku": "TEST-001", "name": "Test product", "price": 19.99},
        {"sku": "TEST-002", "name": "Test product 2", "price": 9}
    ],
    "search_criteria": {
        "filter_groups": [{"filters": [{"field": "sku", "value": "TEST-%", "condition_type": "like"}]}],
        "sort_orders": [{"field": "name", "direction": "ASC"}],
        "page_size": 2
    },
    "total_count": 2
}
```

## Add a write endpoint

A write endpoint takes a data interface as a parameter. The JSON key is the parameter name, here `summary`, and the web
API creates the object through its preference and calls a setter for each field in the body. It doesn't check which
fields are there: a field that the body leaves out is never set, so the service validates the object itself.

`save()` in `Model/ProductSummaryRepository.php` above collects all problems in one `InputException` with
`addError()` and throws it if any were added, so the caller sees every problem at once. Writes need more trust than
reads, so give them a resource of their own below the read resource. In `etc/acl.xml`, replace the
`Vendor_Module::product_summary` resource with:

```xml
                    <resource id="Vendor_Module::product_summary" title="Product Summary API" translate="title"
                              sortOrder="100">
                        <resource id="Vendor_Module::product_summary_save" title="Change Product Summaries"
                                  translate="title" sortOrder="10"/>
                    </resource>
```

Add the route to `etc/webapi.xml`:

```xml
    <route url="/V1/vendor-module/product-summaries/:sku" method="PUT">
        <service class="Vendor\Module\Api\ProductSummaryRepositoryInterface" method="save"/>
        <resources>
            <resource ref="Vendor_Module::product_summary_save"/>
        </resources>
    </route>
```

Run `bin/magento cache:flush`. Send the change to `/rest/all/`, so that the name is saved as the default value and not
as a store-view override; see
[Store codes in the URL](/docs/{{version}}/web-api-overview#content-store-codes-in-the-url):

```bash
curl -s -X PUT "https://example.com/rest/all/V1/vendor-module/product-summaries/TEST-001" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"summary": {"name": "Test product", "price": 17.99}}'
```

```json
{"sku":"TEST-001","name":"Test product","price":17.99}
```

A body without `name` and with a negative price fails with HTTP 400 and both errors:

```json
{
    "message": "One or more input exceptions have occurred.",
    "errors": [
        {"message": "\"%fieldName\" is required. Enter and try again.", "parameters": {"fieldName": "name"}},
        {"message": "The price must be greater than 0.", "parameters": []}
    ]
}
```

What the web API checks before the service runs, and what is left to the service:

| Request | Response |
|---|---|
| No `summary` key | HTTP 400, `"%fieldName" is required. Enter and try again.` with `fieldName` `summary` |
| A field that the data interface has no setter for, such as `qty` | HTTP 400, `"%fieldName" is not supported. Correct the field name and try again.` with `fieldName` `Qty` |
| A value of the wrong type, such as `"price": "abc"` | HTTP 400, `Error occurred during "price" processing. The "abc" value's type is invalid. The "float" type was expected. Verify and try again.` |
| A missing or empty field inside `summary` | Not checked. The service throws `InputException`, as above. |
| An unknown SKU | HTTP 404 from the product repository's `NoSuchEntityException` |

## Routes for customers and guests

A route with the resource `self` is open to every customer token, and a route with `anonymous` to everyone. Mage-OS
checks nothing else for them, so the route and the service must make sure a caller gets only what is theirs or what
the storefront shows anyway. This service has one method for each case. `Api/StorefrontProductSummaryInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Vendor\Module\Api\Data\ProductSummaryInterface;

/**
 * Product summaries for guests and customers.
 *
 * @api
 */
interface StorefrontProductSummaryInterface
{
    /**
     * Get the summary of a product that the storefront shows.
     *
     * @param string $sku
     * @return \Vendor\Module\Api\Data\ProductSummaryInterface
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     */
    public function getVisibleBySku(string $sku): ProductSummaryInterface;

    /**
     * Get the summaries of the products in a customer's last ten orders.
     *
     * @param int $customerId
     * @return \Vendor\Module\Api\Data\ProductSummaryInterface[]
     */
    public function getRecentlyOrdered(int $customerId): array;
}
```

`Model/StorefrontProductSummary.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Catalog\Model\Product\Attribute\Source\Status;
use Magento\Catalog\Model\Product\Visibility;
use Magento\Framework\Api\SearchCriteriaBuilder;
use Magento\Framework\Api\SortOrderBuilder;
use Magento\Framework\Exception\NoSuchEntityException;
use Magento\Sales\Api\OrderRepositoryInterface;
use Magento\Store\Model\StoreManagerInterface;
use Vendor\Module\Api\Data\ProductSummaryInterface;
use Vendor\Module\Api\ProductSummaryManagementInterface;
use Vendor\Module\Api\StorefrontProductSummaryInterface;

class StorefrontProductSummary implements StorefrontProductSummaryInterface
{
    public function __construct(
        private readonly ProductRepositoryInterface $productRepository,
        private readonly ProductSummaryManagementInterface $productSummaryManagement,
        private readonly OrderRepositoryInterface $orderRepository,
        private readonly SearchCriteriaBuilder $searchCriteriaBuilder,
        private readonly SortOrderBuilder $sortOrderBuilder,
        private readonly StoreManagerInterface $storeManager
    ) {
    }

    /**
     * @inheritdoc
     */
    public function getVisibleBySku(string $sku): ProductSummaryInterface
    {
        $store = $this->storeManager->getStore();
        $product = $this->productRepository->get($sku, false, (int) $store->getId());

        if ((int) $product->getStatus() !== Status::STATUS_ENABLED
            || (int) $product->getVisibility() === Visibility::VISIBILITY_NOT_VISIBLE
            || !in_array((int) $store->getWebsiteId(), array_map('intval', $product->getWebsiteIds()), true)
        ) {
            throw new NoSuchEntityException(__('The product with SKU "%1" does not exist.', $sku));
        }

        return $this->productSummaryManagement->getBySku($sku);
    }

    /**
     * @inheritdoc
     */
    public function getRecentlyOrdered(int $customerId): array
    {
        $searchCriteria = $this->searchCriteriaBuilder
            ->addFilter('customer_id', $customerId)
            ->addSortOrder($this->sortOrderBuilder->setField('created_at')->setDescendingDirection()->create())
            ->setPageSize(10)
            ->create();

        $skus = [];
        foreach ($this->orderRepository->getList($searchCriteria)->getItems() as $order) {
            foreach ($order->getItems() as $item) {
                if (!$item->getParentItemId()) {
                    $skus[] = (string) $item->getSku();
                }
            }
        }

        return $this->productSummaryManagement->getBySkus(array_values(array_unique($skus)));
    }
}
```

Add the preference to `etc/di.xml`:

```xml
    <preference for="Vendor\Module\Api\StorefrontProductSummaryInterface"
                type="Vendor\Module\Model\StorefrontProductSummary"/>
```

Add the routes to `etc/webapi.xml`:

```xml
    <route url="/V1/vendor-module/storefront/product-summaries/:sku" method="GET">
        <service class="Vendor\Module\Api\StorefrontProductSummaryInterface" method="getVisibleBySku"/>
        <resources>
            <resource ref="anonymous"/>
        </resources>
    </route>
    <route url="/V1/vendor-module/customers/:customerId/recently-ordered" method="GET">
        <service class="Vendor\Module\Api\StorefrontProductSummaryInterface" method="getRecentlyOrdered"/>
        <resources>
            <resource ref="Vendor_Module::product_summary"/>
        </resources>
    </route>
    <route url="/V1/vendor-module/customers/me/recently-ordered" method="GET">
        <service class="Vendor\Module\Api\StorefrontProductSummaryInterface" method="getRecentlyOrdered"/>
        <resources>
            <resource ref="self"/>
        </resources>
        <data>
            <parameter name="customerId" force="true">%customer_id%</parameter>
        </data>
    </route>
```

- **Anonymous:** `getVisibleBySku()` returns a product only if it is enabled, visible and assigned to the website of
  the store view in the URL. `getBySku()` doesn't check that, so it must not get an `anonymous` route: it would show
  disabled products to anyone. REST, unlike GraphQL, has no plugin that filters products for the storefront. **Allow
  Anonymous Guest Access** (`webapi/webapisecurity/allow_insecure`) restricts only a list of core routes; your
  `anonymous` routes are public whatever it is set to.
- **Self:** the same method serves an integration, which may ask for any customer, and the customer, who may only ask
  for themselves. The `self` route takes the customer ID from the token: `force="true"` makes `%customer_id%` win over
  a `customerId` in the request, so `?customerId=1` changes nothing. Core's `GET /V1/customers/me` works the same way.
  A customer token on the integration route fails with HTTP 401.

Run `bin/magento cache:flush`. A guest reads a summary without a token; a disabled or invisible product returns
HTTP 404 with `The product with SKU "%1" does not exist.`:

```bash
curl -s "https://example.com/rest/V1/vendor-module/storefront/product-summaries/TEST-001"
```

A customer reads the products of their own recent orders with a customer token:

```bash
curl -s "https://example.com/rest/V1/vendor-module/customers/me/recently-ordered" \
  -H "Authorization: Bearer $CUSTOMER_TOKEN"
```

```json
[{"sku":"TEST-001","name":"Test product","price":17.99}]
```

## Asynchronous and bulk routes

Mage-OS publishes every `POST`, `PUT` and `DELETE` route, yours included, also as an asynchronous route. Insert `async`
after the store code. The request is queued, the response is HTTP 202 with a `bulk_uuid`, and the
`async.operations.all` consumer runs the service method later:

```bash
curl -s -X PUT "https://example.com/rest/all/async/V1/vendor-module/product-summaries/TEST-001" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"summary": {"name": "Test product", "price": 16.99}}'
```

```json
{"bulk_uuid":"51e01eb9-839a-4de3-9430-d5bdb5034862","request_items":[{"id":0,"data_hash":"4d27f14ace602605b4ba15546edd41ec9052bff945c56677d6a3ad655634230b","status":"accepted"}],"errors":false}
```

- The web API checks the body against the data interface before it queues the request, so a wrong type is still
  rejected with HTTP 400. Errors from the service, such as the `InputException` of `save()`, appear only in
  `GET /V1/bulk/<bulk_uuid>/detailed-status` once the consumer has run.
- `POST` routes that only read, such as the batch lookup above, are published too. Their result is discarded, so the
  asynchronous variant is useless for them.
- See [Asynchronous and bulk requests](/docs/{{version}}/web-api-overview#content-asynchronous-and-bulk-requests)
  for the consumer and the status routes, and [webapi_async.xml](/docs/{{version}}/webapi_async_xml) for custom
  asynchronous routes.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, bulk routes with a parameter, such as
> `PUT /rest/all/async/bulk/V1/vendor-module/product-summaries/bySku`, reject every request with HTTP 400 and
> `Request body must be an array` ([mageos-magento2#443](https://github.com/mage-os/mageos-magento2/issues/443)). Send
> those changes one by one to the asynchronous route instead. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/457) is unreleased.

## Test the endpoint

API-functional tests call your routes over HTTP on a running store. They extend
`Magento\TestFramework\TestCase\WebapiAbstract` and run with the test framework in `dev/tests/api-functional`.
`_webApiCall()` sends the request with an access token of an integration that the framework creates, returns the
decoded response and throws an exception with the HTTP status as its code when the call fails.
`Test/Api/ProductSummaryRepositoryTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Api;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Framework\Webapi\Rest\Request;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\TestCase\WebapiAbstract;

class ProductSummaryRepositoryTest extends WebapiAbstract
{
    #[DataFixture(ProductFixture::class, ['sku' => 'vendor-summary-test', 'price' => 10], as: 'product')]
    public function testSaveChangesNameAndPrice(): void
    {
        $response = $this->_webApiCall(
            [
                'rest' => [
                    'resourcePath' => '/V1/vendor-module/product-summaries/vendor-summary-test',
                    'httpMethod' => Request::HTTP_METHOD_PUT,
                ],
            ],
            ['summary' => ['name' => 'Renamed', 'price' => 12.5]]
        );

        self::assertSame(['sku' => 'vendor-summary-test', 'name' => 'Renamed', 'price' => 12.5], $response);
    }

    #[DataFixture(ProductFixture::class, ['sku' => 'vendor-summary-test'], as: 'product')]
    public function testSaveRejectsAnInvalidPrice(): void
    {
        $this->expectExceptionCode(400);
        $this->expectExceptionMessage('The price must be greater than 0.');

        $this->_webApiCall(
            [
                'rest' => [
                    'resourcePath' => '/V1/vendor-module/product-summaries/vendor-summary-test',
                    'httpMethod' => Request::HTTP_METHOD_PUT,
                ],
            ],
            ['summary' => ['name' => 'Renamed', 'price' => 0]]
        );
    }
}
```

Copy `dev/tests/api-functional/phpunit_rest.xml.dist` to `phpunit_rest.xml` in the same directory and set
`TESTS_BASE_URL` to the store URL, such as `https://app.shop.test`. `TESTS_WEBSERVICE_USER` and
`TESTS_WEBSERVICE_APIKEY` can keep their template values: the framework doesn't read them. Then run the test file:

```bash
cd dev/tests/api-functional
../../../vendor/bin/phpunit -c phpunit_rest.xml ../../../app/code/Vendor/Module/Test/Api/ProductSummaryRepositoryTest.php
```

```text
OK (2 tests, 3 assertions)
```

The file sets `TESTS_MAGENTO_INSTALLATION` to `disabled`, so the tests run against the installed store and write
their fixtures to its database. Every run also adds an integration with access to all resources, which stays in the
store; [What the run leaves in the store](/docs/{{version}}/functional-testing#content-what-the-run-leaves-in-the-store)
shows how to delete it. Run the tests on a development or test store only.

## Add fields to an existing entity

The order API (`GET /V1/orders/:id` and `GET /V1/orders`) doesn't return the tracking numbers of the order's
shipments. You can't add a getter to a core interface, but you can declare an extension attribute and fill it with a
plugin. It then appears under `extension_attributes` in REST and SOAP responses. A value from a table of your own can
instead be joined with `<join>` in `extension_attributes.xml`, without a plugin, but only into lists that the repository
loads with `getList()`, not into `get()`; see
[extension_attributes.xml](/docs/{{version}}/extension_attributes_xml#content-join).

### Declare the extension attribute

`etc/extension_attributes.xml`. Prefix the code with your module name to avoid clashes with other extensions. See
[extension_attributes.xml](/docs/{{version}}/extension_attributes_xml) for the other options.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Api/etc/extension_attributes.xsd">
    <extension_attributes for="Magento\Sales\Api\Data\OrderInterface">
        <attribute code="vendor_module_tracking_numbers" type="string[]"/>
    </extension_attributes>
</config>
```

Mage-OS generates `Magento\Sales\Api\Data\OrderExtensionInterface` with the methods
`getVendorModuleTrackingNumbers()` and `setVendorModuleTrackingNumbers()`.

### Fill it with a plugin

An after plugin on `Magento\Sales\Api\OrderRepositoryInterface` sets the value whenever the API loads orders. For order
lists, it loads the tracking numbers of all orders with one query instead of one query per order. See
[Plugins](/docs/{{version}}/plugins) for how plugins work.

`Plugin/AddTrackingNumbersToOrders.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Framework\Api\SearchCriteriaBuilder;
use Magento\Sales\Api\Data\OrderExtensionFactory;
use Magento\Sales\Api\Data\OrderInterface;
use Magento\Sales\Api\Data\OrderSearchResultInterface;
use Magento\Sales\Api\OrderRepositoryInterface;
use Magento\Sales\Api\ShipmentTrackRepositoryInterface;

class AddTrackingNumbersToOrders
{
    public function __construct(
        private readonly ShipmentTrackRepositoryInterface $trackRepository,
        private readonly SearchCriteriaBuilder $searchCriteriaBuilder,
        private readonly OrderExtensionFactory $orderExtensionFactory
    ) {
    }

    /**
     * Add the tracking numbers to an order loaded by ID.
     *
     * @param OrderRepositoryInterface $subject
     * @param OrderInterface $order
     * @return OrderInterface
     * @SuppressWarnings(PHPMD.UnusedFormalParameter)
     */
    public function afterGet(OrderRepositoryInterface $subject, OrderInterface $order): OrderInterface
    {
        $this->addTrackingNumbers([$order]);

        return $order;
    }

    /**
     * Add the tracking numbers to every order of a search result.
     *
     * @param OrderRepositoryInterface $subject
     * @param OrderSearchResultInterface $searchResult
     * @return OrderSearchResultInterface
     * @SuppressWarnings(PHPMD.UnusedFormalParameter)
     */
    public function afterGetList(
        OrderRepositoryInterface $subject,
        OrderSearchResultInterface $searchResult
    ): OrderSearchResultInterface {
        $this->addTrackingNumbers($searchResult->getItems());

        return $searchResult;
    }

    /**
     * Load the tracking numbers of the given orders with one query.
     *
     * @param OrderInterface[] $orders
     * @return void
     */
    private function addTrackingNumbers(array $orders): void
    {
        $orderIds = [];
        foreach ($orders as $order) {
            $orderIds[] = (int) $order->getEntityId();
        }
        if ($orderIds === []) {
            return;
        }

        $searchCriteria = $this->searchCriteriaBuilder
            ->addFilter('order_id', $orderIds, 'in')
            ->create();

        $trackingNumbers = [];
        foreach ($this->trackRepository->getList($searchCriteria)->getItems() as $track) {
            $trackingNumbers[(int) $track->getOrderId()][] = (string) $track->getTrackNumber();
        }

        foreach ($orders as $order) {
            $orderId = (int) $order->getEntityId();
            $extensionAttributes = $order->getExtensionAttributes() ?? $this->orderExtensionFactory->create();
            $extensionAttributes->setVendorModuleTrackingNumbers($trackingNumbers[$orderId] ?? []);
            $order->setExtensionAttributes($extensionAttributes);
        }
    }
}
```

Declare the plugin in `etc/webapi_rest/di.xml`, not in `etc/di.xml`. That way the extra query runs only for REST
requests, not every time the Admin or the storefront loads an order. Add the same file as `etc/webapi_soap/di.xml` if
SOAP clients need the field too.

> **Note**
> Mage-OS compiles plugins into the generated interceptor classes, so `bin/magento cache:flush` alone doesn't pick up a
> plugin you add, change or remove. Run `bin/magento setup:upgrade`, which deletes the generated code, or delete
> `generated/code` and `generated/metadata` and then flush the cache.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Sales\Api\OrderRepositoryInterface">
        <plugin name="vendor_module_add_tracking_numbers"
                type="Vendor\Module\Plugin\AddTrackingNumbersToOrders"/>
    </type>
</config>
```

### Test the new field

`bin/magento setup:upgrade` removes the generated code, so the extension interfaces and the interceptor of the order
repository are generated again with the new methods and the plugin. The order endpoint requires
`Magento_Sales::actions_view`. Grant **Sales > Operations > Orders > Actions > View** to the integration used for
`$TOKEN`, reauthorize it after the permission change, and use an order ID from your test store:

```bash
bin/magento setup:upgrade
bin/magento cache:flush
curl -s "https://example.com/rest/V1/orders/42" -H "Authorization: Bearer $TOKEN"
```

The response (shortened):

```json
{
    "entity_id": 42,
    "increment_id": "000000042",
    "extension_attributes": {
        "vendor_module_tracking_numbers": [
            "1Z999AA10123456784"
        ]
    }
}
```

The field is output only: if a client sends it back, nothing saves it. To accept values from clients, also add an
after plugin on `save()` that stores them.

## Troubleshooting

| Error | Fix |
|---|---|
| `Method's return type must be specified using @return annotation.` (HTTP 500) | Add `@return` (and `@param`) docblocks to every method of the interfaces. |
| `"%fieldName" is required. Enter and try again.` | Name the JSON keys of the request body after the method parameters, here `skus`. |
| `Cannot instantiate interface ...` (HTTP 500) | Add the missing `<preference>` to `etc/di.xml`, then run `bin/magento cache:flush`. |
| `Request does not match any route.` (HTTP 404) | Check the URL and HTTP method against `etc/webapi.xml`, then run `bin/magento cache:flush`. |
| `The consumer isn't authorized to access %resources.` (HTTP 401) | Grant the resource to the integration or admin role, and check that the token is valid. |
| The response is a JSON list without your keys, such as `[2,["TEST-001"]]` instead of `{"count":2,"skus":["TEST-001"]}` | The web API turns every PHP array into a JSON list, also with `@return mixed`, `@return array` or `@return string[]`. Return a data interface with a getter for each key instead. |
| `Return value must be of type ...SearchResultsInterface, Magento\Framework\Api\SearchResults returned` (HTTP 400) | Map your search results interface to a class that implements it; see [Add a list endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-add-a-list-endpoint). |
| The extension attribute is missing from the response | Run `bin/magento setup:upgrade` to regenerate the extension classes and the interceptors. Attributes with a `null` value are left out of the response. |

## Related pages

- [Web API overview](/docs/{{version}}/web-api-overview): tokens, store codes, `searchCriteria` and async routes.
- [Message queues](/docs/{{version}}/message-queues): the consumers behind asynchronous routes.
- [webapi.xml](/docs/{{version}}/webapi_xml), [acl.xml](/docs/{{version}}/acl_xml) and
  [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml): the files this page uses.
- [Service contracts](/docs/{{version}}/service-contracts): the interfaces behind the routes.
- [GraphQL APIs](/docs/{{version}}/graphql-apis#content-add-your-own-query): expose the same data in GraphQL by calling
  the service contract from a resolver.
- [Add a custom authorization provider](/docs/{{version}}/add-a-custom-authorization-provider): how REST, SOAP and
  GraphQL find the caller and check the ACL.
