---
description: Build a featured product component in Angular with Daffodil's product driver, link to the Mage-OS product URL and test SKU changes without a store.
keywords: Daffodil, Angular, DaffProductDriver, DaffProduct, SKU, product page, GraphQL, RouterLink, RxJS, Vitest
---

# Angular components in Daffodil

[TOC]

Add a featured product to the home page of the application from
[Getting started with Daffodil](/docs/{{version}}/daffodil-getting-started). Give the component a SKU and it
shows the product name, stock status and a link to the product page. Changing the SKU reloads just that component.

This example uses Daffodil 0.95.1 and Angular 22. The application already registers
`provideDaffProductMagentoDriver()` in `src/app/app.config.ts`. Inject `DaffProductDriver` in the component.
Angular supplies the Magento implementation, so the component doesn't need to know the GraphQL endpoint or query.

## Choose a product lookup

| What you have | Driver call | Result with the Magento driver |
| --- | --- | --- |
| A SKU | `get('TEST-001')` | Filters `products` by SKU and returns the main product ID and a list of products. |
| A storefront path | `getByUrl('test-shirt.html')` | Queries `route` and returns the same shape. Use the store's actual URL suffix. |
| A home page listing | `getAll()` | Queries `products` with an empty search string and returns an array. The server's default page size applies. |

The Magento implementation of the
[product driver](https://github.com/graycoreio/daffodil/blob/v0.95.1/libs/product/driver/magento/2.4.7/src/product.service.ts)
uses the SKU as `DaffProduct.id`. For `get()` and `getByUrl()`, find the product whose ID matches the response's
`id`. Other entries in `products` can belong to related products. On a listing, pass each loaded product to its
card. Calling `get()` in every card adds one lookup per SKU.

## Write the component

Create `src/app/featured-product.ts` in the Angular project.

```typescript
import { AsyncPipe } from '@angular/common';
import { Component, inject, input } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { DaffProductDriver } from '@daffodil/product/driver';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

@Component({
  selector: 'app-featured-product',
  imports: [AsyncPipe, RouterLink],
  template: `
    <section aria-live="polite">
      <h2>Featured product</h2>
      @if (result$ | async; as result) {
        @if (result.product; as product) {
          <h3><a [routerLink]="product.url">{{ product.name }}</a></h3>
          @if (product.in_stock !== undefined) {
            <p>{{ product.in_stock ? 'In stock' : 'Out of stock' }}</p>
          }
        } @else {
          <p>Product unavailable.</p>
        }
      } @else {
        <p>Loading product…</p>
      }
    </section>
  `,
  styles: `
    section { padding: 1.5rem 2rem; background: #f5f7fa; overflow-wrap: anywhere; }
    h2 { margin: 0; font-size: 1rem; }
    h3 { margin: 0.5rem 0; font-size: 1.5rem; }
    p { margin: 0.5rem 0 0; line-height: 1.4; }
  `,
})
export class FeaturedProduct {
  readonly sku = input.required<string>();
  private readonly driver = inject(DaffProductDriver);

  readonly result$ = toObservable(this.sku).pipe(
    switchMap(sku => this.driver.get(sku).pipe(
      map(({ id, products }) => ({ product: products.find(item => item.id === id) })),
      catchError(() => of({ product: null })),
      startWith(null),
    )),
  );
}
```

`switchMap` stops listening to the previous lookup when the input changes. `startWith(null)` clears the old
product while the new one loads. Keeping `catchError` inside `switchMap` lets the next SKU work even if this
request fails. The template subscribes once with `AsyncPipe` and renders the name as text.

## Show it on the home page

Replace the generated welcome section with the featured product and keep the catalog below it. Use a SKU from
your store in `src/app/daff/pages/home/home.component.ts`.

```typescript
import { Component } from '@angular/core';
import { FeaturedProduct } from '../../../featured-product';
import { ProductListComponent } from '../../product/components/product-list/product-list.component';

@Component({
  selector: 'app-home',
  imports: [FeaturedProduct, ProductListComponent],
  template: `
    <app-featured-product sku="TEST-001" />
    <app-product-list />
  `,
})
export class HomeComponent {}
```

Reload the home page. In **Network**, look for `MagentoGetAProduct` with the SKU in `variables`. The name above
**Merchandise** should match `data.products.items[0].name` for that SKU. Follow the link and check the product
heading. Then try a SKU that doesn't exist. The component shows **Product unavailable** and the listing still
works. The same message covers a failed request, so inspect the response when diagnosing it.

## Test a change of SKU

Use Angular's dependency injection to supply a test driver. This test starts with a failed request, changes
the input and checks that the link points to the main product even when another product comes first in the
response. Create `src/app/featured-product.spec.ts`.

```typescript
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { DaffProductDriver } from '@daffodil/product/driver';
import { of, throwError } from 'rxjs';
import { expect, it } from 'vitest';
import { FeaturedProduct } from './featured-product';

it('recovers after a failed lookup and links to the requested product', async () => {
  const driver = {
    get: (sku: string) => sku === 'TEST-001'
      ? of({
          id: sku,
          products: [
            { id: 'TEST-002', name: 'Socks', url: '/socks.html' },
            { id: sku, name: 'Shirt', url: '/shirt.html', in_stock: true },
          ],
        })
      : throwError(() => new Error('Lookup failed')),
  };

  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: DaffProductDriver, useValue: driver }],
  });
  const fixture = TestBed.createComponent(FeaturedProduct);
  fixture.componentRef.setInput('sku', 'MISSING');
  await fixture.whenStable();
  expect(fixture.nativeElement.textContent).toContain('Product unavailable');

  fixture.componentRef.setInput('sku', 'TEST-001');
  await fixture.whenStable();
  const link = fixture.nativeElement.querySelector('a');
  expect(link.textContent).toBe('Shirt');
  expect(link.getAttribute('href')).toBe('/shirt.html');
});
```

```bash
npx ng test --watch=false --include=src/app/featured-product.spec.ts
```

Expect one passing test. It exercises the component without making a network request. Keep the browser check
to verify the real driver, the store view and URL resolution.

## Related pages

- [Module compatibility with Daffodil](/docs/{{version}}/daffodil-module-compatibility)
- [GraphQL APIs](/docs/{{version}}/graphql-apis#content-query-products)
- [Daffodil drivers](https://github.com/graycoreio/daffodil/blob/v0.95.1/docs/guides/essentials/drivers.md)
