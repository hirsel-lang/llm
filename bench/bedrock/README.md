# Buffered Converse

The workload assembles a recorded HTTP answer, checks the receipt and all
usage, then sends the assistant blocks through request preparation with two
tool results, one image and one error. It checks the method, encoded path,
headers and authentication kind and consumes the entire JSON body in each
of 256 iterations. The printed SHA-256 covers the concatenated lowercase
hexadecimal body digests. The process needs only arguments and stdout.

From the repository root, stage a consumer of the current packed library
outside the checkout. The archive path passed to Hirsel is relative to
the current directory.

```sh
work=$(mktemp -d)
cp bench/bedrock/main.hirsel "$work"
hirsel pack . --frozen -o bedrock.hpkg > "$work/package"
mv bedrock.hpkg "$work/llm.hpkg"
read -r name version root < "$work/package"
sed "s/@LLM_ROOT@/$root/" bench/bedrock/hirsel.hdata.in > "$work/hirsel.hdata"
cd "$work"
hirsel lock .
hirsel build . --frozen --release -o converse
./converse
./converse sign
```

Expected output from the Converse REST JSON model, compact JSON in request
member order, UTF-8 and standard padded base64:

```text
22ae7cc341ca7e4a0774bc2061e4197bf2ca759a3880434feeb431d7c19f2dd8
```

The optional `sign` argument signs a fixed final POST 256 times with synthetic
credentials at midnight UTC on January 1, 2024. The output covers all 256
lowercase SHA-256 digests of the authorization field. The independent
SigV4 answer for the encoded inference profile path is

```text
0bd1dd74d6067763056fdf7b23bfadfe0b5c86893eb7ffd188e0a72f1c3d5440
```
