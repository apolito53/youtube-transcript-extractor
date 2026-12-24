# Working memory

The source and Fly configuration select GPT-6 Luna for AI formatting. The **Sync Fly formatter model** workflow verifies the installed image's formatter offline and applies only the model setting to that image. Its run log records the verified image digest, model and machine state. The What's new dialog still requires an application release. Its release history is maintained in `src/youtube_transcript_extractor/static/release-notes.js`: add meaningful shipped changes in plain language, newest first, whenever the production experience changes. Use dates only when known. It is separate from technical Git history.

Before deploying, establish the live Fly image's exact source and an authorized app-specific deployment path. The public JavaScript and health response observed during the release-notes work lacked the request-ID changes present in Git commit `7ea6f34`; deploying current `master` without reconciling that difference would also ship unrelated API and logging changes. The Phase 0 resolver workflow has separate payment-related side effects and is not a deployment path for this feature.

The app has API failure logging, but does not yet have the centrally required local bounded debug/logging collector and retrieval workflow. Follow the project development-services guidance when addressing that gap.

## Fly startup recovery · December 23, 2026

Keep `YTX_PHASE0_X402_ENABLED=false` on the transcript app. The [completed Base Sepolia experiment](docs/GATE_B_PHASE0_RESULTS.md) registered a synthetic route at import time. When its facilitator returned 503 during supported-payment discovery, the process exited before it could serve even the homepage or health check. The [recovery run](https://github.com/apolito53/youtube-transcript-extractor/actions/runs/51491582722) disabled only that flag and verified the same Machine, image digest and data mount. Fresh caption extraction, AI formatting and both cache hits passed afterward.

For another startup failure, run **Inspect Fly startup** on `master` for a read-only summary of Machine events and error counts. The historical Phase 0 deploy script re-enables the experiment. Use an isolated test deployment if that work resumes.
