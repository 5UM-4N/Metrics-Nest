"""Phonetic Validator (service.name phonetic-validator): 2 dashboards.

Phonetic Validator fills RUDRA's fields its own way: app.channel is the input file, app.playlist the section,
app.topic the word, trace.id one word across runs. Metadata slots are documented in its
docs/operations/monitoring.md (Events).
"""
from __future__ import annotations

from kibana.common import P95, App, count, dashboard, metric, per_day, percentiles, terms

APP = App("phonetic-validator", "Phonetic Validator")
NDJSON = "phonetic-validator.ndjson"
LOG_FOLDER = "Phonetic-Validator"   # its logs: <App Logs root>/Phonetic-Validator/Logs

# item.result, one per word: status, confidence, respelling, iast, sources, candidates, picked_by, changed.
WORD_STATUS = "app.metadataKey1Value"
CONFIDENCE = "app.metadataKey2Value"
RESPELLING = "app.metadataKey3Value"
IAST = "app.metadataKey4Value"
SOURCES = "app.metadataKey5Value"
CANDIDATES = "app.metadataKey6Value.num"
PICKED_BY = "app.metadataKey7Value"
CHANGED = "app.metadataKey8Value"
# batch.validate, one per pass over a file: total, manual, confirmed, generated, skipped, pending, review,
# llm_source, llm_picked. run.finish has the same counts, then errors and exit_code, but a validate run's
# exit_code is an 11th key, past the 10 slots, so the run panels read event.outcome instead.
BATCH_TOTAL = "app.metadataKey1Value.num"
BATCH_GENERATED = "app.metadataKey4Value.num"
BATCH_REVIEW = "app.metadataKey7Value.num"
BATCH_LLM_SOURCE = "app.metadataKey8Value.num"
BATCH_LLM_PICKED = "app.metadataKey9Value.num"

RUN_FINISH = 'event.action : "run.finish"'
WORDS = 'event.action : "item.result"'
BATCHES = 'event.action : "batch.validate"'
LOW_CONFIDENCE = f'{WORDS} and {CONFIDENCE} : "low"'
LLM = 'event.dataset : "llm"'
FAILURE = 'event.outcome : "failure"'


def visualizations() -> list[dict]:
    v = APP.visualization
    return [
        # Runs and words
        v("pv-runs-per-day", "Phonetic Validator · Runs per day by outcome", "histogram",
          [count(), per_day(), terms("event.outcome")], RUN_FINISH, "success: exit 0; failure: an error or a crash"),
        v("pv-run-duration", "Phonetic Validator · Longest run per day", "line",
          [metric("max", "event.duration"), per_day()], RUN_FINISH, y_title="Duration"),
        v("pv-batch-words", "Phonetic Validator · Words per day: checked, generated, for review", "histogram",
          [metric("sum", BATCH_TOTAL), metric("sum", BATCH_GENERATED, "3"), metric("sum", BATCH_REVIEW, "4"),
           per_day()], BATCHES, "From each pass's batch.validate counts", stacked=False, y_title="Words"),
        v("pv-batch-llm", "Phonetic Validator · LLM answers and picks per day", "histogram",
          [metric("sum", BATCH_LLM_SOURCE), metric("sum", BATCH_LLM_PICKED, "3"), per_day()], BATCHES,
          "LLM-source answers (1) and words where the LLM picked between candidates (3)", stacked=False,
          y_title="Words"),
        v("pv-words-by-status", "Phonetic Validator · Words by status", "pie",
          [count(), terms(WORD_STATUS, "2", "segment", missing=False)], WORDS,
          "manual, confirmed, generated, skipped, pending"),
        v("pv-words-by-confidence", "Phonetic Validator · Words by confidence", "pie",
          [count(), terms(CONFIDENCE, "2", "segment", missing=False)], WORDS),
        v("pv-words-picked-by", "Phonetic Validator · Who picked the respelling", "pie",
          [count(), terms(PICKED_BY, "2", "segment", missing=False)], WORDS),
        v("pv-words-changed", "Phonetic Validator · Respellings changed per day", "histogram",
          [count(), per_day(), terms("app.playlist", "3", "group", 10)], f'{WORDS} and {CHANGED} : "true"',
          "Words whose respelling differs from the input file's", y_title="Words"),
        v("pv-low-confidence", "Phonetic Validator · Low-confidence words by section", "table",
          [count(), terms("app.channel", "2", "bucket", 10), terms("app.playlist", "3", "bucket", 30)],
          LOW_CONFIDENCE),
        v("pv-candidates", "Phonetic Validator · Candidates per word (average per day)", "line",
          [metric("avg", CANDIDATES), per_day()], WORDS, y_title="Candidates"),
        # LLM, dictionaries, and errors
        v("pv-llm-latency", "Phonetic Validator · LLM latency by purpose (median, p95)", "histogram",
          [percentiles("event.duration"), terms("app.llm.purpose", "2", "segment", order_by=P95)], LLM,
          "iast_source: the LLM as a source; iast_pick: the LLM choosing between candidates", stacked=False,
          y_title="Duration"),
        v("pv-llm-per-day", "Phonetic Validator · LLM calls per day by outcome", "histogram",
          [count(), per_day(), terms("event.outcome")], LLM, y_title="Calls"),
        v("pv-llm-model", "Phonetic Validator · LLM latency by model (median, p95)", "histogram",
          [percentiles("event.duration"), terms("app.llm.model", "2", "segment", 5, order_by=P95)], LLM,
          stacked=False, y_title="Duration"),
        v("pv-dictionary-build", "Phonetic Validator · Dictionary build time", "table",
          [metric("max", "event.duration"), terms("app.provider", "2", "bucket", 10)],
          'event.action : "dictionary.build"', "--build-dicts, per dictionary"),
        v("pv-errors-per-day", "Phonetic Validator · Failures per day by error code", "histogram",
          [count(), per_day(), terms("error.code")], FAILURE),
        v("pv-top-errors", "Phonetic Validator · Top failures", "table",
          [count(), terms("event.action", "2", "bucket", 20), terms("error.code", "3", "bucket", 10)], FAILURE),
    ]


def saved_searches() -> list[dict]:
    s = APP.saved_search
    return [
        s("pv-search-low-confidence", "Phonetic Validator · Low-confidence words", LOW_CONFIDENCE,
          ["app.topic", "app.playlist", RESPELLING, IAST, SOURCES, PICKED_BY]),
        s("pv-search-runs", "Phonetic Validator · Runs", 'event.action : ("run.start" or "run.finish")',
          ["event.action", "event.outcome", "app.run_id", "message"]),
        s("pv-search-errors", "Phonetic Validator · Errors", FAILURE,
          ["log.level", "event.action", "error.code", "error.message", "app.topic"]),
        s("pv-search-word-journey", "Phonetic Validator · One word's history (edit the trace.id)",
          'trace.id : "paste-a-tracking-id-here"',
          ["app.run_id", "event.action", CONFIDENCE, RESPELLING, "message"],
          "Replace the trace.id with a word's tracking ID (trk-…): the same word keeps it on every run"),
    ]


def dashboards() -> list[dict]:
    viz, search = "visualization", "search"
    return [
        dashboard("pv-dashboard-words", "Phonetic Validator · Runs and words",
                  "Did the runs succeed, and how confident are the respellings?", [
            (viz, "pv-runs-per-day", 24, 12), (viz, "pv-run-duration", 24, 12),
            (viz, "pv-batch-words", 24, 14), (viz, "pv-batch-llm", 24, 14),
            (viz, "pv-words-by-status", 16, 12), (viz, "pv-words-by-confidence", 16, 12),
            (viz, "pv-words-picked-by", 16, 12),
            (viz, "pv-words-changed", 24, 14), (viz, "pv-candidates", 24, 14),
            (viz, "pv-low-confidence", 48, 15),
            (search, "pv-search-low-confidence", 48, 15),
        ]),
        dashboard("pv-dashboard-llm", "Phonetic Validator · LLM, dictionaries, and errors",
                  "LLM speed and reliability, dictionary builds, and what failed", [
            (viz, "pv-llm-latency", 24, 14), (viz, "pv-llm-model", 24, 14),
            (viz, "pv-llm-per-day", 24, 14), (viz, "pv-dictionary-build", 24, 14),
            (viz, "pv-errors-per-day", 24, 14), (viz, "pv-top-errors", 24, 14),
            (search, "pv-search-errors", 48, 15),
        ]),
    ]


def saved_objects() -> list[dict]:
    """Every object of the app, each one after the objects it references (the data view comes first)."""
    return [*visualizations(), *saved_searches(), *dashboards()]
