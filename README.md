# Hirsel LLM

`hirsel.ai/llm@2.0.0` builds requests and reads replies for Anthropic
Messages, OpenAI Responses, OpenAI-compatible Chat Completions, Gemini
GenerateContent and Amazon Bedrock Converse and ConverseStream. It depends on
toolchain `std@1` and `hirsel.ai/aws_sigv4@1`. The application owns its
HTTP pool, endpoints, credentials, tools, and conversation history.

## API

- `llm` defines requests, targets, events, bounds, and the reply assembler.
- `wire` dispatches to the provider modules. `build` produces a
  public HTTP request with a credential slot. `whole` and `feed` append
  events to a caller-owned list. Pass `finish` at stream EOF.
- `route` keeps the endpoint, credential name, protocol, model and allowed features of a
  conversation in one record without a secret. `needs` reads what a request uses from its
  settings, tool schemas and whole history. `prepare` refuses, by name and place, what the
  route does not allow, and otherwise encodes the request unchanged. The application lists the
  features it has seen the endpoint and model support; the package assumes none. A gateway
  route names one provider, turns fallback off and refuses members that would choose another
  model or provider. Chat sends images and failed results from tools only on a route that
  allows them; the text of a failed one must be a JSON object with an `error` member.
  Messages takes no image in a failed result. `continues` refuses to move a conversation to a different endpoint,
  protocol, model or provider. To go on there without the reasoning that only the first one can
  read, use `carry`: it keeps text, calls, results and images, and `left` lists the place and
  reason of everything it left out. On the same route it only takes out an encrypted Chat entry
  that repeats the ID of an earlier one.
- `strict` checks a tool's schema against the rules of strict tool use. Set `strict` on a
  `ToolDef` to ask for it. The route must allow `StrictTools`, and a schema the provider does not
  accept is refused before anything is sent, with the place of its first fault. The schema is
  sent as it is: write it with `sap.strict_schema`, since `sap.schema` adds members that strict
  mode does not take. Strict mode is unavailable here for Gemini and Bedrock.
- `embeddings` encodes one batch for an OpenAI-shaped endpoint and reads its reply. The caller
  states the whole `Space`: provider, model, revision, dimensions, normalization and distance.
  Each vector goes to the input that its index names. A missing, repeated or unknown index,
  another model, form or number of dimensions, a value that is not finite, and under `Unit` a
  vector without length 1 are each refused by name. `Limits` holds before anything is sent.
- `live` sends a request on a caller-provided `std.http_client.Endpoint`.
  Pass the absolute monotonic deadline and a `Secret` scoped to the
  endpoint. Set the pool's `decode` to false and `redirects` to `Return`.
  Calls request identity encoding and reject unsupported response encodings. `exchange` sets
  its `found` argument to the request ID of the response, also when that is an error.
  `embed` sends one embeddings request and leaves its receipt, also when the reply is refused.
- `policy` adds retry and ordered routing. Bound its `Backoff` (from `fixed_backoff` or
  `exponential_backoff`) with `max_attempts` or `deadline_ms`.
  Retries follow the official clients: 408, 409, 429 and 5xx (Gemini: 408, 429, 500, 502,
  503, 504 and 529), unless `x-should-retry` says otherwise or the budget is spent.
  `retry-after-ms` and `retry-after` set the shortest wait for all of them. Once a
  provider has answered 200, an error it reports is never retried, and a reply that cannot be
  read (wrong content type or encoding, unknown content) also ends the plan: the model may
  have run. A failed stream first delivers any tool call still held back. Unknown POST
  delivery ends the attempt. An HTTP-date retry requires the caller's wall-time sample.
  Each `Attempt` has the usage and receipt of a request that failed. A `Wait` can be stored, and
  `remaining_ms` gives what is left of it after a restart.
- `sap` prepares a schema from a caller-supplied `std.codec.Codec[T]`.
  Generate a tool's schema with `schema`, or with `strict_schema` for a tool with `strict` set.
  Its documentation lists the limits that only `parse` enforces then. Repair tool arguments with `parse`,
  or use `partial` with a caller-defined preview type. Final values pass
  through std's Interop JSON and codec decoder.

The pure wire layer returns errors through `Result`. For incremental
delivery, push each received event into an assembler. On an error,
`llm.partial` takes the assembler and returns the blocks received so far.
A successful `llm.finish` requires a provider terminal. Only a successful
turn should be replayed or used to call a tool. A turn that ends at a length
limit, a filter or a refusal omits tool calls whose arguments were cut off;
`llm.partial` keeps them as unfinished blocks. Usage fields are optional
snapshots. Input excludes tokens read from or written to the cache, and
output includes reasoning tokens where the provider reports them.

Every attempt the provider answered gives one `Receipt`: the reply's ID, the
request ID from the response headers, the stop reason as the provider spells
it, and its usage objects as sent, with any cost. `Reply.receipt` holds the
receipt of the attempt that answered. IDs, stop reason and usage count towards
`Bounds.text_bytes`, except the request ID, which the HTTP head limits.

Provider signatures and reasoning metadata stay on their original blocks.
A signed replay checks the request's API and model. Chat targets expose an
explicit finish rule, token-cap field, reasoning-delta field and usage
option. Gemini tool IDs use the response ID and block ordinal when the
provider omits an ID. Replay omits those synthetic IDs on the Gemini wire.

A Chat reply's `reasoning_details` (signed, encrypted or summarised reasoning) are
the seal of its `Thinking` block and go back with the turn. That block has no text
unless the target's `reasoning_field` is set. Text that Anthropic or Gemini left
unsigned is not kept there, because they refuse it. Pieces of a stream are joined by
their `index`, and entries of an unknown type are kept as they are. A list that came
empty goes back empty, and a route needs no `Replay` for it. Reasoning without
a seal cannot be replayed over Chat: `Unsupported(Replay)`.

## Bedrock Converse

Use `llm.bedrock_target(model)` with a direct route (`gateway: None`) and
`route.prepare(r, q, Whole, input_tokens)`. Pass a raw model ID or ARN.
The model goes in the path. List only features verified for that model,
including `ToolImages`, `ToolErrors` and `Replay`. Results must follow the
order of calls. An unambiguous JSON object in result text becomes a
`json` part, other text stays text, and images follow in the same result.
Signed reasoning and redacted bytes replay only on the same API and model.
Cache controls, reasoning settings and extra fields are refused.

Build a `bedrock.FinalRequest` from the exact method, target path, empty
query, public headers and body. Include the host of the regional HTTPS
endpoint, e.g. `bedrock-runtime.us-east-1.amazonaws.com`. Besides host and
JSON content type, the signer accepts the matching JSON or EventStream
Accept header and identity encoding.
Call `bedrock.sign(credentials, now_ms, region, take request)` with
`std.cred.Credentials` and Unix milliseconds. The signer checks expiry
and the host, signs the final payload, and escapes the encoded model
segment again for the canonical request. Send once to the signed host
over TLS. If the transport generates Host, ensure it is identical and
omit the explicit copy. Disable redirects. Never log the signed headers.
The generic `live` driver refuses SigV4 before opening a connection.

Pass status, response headers, body, bounds and a wall-clock sample to
`bedrock.answer` with the target and output list. Each answer emits one
receipt even on failure. The body ID stays absent if omitted. Conflicting
`x-amzn-requestid` values produce no request ID. This entry point charges
the header ID against the text budget. With just the body, use `wire.whole`.
Only a successful answer with `Done` can authorize further processing.
Throttling and service unavailability respect retry hints. Unknown delivery
including timeouts after sending must never trigger an automatic repeat.

For ConverseStream use `Stream` in the same route. Sign the resulting
`/converse-stream` target. For a failed HTTP status use `bedrock.answer`.
On success pass the actual response headers to
`bedrock.decoder(target, bounds, headers)`. The first feed or finish checks
for `application/vnd.amazon.eventstream` before decoding. The body-only
`wire.decoder` assumes this check already passed and has no request ID.

Pass each read to `bedrock.feed(mut decoder, bytes, mut events)` and call
`bedrock.finish(mut decoder, mut events)` at clean EOF. On cancellation or
a transport error call `bedrock.release(mut decoder, mut events)`. Drain the
events even on failure. Only successful finish emits `Done`. A tool block
alone never authorizes execution. Each attempt emits one receipt, including
the stop and usage when known. A missing metadata event leaves usage unknown.
The decoder rejects trailing bytes, bad checksums, malformed headers,
exceptions and incomplete frames. It skips validated unknown event types.
`event_bytes` bounds one complete frame including both checksums,
`response_bytes` the entire stream and `args_bytes` each tool's input
before and after compaction.

## Verification

```sh
hirsel check . --frozen
hirsel test . --all --frozen --grant Tasks --test-timeout 300 -j 2
```

The `consumer` CI job, using `hirsel-lang/testing` `tools/consumer`, packs this package, stages and runs the downstream example, and
inspects the exact reached authority for every exported definition. The
example constructs its own witnesses for a record, default, enum and
validating via type. It runs with zero host grants. The compiler checks the
binding ceiling for the entire package.

| Reached exports | Authority |
|---|---|
| `live/{complete,embed,exchange,stream,stream_at}` | Net, Clock, Secret |
| `policy/{complete,stream}` | Net, Clock, Secret |
| `bedrock/sign` | Secret |
| All other exports, including policy decisions | Pure |

The package verdict and archive binding ceiling are `[Net, Clock, Secret]`.
`live` reaches those effects through the opaque endpoint and the protected
header operation. Applications pass Clock directly only to policy.

The checked-in wire fixtures are synthetic. The BAML corpus uses the
upstream expected values and identifies where Hirsel deliberately differs.

[Packed example](examples/consumer/main.hirsel) · [BAML corpus](fixtures/baml/README.md) · [Workflow](.github/workflows/laws.yml)
