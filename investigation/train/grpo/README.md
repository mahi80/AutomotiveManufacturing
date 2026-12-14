# Phase 2: GRPO training of our own model

Not started. Starts only after Gate 2, on de-identified closed cases that each plant has given
written permission for, and only on traces the evidence checker passed.

| Step | What | Tool |
|---|---|---|
| 1 | Supervised fine-tune (LoRA) a small model on narrow steps: defect/cause classification, field extraction, 8D wording | TRL `SFTTrainer`, or LoRA SFT on Amazon Ergo via SageMaker AI |
| 2 | GRPO on the investigation policy: sample a group of rollouts per case, reward each with `bench/grader.py` (cause match, lot F1, evidence validity), update toward above-average rollouts | TRL `GRPOTrainer` with `reward_funcs = [grader_reward]` |
| 3 | Gate the new model on the held-out blind replay set before it replaces the rented model | `bench/run.py` |

Rewards are symbolic (from the grader), never a model's opinion of "quality".
Run-time best-of-K selection in `src/qinv/grpo/select.py` uses the same idea without changing weights.
