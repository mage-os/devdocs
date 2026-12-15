---
description: schema.graphqls reference for Mage-OS. Declare GraphQL types, queries and mutations, connect them to PHP with directives, and extend other modules' types.
keywords: Mage-OS, schema.graphqls, GraphQL schema, @resolver, @doc, @cache, @typeResolver, @deprecated, Query, Mutation, interface, enum, input
---

# schema.graphqls

[TOC]

`etc/schema.graphqls` adds types, queries and mutations to the GraphQL API of Mage-OS. The file uses the GraphQL
schema definition language plus a few directives that connect fields to PHP classes.
`Magento\Framework\GraphQlSchemaStitching\GraphQlReader` merges the `schema.graphqls` files of all enabled modules into
one schema, which is served at `/graphql`. The merged schema is cached in the `config` cache, so run
`bin/magento cache:clean config` after a change. Cached GET responses stay in the full page cache until you clean it as
well.

How to send requests, how caching works and a complete tutorial with a resolver and cache tags are on
[GraphQL APIs](/docs/{{version}}/graphql-apis).

## Location and merging

- Path: `<module>/etc/schema.graphqls`. There are no area-specific variants and no other file names.
- `Magento_GraphQl` declares the empty root types `Query` and `Mutation` and the directives. Add `Magento_GraphQl` to
  the `<sequence>` in your [module.xml](/docs/{{version}}/module_xml) and require `magento/module-graph-ql`.
- Types with the same name merge field by field, in module load order. To add a field to a type of another module,
  declare the type again with only your field, as core modules do with `type Query {`. Writing `extend type` has the
  same effect.
- When two files declare the same field, the module that loads later replaces it. A test module that redeclared a
  field with a new `@doc` changed the description in the schema.
- All modules share one namespace for type names. Prefix your types (`VendorFaqQuestion`, not `Question`), or they merge
  into a type of another module.
- There is no schema file to validate against. A syntax error or an unknown type in any module's `schema.graphqls`
  makes every request to `/graphql` fail with HTTP 500, not only the requests for that module's fields.

## Example

A query that returns FAQ questions. `etc/schema.graphqls`:

```graphql
type Query {
    vendorFaqQuestions(
        status: VendorFaqQuestionStatus @doc(description: "Return only questions with this status. Default: PUBLISHED.")
        pageSize: Int = 10 @doc(description: "The maximum number of questions to return.")
    ): VendorFaqQuestions
        @resolver(class: "Vendor\\Module\\Model\\Resolver\\Questions")
        @cache(cacheable: false)
        @doc(description: "Return the FAQ questions of the current store view.")
}

type VendorFaqQuestions @doc(description: "A list of FAQ questions.") {
    items: [VendorFaqQuestion] @doc(description: "The questions.")
    total_count: Int @doc(description: "The number of questions that match the arguments.")
}

type VendorFaqQuestion @doc(description: "An FAQ question and its answer.") {
    question_id: Int! @doc(description: "The ID of the question.")
    question: String @doc(description: "The question.")
    answer: String @doc(description: "The answer.")
    status: VendorFaqQuestionStatus @doc(description: "The status of the question.")
    position: Int @deprecated(reason: "Questions are sorted by `question_id`.")
}

enum VendorFaqQuestionStatus @doc(description: "The status of an FAQ question.") {
    PUBLISHED @doc(description: "Shown on the storefront.")
    DRAFT @doc(description: "Not shown on the storefront.")
}
```

The resolver returns an array whose keys match the fields of `VendorFaqQuestions`. The fields of `VendorFaqQuestion`
need no resolver of their own: Mage-OS reads them from the array of each item. The questions are hard-coded to keep the
example short; a real module loads them through a repository.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Resolver;

use Magento\Framework\GraphQl\Config\Element\Field;
use Magento\Framework\GraphQl\Exception\GraphQlInputException;
use Magento\Framework\GraphQl\Query\ResolverInterface;
use Magento\Framework\GraphQl\Schema\Type\ResolveInfo;

class Questions implements ResolverInterface
{
    private const QUESTIONS = [
        ['question_id' => 1, 'question' => 'Do you ship abroad?', 'answer' => 'Yes.', 'status' => 'PUBLISHED'],
        ['question_id' => 2, 'question' => 'Can I pay by invoice?', 'answer' => 'Not yet.', 'status' => 'DRAFT'],
        ['question_id' => 3, 'question' => 'How long is delivery?', 'answer' => '2-3 days.', 'status' => 'PUBLISHED'],
    ];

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
        $status = $args['status'] ?? 'PUBLISHED';
        $pageSize = $args['pageSize'] ?? 10;
        if ($pageSize < 1) {
            throw new GraphQlInputException(__('pageSize must be greater than 0.'));
        }

        $items = array_values(array_filter(
            self::QUESTIONS,
            static fn (array $question): bool => $question['status'] === $status
        ));

        return [
            'items' => array_slice($items, 0, $pageSize),
            'total_count' => count($items),
        ];
    }
}
```

A query with the `DRAFT` status:

```graphql
{
  vendorFaqQuestions(status: DRAFT) {
    total_count
    items {
      question_id
      question
    }
  }
}
```

```json
{"data":{"vendorFaqQuestions":{"total_count":1,"items":[{"question_id":2,"question":"Can I pay by invoice?"}]}}}
```

`vendorFaqQuestions(pageSize: 0)` returns the message of the `GraphQlInputException` in `errors`, with
`"category":"graphql-input"`.

## Reference

### Definitions

| Definition | Use |
|------------|-----|
| `type` | An output type with fields. `type Query` and `type Mutation` hold the entry points. |
| `input` | An input type for arguments, for example a filter or the data of a mutation; see [Add a mutation](/docs/{{version}}/graphql-apis#content-add-a-mutation). |
| `enum` | A fixed list of values. The resolver receives and returns the value names as strings. |
| `interface` | Fields shared by several types. Needs `@typeResolver`. |
| `union` | One of several types. Needs `@typeResolver`. No core module declares one. |
| `scalar` | A custom scalar type. |

A `type` that `implements` an interface gets the fields of the interface copied into it, also fields that other
modules add to the interface later. This is how a field added to `ProductInterface` appears on `SimpleProduct`,
`ConfigurableProduct` and the other product types, see
[Add a field to an existing type](/docs/{{version}}/graphql-apis#content-add-a-field-to-an-existing-type).

### Directives

| Directive | On | Description |
|-----------|----|-------------|
| `@resolver(class: "...")` | field | Class that returns the value of the field. It implements `Magento\Framework\GraphQl\Query\ResolverInterface`, `BatchResolverInterface` or `BatchServiceContractResolverInterface` from the same namespace. Fields without it take the value with the same key from the array that the parent resolver returned. |
| `@doc(description: "...")` | type, field, argument, enum value | Description that clients see through introspection. |
| `@cache(cacheIdentity: "...")` | field with `@resolver` | Class implementing `Magento\Framework\GraphQl\Query\Resolver\IdentityInterface` that returns the cache tags of the result. |
| `@cache(cacheable: false)` | field with `@resolver` | The response is never cached, for example for customer data. |
| `@deprecated(reason: "...")` | field | Marks the element as deprecated. Introspection shows `isDeprecated: true` and the reason; the field keeps working. |
| `@typeResolver(class: "...")` | interface, union | Class implementing `Magento\Framework\GraphQl\Query\Resolver\TypeResolverInterface` that returns the name of the concrete type for a value. Core: `ProductInterface @typeResolver(class: "Magento\\CatalogGraphQl\\Model\\ProductInterfaceTypeResolverComposite")`. |

Write class names with escaped backslashes: `"Vendor\\Module\\Model\\Resolver\\Questions"`. Caching and cache tags are
explained in [GraphQL APIs](/docs/{{version}}/graphql-apis#content-caching).

### Arguments and default values

Arguments are declared in parentheses after the field name. An argument that the client leaves out and that has no
default is missing from `$args`, so read arguments with `??`.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, an argument default of `false`, `0`, `0.0`, `""`, `"0"` or an enum value never reaches
> the resolver and is missing from the introspection result
> ([mageos-magento2#517](https://github.com/mage-os/mageos-magento2/issues/517)). Set these defaults in the resolver
> instead, as the example does for `status`, and name them in the `@doc` of the argument.

A test query with the defaults `Int = 5`, `String = "x"`, `Boolean = true` and `Float = 0.5` received them in `$args`.
`Boolean = false`, `Int = 0`, `String = "0"` and `status: VendorFaqQuestionStatus = DRAFT` were missing. Fields of an
`input` type get no default at all, whatever its value: with `input VendorFaqFilter { size: Int = 5 }`, the argument
`filter: {}` arrived as an empty array.

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with requests sent to `/graphql`. Mage-OS 4.1.0
and 4.2.0 don't change the GraphQL framework.

## Related pages

- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [module.xml](/docs/{{version}}/module_xml)
- [di.xml](/docs/{{version}}/di_xml)
- [webapi.xml](/docs/{{version}}/webapi_xml) for REST and SOAP
