# Offline turns

From the repository root:

```sh
hirsel build bench/turns --frozen --release -o bench/turns/run
bench/turns/run replay 100 4 128
```

Arguments are the operation, measured repetitions, calls per reply and text bytes.
Standard output echoes them followed by the total final checkpoint bytes including
the checksum. A replay starts cold. Each other operation runs once before timing.
The work line on standard error reports elapsed nanoseconds for the measured loop.

| Operation | Repetitions | Calls | Text bytes | Work |
| --- | ---: | ---: | ---: | --- |
| replay | 1, 10, 100 | 4 | 128 | One prepared request per turn, restart halfway through reverse completions and again after the last result |
| replay | 10 | 1, 16 | 128 | Same workload with different fanout |
| encode | 4 | 16 | 262144 | Encode and compare every byte |
| decode | 4 | 16 | 262144 | Validate, reconstruct the index and recover the last claim |
| recover | 5000 | 16 | 262144 | Decide whether an outstanding read may be repeated |
| event | 200 | 4, 256 | 128 | Deliver the last decision again |
| finish | 16 | 32, 256 | 128 | Commit distinct new results in reverse order |

Replay checks every recovery decision and ordered call and result. The host supplies
recorded completions even for reads that could repeat. No model or tool runs.
The two restarts use serialized state in the same process. Storage and process
reopen belong to the embedding application's benchmark.

For this fixture the checkpoint has 327 fixed bytes, checksum included, plus the text,
82 bytes plus the ID length for each claim, and 22 bytes plus the ID and value
lengths per finished result. IDs are `idI`, values are `valueT-I`, with decimal
turn T and call I starting at zero. Finish includes its one priming result.
