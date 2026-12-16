---
description: Build an Angular storefront with Daffodil, connect its Magento drivers to your Mage-OS GraphQL endpoint and open a product from your own catalog.
keywords: Daffodil, Angular, Mage-OS, headless storefront, GraphQL, Magento driver, ng add, proxy, store view, Apollo
---

# Getting started with Daffodil

[TOC]

[Daffodil](https://github.com/graycoreio/daffodil) is an open source toolkit for building storefronts with Angular.
In this guide you run an Angular application alongside a Mage-OS store, load its catalog and open a product by
its storefront URL. You can leave the store's current theme in place. The application gets its data from
[GraphQL](/docs/{{version}}/graphql-apis) and renders the page itself.

## How a product reaches the page

The [Magento driver](https://www.daff.io/docs/packages/driver/magento) runs inside your Angular application.
When a component asks for a product by SKU, Daffodil uses Apollo to query Mage-OS over GraphQL. The product
driver maps the SKU to `DaffProduct.id` and passes the product name through to the component.

In this example, the English store view calls the product “Mug” and the German view calls it “Tasse”.
The `Store` request header selects the view. The SKU stays the same.

```text diagram=daffodil-product
Angular    →  get('TEST-001')             →  Daffodil
Daffodil   →  /graphql, Store: de         →  Mage-OS
Mage-OS    →  sku: TEST-001, name: Tasse  →  Daffodil
Daffodil   →  id: TEST-001, name: Tasse   →  Angular
```

## Requirements

These steps ran with Mage-OS 4.2.0, [Daffodil 0.95.1](https://github.com/graycoreio/daffodil/releases/tag/v0.95.1),
Angular 22.3.3, Angular CLI 22.3.1 and Node.js 22.23.5.

- A [development store](/docs/{{version}}/installation-guide) with at least one enabled product visible in the
  catalog and search. The catalog example needs no additional Composer package.
- Node.js and npm on the machine that runs Angular. Check
  [Angular's version requirements](https://angular.dev/reference/versions) for the Node.js versions that work
  with Angular 22.

## Check the store first

Replace `app.shop.test` with the host of your store and `TEST-001` with the SKU of a visible product. Run the
request from the machine that will run Angular.

```bash
curl -sS https://app.shop.test/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ storeConfig { store_code } products(filter: {sku: {eq: \"TEST-001\"}}) { items { sku name url_key url_suffix } } }"}'
```

Check `data.storeConfig.store_code` and the product under `data.products.items`. Keep its name and URL for the
browser check below. If the list is empty, check the website assignment, visibility and
[indexers](/docs/{{version}}/indexers) before debugging Angular. An HTTP 200 response can still contain
[GraphQL errors](/docs/{{version}}/graphql-apis#content-errors).

## Create the Angular application

Start in a directory outside the Mage-OS project. The
[Daffodil generator](https://github.com/graycoreio/daffodil/blob/v0.95.1/tools/schematics/ng-add/schema.json)
sets up a fresh Angular project. It replaces the starter component and changes the routes and providers.

```bash
npx @angular/cli@22.3.1 new storefront --style=scss --routing --ssr=false \
  --defaults --skip-git --package-manager=npm
cd storefront
npx ng add @daffodil/commerce@0.95.1 --driver=magento --is-new-project
```

Confirm the package installation when prompted. Run the remaining commands in `storefront/`. Check the
installed packages with `npm ls @angular/core @daffodil/commerce @daffodil/product --depth=0`. Keep the lockfile
with the application so other developers can install the same versions with `npm ci`.

## Connect your store

The generator sets the endpoint to `https://demo.mage-os.org/graphql`. In `src/app/app.config.ts`, change the
existing call to `provideMagentoDriver` and keep the other providers.

```typescript
provideMagentoDriver({ uri: '/graphql' }),
```

Keep the generated version numbers in the imports. For example, the product driver ends in `/magento/2.4.7`
and the external router in `/magento/2.4.3`. Each number identifies the start of a
[Magento API version range](https://github.com/graycoreio/daffodil/blob/v0.95.1/docs/guides/essentials/drivers.md#versioned-drivers)
for that package. Both imports work with Mage-OS 4.2.0, which is based on Magento 2.4.9.

Use the [Angular development proxy](https://angular.dev/tools/cli/serve#proxying-to-a-backend-server)
to send requests for `/graphql` to Mage-OS. Create `proxy.conf.json` next to `angular.json` and replace the target
with your store's origin. The proxy keeps the path, so leave `/graphql` off the target.

```json
{
  "/graphql": {
    "target": "https://app.shop.test",
    "changeOrigin": true
  }
}
```

```bash
npm start -- --proxy-config proxy.conf.json
```

The browser requests `http://localhost:4200/graphql` from the same origin that served the page. Angular forwards
it to `https://app.shop.test/graphql`. This avoids a
[cross-origin request](/docs/{{version}}/web-api-overview#content-cors-for-browser-clients). Restart the server
after changing the proxy file. If Node.js rejects a local certificate that your system already trusts, start the
server with `NODE_USE_SYSTEM_CA=1 npm start -- --proxy-config proxy.conf.json` on the Node.js version above.

### Select a store view

The default configuration uses the default store view. To use a different view, first repeat the request above
with `-H 'Store: de'`, replacing `de` with your store view code. In `src/app/app.config.ts`, add `HttpHeaders` to
the existing import from `@angular/common/http`. Change the same provider to send the header on every request.

```typescript
provideMagentoDriver({
  uri: '/graphql',
  headers: new HttpHeaders({ Store: 'de' }),
}),
```

Reload the application and check the `Store` request header and a translated product name. See
[Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views)
for how Mage-OS selects the catalog and language.

## Verify the storefront

Open the local address printed by Angular, usually `http://localhost:4200/`. In the browser's **Network** panel,
filter for `graphql` and reload the page.

1. Under **Merchandise**, check a product name against the response to `MagentoGetAllProducts`. The starter
   requests one page of products. Your test SKU may be on another page.
2. Open a product. In a fresh session, `MagentoResolveUrlv243` identifies the URL as a product and
   `MagentoGetAProductByUrl` loads its details. Check the name against `data.route.name`.
3. Reload the product URL directly. For a product with `url_key` of `test-shirt` and `url_suffix` of `.html`,
   try `http://localhost:4200/test-shirt.html`. Use the actual path from your store.

If the curl request succeeds but the products fail to load, check both GET and POST at the proxy. The
[product driver](https://github.com/graycoreio/daffodil/blob/v0.95.1/libs/product/driver/magento/2.4.7/src/provider.ts)
registers its reads as cacheable GET requests. A proxy that only passes POST will pass the first curl check
and still break the product list.

## What the starter includes

`src/app/app.routes.ts` registers the home page, a product route and a fallback. The category links come from
the navigation driver. Following one in the generated application shows **Page Not Found** until you implement
a category route. Add cart, checkout and account flows separately.

Check a discounted product before reusing the price display. The starter applies Angular's `currency` pipe
to `product.price`. In this version the driver takes that number from `price_range.maximum_price.regular_price`.
On a configurable product it can differ from both the cheapest variant and the amount the shopper pays.
Compare the [regular and final prices](/docs/{{version}}/graphql-apis#content-query-products) and use the
currency returned by the store.

Run `npm run build` to build the application. This browser-only example writes the files to
`dist/storefront/browser/`. The development proxy stops with the development server. On a deployed storefront,
route `/graphql` to Mage-OS before the Angular fallback and serve `index.html` for direct visits to Angular routes.
Keep media URLs reachable. Check a product URL in a new tab as well as by following a link from the home page.

If the storefront uses a separate domain, check where account links in transactional emails lead. Graycore's
optional [email URL mapping](https://github.com/graycoreio/magento2-daffodil/blob/v0.2.4/docs/stories/emails.md)
shows how to send shoppers to routes in the Angular application.

## Test the generated navigation

The Angular CLI leaves a test for its original welcome page in `src/app/app.spec.ts`. After `ng add`, that
test fails with `No provider found for InjectionToken DaffNavigationDriver`. Replace the file with a test
that supplies a category and checks its link.

```typescript
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { DaffNavigationDriver } from '@daffodil/navigation/driver';
import { of } from 'rxjs';
import { expect, it } from 'vitest';
import { App } from './app';

it('links to a category from the navigation driver', async () => {
  const category = { id: '1', name: 'Shirts', url: '/shirts.html', children: [] };
  const driver = { getTree: () => of({ children: [category] }) };
  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: DaffNavigationDriver, useValue: driver }],
  });
  const fixture = TestBed.createComponent(App);
  await fixture.whenStable();
  const link = fixture.nativeElement.querySelector('nav a[href="/shirts.html"]');
  expect(link.textContent.trim()).toBe('Shirts');
});
```

Run `npx ng test --watch=false`. Expect one passing test. It checks that the menu renders the link. The
destination still needs a category page.

## Related pages

- [Angular components in Daffodil](/docs/{{version}}/daffodil-angular-components)
- [Module compatibility with Daffodil](/docs/{{version}}/daffodil-module-compatibility)
- [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack)
- [Graycore's Mage-OS and Daffodil starter](https://github.com/graycoreio/mage-os-ai-starter-daffodil)
  includes both projects in a development container.
