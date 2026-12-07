"""RUDRA (service.name youtube-automation): 7 dashboards, kept with the IDs they had in RUDRA's
deploy/elastic, so importing them over the old ones updates them in place.

Metadata slots are documented in RUDRA's docs/operations/logging.md (Metadata by event).
"""
from __future__ import annotations

from kibana.common import (P95, App, count, dashboard, filters, last_value, metric, per_day,
                           percentiles, terms)

APP = App("youtube-automation", "RUDRA")
NDJSON = "rudra.ndjson"
LOG_FOLDER = "Project-Rudra"   # its logs: <App Logs root>/Project-Rudra/Logs
saved_search = APP.saved_search

# Where run.finish, state.*, pipeline.*, and ollama.chat put their numbers (docs/operations/logging.md).
EXIT_CODE = "app.metadataKey7Value.num"          # run.finish: exit_code
RUN_ERRORS = "app.metadataKey6Value.num"         # run.finish: errors
QUEUED = "app.metadataKey1Value.num"             # state.playlist / state.channel: queued
PENDING = "app.metadataKey2Value.num"            # state.channel: pending_uploads
CACHED = "app.metadataKey1Value"                 # pipeline.<step>: cached
# The timed pipeline steps only: plain log lines from ops/production/pipeline.py also have pipeline.* actions (pipeline.run, ...).
PIPELINE_STEPS = 'event.dataset : "method" and event.action : pipeline.*'
VISUAL_SOURCE = "app.metadataKey2Value"          # pipeline.visuals: source
REASONING_CHARS = "app.metadataKey3Value.num"    # ollama.chat: reasoning_chars
# Validation. pipeline.script, for a new script: cached, words, attempts, target_words, review, corrections.
SCRIPT_WORDS = "app.metadataKey2Value.num"
SCRIPT_ATTEMPTS = "app.metadataKey3Value"
SCRIPT_TARGET = "app.metadataKey4Value.num"
# pipeline.script_review: cached, review, corrections, words_before, words_after.
REVIEW_OUTCOME = "app.metadataKey2Value"
REVIEW_CORRECTIONS = "app.metadataKey3Value.num"
# validation.<gate>: gate, result, findings, failed_checks, warned_checks, checks.
GATE = "app.metadataKey1Value"
GATE_RESULT = "app.metadataKey2Value"
# validation.check, one per rule: gate, check, result (pass / warn / fail), value.
CHECK_GATE = "app.metadataKey1Value"
CHECK_NAME = "app.metadataKey2Value"
CHECK_RESULT = "app.metadataKey3Value"
# A rule's measurements follow those three, in the order the check records them (checks.measure).
AUDIO_RATIO = "app.metadataKey6Value.num"        # audio.duration_vs_script: audio_seconds, expected_seconds, ratio
SEGMENT_COVERAGE = "app.metadataKey5Value.num"   # audio.segments_cover_text: segments, coverage
LONGEST_SILENCE = "app.metadataKey4Value.num"    # audio.silence: longest_silence_seconds, audio_seconds
STEP_NAME = "app.metadataKey1Value"              # step.start: step, index, of
SDXL_CACHED = "app.metadataKey1Value"            # sdxl.load_model: cached, model, device
NEW_SCRIPTS = f'event.dataset : "method" and event.action : "pipeline.script" and {CACHED} : "false"'
SCRIPT_REVIEWS = 'event.dataset : "method" and event.action : "pipeline.script_review"'
GATES = 'event.dataset : "method" and event.action : validation.*'
CHECKS = 'event.dataset : "validation" and event.action : "validation.check"'
CHECK_PROBLEMS = f'{CHECKS} and not {CHECK_RESULT} : "pass"'


def rule(name: str) -> str:
    """The validation.check events of one rule."""
    return f'{CHECKS} and {CHECK_NAME} : "{name}"'
# Once per topic: the item's result, not the step and span failures that led to it.
VALIDATION_FAILURES = 'event.action : "item.result" and error.code : "validation"'



# Uploads and --overwrite (ops/run/runner.py). runner.replace_on_youtube logs info when the old video was deleted
# (old_video_id, video_id), a warning when it waits for review, and an error when the delete failed.
UPLOADED = 'event.action : "youtube.videos.insert" and event.outcome : "success"'
REPLACED = 'event.action : "runner.replace_on_youtube" and log.level : "info"'
OLD_ID, NEW_ID = "app.metadataKey1Value", "app.metadataKey2Value"   # runner.replace_on_youtube: old_video_id, video_id
KEPT_OLD = 'event.action : "runner.overwrite_one" and message : "stays on YouTube"'
DELETE_FAILED = 'event.action : "runner.replace_on_youtube" and log.level : "error"'
OVERWRITE_PROBLEMS = ('event.action : ("runner.overwrite_one" or "runner.replace_on_youtube") and '
                      'log.level : ("warning" or "error")')
ITEM_RESULT = 'event.action : "item.result"'
RUN_FINISH = 'event.action : "run.finish"'
FAILURE = 'event.outcome : "failure"'


def visualizations() -> list[dict]:
    v = APP.visualization
    return [
        # Daily operations
        v("yta-items-per-day", "RUDRA · Videos per day by status", "histogram",
          [count(), per_day(), terms("app.item_status")], ITEM_RESULT, "Published, generated, failed, skipped per day"),
        v("yta-items-by-status", "RUDRA · Videos by status", "pie", [count(), terms("app.item_status", "2", "segment")],
          ITEM_RESULT),
        v("yta-items-by-playlist", "RUDRA · Videos by channel, playlist, and status", "table",
          [count(), terms("app.channel", "2", "bucket", 20), terms("app.playlist", "3", "bucket", 50),
           terms("app.item_status", "4", "bucket")], ITEM_RESULT),
        v("yta-last-exit-code", "RUDRA · Last run exit code", "metric", [last_value(EXIT_CODE)], RUN_FINISH,
          "0 OK, 1 something failed, 2 crashed, 3 skipped (another task was running)"),
        v("yta-runs-per-day", "RUDRA · Runs per day by outcome", "histogram",
          [count(), per_day(), terms("event.outcome")], RUN_FINISH),
        v("yta-run-duration", "RUDRA · Longest run per day", "line",
          [metric("max", "event.duration"), per_day()], RUN_FINISH, y_title="Duration"),
        v("yta-run-errors", "RUDRA · Errors logged per run per day", "histogram",
          [metric("sum", RUN_ERRORS), per_day()], RUN_FINISH, y_title="Errors"),
        # Pipeline performance
        v("yta-step-time", "RUDRA · Time per pipeline step (median, p95; uncached)", "histogram",
          [percentiles("event.duration"), terms("event.action", "2", "segment", 15, order_by=P95)],
          f'{PIPELINE_STEPS} and {CACHED} : "false"', stacked=False, y_title="Duration"),
        v("yta-step-time-trend", "RUDRA · Average step time per day", "line",
          [metric("avg", "event.duration"), per_day(), terms("event.action", "3", "group", 10)],
          f'{PIPELINE_STEPS} and {CACHED} : "false"', y_title="Duration"),
        v("yta-slowest-topics", "RUDRA · Slowest topics", "table",
          [metric("max", "event.duration"), terms("app.topic", "2", "bucket", 20, missing=False),
           terms("app.playlist", "3", "bucket", 5)], 'event.action : "item.process"'),
        v("yta-visual-source", "RUDRA · Where the visuals came from", "pie",
          [count(), terms(VISUAL_SOURCE, "2", "segment")], 'event.action : "pipeline.visuals"',
          "cache, gallery (playlist), ai (SDXL), or channel_gallery"),
        v("yta-cache-hits", "RUDRA · Cached vs made, by step", "histogram",
          [count(), terms("event.action", "2", "segment", 15), terms(CACHED, "3", "group")], PIPELINE_STEPS),
        # LLM, TTS, images
        v("yta-llm-latency", "RUDRA · LLM latency by purpose (median, p95)", "histogram",
          [percentiles("event.duration"), terms("app.llm.purpose", "2", "segment", order_by=P95)], 'event.dataset : "llm"',
          stacked=False, y_title="Duration"),
        v("yta-llm-tokens", "RUDRA · LLM tokens per day", "histogram",
          [metric("sum", "app.llm.completion_tokens"), metric("sum", "app.llm.prompt_tokens", "4"), per_day()],
          'event.dataset : "llm"', stacked=False, y_title="Tokens"),
        v("yta-llm-speed", "RUDRA · LLM tokens per second", "line",
          [metric("avg", "app.llm.tokens_per_sec"), per_day(), terms("app.llm.model", "3", "group", 5)],
          'event.dataset : "llm"', y_title="Tokens/s"),
        v("yta-llm-outcome", "RUDRA · LLM calls by outcome", "pie", [count(), terms("event.outcome", "2", "segment")],
          'event.dataset : "llm"'),
        v("yta-llm-reasoning", "RUDRA · Reasoning text stripped per day (<think> chars)", "histogram",
          [metric("sum", REASONING_CHARS), per_day()], 'event.action : "ollama.chat"', y_title="Characters"),
        v("yta-tts-rtf", "RUDRA · TTS real-time factor (lower is faster)", "line",
          [metric("avg", "app.tts.realtime_factor"), per_day()], 'event.dataset : "tts"', y_title="RTF"),
        v("yta-tts-audio", "RUDRA · Narration seconds per day", "histogram",
          [metric("sum", "app.tts.audio_seconds"), per_day()],
          'event.dataset : "tts" and event.outcome : "success"', y_title="Seconds"),
        v("yta-tts-attempts", "RUDRA · TTS attempts and outcome", "table",
          [count(), terms("app.attempt", "2", "bucket", 5), terms("event.outcome", "3", "bucket")],
          'event.dataset : "tts"'),
        v("yta-image-time", "RUDRA · SDXL time per image (median, p95)", "line",
          [percentiles("event.duration"), per_day()], 'event.action : "sdxl.generate"', y_title="Duration"),
        v("yta-images-per-day", "RUDRA · AI images per day", "histogram",
          [count(), per_day()], 'event.action : "sdxl.generate" and event.outcome : "success"', y_title="Images"),
        # External APIs and errors
        v("yta-api-latency", "RUDRA · API latency p95 by call", "histogram",
          [percentiles("event.duration", percents=(95,)), terms("event.action", "2", "segment", 15, order_by=P95)],
          'event.dataset : ("http" or "upload")', stacked=False, y_title="Duration"),
        v("yta-api-status", "RUDRA · API responses by status code", "pie",
          [count(), terms("http.response.status_code", "2", "segment")], 'event.dataset : ("http" or "upload")'),
        v("yta-errors-per-day", "RUDRA · Failures per day by error code", "histogram",
          [count(), per_day(), terms("error.code")], FAILURE),
        v("yta-top-errors", "RUDRA · Top failures", "table",
          [count(), terms("event.action", "2", "bucket", 20), terms("error.code", "3", "bucket", 10)], FAILURE),
        v("yta-retryable", "RUDRA · Failures: retryable or not", "pie",
          [count(), terms("app.retryable", "2", "segment")], FAILURE),
        # Backlog and uploads
        v("yta-queue-depth", "RUDRA · Queued topics per playlist", "line",
          [metric("max", QUEUED), per_day(), terms("app.playlist", "3", "group", 20)],
          'event.action : "state.playlist"', y_title="Queued"),
        v("yta-pending-uploads", "RUDRA · Pending uploads (latest)", "metric", [last_value(PENDING)],
          'event.action : "state.channel"'),
        v("yta-queued-total", "RUDRA · Queued topics (latest, per channel)", "table",
          # By name: Elasticsearch can't sort buckets by a last value (top_hits).
          [last_value(QUEUED), terms("app.channel", "2", "bucket", 20, order_by="_key")],
          'event.action : "state.channel"'),
        v("yta-uploads-per-day", "RUDRA · YouTube uploads per day", "histogram",
          [count(), per_day(), terms("app.channel", "3", "group", 10)],
          'event.action : "youtube.videos.insert" and event.outcome : "success"', y_title="Uploads"),
        v("yta-quota-hits", "RUDRA · Quota and upload-limit hits per day", "histogram",
          [count(), per_day(), terms("error.code")], 'error.code : ("quota_exceeded" or "upload_limit")'),
        # Uploads and overwrites
        v("yta-up-uploaded", "RUDRA · Videos uploaded", "metric", [count(label="Uploaded")], UPLOADED),
        v("yta-up-replaced", "RUDRA · Old videos replaced", "metric", [count(label="Replaced")], REPLACED,
          "--overwrite deleted the old video after its new one was uploaded"),
        v("yta-up-kept-old", "RUDRA · Old videos kept", "metric", [count(label="Kept")], KEPT_OLD,
          "--overwrite didn't upload the new video (it failed, or --no-upload), so the old one stays"),
        v("yta-up-delete-failed", "RUDRA · Failed old-video deletes", "metric", [count(label="Delete failed")],
          DELETE_FAILED, "The new video is up but the old one is too: delete it in YouTube Studio"),
        v("yta-up-per-playlist", "RUDRA · Uploads per day by playlist", "histogram",
          [count(), per_day(), terms("app.playlist", "3", "group", 10)], UPLOADED, y_title="Uploads"),
        v("yta-up-overwrite-outcomes", "RUDRA · Overwrite outcomes per day", "histogram",
          [count(), per_day(), filters({"Replaced": REPLACED, "Old video kept": KEPT_OLD,
                                        "Delete failed": DELETE_FAILED})],
          f"({REPLACED}) or ({KEPT_OLD}) or ({DELETE_FAILED})", y_title="Videos"),
        v("yta-up-upload-time", "RUDRA · Upload time per day (median, p95)", "line",
          [percentiles("event.duration"), per_day()], UPLOADED, y_title="Duration"),
        # Validation: the script length rule and the concept review (live), and the quality gates (BL-08)
        v("yta-val-script-attempts", "RUDRA · Drafts needed per new script", "histogram",
          [count(), terms(SCRIPT_ATTEMPTS, "2", "segment", 5, missing=False)], NEW_SCRIPTS,
          "1 = the first draft was long enough; more = it was asked again (validation.retries.script)"),
        v("yta-val-script-length", "RUDRA · New script length vs. the minimum (average per day)", "line",
          [metric("avg", SCRIPT_WORDS), per_day(), metric("avg", SCRIPT_TARGET, "3")], NEW_SCRIPTS,
          "Words written (1) and the minimum, duration x llm.script_words_per_minute (3)", y_title="Words"),
        v("yta-val-too-short", "RUDRA · Topics failed by validation per day", "histogram",
          [count(), per_day(), terms("app.playlist", "3", "group", 10)], VALIDATION_FAILURES,
          "A script still too short after its retries (error.code validation); the topic stays queued",
          y_title="Topics"),
        v("yta-val-review-outcomes", "RUDRA · Concept review outcomes", "pie",
          [count(), terms(REVIEW_OUTCOME, "2", "segment", 5)], SCRIPT_REVIEWS,
          "corrected (the corrected script was used), no_corrections, kept (its answer couldn't be used); "
          "(none): the review's LLM call failed"),
        v("yta-val-review-per-day", "RUDRA · Concept reviews per day by outcome", "histogram",
          [count(), per_day(), terms(REVIEW_OUTCOME, "3", "group", 5)], SCRIPT_REVIEWS, y_title="Reviews"),
        v("yta-val-review-corrections", "RUDRA · Concept corrections per day", "histogram",
          [metric("sum", REVIEW_CORRECTIONS), per_day()], SCRIPT_REVIEWS,
          "Corrections the review found, whether or not the corrected script was used", y_title="Corrections"),
        v("yta-val-review-time", "RUDRA · Concept review time per day (median, p95)", "line",
          [percentiles("event.duration"), per_day()], SCRIPT_REVIEWS, y_title="Duration"),
        v("yta-val-corrected-topics", "RUDRA · Topics with the most concept corrections", "table",
          [metric("sum", REVIEW_CORRECTIONS), terms("app.topic", "2", "bucket", 20, missing=False),
           terms("app.playlist", "3", "bucket", 5)], SCRIPT_REVIEWS),
        v("yta-val-gate-results", "RUDRA · Validation gate results", "histogram",
          [count(), terms(GATE, "2", "segment", 10, missing=False), terms(GATE_RESULT, "3", "group", 3)], GATES,
          "pass / warn / fail per gate, for the output each step made (cached steps aren't checked again)"),
        v("yta-val-gate-attempts", "RUDRA · Validation gate tries", "histogram",
          [count(), terms("app.attempt", "2", "segment", 5, missing=False), terms(GATE, "3", "group", 10)], GATES,
          "Try 2 and later: a gate failed and its step was made again (only once gates enforce, BL-08)"),
        v("yta-val-check-results", "RUDRA · Results by validation rule", "histogram",
          [count(), terms(CHECK_NAME, "2", "segment", 40, missing=False), terms(CHECK_RESULT, "3", "group", 3)],
          CHECKS, "Every rule that ran (validation.check): pass / warn / fail. The script gate's seven rules start "
                  "with script."),
        v("yta-val-check-outcomes", "RUDRA · Validation rules: pass, warn, fail", "pie",
          [count(), terms(CHECK_RESULT, "2", "segment", 3, missing=False)], CHECKS),
        v("yta-val-check-problems", "RUDRA · Validation rule warnings and failures per day", "histogram",
          [count(), per_day(), terms(CHECK_NAME, "3", "group", 15, missing=False)], CHECK_PROBLEMS,
          y_title="Rules"),
        v("yta-val-top-problems", "RUDRA · Most common validation problems", "table",
          [count(), terms(CHECK_NAME, "2", "bucket", 20, missing=False),
           terms(CHECK_RESULT, "3", "bucket", 2, missing=False), terms("app.playlist", "4", "bucket", 5)],
          CHECK_PROBLEMS),
        v("yta-val-rule-time", "RUDRA · Time per validation rule (median, p95)", "histogram",
          [percentiles("event.duration"), terms(CHECK_NAME, "2", "segment", 30, order_by=P95, missing=False)], CHECKS,
          "Each rule's own event.duration; the audio rules read and scan the whole voiceover", stacked=False,
          y_title="Duration"),
        v("yta-val-gate-time", "RUDRA · Time per validation gate (median, p95)", "histogram",
          [percentiles("event.duration"), terms(GATE, "2", "segment", 10, order_by=P95, missing=False)], GATES,
          "All of a gate's rules together", stacked=False, y_title="Duration"),
        v("yta-val-audio-ratio", "RUDRA · Voiceover length vs. script (average ratio per day)", "line",
          [metric("avg", AUDIO_RATIO), per_day()], rule("audio.duration_vs_script"),
          "Voiceover seconds / the script's expected seconds; validation.audio.ratio_min / ratio_max (0.75 / 1.35) "
          "are the limits", y_title="Ratio"),
        v("yta-val-silence", "RUDRA · Longest silence in a voiceover (max per day)", "line",
          [metric("max", LONGEST_SILENCE), per_day()], rule("audio.silence"),
          "Seconds; a warning above validation.audio.max_silence_seconds (3), a failure above "
          "fail_silence_seconds (8)", y_title="Seconds"),
        v("yta-val-coverage", "RUDRA · Script words in the voiceover's segments (minimum per day)", "line",
          [metric("min", SEGMENT_COVERAGE), per_day()], rule("audio.segments_cover_text"),
          "1.0 = every script word was spoken; below 0.95 fails (chunks dropped)", y_title="Coverage"),
        # In progress, models, and the API server
        v("yta-last-step", "RUDRA · Last step started, by topic", "table",
          [count(), last_value(STEP_NAME, "4"), terms("app.topic", "2", "bucket", 30, missing=False),
           terms("app.playlist", "3", "bucket", 5)], 'event.action : "step.start"',
          "Where each topic is now, or where its last run stopped (with no item.result after it)"),
        v("yta-sdxl-load", "RUDRA · SDXL model load time (real loads)", "line",
          [metric("max", "event.duration"), per_day()], f'event.action : "sdxl.load_model" and {SDXL_CACHED} : "false"',
          "Loads that read the model from disk; one already in memory (cached) isn't counted", y_title="Duration"),
        v("yta-service-events", "RUDRA · API server starts and Python warnings per day", "histogram",
          [count(), per_day(), terms("log.logger", "3", "group", 5, missing=False)],
          'event.action : "service.start" or log.logger : "py.warnings"',
          "ops.run.run_log: the API server started (api-events.jsonl). py.warnings: a library's Python warning",
          y_title="Events"),
    ]


def saved_searches() -> list[dict]:
    return [
        saved_search("yta-search-failed-videos", "RUDRA · Failed videos", f'{ITEM_RESULT} and app.item_status : "failed"',
                     ["app.channel", "app.playlist", "app.topic", "error.code", "error.message"]),
        saved_search("yta-search-errors", "RUDRA · Errors", FAILURE,
                     ["log.level", "event.action", "error.code", "error.message", "app.topic"]),
        saved_search("yta-search-runs", "RUDRA · Runs", 'event.action : ("run.start" or "run.finish")',
                     ["event.action", "event.outcome", "app.run_id", "message"]),
        saved_search("yta-search-uploads", "RUDRA · Uploads", 'event.action : "youtube.videos.insert"',
                     ["event.outcome", "app.channel", "app.topic", "app.upload.video_id", "event.duration"]),
        saved_search("yta-search-replaced", "RUDRA · Replaced videos (old → new)", REPLACED,
                     ["message", OLD_ID, NEW_ID, "app.channel"],
                     f"One row per old video --overwrite deleted: {OLD_ID} is the old video ID, {NEW_ID} the new one"),
        saved_search("yta-search-overwrite-problems", "RUDRA · Overwrite problems", OVERWRITE_PROBLEMS,
                     ["log.level", "event.action", "message"],
                     "Old videos kept because the new one wasn't uploaded, failed or postponed deletes, and files "
                     "kept because overwrite.delete doesn't list them"),
        saved_search("yta-search-video-journey", "RUDRA · One video's journey (edit the trace.id)",
                     'trace.id : "paste-a-tracking-id-here"',
                     ["event.action", "event.outcome", "app.run_id", "app.topic", "message"],
                     "Replace the trace.id with a tracking ID (trk-… or a POST /api/v1/videos UUID)"),
        saved_search("yta-search-script-reviews", "RUDRA · Script reviews and validation failures",
                     f"({SCRIPT_REVIEWS}) or ({VALIDATION_FAILURES})",
                     ["app.topic", "event.action", REVIEW_OUTCOME, "app.metadataKey3Value", "error.message"],
                     "Each concept review (outcome, corrections) and each topic failed by validation. The "
                     "corrections themselves are in the topic folder's script_review.json"),
        saved_search("yta-search-validation-rules", "RUDRA · Validation rule warnings and failures", CHECK_PROBLEMS,
                     ["app.topic", CHECK_GATE, CHECK_NAME, CHECK_RESULT, "message"],
                     "One row per rule that warned or failed, with its message (the measured value is in "
                     "app.metadataKey4Value). Remove the 'not ... pass' part of the query to see every rule"),
    ]


def dashboards() -> list[dict]:
    viz, search = "visualization", "search"
    return [
        dashboard("yta-dashboard-daily", "RUDRA · Daily operations", "Did today's videos go out, and did the run succeed?", [
            (viz, "yta-last-exit-code", 12, 8), (viz, "yta-pending-uploads", 12, 8), (viz, "yta-items-by-status", 24, 8),
            (viz, "yta-items-per-day", 24, 14), (viz, "yta-runs-per-day", 24, 14),
            (viz, "yta-run-duration", 24, 12), (viz, "yta-run-errors", 24, 12),
            (viz, "yta-items-by-playlist", 24, 15), (search, "yta-search-failed-videos", 24, 15),
        ]),
        dashboard("yta-dashboard-pipeline", "RUDRA · Pipeline performance", "Where the render time goes", [
            (viz, "yta-step-time", 24, 15), (viz, "yta-step-time-trend", 24, 15),
            (viz, "yta-slowest-topics", 24, 15), (viz, "yta-visual-source", 12, 15), (viz, "yta-cache-hits", 12, 15),
            (viz, "yta-last-step", 24, 15), (viz, "yta-val-gate-time", 24, 15),
        ]),
        dashboard("yta-dashboard-models", "RUDRA · LLM, TTS, and images", "Local model speed and reliability", [
            (viz, "yta-llm-latency", 24, 14), (viz, "yta-llm-tokens", 24, 14),
            (viz, "yta-llm-speed", 16, 12), (viz, "yta-llm-outcome", 16, 12), (viz, "yta-llm-reasoning", 16, 12),
            (viz, "yta-tts-rtf", 16, 12), (viz, "yta-tts-audio", 16, 12), (viz, "yta-tts-attempts", 16, 12),
            (viz, "yta-image-time", 24, 12), (viz, "yta-images-per-day", 24, 12),
            (viz, "yta-sdxl-load", 48, 12),
        ]),
        dashboard("yta-dashboard-errors", "RUDRA · External APIs and errors", "What failed, and how the APIs behave", [
            (viz, "yta-errors-per-day", 32, 14), (viz, "yta-retryable", 16, 14),
            (viz, "yta-top-errors", 24, 15), (viz, "yta-api-status", 24, 15),
            (viz, "yta-api-latency", 24, 14), (viz, "yta-quota-hits", 24, 14),
            (viz, "yta-service-events", 48, 12),
            (search, "yta-search-errors", 48, 15),
        ]),
        dashboard("yta-dashboard-backlog", "RUDRA · Backlog and uploads", "Queue depth, pending uploads, and quota", [
            (viz, "yta-pending-uploads", 16, 8), (viz, "yta-queued-total", 32, 8),
            (viz, "yta-queue-depth", 48, 14), (viz, "yta-uploads-per-day", 24, 14), (viz, "yta-quota-hits", 24, 14),
            (search, "yta-search-uploads", 48, 15),
        ], time_from="now-90d"),
        dashboard("yta-dashboard-uploads", "RUDRA · Uploads and overwrites",
                  "What went up to YouTube, and what --overwrite replaced or left in place", [
            (viz, "yta-up-uploaded", 12, 8), (viz, "yta-up-replaced", 12, 8), (viz, "yta-up-kept-old", 12, 8),
            (viz, "yta-up-delete-failed", 12, 8),
            (viz, "yta-up-per-playlist", 24, 14), (viz, "yta-up-overwrite-outcomes", 24, 14),
            (viz, "yta-up-upload-time", 24, 12), (viz, "yta-quota-hits", 24, 12),
            (search, "yta-search-replaced", 48, 15),
            (search, "yta-search-overwrite-problems", 48, 15),
            (search, "yta-search-uploads", 48, 15),
        ]),
        dashboard("yta-dashboard-validation", "RUDRA · Validation",
                  "Every validation rule's result, new scripts' length, and the concept review", [
            (viz, "yta-val-check-outcomes", 16, 12), (viz, "yta-val-script-attempts", 16, 12),
            (viz, "yta-val-too-short", 16, 12),
            (viz, "yta-val-check-results", 48, 15),
            (viz, "yta-val-check-problems", 24, 14), (viz, "yta-val-top-problems", 24, 14),
            (viz, "yta-val-gate-results", 24, 12), (viz, "yta-val-gate-attempts", 24, 12),
            (viz, "yta-val-rule-time", 24, 14), (viz, "yta-val-gate-time", 24, 14),
            (viz, "yta-val-audio-ratio", 16, 12), (viz, "yta-val-silence", 16, 12), (viz, "yta-val-coverage", 16, 12),
            (search, "yta-search-validation-rules", 48, 15),
            (viz, "yta-val-review-outcomes", 16, 12), (viz, "yta-val-review-per-day", 16, 12),
            (viz, "yta-val-review-corrections", 16, 12),
            (viz, "yta-val-script-length", 24, 14), (viz, "yta-val-review-time", 24, 14),
            (viz, "yta-val-corrected-topics", 48, 15),
            (search, "yta-search-script-reviews", 48, 15),
        ]),
    ]


def saved_objects() -> list[dict]:
    """Every object of the app, each one after the objects it references (the data view comes first)."""
    return [*visualizations(), *saved_searches(), *dashboards()]
