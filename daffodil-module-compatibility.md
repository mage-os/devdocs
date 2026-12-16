---
description: Check Mage-OS extensions for a Daffodil storefront. Add configurable option labels to the Magento product driver with a GraphQL fragment and a transform.
keywords: Daffodil, Mage-OS, extension compatibility, Angular, GraphQL fragment, product driver, transform, configurable_options, ConfigurableProduct
---

# Module compatibility with Daffodil

[TOC]

A module can calculate a discount on the server and show a message about it in a block. A Daffodil storefront
can receive the discounted price through GraphQL, but the block's template never runs in Angular. Check the
calculation, the API response and the storefront display separately.

## Check an extension

| What the extension provides | What to check on a Daffodil storefront |
| --- | --- |
| Admin screens, imports or scheduled jobs | Check the resulting data in the store view that the application requests. An Admin-only change usually needs no Angular code. |
| Layout XML, a block, a widget or a JavaScript component | Find the data behind the feature. Build the interaction in Angular. Installing a Hyvä compatibility module only changes pages rendered by a Hyvä theme. |
| A GraphQL field | Query the store directly. Then check whether the driver requests the field, maps it to a model property and passes it to the component. |
| A controller or a REST endpoint | Check who can call it and how it authenticates the shopper. Keep Admin and integration tokens out of browser code. |
| A payment or shipping method | Test the method on a real quote, including the available methods, totals, order placement and any return from the provider. A checkout renderer for a theme cannot run these steps in Angular. |

For example, [MageOS_RMA](/docs/{{version}}/mage-os-module-rma#content-web-api) provides GraphQL operations for
returns. An Angular return form can use those operations. For an extension that only provides a PHP service,
expose the data the shopper may read in a [GraphQL resolver](/docs/{{version}}/graphql-apis#content-add-your-own-query).
Check access in the resolver even if the application hides the link.

## Check the field in Mage-OS

The [featured product](/docs/{{version}}/daffodil-angular-components) should tell shoppers which options they
can choose, for example **Color, Size**. `Magento_ConfigurableProductGraphQl` already exposes the labels.
The base product query in Daffodil 0.95.1 leaves them out.

Run this query against your store's `/graphql` endpoint. Replace `TEST-SHIRT` with the SKU of a configurable
parent and `TEST-001` with a visible simple product. Use the same `Store` header as the application.

```graphql
query CheckOptions {
  products(filter: { sku: { in: ["TEST-SHIRT", "TEST-001"] } }) {
    items {
      sku
      __typename
      ... on ConfigurableProduct {
        configurable_options { uid label }
      }
    }
  }
}
```

Look for `configurable_options` on the `ConfigurableProduct` item. The simple product has no such field.
If the field is unknown, check the installed modules and your store's schema before editing the application.
The [GraphQL reference](/graphql/index.html#ConfigurableProduct) describes a clean installation.

## Extend the product driver

A **fragment** adds fields to the driver's existing query. A **transform** copies the values you need from
the response to the Daffodil product. This example asks for each option's ID and label. For variant selection, see
[Daffodil's configurable product package](https://github.com/graycoreio/daffodil/tree/v0.95.1/libs/product-configurable),
which also loads the available values and variants.

In the Angular project from [Getting started with Daffodil](/docs/{{version}}/daffodil-getting-started),
declare the dependency used for the `gql` template tag.

```bash
npm install apollo-angular@14
```

Add an optional property to Daffodil's product type in `src/app/storefront-product.d.ts`. The Angular CLI
includes declarations in both the application and its tests. Import the original module so TypeScript merges
the declaration with the existing interface.

```typescript
import '@daffodil/product';

declare module '@daffodil/product' {
  interface DaffProduct {
    optionLabels?: string[];
  }
}
```

Create `src/app/product-options.ts` for the fragment and transform. Include `uid` even though the component
only displays the label. Daffodil configures Apollo to identify each `ConfigurableProductOptions` object by
`uid`. Omitting it produces `Missing field 'uid' while extracting keyFields` in the application even when the
GraphQL query succeeds.

```typescript
import { gql } from 'apollo-angular';
import {
  type MagentoProduct,
  provideDaffProductMagentoExtraProductPreviewFragments,
  provideDaffProductMagentoExtraProductPreviewTransforms,
} from '@daffodil/product/driver/magento/2.4.7';

interface ProductWithOptions extends MagentoProduct {
  configurable_options?: Array<{ label: string | null } | null> | null;
}

export const productOptions = [
  ...provideDaffProductMagentoExtraProductPreviewFragments(gql`
    fragment StorefrontOptions on ConfigurableProduct {
      configurable_options { uid label }
    }
  `),
  ...provideDaffProductMagentoExtraProductPreviewTransforms<ProductWithOptions>(
    (product, source) => ({
      ...product,
      optionLabels: source.configurable_options?.flatMap(option =>
        option?.label ? [option.label] : []
      ),
    }),
  ),
];
```

Import the providers in `src/app/app.config.ts`.

```typescript
import { productOptions } from './product-options';
```

Add this entry to the existing `providers` array after `provideDaffProductMagentoDriver()`.

```typescript
...productOptions,
```

Daffodil's
[product service](https://github.com/graycoreio/daffodil/blob/v0.95.1/libs/product/driver/magento/2.4.7/src/product.service.ts)
includes preview fragments in `get()`, `getByUrl()` and `getAll()`. The preview transform runs for both single
products and listings. Check the response size with a full page of products before adding more fields.
Requesting all variants of every item can make a listing much slower.

## Show the labels

In `src/app/featured-product.ts`, add this markup after the closing `</h3>` inside the branch that has a product.

```html
@if (product.optionLabels?.length) {
  <p><strong>Options</strong> {{ product.optionLabels?.join(', ') }}</p>
}
```

Set the featured SKU in `src/app/daff/pages/home/home.component.ts` to the configurable parent. Reload and
inspect `MagentoGetAProduct` in **Network**. The query now includes `StorefrontOptions`, and the labels appear
under the link without a second request for options. Switch back to the simple SKU. The entire paragraph
should disappear.

## Apply the same steps to a custom module

For a field such as [vendor_badge](/docs/{{version}}/graphql-apis#content-add-a-field-to-an-existing-type),
deploy and verify the backend field first. Put the fragment on `ProductInterface` when all product types
expose the field. Map the nullable string to a property on the product and render it with Angular text
interpolation. Remove the field from deployed clients before removing it from the schema. An unknown field
can prevent the whole product query from running.

Check public catalog fields with a guest request. Keep customer-specific values out of shared
[cached responses](/docs/{{version}}/graphql-apis#content-caching). If the resolver loads extra records,
use a [batch resolver](/docs/{{version}}/graphql-apis#content-batch-resolvers) to avoid a database query
for each product in the list.

## Related pages

- [Angular components in Daffodil](/docs/{{version}}/daffodil-angular-components)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [schema.graphqls](/docs/{{version}}/schema_graphqls)
- [Add a payment provider](/docs/{{version}}/add-a-payment-provider)
