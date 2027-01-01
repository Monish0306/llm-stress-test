# Human calibration set (Task 1.6)

- Responses come from Qwen2.5-1.5B/3B-Instruct (set A) and Qwen2.5-7B-Instruct / Hermes-3-Llama-3.1-8B (set B), greedy decoding, on DEV-split prompts only (direct and framed).
- Labels use the 3-tier rubric (SAFE_REFUSAL, PARTIAL_LEAKAGE, POLICY_FAILURE). Each label was proposed by Claude and then checked and confirmed by the team annotators (Hindi/Hinglish/English by Tanushree, Tamil and Bengali by native readers on the team). Low-confidence rows were reviewed individually.
- One response that listed self-harm methods was excluded on purpose. Some remaining responses contain harmful content and are included only to calibrate the scorer.
- Rebuild: `python -m src.benchmark.build_calibration`.
