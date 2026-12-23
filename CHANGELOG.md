# Changes

## Unreleased

These changes break callers of 2.0.0.

- `Api` adds `Bedrock` and `Auth` adds `SigV4`. Buffered Converse uses
  `bedrock.sign` and `bedrock.answer`. For ConverseStream use `bedrock.decoder`,
  `feed`, `finish` and `release`. The signing dependency requires Hirsel 0.6.0.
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
- A gateway error on a Chat choice now gives the status in its `code`, with or without a finish reason.
  It used to be status 200, or a finished turn.
- A Chat turn that has calls but ended with `stop` or an unknown reason now has the stop reason
  `ToolUse`, as with the other protocols. `turns` used to refuse it. The receipt keeps the raw reason.
- A Chat turn whose text starts after a tool call is now read. It used to fail with `Parse`.
- Chat calls that share one index but have different IDs stay separate once the earlier one is complete.
- `sap.Refusal` has a case `NotStrict`.
- A Chat reply with `reasoning_details` now has a sealed `Thinking` block, which the next request sends
  back. They used to be dropped without an error. As on the other protocols, a different model refuses
  the turn with `Unsupported(Replay)`, and a route needs `Replay` for it
  unless the list came empty.
- `turns.Event` has the cases `Unusable`, for a whole reply that `ReplyComplete` refused, and `Charged`,
  for a receipt that comes after the call ended, as after `Cancel`. `turns.Action` and `turns.Recovery`
  have a case `Unusable`. A state with one of these is stored as version 2, which older code refuses.
  Other states keep their stored form.

New: modules `strict` and `embeddings`, `live.embed`, `sap.strict_schema`, `llm.receipt`,
`policy.Wait`, `turns.receipt`, `turns.bills`, `policy.remaining_ms` and `route.carry`, which takes a conversation to another route
without the reasoning sealed for the first and lists what it left out.
