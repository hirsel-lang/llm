# BAML SAP fixtures

The fixture inputs come from the Apache-2.0 BAML SAP tests at
`dd7bc974eee07b442d1b0b3061d7990d0e0adc81`. Each row in
`cases.json` records the upstream test, the original input, the BAML
expected value, the translated Hirsel shape and the Hirsel expectation.
The Hirsel test driver compares canonical JSON or a typed refusal.

- Same: 6. Hirsel nominal sums add an external tag to the same selected value.
- Differs: 1. Required members remain pending during partial parsing.
- Cut: 1. Comma-grouped numeric input is refused.

Regenerate from that exact BAML checkout with `tools/harvest /tmp/ref-baml`.
The fixtures include selected inputs and expected values from upstream.
The test driver and shape translations are specific to this package.

[Upstream corpus](https://github.com/BoundaryML/baml/tree/dd7bc974eee07b442d1b0b3061d7990d0e0adc81/baml_language/crates/bex_sap/src/tests)
