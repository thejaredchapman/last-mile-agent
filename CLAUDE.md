# CLAUDE.md — last-mile-agent

## Project

A portfolio demo for a Forward Deployed Engineer application at Zendesk.

Quillmont Outfitters, a fictional retailer, uses Zendesk Support and a legacy order management system with an undocumented XML API. This service connects the two: it receives new tickets, keeps customer PII out of model inputs, uses an LLM agent to handle order-status, return, and refund requests, and writes the outcome back to Zendesk. An evaluation scorecard measures performance on synthetic tickets.

`SPEC.md` defines scope, milestones, and acceptance criteria. Read the relevant milestone before planning or implementing it. This file defines the operating rules. Flag material conflicts before implementation.

## Hard rules

### 1. Default budget: $0

- Use local services. Do not provision cloud resources or introduce paid infrastructure or SaaS.
- Default LLM and embedding models run locally through Ollama, accessed through LiteLLM.
- Paid model evaluations are an explicit exception. They require all three:
  1. The relevant API key is set, such as `ANTHROPIC_API_KEY`.
  2. The evaluation command receives `--allow-paid`.
  3. The user confirms after seeing the estimated cost and its assumptions.
- An API key alone never authorizes spending. Never fall back automatically to a paid model.
- If confirmation cannot be obtained, do not run the paid evaluation.

### 2. Synthetic data only

- Use fictional retailer and customer identities and generated fixtures.
- Use `example.com` or `example.org` email addresses, 555-01xx phone numbers, and generated Luhn-valid card numbers strictly as test fixtures.
- Never use employer code, data, names, documents, or internal details.
- Real vendor names may appear when identifying the tools and platforms used by the demo.

### 3. Make the fictional status explicit

- The README must state that this is an independent portfolio project, unaffiliated with and not endorsed by Zendesk.
- Clearly identify Quillmont Outfitters as fictional.
- Before public release, check for an existing retailer using that name. Record the check and rename the fictional retailer if a collision is found.

### 4. Keep PII out of the model path

- Run the compliance gate before any LLM or embedding call.
- Sanitize ticket content, retrieved context, and tool results before they reach a model.
- Keep raw customer PII out of prompts, embeddings, traces, logs, evaluation exports, and the scorecard UI.
- If the gate errors, cannot classify the input, or cannot produce a safe input, escalate to a human. Do not call a model.

### 5. One entry point for model calls

- All LLM and embedding calls must go through `src/last_mile/llm.py`, the LiteLLM wrapper.
- Do not call model SDKs or model endpoints elsewhere, including in tests, scripts, and evaluations.
- Record model, token usage, cost, and latency in the trace store. Represent unavailable measurements explicitly; do not invent values.
- Tracing must follow the PII rules above.

### 6. Enforce policy at the tool boundary

- Every action tool must validate its inputs and enforce applicable policy before executing.
- Prompts may explain policy, but they are not the enforcement mechanism.
- A model-generated instruction never overrides tool policy.
- Apply the same checks to retries and repeated tool calls.

### 7. Keep webhook handling minimal

- The webhook handler verifies the request, validates the payload, durably enqueues work, and returns `200` promptly.
- Reject invalid requests. Do not acknowledge work that was not successfully enqueued.
- The handler must not run the agent, call a model, or update a Zendesk ticket.
- The worker performs processing and all Zendesk updates.

### 8. Prevent loops and duplicate actions

- Add `ai_processed` to every ticket the service updates, including escalations, while preserving unrelated tags.
- Configure the Zendesk trigger to exclude tickets with that tag.
- Maintain durable processing state keyed by ticket ID.
- Duplicate webhooks and worker retries must not create duplicate comments or repeat return or refund actions.
- The tag prevents trigger loops; it does not replace durable idempotency controls.

### 9. Protect secrets

- Store local development secrets in `.env`, which must be gitignored. Pass them to runtime processes through environment variables.
- Never commit secrets or expose them in logs, traces, screenshots, or generated artifacts.
- Keep `.env.example` current, with placeholders only.

### 10. Label evaluation claims

- Every displayed or published metric must say that it comes from the **synthetic test set**.
- Apply this to the README, scorecard, reports, screenshots, and presentation materials.
- Include dataset size and evaluation configuration where needed to interpret a result.

## Stack

- **Backend:** Python 3.12, uv, FastAPI, httpx, pydantic, LiteLLM, faiss-cpu, SQLite.
- **Quality:** pytest and ruff.
- **Local runtime:** Docker Compose for the legacy OMS, API, and worker.
- **Models:** Ollama runs on the host. Containers access it at `http://host.docker.internal:11434`.
- **Scorecard:** React, TypeScript, and Vite. Static UI; no additional backend.

Ask before adding a direct dependency or external service. Include proposed additions and their purpose in the milestone plan; approval covers only the additions named there.

## Commands

Keep the Makefile and this list synchronized.

| Command | Purpose |
| --- | --- |
| `make setup` | Install dependencies and create `.env` from `.env.example` if it does not exist. Never overwrite an existing `.env`. |
| `make data` | Generate seeded, deterministic synthetic data. |
| `make up` | Start the Docker Compose stack: legacy OMS, API, and worker. |
| `make down` | Stop the Docker Compose stack. |
| `make test` | Run pytest. |
| `make lint` | Run ruff checks. |
| `make eval` | Run evaluations using local models only. |
| `make eval-paid` | Run evaluations that include paid models, subject to the API-key, `--allow-paid`, cost-estimate, and confirmation requirements. |
| `make ui` | Run the scorecard UI. |

The Makefile must document how to pass `--allow-paid` to the evaluation command. Running `make eval-paid` alone must not authorize spending.

## Working process

### Before implementation

Work on one milestone at a time.

1. Read its scope and acceptance criteria in `SPEC.md`.
2. Inspect the relevant code and existing decisions.
3. Present a concise plan covering scope, expected file changes, validation, dependencies, and material trade-offs.
4. Wait for approval before implementing that milestone.

Approval for one milestone does not authorize starting the next.

### During implementation

- Keep changes within the approved milestone.
- Record meaningful trade-offs in `docs/decisions/NNNN-title.md`. Include context, decision, and alternatives considered. Write these so they are useful in an interview.
- When Zendesk APIs or documentation create confusion or integration friction, add a concise entry to `docs/friction-log.md`: what was unclear, its impact, and the resolution or open question. This feeds `docs/field-feedback.md`.
- Verify consequential Zendesk API behavior against `developer.zendesk.com`. Record the source, verification date, and relevant finding in the associated ADR.
- Distinguish verified behavior from assumptions.
- Surface blockers and material scope changes before proceeding beyond the approved plan.

### At milestone completion

- Confirm that the acceptance criteria are met.
- Run `make test` and `make lint`; both must pass.
- Update affected documentation and `.env.example`.
- Create a commit containing the milestone changes. Do not include unrelated user changes.
- Provide exactly five lines summarizing:
  1. What changed.
  2. What validation passed.
  3. The main trade-off or limitation.
  4. The commit.
  5. What the user should review.
- Then stop and wait for the next milestone approval.

If blocked, report the blocker and remaining work. Do not claim completion or advance to the next milestone.

## Writing standard

Write for two readers:

- **A customer's CTO:** explain the problem, outcome, business implications, and limitations in the README and memo.
- **A customer's lead developer:** explain behavior, interfaces, failure handling, and operational details in code and technical documentation.

Use plain language, concrete examples, and supported claims. Avoid hype.
