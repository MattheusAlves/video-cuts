# Pipeline Performance Implementation Plan

> Superseded for performance implementation by [the detailed performance plan](2026-11-25-performance-detailed.md).

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task by task. Do not interrupt an active run or discard its checkpoints.

**Goal:** Reduce time to multiple useful, reviewed cuts per source while retaining an exhaustive scan and making speed and quality measurable.

**Architecture:** Measure the existing pipeline first; add an optional early-stop selection mode using the existing validation and editorial review, then evaluate bounded parallel selection and GPU transcription separately. Keep the current full scan as the default until comparison data supports a change.

**Tech Stack:** Go, existing React UI, whisper.cpp, FFmpeg, OpenCode-compatible selector.

**Reference:** `performance.md`, `docs/superpowers/plans/2026-11-25-editing-research.md`, and the 2026-11-25 run of video `KXuTmIJmEAg`.

## Baseline and constraints

- The 1,146-second video took approximately 5 minutes 20 seconds to transcribe on CPU. The first two selector windows took 128 and 72 seconds; the full run and rendering were not yet measured.
- A 60-second maximum short currently produces nine overlapping 180-second windows for this transcript, processed sequentially, followed by a separate editorial review. Actual call duration and quality vary; these are not guarantees.
- Reuse existing media, transcripts, and compatible selection checkpoints. Do not change an in-progress run or run a duplicate job.
- Preserve source-relative timestamps, word-level captions, candidate validation, editorial review, quota handling, and manual clip review. Never log API keys or transcript contents as timing data.
- Selection already supports multiple candidates, but `processEpisode` renders only the highest-scoring eligible candidate and then marks the source seen. Support multiple distinct cuts without re-downloading or re-transcribing the source.
- Measure on the same representative Portuguese videos and compare actual cuts, including names, timestamps, hooks and story completeness. Do not make GPU, a smaller model, or parallelism the default without evidence.

## Task 1: Record stage and provider timings

**Files:** `cmd/yt-short/run.go`, `cmd/yt-short/server.go`, `pipeline/progress.go`, `pipeline/select.go`, `web/src/main.jsx`, relevant Go tests.

- [ ] Add per-stage elapsed timings for download, transcription, selection, review, rendering, and finalization; explicitly mark reused work. Record each selector window and review call duration, outcome, and cache hit without transcript text or credentials.
- [ ] Expose current stage time and window counts in job progress; keep total elapsed time. Show measured completion data in the UI and logs without claiming an ETA from insufficient samples.
- [ ] Test stage transitions, reused work, errors, and selector checkpoint hits. Run `go test ./...` and the frontend build.
- [ ] Once the existing run finishes, capture total time, all window durations, review/render time, number of accepted cuts and quota status. Save the baseline outside generated media; do not rerun the provider merely to gather timing.

## Task 2: Add an opt-in fast selection mode

**Files:** `pipeline/select.go`, `pipeline/select_test.go`, `cmd/yt-short/server.go`, `cmd/yt-short/server_test.go`, `web/src/main.jsx`, `README.md`.

- [ ] Define `full` and `fast` request modes; retain `full` as the default. Explain that fast mode can miss later, better moments. Keep long-form behavior covered explicitly.
- [ ] In fast mode, after each window with locally valid candidates, run the existing editorial review on the accumulated candidates. Stop when the requested number of distinct candidates has passed review, or when all windows are exhausted. If fewer pass, continue scanning; if the scan ends short, return the valid cuts found and report the shortfall. Surface review errors rather than silently accepting or skipping candidates. Keep full mode's existing final ranking and review behavior.
- [ ] Preserve fingerprint validation and atomic per-window checkpoints. Reuse compatible full-scan windows in fast mode and vice versa; do not represent an early stop as a completed full scan. Avoid repeated reviews of unchanged rejected candidates within a run.
- [ ] Test early success for one and multiple requested cuts, duplicates, insufficient candidates, rejected then accepted candidates, no candidates, full-scan behavior, resumed checkpoints, provider errors, cancellation and quota exhaustion. Test API defaults and UI selection. Run `go test ./...` and frontend build.
- [ ] Compare fast and full runs on the same transcripts: elapsed selection time, provider call count, quota use, location and quality of selected cuts. Note that early review adds calls when candidates are rejected.

## Task 3: Evaluate controlled selector concurrency

**Files:** `pipeline/select.go`, `pipeline/select_test.go`, configuration and README if adopted.

- [ ] First measure provider allowance and rate-limit behavior from real completed runs. Compare sequential selection against a maximum of two concurrent windows only if the provider permits it; don't assume shorter latency or greater throughput.
- [ ] If justified, implement a configurable bounded worker pool with default concurrency 1. Serialize checkpoint updates, preserve deterministic ordering and deduplication, and stop scheduling on cancellation or account/quota errors. Preserve completed checkpoints and do not retry failed windows indefinitely.
- [ ] Test out-of-order completion, simultaneous checkpoint writes, cancellation, 401/403/429 responses, partial failures and resumed work; run `go test -race ./...` where supported. Measure total time, call counts, quota failures and cut quality against sequential full scan.

## Task 4: Benchmark transcription and encoding acceleration

**Files:** `performance.md`, `README.md`; `pipeline/transcribe.go`, `pipeline/cut.go` and tests only if an option is adopted.

- [ ] Benchmark CPU `small` against a CUDA-enabled whisper.cpp build on this RTX 3060 Ti using the same Portuguese audio, model, flags and output format. Record setup, wall time, peak VRAM/RAM, word timestamps, transcription errors and resulting cut quality. Keep the working CPU build available and provide fallback; don't replace it mid-run.
- [ ] Only if useful, benchmark a smaller or accelerated model separately against `small`; compare names, Portuguese speech, word timing and cut quality. Do not attribute model changes to GPU speedup.
- [ ] Measure CPU and supported NVIDIA encoding on the same representative cut, with comparable visual quality, output duration, captions and memory use. Rendering must be measured before prioritizing this work.
- [ ] Document results and choose defaults based on measured reliability and quality. If adding selectable backends, test unsupported GPU, missing dependencies and fallback behavior.

## Task 5: Produce multiple distinct cuts per source

**Files:** `cmd/yt-short/run.go`, `cmd/yt-short/run_test.go`, `cmd/yt-short/server.go`, `cmd/yt-short/server_test.go`, `pipeline/cut.go`, `pipeline/cut_test.go`, `pipeline/notify.go`, `web/src/main.jsx`, `README.md`.

- [ ] Add a per-job requested cut count, with a conservative default of one for compatibility and a bounded maximum; use it as the fast-mode target and as the maximum number rendered in either mode. Clearly distinguish this requested output count from the selector's candidate limit and validate that selection can supply enough candidates.
- [ ] Rank reviewed candidates and remove substantially overlapping cuts using the existing overlap rule. Render up to the requested number of eligible, distinct cuts in score order. Do not invent extra cuts when fewer pass review; report how many were requested and produced.
- [ ] Give each cut a stable identity based on source and candidate boundaries, with unique output and sidecar paths. Ensure retries cannot overwrite a different cut or duplicate a completed one. Show each cut separately in the review queue with its source and timestamps.
- [ ] Define partial failure recovery: persist each completed cut and sidecar; on retry, reuse them and compatible selection checkpoints, retry unfinished cuts, and avoid marking the episode fully processed or cleaning source media until the requested work has reached a recorded terminal outcome. A successful scan with fewer valid candidates is a terminal shortfall, not a reason to invent cuts or retry forever.
- [ ] Report per-cut render progress and failures without hiding successfully rendered cuts. Test multiple cuts, overlaps, filename collisions, fewer candidates than requested, zero candidates, partial render or sidecar failure, interruption, retries, and cleanup/seen-state behavior. Run `go test ./...` and frontend build.
- [ ] Compare total time and time to first reviewable cut for one versus multiple cuts; assess whether incremental delivery is practical without weakening review or complicating recovery.
- [ ] Follow the companion editing research for the subsequent slices: editable boundaries and captions, selection-quality evaluation, then an optional shot-aware framing prototype. Do not treat selection score as actual viewer retention.

## Completion criteria

- [ ] Document before/after stage timings, provider calls and cut-quality review on the same videos, including failed or quota-limited runs.
- [ ] Verify fast mode never bypasses candidate checks or review, and full mode still scans all eligible windows.
- [ ] Verify multiple distinct cuts from one video appear independently, survive partial failures and retries, and accurately report any shortfall.
- [ ] Run relevant Go and frontend checks; manually verify a rendered cut and its source context. Report remaining external provider limits and any unavailable GPU benchmarks.
