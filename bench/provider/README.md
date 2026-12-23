# Provider requests and replies

`main.hirsel` measures one call of the public API per run and prints its whole answer, so a
run counts only when the answer is right. Nothing contacts a provider.

```text
provider make KIND N K                 writes the reply KIND reads
provider CASE N K CHUNK WARM           reads that reply from stdin and prints the answer
```

| Case | Work | Answer |
| --- | --- | --- |
| `request-chat`, `request-messages` | `wire.build` for a turn with K tool results, each with an image of N bytes | the request body |
| `chat`, `messages` | `wire.feed` in pieces of CHUNK bytes, `wire.finish`, `llm.finish` | text, calls, usage |
| `whole` | `wire.whole` and `llm.finish` for a buffered Chat reply | text, calls, usage |
| `embed-plain`, `embed-packed` | `embeddings.read` for N vectors of K numbers | a digest of each vector |

A streamed or buffered reply has N characters: text when K is 0, otherwise the arguments of K
calls whose fragments take turns. WARM 0 measures the first operation of the process. A larger
number runs one operation first and then times that many.

The content follows from the arguments, so a separate program can work out the answer:

- Text comes in pieces of ten characters: the piece number in six digits, then in turn ` "a"`,
  newline `b` backslash `c`, ` é漢 ` and ` end`.
- Number `j` of vector `i` is `((31 i + 17 j) mod 2001 - 1000) / 1024`, exact in both forms.
- A digest starts at 0 and takes `s = s * 1099511628211 + bits` modulo 2^64 for each number,
  with the bits of its 64-bit float.

Each run writes one `hirsel-perf` line to stderr. Build with the package packed beside the files:

```sh
hirsel pack PATH/llm --frozen -o llm.hpkg
sed 's/@LLM_ROOT@/ROOT/' hirsel.hdata.in > hirsel.hdata    # ROOT: the last word pack printed
hirsel build . --release --json -o provider > provider.json
```

Ten times the input should take about ten times the instructions and memory.
