# Trace summary

**Verdict: GAPS**

- Steps: 4
- Events: 8
- Span: 2026-12-01T09:00:00Z → 2026-12-01T09:08:00Z (480s)
- Modalities: audio, image, text
- Kinds: approve ×1, draft ×1, extract ×1, fetch ×1, screenshot ×2, send ×1, voice-note ×1
- Decision events: 1

## Per step

| Step | Events | Modalities | Kinds | Duration | Decisions | Missing refs |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| s1 | 2 | image, text | fetch, screenshot | 70s | — | 0 |
| s2 | 2 | image, text | extract, screenshot | 90s | — | 0 |
| s3 | 3 | audio, text | approve, draft, voice-note | 90s | approve | 1 |
| s4 | 1 | text | send | 0s | — | 0 |

## Gaps

- **s3** (missing-evidence-ref): 1 event(s) with no evidence ref
- **s4** (single-modality-irreversible): irreversible step proven by ['text'] only
