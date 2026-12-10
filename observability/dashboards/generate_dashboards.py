import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "resources"

OUTPUT.mkdir(parents=True, exist_ok=True)

DATASOURCE = {
    "type": "prometheus",
    "uid": "${datasource}",
}

HTTP_FILTER = (
    'namespace=~"$namespace",'
    'component=~"$component",'
    'route!~"/healthz|/readyz|/livez|/metrics"'
)

APP_FILTER = (
    'namespace=~"$namespace",'
    'component=~"$component"'
)

CONTAINER_FILTER = (
    'namespace=~"$namespace",'
    'container!="",'
    'container!="POD"'
)


def datasource_variable():
    return {
        "name": "datasource",
        "label": "Prometheus",
        "type": "datasource",
        "query": "prometheus",
        "refresh": 1,
        "hide": 0,
    }


def query_variable(name, label, query, all_value=None):
    variable = {
        "name": name,
        "label": label,
        "type": "query",
        "datasource": DATASOURCE,
        "definition": query,
        "query": query,
        "refresh": 1,
        "sort": 1,
        "multi": False,
        "includeAll": False,
    }

    if all_value is not None:
        variable.update(
            {
                "includeAll": True,
                "allValue": all_value,
                "current": {
                    "text": "All",
                    "value": "$__all",
                },
            }
        )

    return variable


def namespace_variable():
    return query_variable(
        "namespace",
        "Environment",
        'label_values(kube_pod_info{namespace=~"ticketsphere.*"}, namespace)',
    )


def component_variable():
    return query_variable(
        "component",
        "Service",
        (
            'label_values(up{namespace=~"$namespace",'
            'component=~"web|movie|train|bus"}, component)'
        ),
        "web|movie|train|bus",
    )


def create_dashboard(title, uid, variables):
    return {
        "uid": uid,
        "title": title,
        "description": "TicketSphere monitoring managed through GitOps",
        "tags": ["ticketsphere", "gitops", "v1"],
        "timezone": "browser",
        "schemaVersion": 39,
        "version": 1,
        "editable": False,
        "refresh": "30s",
        "time": {
            "from": "now-30m",
            "to": "now",
        },
        "timepicker": {
            "refresh_intervals": [
                "15s",
                "30s",
                "1m",
                "5m",
            ]
        },
        "templating": {
            "list": variables,
        },
        "panels": [],
    }


def add_row(dashboard, title, y):
    dashboard["panels"].append(
        {
            "id": len(dashboard["panels"]) + 1,
            "type": "row",
            "title": title,
            "collapsed": False,
            "panels": [],
            "gridPos": {
                "x": 0,
                "y": y,
                "w": 24,
                "h": 1,
            },
        }
    )


def add_panel(
    dashboard,
    title,
    queries,
    x,
    y,
    width=12,
    height=8,
    unit="short",
    panel_type="timeseries",
    description="",
    thresholds=None,
):
    targets = []

    for index, (expression, legend) in enumerate(queries):
        targets.append(
            {
                "refId": chr(65 + index),
                "datasource": DATASOURCE,
                "expr": expression,
                "legendFormat": legend,
                "instant": panel_type == "stat",
                "range": panel_type != "stat",
                "editorMode": "code",
            }
        )

    defaults = {
        "unit": unit,
        "decimals": 2,
        "color": {
            "mode": "palette-classic",
        },
    }

    if thresholds:
        defaults["thresholds"] = {
            "mode": "absolute",
            "steps": thresholds,
        }

        defaults["color"] = {
            "mode": "thresholds",
        }

    if panel_type == "stat":
        options = {
            "reduceOptions": {
                "values": False,
                "calcs": ["lastNotNull"],
                "fields": "",
            },
            "orientation": "auto",
            "textMode": "auto",
            "colorMode": "value",
            "graphMode": "none",
            "justifyMode": "auto",
        }
    else:
        options = {
            "legend": {
                "displayMode": "table",
                "placement": "bottom",
                "showLegend": True,
                "calcs": [
                    "lastNotNull",
                    "max",
                ],
            },
            "tooltip": {
                "mode": "multi",
                "sort": "desc",
            },
        }

    dashboard["panels"].append(
        {
            "id": len(dashboard["panels"]) + 1,
            "type": panel_type,
            "title": title,
            "description": description,
            "datasource": DATASOURCE,
            "gridPos": {
                "x": x,
                "y": y,
                "w": width,
                "h": height,
            },
            "targets": targets,
            "fieldConfig": {
                "defaults": defaults,
                "overrides": [],
            },
            "options": options,
        }
    )


def latency_query(percentile, grouped=True):
    grouping = "le, component" if grouped else "le"

    return (
        f"histogram_quantile({percentile}, "
        f"sum by ({grouping}) ("
        "rate(ticketsphere_http_request_duration_seconds_bucket"
        f"{{{HTTP_FILTER}}}[5m])))"
    )


def save_dashboard(dashboard, name):
    dashboard_json = json.dumps(
        dashboard,
        indent=2,
        ensure_ascii=False,
    )

    indented_json = "\n".join(
        f"    {line}" for line in dashboard_json.splitlines()
    )

    manifest = (
        "apiVersion: v1\n"
        "kind: ConfigMap\n"
        "metadata:\n"
        f"  name: {name}\n"
        "  namespace: monitoring\n"
        "  labels:\n"
        '    grafana_dashboard: "1"\n'
        "    app.kubernetes.io/part-of: ticketsphere\n"
        "data:\n"
        f"  {name}.json: |\n"
        f"{indented_json}\n"
    )

    target = OUTPUT / f"{name}.yaml"
    target.write_text(manifest, encoding="utf-8")

    print(f"Generated {target}")
    print(f"Panels including rows: {len(dashboard['panels'])}")


ERROR_THRESHOLDS = [
    {"color": "green", "value": None},
    {"color": "yellow", "value": 1},
    {"color": "red", "value": 5},
]

LATENCY_THRESHOLDS = [
    {"color": "green", "value": None},
    {"color": "yellow", "value": 0.5},
    {"color": "red", "value": 1},
]

RESTART_THRESHOLDS = [
    {"color": "green", "value": None},
    {"color": "yellow", "value": 1},
    {"color": "red", "value": 5},
]


def application_dashboard():
    dashboard = create_dashboard(
        "TicketSphere V1 - Application Overview",
        "ticketsphere-v1-application",
        [
            datasource_variable(),
            namespace_variable(),
            component_variable(),
        ],
    )

    add_row(dashboard, "Application health", 0)

    add_panel(
        dashboard,
        "Healthy scrape targets",
        [
            (
                f"sum(up{{{APP_FILTER}}})",
                "Healthy",
            )
        ],
        0,
        1,
        width=6,
        height=5,
        panel_type="stat",
        description="Number of application targets successfully scraped.",
    )

    request_rate = (
        f"sum(rate(ticketsphere_http_requests_total"
        f"{{{HTTP_FILTER}}}[5m]))"
    )

    add_panel(
        dashboard,
        "Requests per second",
        [(request_rate, "RPS")],
        6,
        1,
        width=6,
        height=5,
        unit="reqps",
        panel_type="stat",
    )

    error_rate = (
        "100 * (sum(rate(ticketsphere_http_requests_total"
        f'{{{HTTP_FILTER},status=~"5.."}}[5m])) '
        f"or vector(0)) / ({request_rate} > 0)"
    )

    add_panel(
        dashboard,
        "HTTP 5xx error rate",
        [(error_rate, "Errors")],
        12,
        1,
        width=6,
        height=5,
        unit="percent",
        panel_type="stat",
        thresholds=ERROR_THRESHOLDS,
    )

    add_panel(
        dashboard,
        "P95 latency",
        [(latency_query(0.95, False), "P95")],
        18,
        1,
        width=6,
        height=5,
        unit="s",
        panel_type="stat",
        thresholds=LATENCY_THRESHOLDS,
    )

    add_row(dashboard, "Traffic and response codes", 6)

    add_panel(
        dashboard,
        "Traffic by service",
        [
            (
                "sum by (component) ("
                "rate(ticketsphere_http_requests_total"
                f"{{{HTTP_FILTER}}}[5m]))",
                "{{component}}",
            )
        ],
        0,
        7,
        unit="reqps",
    )

    add_panel(
        dashboard,
        "HTTP responses in last 5 minutes",
        [
            (
                "sum by (component, status) ("
                "increase(ticketsphere_http_requests_total"
                f"{{{HTTP_FILTER}}}[5m]))",
                "{{component}} - {{status}}",
            )
        ],
        12,
        7,
    )

    add_row(dashboard, "Request latency", 15)

    add_panel(
        dashboard,
        "P50 vs P95 vs P99 latency",
        [
            (latency_query(0.50), "P50 - {{component}}"),
            (latency_query(0.95), "P95 - {{component}}"),
            (latency_query(0.99), "P99 - {{component}}"),
        ],
        0,
        16,
        width=24,
        height=9,
        unit="s",
        description="Estimated request latency percentiles over five minutes.",
    )

    add_row(dashboard, "PostgreSQL connection pools", 25)

    add_panel(
        dashboard,
        "Current database pool size",
        [
            (
                f"ticketsphere_db_pool_size{{{APP_FILTER}}}",
                "{{component}} - {{pod}}",
            )
        ],
        0,
        26,
    )

    add_panel(
        dashboard,
        "Available database connections",
        [
            (
                f"ticketsphere_db_pool_available{{{APP_FILTER}}}",
                "{{component}} - {{pod}}",
            )
        ],
        12,
        26,
    )

    add_panel(
        dashboard,
        "Requests waiting for a connection",
        [
            (
                f"ticketsphere_db_pool_requests_waiting{{{APP_FILTER}}}",
                "{{component}} - {{pod}}",
            )
        ],
        0,
        34,
    )

    add_panel(
        dashboard,
        "Queued database requests in last 5 minutes",
        [
            (
                "sum by (component) ("
                "increase(ticketsphere_db_pool_requests_queued_total"
                f"{{{APP_FILTER}}}[5m]))",
                "{{component}}",
            )
        ],
        12,
        34,
    )

    add_panel(
        dashboard,
        "Total database pool wait time in last 5 minutes",
        [
            (
                "sum by (component) ("
                "increase(ticketsphere_db_pool_wait_seconds_total"
                f"{{{APP_FILTER}}}[5m]))",
                "{{component}}",
            )
        ],
        0,
        42,
        width=24,
        unit="s",
    )

    save_dashboard(
        dashboard,
        "ticketsphere-application-dashboard",
    )


def infrastructure_dashboard():
    dashboard = create_dashboard(
        "TicketSphere V1 - Kubernetes Infrastructure",
        "ticketsphere-v1-infrastructure",
        [
            datasource_variable(),
            namespace_variable(),
        ],
    )

    add_row(dashboard, "Kubernetes workload health", 0)

    add_panel(
        dashboard,
        "Running pods",
        [
            (
                'sum(kube_pod_status_phase{'
                'namespace=~"$namespace",phase="Running"})',
                "Running",
            )
        ],
        0,
        1,
        width=8,
        height=5,
        panel_type="stat",
    )

    add_panel(
        dashboard,
        "Container restarts - 15 minutes",
        [
            (
                "sum(increase(kube_pod_container_status_restarts_total"
                '{namespace=~"$namespace"}[15m]))',
                "Restarts",
            )
        ],
        8,
        1,
        width=8,
        height=5,
        panel_type="stat",
        thresholds=RESTART_THRESHOLDS,
    )

    add_panel(
        dashboard,
        "Ready pods",
        [
            (
                'sum(kube_pod_status_ready{'
                'namespace=~"$namespace",condition="true"})',
                "Ready",
            )
        ],
        16,
        1,
        width=8,
        height=5,
        panel_type="stat",
    )

    add_row(dashboard, "Pod resource consumption", 6)

    cpu_usage = (
        "sum by (pod) (rate(container_cpu_usage_seconds_total"
        f"{{{CONTAINER_FILTER}}}[5m]))"
    )

    memory_usage = (
        "sum by (pod) (container_memory_working_set_bytes"
        f"{{{CONTAINER_FILTER}}})"
    )

    add_panel(
        dashboard,
        "CPU usage by pod",
        [
            (
                f"1000 * {cpu_usage}",
                "{{pod}}",
            )
        ],
        0,
        7,
        unit="suffix:mCPU",
    )

    add_panel(
        dashboard,
        "Memory usage by pod",
        [(memory_usage, "{{pod}}")],
        12,
        7,
        unit="bytes",
    )

    cpu_requests = (
        "sum by (pod) ("
        "kube_pod_container_resource_requests"
        '{namespace=~"$namespace",resource="cpu"})'
    )

    memory_limits = (
        "sum by (pod) ("
        "kube_pod_container_resource_limits"
        '{namespace=~"$namespace",resource="memory"})'
    )

    add_panel(
        dashboard,
        "CPU usage as percentage of requests",
        [
            (
                f"100 * {cpu_usage} / ({cpu_requests} > 0)",
                "{{pod}}",
            )
        ],
        0,
        15,
        unit="percent",
    )

    add_panel(
        dashboard,
        "Memory usage as percentage of limits",
        [
            (
                f"100 * {memory_usage} / ({memory_limits} > 0)",
                "{{pod}}",
            )
        ],
        12,
        15,
        unit="percent",
    )

    add_panel(
        dashboard,
        "CPU throttled periods",
        [
            (
                "100 * sum by (pod) ("
                "rate(container_cpu_cfs_throttled_periods_total"
                f"{{{CONTAINER_FILTER}}}[5m])) / "
                "(sum by (pod) ("
                "rate(container_cpu_cfs_periods_total"
                f"{{{CONTAINER_FILTER}}}[5m])) > 0)",
                "{{pod}}",
            )
        ],
        0,
        23,
        width=24,
        unit="percent",
    )

    add_row(dashboard, "Availability and recovery", 31)

    add_panel(
        dashboard,
        "Desired vs available replicas",
        [
            (
                'kube_deployment_spec_replicas{namespace=~"$namespace"}',
                "Desired - {{deployment}}",
            ),
            (
                "kube_deployment_status_replicas_available"
                '{namespace=~"$namespace"}',
                "Available - {{deployment}}",
            ),
        ],
        0,
        32,
        width=24,
    )

    add_panel(
        dashboard,
        "Pod readiness",
        [
            (
                "kube_pod_status_ready"
                '{namespace=~"$namespace",condition="true"}',
                "{{pod}}",
            )
        ],
        0,
        40,
    )

    add_panel(
        dashboard,
        "Container restarts by pod - 15 minutes",
        [
            (
                "sum by (pod) ("
                "increase(kube_pod_container_status_restarts_total"
                '{namespace=~"$namespace"}[15m]))',
                "{{pod}}",
            )
        ],
        12,
        40,
    )

    add_panel(
        dashboard,
        "Containers with last termination reason OOMKilled",
        [
            (
                "max by (pod, container) ("
                "kube_pod_container_status_last_terminated_reason"
                '{namespace=~"$namespace",reason="OOMKilled"} == 1)',
                "{{pod}} - {{container}}",
            )
        ],
        0,
        48,
        width=24,
    )

    add_row(dashboard, "EKS worker node capacity", 56)

    add_panel(
        dashboard,
        "Node CPU utilization",
        [
            (
                "100 * (1 - avg by (instance) ("
                'rate(node_cpu_seconds_total{mode="idle"}[5m])))',
                "{{instance}}",
            )
        ],
        0,
        57,
        unit="percent",
    )

    add_panel(
        dashboard,
        "Node memory utilization",
        [
            (
                "100 * (1 - "
                "node_memory_MemAvailable_bytes / "
                "node_memory_MemTotal_bytes)",
                "{{instance}}",
            )
        ],
        12,
        57,
        unit="percent",
    )

    save_dashboard(
        dashboard,
        "ticketsphere-infrastructure-dashboard",
    )


if __name__ == "__main__":
    application_dashboard()
    infrastructure_dashboard()