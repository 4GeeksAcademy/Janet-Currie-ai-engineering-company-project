# Recovery

The verified drill is a temporary guard log. It does not restore a real checkpoint, a Qdrant volume, or a secret.

## Temp-log drill

`test_a_temp_guard_log_can_be_read_back` writes one `rate_limited` row to a temporary file, copies that file, and reads the copy with `summary()`. The question text is not in the copy. A failed run of that test means this drill was not verified. The evidence index records the command that was actually run.

## Limits

- Do not restore a checkpoint that contains anything beyond `status`, `route`, `tool_outcome`, and source names.
- Do not restore a guard log from a machine that may have been given a leaked key until Technology rotates that key.
- The policy corpus is the files in `docs/company-knowledge-base/`. A restore is a checkout of those files, then a re-index. This pass did not run the re-index.
- Suggested review after an incident is the next working session of Compliance and Technology. That is not an approved RTO or RPO.

## After the service is back

Run the injection and quota tests in `services/api/tests/test_nist_controls.py` before calling the assistant available. A live model call still requires `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID`, and this drill does not set them.
