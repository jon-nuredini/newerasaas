# Final desktop validation checklist

- [x] Add task completion protocol to root instructions.
- [x] Implement mock scenario selection and short experimental timeout.
- [x] Run backend regression tests.
- [ ] Verify cancellation, timeout, provider failure, interruption and recovery in the native app. Cancellation, timeout, 502 and idle disconnect/recovery observed; interruption during streaming and 503 UI remain.
- [ ] Exercise rejection of unauthorized native commands.
- [ ] Verify graceful process termination and collect repeatable startup and memory measurements.
- [x] Record installer path and size; installer is not authorized to be installed.
- [x] Record an evidence matrix and retain unresolved findings.
- [ ] Validate live local inference after founder supplies endpoint and model.
