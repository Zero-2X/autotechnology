"""Compare observations with the same account, source and reporting scope."""

from collections import Counter, defaultdict
from datetime import date
from statistics import median

from .performance import COUNTS, PERCENTAGES, TARGET_FIELDS


def metric_report_scope(row, metric):
    report = row.get('report_window')
    evidence = row.get('import_evidence')
    if not isinstance(report, dict) or not isinstance(evidence, dict):
        return None
    columns = evidence.get('columns')
    column = columns.get(metric) if isinstance(columns, dict) else None
    if not isinstance(column, str) or not column:
        return None
    source, kind = row.get('source'), report.get('kind')
    if source == 'operator_douyin_xlsx' and report == {'kind': 'platform_export_snapshot'}:
        return source, kind, '', '', column
    if source != 'operator_csv_import':
        return None
    if report == {'kind': 'lifetime'}:
        return source, kind, '', '', column
    if kind == 'date_range' and set(report) == {'kind', 'start', 'end'}:
        try:
            start, end = (date.fromisoformat(report[key]) for key in ('start', 'end'))
        except (ValueError, TypeError):
            return None
        if start <= end:
            return source, kind, start.isoformat(), end.isoformat(), column
    return None


def compare_columns(catalog, targets, observations, *, metric):
    if metric not in COUNTS + PERCENTAGES:
        raise ValueError('请选择受支持的效果指标')

    columns = {column['id']: column for column in catalog['columns']}
    membership = defaultdict(set)
    for series in catalog['series']:
        if series['column_id'] in columns:
            for slot in series['episodes']:
                membership[slot['draft_id']].add(series['column_id'])

    eligible, verified_by_column = {}, Counter()
    unassigned = ambiguous = 0
    for target in targets:
        assigned = membership.get(target['content_id'], ())
        if not assigned:
            unassigned += 1
        elif len(assigned) > 1:
            ambiguous += 1
        else:
            column_id, = assigned
            key = tuple(target[field] for field in TARGET_FIELDS)
            eligible[key] = column_id
            verified_by_column[column_id] += 1

    verified = {tuple(target[field] for field in TARGET_FIELDS) for target in targets}
    latest = defaultdict(dict)
    unmatched, missing_scope = 0, set()
    for row in observations:
        key = tuple(row.get(field) for field in TARGET_FIELDS)
        if key not in verified:
            unmatched += 1
        elif key in eligible:
            cohort = metric_report_scope(row, metric)
            if cohort is None:
                missing_scope.add(key)
            else:
                # The store returns newest observations first. A newer blank
                # stays unknown even if an older capture had a value.
                latest[cohort].setdefault(key, row)

    comparisons = []
    for (source, kind, start, end, native_column), records in sorted(latest.items()):
        by_column = defaultdict(list)
        for key, row in records.items():
            by_column[eligible[key]].append(row.get('metrics', {}).get(metric))
        rows = {}
        for column_id, samples in by_column.items():
            maximum = 100 if metric in PERCENTAGES else 1_000_000_000_000
            values = [value for value in samples if type(value) in (int, float) and 0 <= value <= maximum]
            rows[column_id] = {'observed_posts': len(samples), 'metric_posts': len(values),
                               'median': median(values) if values else None,
                               'total': sum(values) if values and metric in COUNTS else None}
        stamps = [row['observed_at'] for row in records.values()]
        comparisons.append({'source': source, 'kind': kind, 'start': start or None, 'end': end or None,
                            'source_column': native_column, 'first_observed_at': min(stamps),
                            'last_observed_at': max(stamps), 'columns': rows})

    return {'columns': [{'id': key, 'name': row['name'], 'status': row['status'], 'verified_posts': verified_by_column[key]}
                        for key, row in columns.items()],
            'cohorts': comparisons, 'excluded': {'unassigned_posts': unassigned, 'ambiguous_posts': ambiguous,
                                                 'missing_scope_posts': len(missing_scope), 'unmatched_observations': unmatched}}
