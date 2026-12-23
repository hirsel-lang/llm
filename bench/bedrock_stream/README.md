# ConverseStream replay

The program reads one synthetic recording 32 times through the public
Bedrock decoder and assembler in 256-byte reads. It takes one argument.

| Argument | Work per replay |
| --- | --- |
| tools | Read the entire reply, including signed and redacted reasoning, text, two calls, usage and the HTTP receipt |
| first | Read through the first complete tool block and cancel before completion |
| cut | Omit the last checksum byte and require a truncation and a receipt without usage |
| 25000 | Assemble and hash 25,000 characters in 250-character deltas |
| 250000 | Repeat with 250,000 characters at the same delta and read sizes |
| large | Assemble the same 250,000 characters in five 50,000-character deltas with the same reads and digest |

Build a packed consumer from the repository root.

```sh
work=$(mktemp -d)
cp bench/bedrock_stream/main.hirsel fixtures/bedrock.hirsel "$work"
hirsel pack . --frozen -o stream.hpkg > "$work/package"
mv stream.hpkg "$work/llm.hpkg"
read -r name version root < "$work/package"
sed "s/@LLM_ROOT@/$root/" bench/bedrock_stream/hirsel.hdata.in > "$work/hirsel.hdata"
cd "$work"
hirsel lock .
hirsel build . --frozen --release -o stream
for mode in tools first cut 25000 250000 large
do
    echo "$mode"
    ./stream "$mode"
done
```

The digest covers 32 newline-terminated answers. The tool answer joins
redacted base64, reasoning, signature, text and the two triples of ID,
name and compact input with spaces. First and cut use their name and the
number of bytes consumed. Text uses the hexadecimal SHA-256 of N copies of
`x`. The Smithy EventStream recording was checked with botocore 1.45.7.

```text
tools
9fa8cf9732dcd499c937b57b661ef92c811f3a1557cdc1c777bb2a2ed5e06217
first
189152d4189140efde467298a30e2a0f4217570f42c9a9947901ff67cb882de3
cut
f026bc7d0f790c66e479750667da522572f8383806b125923e63e48a228c26a8
25000
7dde6e138e3b448ff942f1dc9fa5e4415a59b5b7a01693cd076b6737c2f7111e
250000
cc6513abb45a3e45a9514915cd2942be4fccfd5d2914483c60d76ebc50aea203
large
cc6513abb45a3e45a9514915cd2942be4fccfd5d2914483c60d76ebc50aea203
```
