// The Go side of each case, and the maker of its input.
// usage: bench gen DIR | bench CASE DIR CHUNK ROUNDS
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/anthropics/anthropic-sdk-go"
	anthropicstream "github.com/anthropics/anthropic-sdk-go/packages/ssestream"
	"github.com/openai/openai-go/v3"
	openaistream "github.com/openai/openai-go/v3/packages/ssestream"
	"github.com/openai/openai-go/v3/responses"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}

var words = []string{"the", " stream", " carries", " one", " token", " at", " a", " time", ",", " and",
	" each", " \"quoted\"", " word", ".\n", " caf\u00e9", " needs", " an", " escape", " or", " none", " \u6f22\u5b57"}

type maker struct {
	out  strings.Builder
	seed uint64
}

func (m *maker) word() string {
	m.seed = m.seed*6364136223846793005 + 1442695040888963407
	return words[(m.seed>>33)%uint64(len(words))]
}

func (m *maker) event(name string, v any) {
	raw, err := json.Marshal(v)
	must(err)
	if name != "" {
		m.out.WriteString("event: " + name + "\n")
	}
	m.out.WriteString("data: " + string(raw) + "\n\n")
}

type o = map[string]any
type l = []any

const deltas = 4000

// The arguments of a call that writes a file, cut into the pieces a model streams.
func (m *maker) arguments() []string {
	var text strings.Builder
	for i := 0; i < deltas/2; i++ {
		text.WriteString(m.word())
	}
	raw, err := json.Marshal(o{"path": "notes.txt", "content": text.String()})
	must(err)
	var parts []string
	for runes := []rune(string(raw)); len(runes) > 0; {
		n := min(4, len(runes))
		parts = append(parts, string(runes[:n]))
		runes = runes[n:]
	}
	return parts
}

func gen(dir string) {
	must(os.MkdirAll(dir, 0o755))
	chat := &maker{seed: 7}
	chunk := func(delta o, finish any) {
		chat.event("", o{"id": "chatcmpl-BenchmarkStream0001", "object": "chat.completion.chunk", "created": 1766000000,
			"model": "model-2026-01-01", "service_tier": "default", "system_fingerprint": "fp_0123456789",
			"choices": l{o{"index": 0, "delta": delta, "logprobs": nil, "finish_reason": finish}}, "usage": nil})
	}
	chunk(o{"role": "assistant", "content": "", "refusal": nil}, nil)
	for i := 0; i < deltas; i++ {
		chunk(o{"content": chat.word()}, nil)
	}
	for i, part := range chat.arguments() {
		call := o{"index": 0, "function": o{"arguments": part}}
		if i == 0 {
			call = o{"index": 0, "id": "call_0001", "type": "function", "function": o{"name": "write", "arguments": part}}
		}
		chunk(o{"tool_calls": l{call}}, nil)
	}
	chunk(o{}, "tool_calls")
	chat.event("", o{"id": "chatcmpl-BenchmarkStream0001", "object": "chat.completion.chunk", "created": 1766000000,
		"model": "model-2026-01-01", "choices": l{}, "usage": o{"prompt_tokens": 1200, "completion_tokens": 6000, "total_tokens": 7200}})
	chat.out.WriteString("data: [DONE]\n\n")

	msg := &maker{seed: 7}
	msg.event("message_start", o{"type": "message_start", "message": o{"id": "msg_0001", "type": "message", "role": "assistant",
		"model": "model-2026-01-01", "content": l{}, "stop_reason": nil, "stop_sequence": nil,
		"usage": o{"input_tokens": 1200, "output_tokens": 1}}})
	msg.event("content_block_start", o{"type": "content_block_start", "index": 0, "content_block": o{"type": "text", "text": ""}})
	msg.event("ping", o{"type": "ping"})
	for i := 0; i < deltas; i++ {
		msg.event("content_block_delta", o{"type": "content_block_delta", "index": 0, "delta": o{"type": "text_delta", "text": msg.word()}})
	}
	msg.event("content_block_stop", o{"type": "content_block_stop", "index": 0})
	msg.event("content_block_start", o{"type": "content_block_start", "index": 1,
		"content_block": o{"type": "tool_use", "id": "toolu_0001", "name": "write", "input": o{}}})
	for _, part := range msg.arguments() {
		msg.event("content_block_delta", o{"type": "content_block_delta", "index": 1, "delta": o{"type": "input_json_delta", "partial_json": part}})
	}
	msg.event("content_block_stop", o{"type": "content_block_stop", "index": 1})
	msg.event("message_delta", o{"type": "message_delta", "delta": o{"stop_reason": "tool_use", "stop_sequence": nil}, "usage": o{"output_tokens": 6000}})
	msg.event("message_stop", o{"type": "message_stop"})

	resp := &maker{seed: 7}
	seq := 0
	send := func(kind string, body o) {
		body["type"], body["sequence_number"] = kind, seq
		seq++
		resp.event(kind, body)
	}
	shell := func(status string, output l, usage any) o {
		return o{"id": "resp_0001", "object": "response", "created_at": 1766000000, "status": status, "model": "model-2026-01-01",
			"error": nil, "incomplete_details": nil, "output": output, "parallel_tool_calls": true, "tools": l{}, "usage": usage}
	}
	item := func(status string, content l) o {
		return o{"id": "msg_0001", "type": "message", "status": status, "role": "assistant", "content": content}
	}
	call := func(status, args string) o {
		return o{"id": "fc_0001", "type": "function_call", "status": status, "call_id": "call_0001", "name": "write", "arguments": args}
	}
	text := func(s string) o { return o{"type": "output_text", "annotations": l{}, "logprobs": l{}, "text": s} }
	send("response.created", o{"response": shell("in_progress", l{}, nil)})
	send("response.in_progress", o{"response": shell("in_progress", l{}, nil)})
	send("response.output_item.added", o{"output_index": 0, "item": item("in_progress", l{})})
	send("response.content_part.added", o{"item_id": "msg_0001", "output_index": 0, "content_index": 0, "part": text("")})
	var whole strings.Builder
	for i := 0; i < deltas; i++ {
		w := resp.word()
		whole.WriteString(w)
		send("response.output_text.delta", o{"item_id": "msg_0001", "output_index": 0, "content_index": 0, "delta": w, "logprobs": l{}, "obfuscation": "x7Qp2LmA"})
	}
	send("response.output_text.done", o{"item_id": "msg_0001", "output_index": 0, "content_index": 0, "text": whole.String(), "logprobs": l{}})
	send("response.content_part.done", o{"item_id": "msg_0001", "output_index": 0, "content_index": 0, "part": text(whole.String())})
	done := item("completed", l{text(whole.String())})
	send("response.output_item.done", o{"output_index": 0, "item": done})
	send("response.output_item.added", o{"output_index": 1, "item": call("in_progress", "")})
	args := resp.arguments()
	for _, part := range args {
		send("response.function_call_arguments.delta", o{"item_id": "fc_0001", "output_index": 1, "delta": part, "obfuscation": "x7Qp2LmA"})
	}
	send("response.function_call_arguments.done", o{"item_id": "fc_0001", "output_index": 1, "arguments": strings.Join(args, "")})
	send("response.output_item.done", o{"output_index": 1, "item": call("completed", strings.Join(args, ""))})
	send("response.completed", o{"response": shell("completed", l{done, call("completed", strings.Join(args, ""))},
		o{"input_tokens": 1200, "input_tokens_details": o{"cached_tokens": 0}, "output_tokens": 6000,
			"output_tokens_details": o{"reasoning_tokens": 0}, "total_tokens": 7200})})

	for name, m := range map[string]*maker{"chat": chat, "anthropic": msg, "responses": resp} {
		must(os.WriteFile(filepath.Join(dir, name+".sse"), []byte(m.out.String()), 0o644))
	}
}

// Hands out at most chunk bytes per read, as a socket does.
type pieces struct {
	rest  []byte
	chunk int
}

func (p *pieces) Read(b []byte) (int, error) {
	if len(p.rest) == 0 {
		return 0, io.EOF
	}
	n := copy(b[:min(len(b), p.chunk)], p.rest)
	p.rest = p.rest[n:]
	return n, nil
}
func (p *pieces) Close() error { return nil }

type answer struct {
	text, args string
	in, out    int64
}

func decode(name string, raw []byte, chunk int) answer {
	res := &http.Response{Body: &pieces{raw, chunk}, Header: http.Header{"Content-Type": {"text/event-stream"}}}
	var a answer
	switch name {
	case "chat":
		s := openaistream.NewStream[openai.ChatCompletionChunk](openaistream.NewDecoder(res), nil)
		var acc openai.ChatCompletionAccumulator
		for s.Next() {
			if !acc.AddChunk(s.Current()) {
				panic("chunk refused")
			}
		}
		must(s.Err())
		m := acc.Choices[0].Message
		a = answer{m.Content, m.ToolCalls[0].Function.Arguments, acc.Usage.PromptTokens, acc.Usage.CompletionTokens}
	case "anthropic":
		s := anthropicstream.NewStream[anthropic.MessageStreamEventUnion](anthropicstream.NewDecoder(res), nil)
		var acc anthropic.Message
		for s.Next() {
			must(acc.Accumulate(s.Current()))
		}
		must(s.Err())
		a = answer{acc.Content[0].Text, string(acc.Content[1].Input), acc.Usage.InputTokens, acc.Usage.OutputTokens}
	case "responses":
		// This SDK has no accumulator for this API, so the deltas are joined here.
		s := openaistream.NewStream[responses.ResponseStreamEventUnion](openaistream.NewDecoder(res), nil)
		var text, args strings.Builder
		for s.Next() {
			e := s.Current()
			switch e.Type {
			case "response.output_text.delta":
				text.WriteString(e.Delta)
			case "response.function_call_arguments.delta":
				args.WriteString(e.Delta)
			case "response.completed":
				a.in, a.out = e.Response.Usage.InputTokens, e.Response.Usage.OutputTokens
			}
		}
		must(s.Err())
		a.text, a.args = text.String(), args.String()
	default:
		panic("unknown case")
	}
	return a
}

func main() {
	if os.Args[1] == "gen" {
		gen(os.Args[2])
		return
	}
	name := os.Args[1]
	raw, err := os.ReadFile(filepath.Join(os.Args[2], name+".sse"))
	must(err)
	chunk, err := strconv.Atoi(os.Args[3])
	must(err)
	rounds, err := strconv.Atoi(os.Args[4])
	must(err)
	var a answer
	start := time.Now()
	for i := 0; i < rounds; i++ {
		a = decode(name, raw, chunk)
	}
	ns := time.Since(start).Nanoseconds()
	var check uint64
	for _, b := range []byte(a.text + a.args) {
		check = check*31 + uint64(b)
	}
	fmt.Printf("{\"case\":%q,\"chunk\":%d,\"rounds\":%d,\"ns\":%d,\"text\":%d,\"args\":%d,\"in\":%d,\"out\":%d,\"check\":\"%d\"}\n",
		name, chunk, rounds, ns, len(a.text), len(a.args), a.in, a.out, check)
}
