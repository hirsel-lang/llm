# BAML SAP fixtures

The Apache-2.0 BAML SAP tests are pinned at
`dd7bc974eee07b442d1b0b3061d7990d0e0adc81`. The extractor reads the committed Git
tree, including the deserializer macros, the word-example wrapper, the tuple
and union assertion macros, and handwritten tests. Handwritten checks that
exercise BAML internals carry their Rust assertion and are accounted for below.

`cases.json` records the upstream path, test name, input, shape and assertion.
A translated shape names the codec type used in `cases.hirsel`. The generated
laws run each `same` and `differs` row in its original final or partial mode.
They compare JSON structurally and run the typed SAP decoder on success.
The generator derives nominal sum tags from the upstream expected JSON.
`rulings.json` records the reasoning and independent expectations for specific
departures. An open row checks that the upstream oracle still differs and
that SAP returns a semantic refusal or a decodable value.

| Disposition | Rows |
| --- | ---: |
| `same` | 180 |
| `differs` | 44 |
| `cut` | 77 |
| `untranslatable` | 288 |
| **Total** | **589** |

| Reason | Rows |
| --- | ---: |
| `differs(EOF closes quoted strings)` | 1 |
| `differs(bare values end at a delimiter)` | 2 |
| `differs(equal-cost alternatives are ambiguous)` | 7 |
| `differs(fractional notation)` | 1 |
| `differs(implied required member)` | 3 |
| `differs(multiple enum names are ambiguous)` | 2 |
| `differs(open: inner quote followed by a delimiter)` | 2 |
| `differs(open: malformed placeholder before a valid object)` | 1 |
| `differs(open: overlapping malformed object prefixes)` | 1 |
| `differs(primitive token required)` | 6 |
| `differs(required fields stay pending)` | 15 |
| `differs(triple-quoted strings excluded)` | 3 |
| `cut(comma or currency numbers)` | 3 |
| `cut(synthesized defaults)` | 1 |
| `cut(tuples)` | 73 |
| `untranslatable(BAML bigint or coercion flags)` | 2 |
| `untranslatable(BAML bigint)` | 14 |
| `untranslatable(BAML enum aliases or descriptions)` | 88 |
| `untranslatable(BAML enum description matching)` | 1 |
| `untranslatable(BAML field aliases)` | 46 |
| `untranslatable(BAML stream attributes)` | 19 |
| `untranslatable(BAML stream state)` | 9 |
| `untranslatable(field name outside Hirsel record syntax)` | 31 |
| `untranslatable(non-string BAML map keys)` | 3 |
| `untranslatable(numeric or boolean literal type)` | 22 |
| `untranslatable(recursive BAML class needs a boxed or mutually recursive codec)` | 10 |
| `untranslatable(recursive BAML type alias)` | 21 |
| `untranslatable(string literal outside Hirsel variant syntax)` | 22 |

With the pinned Hirsel toolchain on PATH, regenerate with
`tools/harvest /tmp/ref-baml`. The fixture inputs and upstream assertions
retain the accompanying Apache-2.0 license.

[Upstream corpus](https://github.com/BoundaryML/baml/tree/dd7bc974eee07b442d1b0b3061d7990d0e0adc81/baml_language/crates/bex_sap/src/tests)
