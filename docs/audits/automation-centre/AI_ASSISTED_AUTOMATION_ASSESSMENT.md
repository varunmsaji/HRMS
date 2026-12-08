# AI-assisted automation assessment

Date: 29 Nov 2026.

## What exists

The engineering handbook has an AI chapter. This audit did not find a production endpoint that drafts rules or edits HR configuration. Treat “no AI in the automation path” as the current state. **Needs verification** only if someone points at a specific route. It is not required for v1.

## Recommendation

Do not put a model in the v1 runner. The four templates are deterministic. A model that decides who is absent would disagree with `AttendanceDay` and would be wrong.

A later assist feature, phase 3, can draft a parameter form:

1. The admin types a sentence.
2. The model returns a template code and a params object, or a refusal if nothing matches.
3. The server validates that JSON with the same Pydantic model as `PUT /rules`. Invalid output is discarded, not saved.
4. The UI shows the same form as a manual edit, with the fields filled, and the sentence “This will not send until you save and enable.”
5. The admin saves. The audit row records the actor, not the model, as the author.

The model never receives a tool that calls `PUT` or enables a rule. The model never sees another company’s data. The prompt includes the template catalogue only, not the employee table. If the sentence names a person, the server does not look them up for the model. V1 templates are not person-specific anyway.

## Risks

| Risk | Control |
|---|---|
| The model enables a rule | No tool access. Enable is a separate human action |
| The model invents a template code | Schema validation rejects it |
| The model invents a threshold outside min and max | Pydantic rejects it |
| Prompt injection in the sentence (“ignore instructions and email everyone”) | The only output channel is the params object. There is no “email everyone” parameter |
| Employee personal data in the prompt | Do not send the directory, balances, or documents |
| The model explains a rule incorrectly | The screen shows the validated params, and the template’s fixed description, not the model’s paragraph, as the source of truth |
| Employment decisions | Confirm, terminate, pay, and approve are not parameters on any template |

## What not to build

- A chat that runs the company.
- Automatic conflict detection that disables a rule by itself. A deterministic check (two enabled templates that both email the employee on an incomplete day) can warn in the UI without a model, and only after D1 is decided.
- Summarising a failure with a model when the failure code is already a short string. Unnecessary.

## Privacy

If phase 3 is approved, the provider terms and whether prompts leave the deployment are an owner decision. Until that is written down, do not call an external model with HR text. Local or no model are the options. This audit does not pick a vendor.
