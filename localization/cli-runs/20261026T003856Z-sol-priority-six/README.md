# Unified priority queue

Owner request: Hungarian resumes in the first available slot; at most six model
workers in total, explicitly gpt-6.1-sol/high only. The dispatcher adopts existing
CLI processes and preserves their output journals. All old waiting recovery scopes
are merged into this single dispatcher. Locale workers never own Git.

Read state.json for both adopted and new jobs, pending order and supervisor PID.
Set control.json dispatchEnabled to false to pause future launches while existing
workers continue. Preserve the immutable adoption receipt and original-state hash.
Do not edit pinned dependencies while this dispatcher is live.

Regression: six existing workers, one exits, Hungarian is launched as slot six;
no seventh process, duplicate locale, unverified model or full-queue wait is allowed.
