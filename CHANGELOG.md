# Changes

## Unreleased

These changes break callers of 2.0.0.

- `Api` adds `Bedrock` and `Auth` adds `SigV4`. Buffered Converse uses
  `bedrock.sign` and `bedrock.answer`. The signing dependency requires Hirsel 0.5.2.
- `ToolDef` has a field `strict`, and `Usage` a field `cache_write_long`. Code that builds either
  must set it: `false` and `None` keep the old meaning.
- `Event` has a case `Receipt`, sent once for each attempt the provider answered. `Reply` has a field
  `receipt`. A match on every event needs the new case.
- `wire.release` now closes a failed turn of every protocol: it adds the usage known so far and the
  receipt, no longer only the calls that Chat holds back.
- `live.exchange` takes `mut found: Option[String]` before its callback, for the request ID.
- `policy.Attempt` has the fields `usage` and `receipt`. `policy.stream` hands over usage and receipt
  together with the first output, so an attempt that showed nothing leaves them only in its `Attempt`.
- `Feature` has a case `StrictTools`. In `route`, `Need` has a case `StrictTools` and `Refused` a case
  `NotStrict`.
- Chat and Responses now report `cache_write`, and `input` no longer includes those tokens.
- A Chat reply with the finish reason `error` is now a failure that is not sent again. It used to
  end as a finished turn.
- `sap.Refusal` has a case `NotStrict`.

New: modules `strict` and `embeddings`, `live.embed`, `sap.strict_schema`, `llm.receipt`,
`policy.Wait` and `policy.remaining_ms`.
