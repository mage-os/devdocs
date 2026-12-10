---
description: Build a REST endpoint in a Mage-OS module with a service contract, webapi.xml and acl.xml, and add fields to core API responses with extension attributes.
keywords: Mage-OS custom REST endpoint, webapi.xml, acl.xml, service contract, data interface, di.xml preference, extension attributes, plugin, web API
---

# Create a web API endpoint

[TOC]

In Mage-OS you don't write controllers for REST or SOAP. You define a service contract (PHP interfaces), map a URL to
one of its methods in `etc/webapi.xml`, and protect it with an ACL resource. Mage-OS converts JSON to method arguments
and return values back to JSON. This page builds a module `Vendor_Module` with two endpoints that return a short
product summary, and then adds a field to the existing order API.

```text
app/code/Vendor/Module/
├── Api/
│   ├── Data/
│   │   └── ProductSummaryInterface.php
│   └── ProductSummaryManagementInterface.php
├── Model/
│   ├── ProductSummary.php
│   └── ProductSummaryManagement.php
├── Plugin/
│   └── AddTrackingNumbersToOrders.php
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
`anonymous` for public routes and `self` for routes that act on the customer of a customer token. A `self` route must
take the customer ID from the token, not from the request: core's `GET /V1/customers/me` forces it with
`<data><parameter name="customerId" force="true">%customer_id%</parameter></data>`. An `anonymous` route has no caller
to check, so the service method itself must not return or change data that belongs to someone. See
[webapi.xml](/docs/{{version}}/webapi_xml#content-data-and-parameter) for all elements.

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
| The extension attribute is missing from the response | Run `bin/magento setup:upgrade` to regenerate the extension classes and the interceptors. Attributes with a `null` value are left out of the response. |

## Related pages

- [Web API overview](/docs/{{version}}/web-api-overview): tokens, store codes, `searchCriteria` and async routes.
- [webapi.xml](/docs/{{version}}/webapi_xml), [acl.xml](/docs/{{version}}/acl_xml) and
  [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml): the files this page uses.
- [Service contracts](/docs/{{version}}/service-contracts): the interfaces behind the routes.
- [GraphQL APIs](/docs/{{version}}/graphql-apis#content-add-your-own-query): expose the same data in GraphQL by calling
  the service contract from a resolver.
- [Add a custom authorization provider](/docs/{{version}}/add-a-custom-authorization-provider): how REST, SOAP and
  GraphQL find the caller and check the ACL.
