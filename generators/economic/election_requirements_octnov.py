#!/usr/bin/env python3
"""
Election 2026 -- Oct-Nov office requirements vs. that year's Jan-Sep pace.

The chart behind the "Research Insights" bite in the ABJ recap of Nov 6, 2026,
extended with 2026 (October only until November closes).

Output: charts/economic-indicators/election_requirements_octnov.html

Counts come from public.requirements_office in Supabase (synced from the AQUILA
requirements tracker), one row per new requirement, by its requirement date.

Usage:
    python -m generators.economic.election_requirements_octnov
"""

import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))  # noqa: E402

import pandas as pd
import plotly.graph_objects as go
from dotenv import load_dotenv

from aquila.brand import NAVY, CONCRETE, COPPER
from aquila.connectors.supabase import get_supabase_client
from generators.economic.election import _style, _save, GRID

load_dotenv('aquila_graph.env')

OFF_YEAR = '#8AABC8'  # the light blue of the newsletter chart
PAGE = 1000           # PostgREST caps a page at 1,000 rows


def load_monthly_counts():
    """New office requirements per calendar month, 2016 onward."""
    client = get_supabase_client()
    dates, start = [], 0
    while True:
        rows = (client.table('requirements_office').select('id,date')
                .gte('date', '2016-01-01').order('date').order('id')
                .range(start, start + PAGE - 1).execute().data)
        dates += [r['date'] for r in rows]
        if len(rows) < PAGE:
            break
        start += PAGE
    s = pd.to_datetime(pd.Series(dates).str.slice(0, 10))
    counts = s.dt.to_period('M').value_counts().sort_index()
    print(f'  [OK] {len(s):,} office requirements, {s.min():%b %Y} - {s.max():%b %d, %Y}')
    return counts, s.max().date()


def octnov_vs_pace(counts, last_date):
    """Per year: Oct-Nov monthly average / Jan-Sep monthly average - 1.

    Months with no requirements before a year's first one are not zeros: the tracker
    started in Feb 2016, so 2016's baseline is the months it has (Feb-Sep).
    A month still in progress is left out; if November is open, the year is October only.
    """
    df = counts.rename('n').to_frame()
    df['year'], df['month'] = df.index.year, df.index.month
    df = df[df.index < pd.Period(date.today(), 'M')]  # drop the month still in progress
    rows = []
    for year, g in df.groupby('year'):
        base = g[g.month <= 9]['n'].mean()
        fall = g[g.month.isin([10, 11])]
        if fall.empty or pd.isna(base):
            continue
        rows.append(dict(year=year, change=fall['n'].mean() / base - 1, months=len(fall),
                         election=year % 2 == 0, base=base, fall=fall['n'].mean()))
    return pd.DataFrame(rows).set_index('year')


def chart(res, last_date):
    labels = [f"'{y % 100:02d}" + ('*' if res.loc[y, 'months'] < 2 else '') for y in res.index]
    colors = [NAVY if e else OFF_YEAR for e in res['election']]
    fig = go.Figure(go.Bar(
        x=labels, y=res['change'] * 100,
        marker_color=colors,
        text=[f'{v:+.0%}'.replace('-', '−') for v in res['change']],
        textposition='outside', cliponaxis=False,
        customdata=list(zip(res['fall'], res['base'])),
        hovertemplate='%{x}: %{y:+.0f}%<br>Oct-Nov %{customdata[0]:.0f}/mo vs '
                      'Jan-Sep %{customdata[1]:.0f}/mo<extra></extra>',
        showlegend=False,
    ))
    # Legend swatches
    for name, color in [('Election year', NAVY), ('Off year', OFF_YEAR)]:
        fig.add_trace(go.Bar(x=[None], y=[None], name=name, marker_color=color))
    fig.add_hline(y=0, line=dict(color=CONCRETE, width=1.5),
                  annotation_text="Jan-Sep pace", annotation_position='top right',
                  annotation_font=dict(size=11, color=CONCRETE))

    elec = res[res['election'] & (res.index >= 2020) & (res['months'] == 2)]['change']
    off = res[~res['election'] & (res.index >= 2021)]['change']
    print(f'    Election 2020-24: {elec.min():+.0%} to {elec.max():+.0%}; '
          f'off years since 2021: {off.min():+.0%} to {off.max():+.0%}')
    partial = res[res['months'] < 2]
    note = (f" *{partial.index[0]}: October only; November is still open (data through {last_date:%b %d})."
            if not partial.empty else '')

    _style(
        fig,
        'Elections Put Austin Office Tenants on Pause',
        "New office requirements in Oct-Nov vs. that year's Jan-Sep monthly pace",
        'AQUILA requirements tracker, new office requirements per month. The tracker began in Feb 2016, '
        f'so 2016 is measured against Feb-Sep.<br>2020 also reflects COVID-19.{note}',
        hovermode='closest', barmode='overlay', bargap=0.3,
        margin=dict(l=70, r=40, t=100, b=150),
        legend=dict(orientation='h', yanchor='bottom', y=1.0, xanchor='left', x=0),
    )
    fig.update_annotations(selector=lambda a: str(a.text).startswith('Source:'), align='left')
    lo, hi = (res['change'].min() * 100), (res['change'].max() * 100)
    fig.update_yaxes(title='Change vs. Jan-Sep pace (%)', ticksuffix='%', gridcolor=GRID,
                     range=[lo - 15, hi + 15])
    fig.update_xaxes(type='category', title=None)
    _save(fig, 'election_requirements_octnov.html')
    return res


def main():
    print('\n[Election] Oct-Nov requirements vs. Jan-Sep pace...')
    counts, last_date = load_monthly_counts()
    res = octnov_vs_pace(counts, last_date)
    print(res.assign(change=res['change'].map('{:+.0%}'.format)).to_string())
    chart(res, last_date)


if __name__ == '__main__':
    main()
