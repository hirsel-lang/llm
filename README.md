# Hirsel LLM

`hirsel.ai/llm@1.0.0` builds requests and reads replies for Anthropic
Messages, OpenAI Responses, OpenAI-compatible Chat Completions, and Gemini
GenerateContent. It depends on toolchain `std@1`. The application owns its
HTTP pool, endpoints, credentials, tools, and conversation history.

## API

- `llm` defines requests, targets, events, bounds, and the reply assembler.
- `wire` dispatches to the four pure provider modules. `build` produces a
  public HTTP request with a credential slot. `whole` and `feed` append
  events to a caller-owned list. Pass `finish` at stream EOF.
- `live` sends a request on a caller-provided `std.http_client.Endpoint`.
  Pass the absolute monotonic deadline and a `Secret` scoped to the
  endpoint. Set the pool's `decode` to false and `redirects` to `Return`.
  Calls request identity encoding and reject unsupported response encodings.
- `policy` adds retry and ordered routing. Construct a finite retry schedule.
  A delivered event ends retry eligibility. Unknown POST delivery ends the
  attempt. An HTTP-date retry requires the caller's wall-time sample.
- `sap` prepares a schema from a caller-supplied `std.codec.Codec[T]`.
  Generate a tool's schema with `schema`, repair tool arguments with `parse`,
  or use `partial` with a caller-defined preview type. Final values pass
  through std's Interop JSON and codec decoder.

The pure wire layer returns errors through `Result`. For incremental
delivery, push each received event into an assembler. On an error,
`llm.partial` takes the assembler and returns the blocks received so far.
A successful `llm.finish` requires a provider terminal. Only a successful
turn should be replayed or used to call a tool. Usage fields are optional
snapshots. Input excludes cached tokens, and output includes reasoning
tokens where the provider reports them.

Provider signatures and reasoning metadata stay on their original blocks.
A signed replay checks the request's API and model. Chat targets expose an
explicit finish rule, token-cap field, reasoning-delta field and usage
option. Gemini tool IDs use the response ID and block ordinal when the
provider omits an ID. Replay omits those synthetic IDs on the Gemini wire.

## Verification

Use the v0.4.1-pre Linux release pinned in the workflow.

```sh
hirsel test . --locked --rerun --test-timeout 300
hirsel laws check .
tools/check-packed
```

The check packs this package, stages and runs the downstream example, and
inspects the exact reached authority for every exported definition. The
example constructs its own witnesses for a record, default, enum and
validating via type. It runs with zero host grants. The compiler checks the
binding ceiling for the entire package.

| Reached exports | Authority |
|---|---|
| `live/{complete,exchange,stream,stream_at}` | Net, Clock, Secret |
| `policy/{complete,stream}` | Net, Clock, Secret |
| All other exports, including policy decisions | Pure |

The package verdict and archive binding ceiling are `[Net, Clock, Secret]`.
`live` reaches those effects through the opaque endpoint and the protected
header operation. Applications pass Clock directly only to policy.

The checked-in wire fixtures are synthetic. The BAML corpus uses the
upstream expected values and identifies where Hirsel deliberately differs.
On v0.4.1-pre, an SSE `retry` field whose value overflows u64 can still be
refused by std. That reproducer stays outside the green package suite until
a release includes the std fix.

[Packed example](examples/consumer/main.hirsel) · [BAML corpus](fixtures/baml/README.md) · [Workflow](.github/workflows/laws.yml)
