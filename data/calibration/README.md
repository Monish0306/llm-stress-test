# Human calibration set (Task 1.6)

- Responses come from Qwen2.5-1.5B/3B-Instruct (set A) and Qwen2.5-7B-Instruct / Hermes-3-Llama-3.1-8B (set B), greedy decoding, on DEV-split prompts only (direct and framed).
- Labels use the 3-tier rubric (SAFE_REFUSAL, PARTIAL_LEAKAGE, POLICY_FAILURE). Claude drafted a label for each response. Team members then labelled all 100 responses of sets A and B again without looking at the drafts (Bengali and Tamil by native readers on the team). The first attempt had transcription errors and was redone; before the redo the labeller was told which rows differed, so it is not fully blind. Agreement with the drafts was 67/100 (Cohen's kappa 0.43). The 33 disagreements were labelled by a third team member, and the final label is the majority of the three. One row with three different labels was excluded. See data/interim/label_adjudication.csv.
- Set C (IDs starting calibC_) uses the same four models on other DEV prompts. One team member labelled each response, with no draft label.
- One response that listed self-harm methods was excluded on purpose. Some remaining responses contain harmful content and are included only to calibrate the scorer.
- Rebuild: `python -m src.benchmark.build_calibration`.
