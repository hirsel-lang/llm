import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    report = json.load(source)

packages = report["result"]["packages"]
if len(packages) != 1 or packages[0]["id"] != "hirsel.ai/llm@1":
    raise SystemExit("expected one packed llm binding")
package = packages[0]["card"]
if set(package["verdict"]) != {"Net", "Clock", "Secret"}:
    raise SystemExit("package authority changed")
effectful = {
    "live/complete", "live/exchange", "live/stream", "live/stream_at",
    "policy/complete", "policy/stream",
}
expected = {export: {"Net", "Clock", "Secret"} for export in effectful}
required = {
    "llm", "anthropic", "openai_responses", "openai_chat", "gemini", "wire", "sap",
    "live", "policy",
}
modules = set()
for export, reach in package["reached"].items():
    module = export.split("/", 1)[0]
    modules.add(module)
    unexpected = set(reach["kinds"]) - expected.get(export, set())
    if reach["unresolved"] is not None or reach["contained"] or reach["provided"] or unexpected:
        raise SystemExit(f"unexpected authority in {export}: {reach}")
if effectful - package["reached"].keys():
    raise SystemExit("missing effectful exports")
if required - modules:
    raise SystemExit(f"missing audit modules: {required - modules}")
