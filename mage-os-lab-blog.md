---
description: Install the optional MageOS_Blog module on Mage-OS 4.2.0, publish posts, use its GraphQL and REST APIs, and configure scheduling and Hyvä.
keywords: Mage-OS Lab, MageOS_Blog, mage-os/module-blog, blog posts, GraphQL, REST API, Hyvä, permalinks, cron
---

# Blog

[TOC]

`MageOS_Blog` is an optional [Mage-OS Lab](https://mage-os.org/labs/?project=module-blog)
extension. It adds posts, categories, tags and authors to the Admin and a blog
to the storefront. Mage-OS 4.2.0 ships without it. This guide uses
[mage-os/module-blog 2.0.0](https://github.com/mage-os-lab/module-blog/tree/v2.0.0).

We checked the post list, article, RSS feed, GraphQL queries and REST
requests on a Mage-OS 4.2.0 store using Luma.

> **Warning**
> On a Hyvä storefront, stay on Blog 1.7.0 for now. The Hyvä companion 1.0.0
> doesn't accept Blog 2.0.0. See
> [Use a Hyvä storefront](#content-use-a-hyvä-storefront).

## Install and enable the blog

Run these commands from the project root on a development store.

```bash
composer require mage-os/module-blog:2.0.0
bin/magento module:enable MageOS_Blog
bin/magento setup:upgrade
bin/magento cache:clean
bin/magento module:status MageOS_Blog
bin/magento config:show mageos_blog/general/enabled
```

The module should be enabled, but the blog is off on a fresh installation, so
the last command prints an empty line. To publish the blog, open **Content > Blog > Configuration**,
choose the scope, set **General > Enabled** to **Yes** and save. For the
default scope, you can also use the CLI.

```bash
bin/magento config:set mageos_blog/general/enabled 1
bin/magento cache:clean config block_html full_page
```

On Mage-OS Minimal 4.1.0, the module's README also asks for
`composer require "spomky-labs/aes-key-wrap:^7.0"`, a
[token dependency missing from that distribution](https://github.com/mage-os/generate-mirror-repo-js/issues/394).

Check **Permalinks > Blog Route** before publishing. The examples below
assume `blog`. If a CMS page already uses that path, pick an unused route.

## Publish a post

1. Open **Content > Blog > Posts** and select **Add New Post**.
2. Set **Title** to `Packing a daypack`, **URL Key** to `packing-a-daypack`
   and **Status** to **Published**.
3. Under **Content**, enter a short introduction in **Short Content** and
   the full article in **Content**.
4. Under **Stores > Store Views**, select only the store view where you
   enabled the blog. Save the post.

Open `/blog` as a visitor in that store view. Follow **Packing a daypack**
to `/blog/packing-a-daypack` and check the article. The RSS feed at
`/blog/rss` is enabled by default.

On a multistore installation, choose the store views explicitly. An empty
assignment makes a published post available in all store views where the
blog is enabled. To keep a post private while editing, choose **Draft**.

To show the article on a product page, select the product under
**Related > Related Products** on the post. In the blog configuration,
turn on **Related Posts on Product Pages > Enabled**. This setting is
off by default.

## Read the post through GraphQL

Send this query to `/graphql` without a token. Set the `Store` request
header to the code of the store view you selected on the post.

```graphql
query DaypackPost {
  blogPost(url_key: "packing-a-daypack") {
    id
    title
    url_key
  }
}
```

The response contains the post with its type-prefixed ID:

```json
{
  "data": {
    "blogPost": {
      "id": "YmxvZ3Bvc3QvMQ==",
      "title": "Packing a daypack",
      "url_key": "packing-a-daypack"
    }
  }
}
```

If the post is missing, check the store view, **Enabled** and **Status**.
An admin token with the `MageOS_Blog::post` permission can also read drafts,
so use an anonymous request to check what visitors see.

The `id` is the base64 form of the entity type and database ID, here
`blogpost/1`. Treat it as opaque and pass it back unchanged in lookups,
filters and mutations. `blogPost` takes either `id` or `url_key`.

Categories, tags and authors have a paginated `posts` field. Page sizes
above 100 are reduced to 100, and zero or negative values return an error.

```graphql
query NewsPosts {
  blogCategory(url_key: "news") {
    id
    title
    posts(pageSize: 5, sort: {publish_date: DESC}) {
      total_count
      items { id title }
    }
  }
}
```

The core `route` query resolves posts, categories, tags, authors, the blog
home page and the search page. It returns `null` for unknown URLs and for
posts a visitor can't see.

```graphql
query DaypackRoute {
  route(url: "blog/packing-a-daypack") {
    type
    relative_url
    redirect_code
    ... on BlogPost { id title }
  }
}
```

Here `type` is `BLOG_POST` and `redirect_code` is `0`. Generate clients from
the installed schema, or read the
[2.0.0 schema](https://github.com/mage-os-lab/module-blog/blob/v2.0.0/etc/schema.graphqls).

> **Warning**
> In Blog 1.4.5 to 2.0.0, `route` returns an internal server error for every
> product, category and CMS page while the module is installed.
> `route(url: "/")` and `urlResolver(url: "/")` return `null` instead of the
> CMS home page. Blog URLs still resolve. The
> [fix on `main`](https://github.com/mage-os-lab/module-blog/pull/77) is
> unreleased. If your headless storefront loads pages through `route`, test
> those URLs before you install the blog.

### Upgrade a GraphQL client from 1.x

Version 2.0.0 breaks clients written for 1.x. Update saved queries and clear
cached blog IDs before you upgrade the module:

- A numeric ID, such as `blogPost(id: 1)`, now returns
  `The requested blog post was not found.` Look the entity up by URL key, or by
  slug for authors, and store the new `id`.
- `store_ids`, `views_count`, `author_id`, `category_ids`, `tag_ids` and
  `parent_id` are gone. Select `author { id }`, `categories { id }`,
  `tags { id }` or `parent { id }` instead.
- The filters are named `id`, `category`, `tag`, `author` and `parent`.
  `store` takes a store view code. A numeric store ID matches nothing and
  doesn't raise an error.

The module's
[GraphQL upgrade guide](https://github.com/mage-os-lab/module-blog/blob/v2.0.0/docs/graphql-upgrade.md)
lists every replacement, including those for mutations. Database IDs and
storefront URLs don't change.

## Manage the blog through REST

Version 2.0.0 adds REST endpoints for admin users and integrations. Every
request, including a read, needs a token with the matching permission. See
[Authentication](/docs/{{version}}/web-api-overview#content-authentication).

| Collection | Body key | Permission |
|---|---|---|
| `/V1/blog/posts` | `post` | `MageOS_Blog::post` |
| `/V1/blog/categories` | `category` | `MageOS_Blog::category` |
| `/V1/blog/tags` | `tag` | `MageOS_Blog::tag` |
| `/V1/blog/authors` | `author` | `MageOS_Blog::author` |

Send `GET` or `POST` to a collection. Append the ID for `GET`, `PUT` or
`DELETE` on one record. REST uses the numeric database IDs, not the GraphQL
ones. This request creates a draft in the store view with ID 1:

```bash
BASE="https://app.shop.test/rest/default"
TOKEN="<token>"
curl -s -X POST "$BASE/V1/blog/posts" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"post": {"title": "Summer news", "status": 0, "store_ids": [1]}}'
```

The response contains the new `post_id` and the generated `url_key`,
`summer-news`. The status values are `0` for draft, `1` for scheduled, `2` for
published and `3` for archived.

A list request needs `searchCriteria`. Without it, the endpoint returns
HTTP 400. The `-g` option stops curl from interpreting the brackets.

```bash
curl -gs "$BASE/V1/blog/posts?searchCriteria[pageSize]=10" \
  -H "Authorization: Bearer $TOKEN"
```

A `PUT` request changes only the fields you send. It keeps the store,
category and tag links you leave out.

> **Warning**
> An empty or missing `store_ids` on creation, or `"store_ids": []` in an
> update, assigns the entity to all store views.

## Import posts with PHP

For a PHP importer, inject `MageOS\Blog\Api\PostRepositoryInterface`.
Its `save()` method updates store, category, tag and product links, and
a plugin writes the post's URL rewrites. Direct inserts into
`mageos_blog_post` skip those steps.

## If the Posts grid fails to load

If the Admin shows `Not registered handle mageos_blog_post_listing_data_source`,
check whether the optional
[Catalog Data AI 2.0.7](/docs/{{version}}/mage-os-lab-catalog-data-ai#content-before-you-install)
module is enabled. On our 4.2.0 test store this also affected **Content >
Pages**. The storefront could still display published posts.

## Schedule publication

Set **Status** to **Scheduled** and enter a **Publish Date**. If you select
**Published**, visitors can see the post even when the date is in the future.

The `mageos_blog_publish_scheduled_posts` job runs every minute in the
`default` cron group. It compares the stored date with the current UTC
time and changes due posts to **Published**.

If a post stays scheduled, check that the blog is enabled and look for the
job code in `cron_schedule`. Check the application logs for
`[MageOS_Blog] Scheduled publish failed` if a due post remains unpublished.

## Update permalinks

Saving a new route or segment in the Admin rebuilds the affected URL
rewrites and creates redirects from the old paths. The RSS feed stays at
`/blog/rss`. If you deploy permalink changes with `app:config:import`,
preview the rewrite changes separately.

```bash
bin/magento mageos:blog:url-rewrite:regenerate --dry-run
```

Review the counts first. The command also assigns posts, categories and
tags with missing store assignments to **All Store Views**. Correct any
assignments that should be narrower before applying the changes.

```bash
bin/magento mageos:blog:url-rewrite:regenerate
bin/magento cache:clean block_html full_page
```

## Use a Hyvä storefront

The base package delivers its styles through Luma's LESS build. On Hyvä 3
with Tailwind 4, install the
[Hyvä companion](https://github.com/mage-os-lab/module-blog-hyva/tree/v1.0.0)
for templates, styles and a **Blog** entry in the main menu. Version 1.0.0
requires `mage-os/module-blog` `^1.3`, so Composer refuses to install it next
to Blog 2.0.0. Use it with Blog 1.7.0, which has the 1.x GraphQL schema and
no REST endpoints. Composer also
installs `hyva-themes/magento2-compat-module-fallback` if it is missing.
Replace `Vendor/theme` with your theme.

```bash
composer require mage-os/module-blog:1.7.0 mage-os/module-blog-hyva:1.0.0
bin/magento module:enable Hyva_CompatModuleFallback MageOS_BlogHyva
bin/magento setup:upgrade
bin/magento hyva:config:generate
npm --prefix app/design/frontend/Vendor/theme/web/tailwind run build
bin/magento cache:clean
```

If posts render without styling, check for the companion in
`app/etc/hyva-themes.json` and its CSS import
in the theme's `web/tailwind/generated/hyva-source.css`. Rebuild the theme
after correcting the configuration.

## Turn off the blog

Set **General > Enabled** to **No** in each scope where you enabled the
blog. Clean the configuration, block and full-page caches. Revisit the
post as a visitor and check that it returns a 404. The posts remain
editable in the Admin.

Before removing the package, remove blog widgets and links from CMS
content and back up the database and `pub/media/mageos_blog/`. The module
declares 11 `mageos_blog_*` tables. Disabling the module and running
`setup:upgrade` can drop those tables.

## Related pages

- [Mage-OS modules](/docs/{{version}}/mage-os-modules)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [REST APIs](/docs/{{version}}/rest-apis)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility)
