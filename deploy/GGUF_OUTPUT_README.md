# WATAN AI — GGUF export

`WATAN-AI-Q8_0.gguf` contains the full-precision `unsloth/Qwen3-14B`
base merged with the active `qwen_dbp_v3/adapter` LoRA, then quantized to Q8_0.
The base snapshot, adapter digests and final checksum are in `export-manifest.json`.

## Run one question on H200

```bash
bash /home/akramtaha/Output/run-gguf.sh "Apakah perbezaan antara ialah dan adalah?"
```

The included runner uses CPU only and exits after one response. It does not start
another GPU service or replace the website's vLLM deployment.

## Verification and limits

The GGUF loaded successfully in the included llama.cpp runtime and completed a
spelling answer. The file size is 15,698,534,240 bytes. See
`gguf-verification.json` for the actual output and measured timing.

The standalone model did not obey a one-word instruction and added an unverified
book reference. This is recorded as a quality failure, even though model loading
and the correct spelling choice passed. This export is not a production accuracy
certification.

The website, Chroma documents, retrieval, conversation contextualizer, prompts,
evidence validation, authentication and tunnel remain separate application
components. They are not embedded in GGUF. Keep the RAG application for grounded
answers with citations. Converting to GGUF does not repair answer quality.

`merged-hf/` and `.export-env/` are intermediate weights and isolated conversion
tools. `.llama-build/` contains the CPU runtime. These were created without
modifying the serving Python environment. No credentials are copied here.
