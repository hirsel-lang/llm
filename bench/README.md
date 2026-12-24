# Speed against the official Go SDKs

`workload.json` is a `hirsel-perf` workload. Each row decodes one streamed reply, fed in
256-byte pieces, into its finished text and tool call, ten times over.

| Row | Peer |
| --- | --- |
| `llm-chat` | [openai-go](https://github.com/openai/openai-go) 3.111.0, with its `ChatCompletionAccumulator` |
| `llm-anthropic` | [anthropic-sdk-go](https://github.com/anthropics/anthropic-sdk-go) 1.84.0, with `Message.Accumulate` |
| `llm-responses` | openai-go 3.111.0, which has no accumulator here, so the deltas are joined |

The replies are synthetic: 4,000 text deltas and a tool call streamed in 2,000 pieces, written
by `go/` from a fixed seed. Nothing contacts a provider. A row counts only if both sides report
the same text, arguments and token counts.

Setup builds `go/` in a pinned Go image, checked against `go.sum`, and runs it under Bubblewrap
without a network. With the `hirsel-perf` bundle, on an idle Linux machine:

```sh
./run --prepare --workload PATH/bench --rows llm
./run --measure --workload PATH/bench --rows llm
```

`hirsel/` depends on a committed revision of this package, not on the files beside it. To
measure another one, run `hirsel add "git+https://github.com/hirsel-lang/llm#REV"` in a
copy of `hirsel/` outside this repository, with `pinned.lock` renamed to `hirsel.lock`, and copy
both files back. The lock has another name here because `hirsel/` is not a member of the
workspace around it, and Hirsel refuses to read such a lock in place.
