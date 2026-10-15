# Vercel website

The project root contains `vercel.json`, which selects Vite, runs `npm run build`, and publishes `frontend/dist`. JavaScript functions live in `api/`.

1. Import the repository into Vercel with the repository root as the project root.
2. Configure the provider/environment variables supported by `api/_lib/chat-core.js`. Keep secrets in the deployment platform, not in committed files.
3. Build and test locally before deployment:

   ```bash
   npm --prefix frontend ci
   npm run verify
   npm run verify:repository
   ```

4. Test chat, translation, feedback, source links and follow-ups on a protected preview.
5. Check the health response against a real chat request and the actual configured provider. A ready label does not prove H200 routing or answer accuracy.

The JavaScript backend can use a synthetic QA fallback. The source includes `FINETUNED_API_BASE` for an OpenAI-compatible fine-tuned model provider; that is not equivalent to forwarding the entire FastAPI retrieval API. Verify the selected path before release.

Research datasets, model metadata, notebooks and maintenance scripts are excluded from the website upload. `app/sample_data/` remains available because JavaScript retrieval imports it.
