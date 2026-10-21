# WATAN AI: reducing GPU memory and choosing a serving engine

Recommendation: retain the working H200 vLLM service while correcting retrieval and answer-quality defects. Compare a compact candidate separately before switching traffic. GGUF is a model format; llama.cpp/llamafile are runtimes/packaging. Neither includes FastAPI, the retrieval database, website, crawler or tunnel.

## Current evidence and limits

Live H200 audit on 2026-10-21: GPU 0 used 39,713 MiB (38.8 GiB): the vLLM worker used 36,204 MiB and API used 3,490 MiB. GPUs 1/2 used 5 MiB each; GPU 3 had unrelated jobs using 86,877 MiB. Those jobs were not changed. The running model supervisor PID was 2254377; API PID 2310990. Model launch flags confirmed memory fraction 0.25 and context 8192; API retrieval device was CUDA with FP16. These are one-time observations, not peak memory/capacity measurements.

An existing `/home/akramtaha/Output/WATAN-AI-Q8_0.gguf` file was found (15,698,534,240 bytes). File existence/size does not establish correct adapter merging, template fidelity, runtime throughput or equal answer quality. It was not promoted or loaded by this test.

## Options, in recommended order

1. Measure one idle and representative loaded run: process VRAM, cache occupancy, prompt/output tokens, preemptions, p50/p95 latency and completed requests per second. Keep the same frozen question set and real input-length distribution.
2. Test a smaller explicit vLLM cache/memory budget in a separate candidate. Budget fractions cover weights, activations and cache; reducing a fraction can cause startup failure when fixed model memory no longer fits. Do not apply an arbitrary 0.20 fraction to this BF16 14B model.
3. Bound simultaneous sequences and batched tokens. Smaller context can reduce the capacity needed, but must still fit system prompt, retrieved evidence, history and output. These settings alone do not guarantee lower nvidia-smi usage when the engine preallocates the same cache budget.
4. Evaluate FP8 KV cache with appropriate scaling/calibration for the installed vLLM and H200 attention backend. This reduces cache bytes per token, not model-weight bytes; at the same reserved budget it may increase capacity instead of reducing total reserved VRAM. Rerun Malay/Arabic, follow-up and long-context tests.
5. For a larger reduction, evaluate supported quantized weights, starting with an 8-bit candidate before considering 4-bit. Validate the exact base-model revision and LoRA compatibility, or merge the intended adapter correctly before conversion/calibration. Quantizing a different public checkpoint does not preserve WATAN training automatically.
6. The API currently uses about 3.4 GiB on GPU for retrieval. A CPU candidate using `RAG_DEVICE=cpu` and `RAG_USE_FP16=false` can avoid that GPU allocation, but measure embedding latency, retrieval ranking and p95 response time before promoting it. Keep document crawling/indexing independent of the text model. Avoid loading an unused vision model. Do not stop another user's GPU workload.

## vLLM versus GGUF/llama.cpp

| Consideration | vLLM candidate | GGUF with llama.cpp/llamafile candidate |
| --- | --- | --- |
| WATAN H200 deployment | Existing integration and operational controls | Requires endpoint, chat-template and adapter/conversion checks |
| Memory reduction | KV-cache budgeting and supported weight/cache quantization | Quantized GGUF weights and optional CPU/GPU split |
| Concurrent users | Benchmark existing batching at 1, 4, 8 and 16 clients | Also supports multi-user continuous batching; benchmark the same workload |
| Compact/offline distribution | Separate model and Python service stack | Useful compact model/runtime packaging; RAG stack remains separate |
| Answer correctness | Depends on exact model, evidence and pipeline | Changing runtime/format does not repair retrieval or unnecessary abstention |

The 14-billion-parameter raw weight arithmetic is approximately 28 GB at 16 bits, 14 GB at 8 bits and 7 GB at 4 bits (decimal). These are NOT complete VRAM requirements: metadata, mixed-precision layers, scales, adapters, activations, KV cache and runtime overhead add memory. Measure the actual artifact and runtime instead of promising a total.

## Promotion gate

Use separate ports and verified free capacity. Preserve the live service. Require the same independent source-backed quality review, no new failed closed guards, acceptable long-context behavior, and measured latency/throughput under the intended concurrency before switching. Document model revision, adapter/merge, quantization method, template, context, batch and cache configuration with each result. Roll back on regression. No memory change was applied in the 2026-10-21 public retest.

Primary references (checked 2026-10-21):
- https://docs.vllm.ai/en/latest/configuration/conserving_memory/
- https://docs.vllm.ai/en/latest/configuration/optimization/
- https://docs.vllm.ai/en/latest/features/quantization/quantized_kvcache/
- https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md

## CPU migration follow-up

On 21 October 2026 the API retrieval encoder was moved to CPU/FP32. GPU 0 allocation dropped from 39,713 to 36,217 MiB (3,496 MiB released), with the text-model supervisor unchanged. See [CPU retrieval and passage comprehension](cpu-reading-2026-10-21.md) and the measured retest findings. This supersedes the earlier CPU-candidate recommendation; the text LLM remains GPU-backed.
