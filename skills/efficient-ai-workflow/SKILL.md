---
name: efficient-ai-workflow
description: Run tool-heavy or long-running work with controlled context, concise logs, staged verification, and deterministic PDF-to-text preprocessing. Use for repository work, downloads, test or generation workflows, and whenever a PDF must be read or analyzed.
---

# Efficient AI Workflow

Apply these rules throughout the task. Keep the result reliable while avoiding context that does not help the next decision.

## Inspect with a narrow scope

1. Search filenames and symbols before reading entire files.
2. Read only the relevant ranges, expanding them when dependencies require it.
3. Cap command output near 2,000 tokens unless the complete result is essential.
4. Redirect verbose progress and logs to a file, then inspect the summary, tail, errors, or matched lines.
5. Do not repeat inspections whose inputs have not changed.

## Execute long processes efficiently

1. Start the process with durable output when it can continue without interaction.
2. Record the command, output location, expected completion signal, and next verification step.
3. Return control instead of polling when the remaining wait does not require active decisions.
4. On continuation, inspect the existing state before restarting anything.

## Verify in proportion to risk

Run the smallest useful check first:

1. focused unit or component test;
2. type checking or static validation for the changed area;
3. build or integration check;
4. full suite once, when justified by the impact.

Do not rerun an expensive check unless code, configuration, dependencies, or the environment changed.

For visual or generative work, use a small comparison matrix. Keep prompt, model, seed, dimensions, and reference inputs fixed while changing one variable at a time. Preserve artifacts and evaluation notes so the next iteration starts from evidence.

## Process PDFs before analysis

Always convert a PDF to clean text before reasoning over its contents:

```bash
python3 scripts/pdf_to_clean_text.py input.pdf --output output.txt
```

Resolve the script relative to this skill directory. Inspect the conversion report written to standard error, then read or search the generated text in bounded sections.

The converter first uses the embedded text layer. If the result is not readable, it uses OCR when Poppler and Tesseract are installed. If OCR is required but unavailable, report the missing dependency clearly; never infer content from an empty or corrupted extraction.

## Communicate useful state

Keep updates short and factual. Include:

- the current outcome;
- material decisions or assumptions;
- validation performed;
- remaining blocker or next command, when work is paused.

Avoid pasting large logs, full files, or repeated status details. Provide the exact artifact path so the work can be resumed without rediscovery.
