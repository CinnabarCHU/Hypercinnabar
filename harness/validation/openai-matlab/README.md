# GPT-6.2 Sol / xhigh calling MATLAB through the official Harness

This is a live, specified-parameter integration test on GitHub Actions. It uses
the hash-pinned Light 0.7.2-3 release, official Harness SDK 0.2.2-rc.5, and
MATLAB R2024b. It is not a scientific method-selection benchmark.

The model imports a small mathematical fixture and runs Interpolation Pro;
then imports the released Newark fixture and runs linear detrending, MTM and
Gaussian filtering; finally it changes only the filter band with `acycle_rerun`.
An independent MATLAB acceptance step verifies the exact interpolation values,
filter outputs against direct Acycle calls, interior pass/stop sinusoid gains,
unchanged input and other parameters, immutable parent/child runs, and PNG files.
No geological units, age model or astronomical interpretation is inferred.
The verifier follows the successful tool responses' run IDs to the original
MATLAB records, checking the input hashes; the compact model-facing responses
use a different schema. The workflow exercises the same verifier on a separate,
credential-free replay before starting paid calls. The published numbers are
then computed from the three actual model-initiated runs, not that replay.

The OpenAI route sends `gpt-6.2-sol`, `xhigh`, and explicit `strict: false` tool
definitions via `compat.supportsStrictMode: true`. A separate Harness session
requests a DeepSeek literature search and returns a source link. Acceptance
requires successful HTTP responses from both OpenAI and the DeepSeek search
endpoint. Retrieved text is not used in the numerical analysis.
The SDK profile includes the Session query service needed for attachment import.
The test uses a private physical copy of the released runtime. MATLAB resolves
directory symlinks when looking up function paths; a symlink in this test's
isolated installation caused the stock exact-path check to reject its own
`interpolate.m`. CI checks function resolution without API keys first.

Only the live runner and final credential scanner receive the two dedicated
Actions Secrets, `ACYCLE_OPENAI_TEST_20261209` and `ACYCLE_DEEPSEEK_TEST_20261209`.
Neither key belongs in a workflow input or repository file. Both are stripped
from numerical child processes; the MATLAB launcher independently refuses to
start if either credential reaches it. The plugin patch is tested offline first.

Raw console output, Session logs, context and model reasoning stay in the
ephemeral runner. The artifact exporter admits only selected result metadata,
final answers, numerical tables and figures, and scans them for exact credential
values, encoded variants and credential patterns before publication. Artifacts
expire after **1 day**. Dedicated test Secrets should be removed after the run.
The workflow has read-only repository permissions, no PR trigger, no shell tools
for the model, a 40-minute job limit and a 24-tool-call limit per user turn.
