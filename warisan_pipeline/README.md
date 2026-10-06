# WaRiSAN Melayu data pipeline

Two scripts, same output style as your existing dataset.

## 1. `malay_rag_pipeline.py`  ->  `data.jsonl` (RAG chunks)
collect (Wikipedia API / RSS / CSS-selector sites / local files) -> clean + Malay language gate + dedup
-> informal->baku + punctuation -> 300-400 token chunks, 50 overlap, metadata + quality score.

    pip install -r requirements.txt
    python malay_rag_pipeline.py --out data.jsonl --wiki-limit 300 --tokenizer BAAI/bge-m3 --rejected rejected.jsonl

Each line: `{"id", "text", "metadata": {source_url, title, published, domain_category, quality_score,
source_type, source_name, section, chunk_index, n_tokens, language, doc_id}}`.
`pipeline_report.json` lists counts per stage and the rejection reasons; `rejected.jsonl` shows why each
document was dropped (not_malay, code_switching, too_short, duplicate:...).

Behaviour you should know about
* robots.txt is always honoured. Sites that opt out of AI crawlers (e.g. Bernama) are skipped unless
  you pass `--ignore-ai-optout` (only with the publisher's permission).
* The language gate keeps Malay and rejects English, Indonesian and heavily mixed text on *positive evidence*
  (it does not require specific Malay words). Code-switched paragraphs are removed, not the whole article.
* The informal->baku map is a conservative starter (about 90 entries). Quotations, linguistic codes
  (K.Penerang, RSAFK1, {..} formulas), numbers, ALL-CAPS abbreviations and official terms such as
  "kata kerja tak transitif" are never touched. Ambiguous words (dari/daripada, bila/apabila) are left alone.
  Extend it with `--lexicon my_map.json` from the DBP pedoman and from your own data.
* Without `--tokenizer`, token counts are a regex approximation. Use the embedder's tokenizer
  (`BAAI/bge-m3`) so "300-400 tokens" means what BGE-M3 sees. Short documents give one shorter chunk.
* On the H200, add `datasketch` etc. with:  `uv pip install --python ~/rag_env/bin/python -r requirements.txt`
  (outbound access to Wikipedia, the news sites and Hugging Face must be allowed by UKM's firewall).

## 2. `docx_rules_to_sft.py`  ->  SFT pairs from `Rumus_Sintaksis_dan_Contoh.docx`
    python docx_rules_to_sft.py --docx Rumus_Sintaksis_dan_Contoh.docx --out_train rumus_sft_train.jsonl --out_val rumus_sft_val.jsonl

Reads 25 rules (the doc says 24; it lists RSAFN1 + 10 FK + 10 FA + 4 FSN = 25) and 73 example sentences. Builds
5 question types (formula, request-for-examples, three phrasings of "analyse this sentence") with a `<think>`
block assembled from the document only, so nothing is invented. Whole rules are held out for validation.
`rumus_flagged.txt` lists 6 examples whose breakdown table disagrees with their own formula (wrong row count or
labels, e.g. RSAFK10 "Dia ialah seorang guru"). They are EXCLUDED from training; ask the author (Fitri) to fix them.

### Add it to training
    cat dbp5k_train.jsonl rumus_sft_train.jsonl rumus_sft_train.jsonl | shuf --random-source=<(yes) > dbp5k_rumus_train.jsonl
    cat dbp5k_val.jsonl rumus_sft_val.jsonl > dbp5k_rumus_val.jsonl
(the rumus file is added twice because it has only ~108 pairs next to 4,690; do not go beyond 2-3x or the model
will memorise these sentences.) Then train with `--data_path dbp5k_rumus_train.jsonl --val_path dbp5k_rumus_val.jsonl`.
