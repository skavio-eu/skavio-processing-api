# Postman public workspace – setup

Files:
- `../Skavio-Processing-API.postman_collection.json`: 143 requests in 16 folders, 134 saved example responses, Quickstart. Generated from `../openapi-v1.json` by `../tools/build_postman.py`.
- `Skavio.postman_environment.json`: `base_url` plus an **empty** secret `api_key`.

Never put a real key into a shared collection or environment. Keys belong in the *current value*, which Postman does not sync.

## Steps (account owner, in the Postman web app)
1. **Team and profile:** Team Settings → set the team name `Skavio`, the public profile handle `skavio`, the official logo (https://getskavio.com/downloads/skavio-512.png) and the website `https://getskavio.com/?utm_source=postman&utm_medium=workspace`.
2. **Workspace:** *Workspaces → Create* → name `Skavio Processing API`, visibility **Public**. Public workspaces need a team profile, which step 1 sets up.
3. **Import:** *Import* → the collection JSON and the environment JSON from this repository. Use the raw GitHub URLs, so later imports overwrite the same files.
4. **Check before sharing:**
   - collection variables `api_key` and `idempotency_key` are empty;
   - the environment `api_key` is empty and of type *secret*;
   - *Run collection → Quickstart* with your own key set as the current value works end to end.
5. **Overview texts:** use the texts below for the workspace summary and description, and for the collection overview. The collection description already contains the Quickstart instructions.
6. **API Network:** workspace *⋯ → Publish to API Network* (category *Business Software / Document Processing*). The listing is reviewed by Postman.
7. **Old documenter link:** keep the published documentation (documenter.getpostman.com) in sync. Collection *⋯ → View documentation → Publish → Republish*.
8. **Run in Postman button:** collection *⋯ → Share → Embed → Run in Postman*. Paste the generated snippet into README.md (section Postman) and into `getskavio.com/developers/`.

## Updating
After every API release:
1. run `python3 tools/build_postman.py`;
2. commit;
3. re-import the collection into the workspace with *Replace*. The collection ID stays the same, so forks keep working.

## Texts
- **Workspace summary (≤ 140):** Official Skavio Processing API collection: invoice extraction, OCR, PDF tools, transcription and meeting minutes with prepaid credits.
- **Workspace description:**
  Run the **Quickstart** folder to upload a file, get a credit estimate, start a job capped at that estimate and download the result. That takes about 2 minutes. All 137 API operations are grouped by area: jobs, batches, bulk, storage, webhooks, workflows, usage and governance. Each request has an example response.

  1. Create a free account and an API key in the [API portal](https://getskavio.com/developers/portal/?utm_source=postman&utm_medium=workspace).
  2. Fork the collection and select the **Skavio – production** environment.
  3. Paste your key into the *current value* of `api_key`.

  Pricing: prepaid credits (1 USD = 1,000 credits), no subscription. Docs: https://getskavio.com/developers/api-reference/ · Support: support@getskavio.com
- **Tags:** document-processing, ocr, invoice, transcription, pdf, ai

## Attribution
- Requests from the collection send `User-Agent: skavio-postman/1.9.0`, so Skavio can count API usage that comes from Postman.
- Links carry `utm_source=postman`.
