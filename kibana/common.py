"""Shared building blocks for the Kibana saved objects: aggregations, chart params, and the visualization,
saved search, dashboard and data view objects. Each app's module in kibana/apps/ uses these through an App,
which limits every query to that app's service.name.

The objects are written in Kibana 7.17's saved-object format (aggregation-based visualizations) with their
migration versions, so Kibana 8.x upgrades them on import. IDs are fixed, so importing again with "overwrite"
updates them instead of making copies.
"""
from __future__ import annotations

import json

DATA_VIEW_ID = "apps-events"
DATA_VIEW_NAME = "All apps events"
# The shared data stream, and RUDRA's stream from before Metrics-Nest, so its older events stay searchable
# until they age out (90 days).
DATA_VIEW_TITLE = "logs-apps-*,logs-youtube_automation-*"
INDEX_REF = "kibanaSavedObjectMeta.searchSourceJSON.index"
VERSIONS = {"index-pattern": "7.11.0", "visualization": "7.17.0", "search": "7.9.3", "dashboard": "7.17.0"}
CORE_VERSION = "7.17.0"

# Aggregations

def count(id_="1", label=""):
    return {"id": id_, "enabled": True, "type": "count", "params": {"customLabel": label} if label else {},
            "schema": "metric"}


def filters(named_queries: dict[str, str], id_="3", schema="group"):
    """One bucket per KQL query, labelled with its key: readable names where a terms bucket would show raw
    event.action values."""
    return {"id": id_, "enabled": True, "type": "filters", "schema": schema, "params": {"filters": [
        {"input": {"query": query, "language": "kuery"}, "label": label} for label, query in named_queries.items()]}}


def metric(kind, field, id_="1", **params):
    return {"id": id_, "enabled": True, "type": kind, "params": {"field": field, **params}, "schema": "metric"}


# A terms bucket under a percentiles metric sorts by one percentile: Elasticsearch refuses the metric's bare id
# ("a metric name must be specified"). Kibana names each percentile <metric id>.<percent>.
P95 = "1.95"


def percentiles(field, id_="1", percents=(50, 95)):
    return metric("percentiles", field, id_, percents=list(percents))


def last_value(field, id_="1"):
    return {"id": id_, "enabled": True, "type": "top_hits", "schema": "metric",
            "params": {"field": field, "aggregate": "concat", "size": 1, "sortField": "@timestamp", "sortOrder": "desc"}}


def per_day(id_="2", schema="segment"):
    return {"id": id_, "enabled": True, "type": "date_histogram", "schema": schema,
            "params": {"field": "@timestamp", "interval": "d", "min_doc_count": 1, "extended_bounds": {},
                       "useNormalizedEsInterval": True, "drop_partials": False}}


def terms(field, id_="3", schema="group", size=10, order_by="1", missing=True):
    return {"id": id_, "enabled": True, "type": "terms", "schema": schema,
            "params": {"field": field, "size": size, "order": "desc", "orderBy": order_by,
                       "otherBucket": False, "missingBucket": missing, "missingBucketLabel": "(none)"}}


# Visualization params

def xy_params(chart: str, stacked: bool = True, y_title: str = "Count", metric_ids=("1",)):
    mode = "stacked" if stacked else "normal"
    return {
        "type": chart, "grid": {"categoryLines": False}, "addTooltip": True, "addLegend": True,
        "legendPosition": "right", "times": [], "addTimeMarker": False, "thresholdLine": {
            "show": False, "value": 10, "width": 1, "style": "full", "color": "#E7664C"},
        "labels": {"show": False}, "detailedTooltip": True, "palette": {"type": "palette", "name": "default"},
        "isVislibVis": True, "fittingFunction": "linear", "radiusRatio": 9,
        "categoryAxes": [{"id": "CategoryAxis-1", "type": "category", "position": "bottom", "show": True,
                          "style": {}, "scale": {"type": "linear"}, "labels": {"show": True, "filter": True,
                                                                              "truncate": 100}, "title": {}}],
        "valueAxes": [{"id": "ValueAxis-1", "name": "LeftAxis-1", "type": "value", "position": "left", "show": True,
                       "style": {}, "scale": {"type": "linear", "mode": "normal"},
                       "labels": {"show": True, "rotate": 0, "filter": False, "truncate": 100},
                       "title": {"text": y_title}}],
        # One series per metric aggregation, or Kibana draws only the first.
        "seriesParams": [{"show": True, "type": chart, "mode": mode, "data": {"label": y_title, "id": metric_id},
                          "valueAxis": "ValueAxis-1", "drawLinesBetweenPoints": True, "lineWidth": 2,
                          "interpolate": "linear", "showCircles": True, "circlesRadius": 3}
                         for metric_id in metric_ids],
    }


def table_params():
    return {"perPage": 10, "showPartialRows": False, "showMetricsAtAllLevels": False, "showTotal": False,
            "totalFunc": "sum", "percentageCol": "", "autoFitRowToContent": False, "row": True}


def pie_params():
    return {"type": "pie", "addTooltip": True, "addLegend": True, "legendPosition": "right", "isDonut": True,
            "distinctColors": True, "palette": {"type": "palette", "name": "default"},
            "labels": {"show": False, "values": True, "last_level": True, "truncate": 100}}


def metric_params():
    return {"addTooltip": True, "addLegend": False, "type": "metric", "metric": {
        "percentageMode": False, "useRanges": False, "colorSchema": "Green to Red", "metricColorMode": "None",
        "colorsRange": [{"from": 0, "to": 10000}], "labels": {"show": True}, "invertColors": False,
        "style": {"bgFill": "#000", "bgColor": False, "labelColor": False, "subText": "", "fontSize": 60}}}


# Saved objects

def search_source(query: str, extra: dict | None = None) -> str:
    return json.dumps({"query": {"query": query, "language": "kuery"}, "filter": [], "indexRefName": INDEX_REF,
                       **(extra or {})})


def index_ref() -> list[dict]:
    return [{"name": INDEX_REF, "type": "index-pattern", "id": DATA_VIEW_ID}]


def visualization(id_: str, title: str, vis_type: str, aggs: list[dict], query: str, description: str = "",
                  stacked: bool = True, y_title: str = "Count") -> dict:
    metric_ids = tuple(a["id"] for a in aggs if a["schema"] == "metric")
    params = {"histogram": lambda: xy_params("histogram", stacked, y_title, metric_ids),
              "line": lambda: xy_params("line", False, y_title, metric_ids), "table": table_params, "pie": pie_params,
              "metric": metric_params}[vis_type]()
    return {
        "id": id_, "type": "visualization", "coreMigrationVersion": CORE_VERSION,
        "migrationVersion": {"visualization": VERSIONS["visualization"]},
        "attributes": {
            "title": title, "description": description, "version": 1, "uiStateJSON": "{}",
            "visState": json.dumps({"title": title, "type": vis_type, "aggs": aggs, "params": params}),
            "kibanaSavedObjectMeta": {"searchSourceJSON": search_source(query)},
        },
        "references": index_ref(),
    }


def saved_search(id_: str, title: str, query: str, columns: list[str], description: str = "") -> dict:
    return {
        "id": id_, "type": "search", "coreMigrationVersion": CORE_VERSION,
        "migrationVersion": {"search": VERSIONS["search"]},
        "attributes": {
            "title": title, "description": description, "hits": 0, "version": 1, "columns": columns,
            "sort": [["@timestamp", "desc"]],
            "kibanaSavedObjectMeta": {"searchSourceJSON": search_source(query, {"highlightAll": True})},
        },
        "references": index_ref(),
    }


def dashboard(id_: str, title: str, description: str, panels: list[tuple[str, str, int, int]],
              time_from: str = "now-30d") -> dict:
    """`panels`: (object type, object id, width out of 48, height), laid out left to right, top to bottom."""
    layout, references, x, y, row = [], [], 0, 0, 0
    for i, (kind, ref_id, w, h) in enumerate(panels):
        if x + w > 48:
            x, y, row = 0, y + row, 0
        index = str(i + 1)
        layout.append({"version": CORE_VERSION, "type": kind, "gridData": {"x": x, "y": y, "w": w, "h": h, "i": index},
                       "panelIndex": index, "embeddableConfig": {"enhancements": {}}, "panelRefName": f"panel_{i}"})
        references.append({"name": f"panel_{i}", "type": kind, "id": ref_id})
        x, row = x + w, max(row, h)
    return {
        "id": id_, "type": "dashboard", "coreMigrationVersion": CORE_VERSION,
        "migrationVersion": {"dashboard": VERSIONS["dashboard"]},
        "attributes": {
            "title": title, "description": description, "hits": 0, "version": 1, "timeRestore": True,
            "timeFrom": time_from, "timeTo": "now", "refreshInterval": {"pause": True, "value": 0},
            "optionsJSON": json.dumps({"useMargins": True, "syncColors": False, "hidePanelTitles": False}),
            "panelsJSON": json.dumps(layout),
            "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps(
                {"query": {"query": "", "language": "kuery"}, "filter": []})},
        },
        "references": references,
    }


def data_view() -> dict:
    return {
        "id": DATA_VIEW_ID, "type": "index-pattern", "coreMigrationVersion": CORE_VERSION,
        "migrationVersion": {"index-pattern": VERSIONS["index-pattern"]},
        "attributes": {
            "title": DATA_VIEW_TITLE, "name": DATA_VIEW_NAME, "timeFieldName": "@timestamp", "fields": "[]",
            "fieldFormatMap": json.dumps({"event.duration": {"id": "duration", "params": {
                "inputFormat": "nanoseconds", "outputFormat": "asMilliseconds", "outputPrecision": 0}}}),
        },
        "references": [],
    }


class App:
    """One app's objects. Every visualization and saved search it makes only sees events whose service.name is
    the app's, so apps sharing the data stream never show up in each other's panels."""

    def __init__(self, service: str, label: str):
        self.service = service
        self.label = label

    def scope(self, query: str) -> str:
        base = f'service.name : "{self.service}"'
        return f"{base} and ({query})" if query else base

    def visualization(self, id_: str, title: str, vis_type: str, aggs: list[dict], query: str,
                      description: str = "", stacked: bool = True, y_title: str = "Count") -> dict:
        return visualization(id_, title, vis_type, aggs, self.scope(query), description, stacked, y_title)

    def saved_search(self, id_: str, title: str, query: str, columns: list[str], description: str = "") -> dict:
        return saved_search(id_, title, self.scope(query), columns, description)
