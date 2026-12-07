# dashboard/app.py - run from the main folder:  streamlit run dashboard/app.py
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / 'snapshot'
st.set_page_config(page_title='NetPulse', layout='wide')


@st.cache_data
def load(name, date_cols):
    return pd.read_csv(DATA / (name + '.csv.gz'), parse_dates=date_cols)


readings = load('readings', ['reading_ts'])
site_daily = load('site_daily', ['reading_date'])
alerts = load('alerts', ['alert_start', 'alert_end'])
faults = load('faults', ['start_ts', 'end_ts'])


def hint(top_kpis):
    # A simple rule of thumb: what a NOC engineer would check first.
    first = str(top_kpis).split(',')[0].strip()
    return {
        'latency_ms': 'Transport: check the backhaul link',
        'prb_util_pct': 'Congestion: check load, neighbours, capacity',
        'active_users': 'Congestion: check load, neighbours, capacity',
        'drop_rate_pct': 'Radio: check hardware alarms and interference',
        'dl_throughput_mbps': 'Radio: check hardware alarms and interference',
    }.get(first, 'Check recent site alarms')


alerts['first_action'] = alerts['top_kpis'].apply(hint)

st.title('NetPulse: telecom network health')
overview, alert_tab, drill, score = st.tabs(['Overview', 'Alerts', 'Cell drill-down', 'Scoreboard'])

with overview:
    c1, c2, c3 = st.columns(3)
    c1.metric('Cells', readings['cell_id'].nunique())
    c2.metric('Readings', '{:,}'.format(len(readings)))
    c3.metric('Alerts', len(alerts))
    daily = site_daily.groupby('reading_date')['avg_prb_util_pct'].mean().reset_index()
    st.plotly_chart(px.line(daily, x='reading_date', y='avg_prb_util_pct',
                            title='Average PRB utilisation per day (%)'))
    st.subheader('Most congested site-days')
    worst = site_daily.sort_values('pct_intervals_congested', ascending=False).head(10)
    st.dataframe(worst[['site_id', 'reading_date', 'pct_intervals_congested',
                        'peak_prb_util_pct']].round(1), hide_index=True)

with alert_tab:
    shown = alerts.sort_values('alert_start', ascending=False)
    st.dataframe(shown[['alert_start', 'cell_id', 'top_kpis', 'first_action']], hide_index=True)

with drill:
    cell = st.selectbox('Cell', sorted(alerts['cell_id'].unique()))
    kpi = st.selectbox('KPI', ['prb_util_pct', 'dl_throughput_mbps', 'drop_rate_pct',
                               'latency_ms', 'active_users'])
    fig = px.line(readings[readings['cell_id'] == cell], x='reading_ts', y=kpi)
    for _, a in alerts[alerts['cell_id'] == cell].iterrows():
        fig.add_vrect(x0=a['alert_start'].to_pydatetime(), x1=a['alert_end'].to_pydatetime(),
                      fillcolor='red', opacity=0.2, line_width=0)
    if st.checkbox('Show the planted faults (answer key) in green'):
        for _, f in faults[faults['cell_id'] == cell].iterrows():
            fig.add_vrect(x0=f['start_ts'].to_pydatetime(), x1=f['end_ts'].to_pydatetime(),
                          fillcolor='green', opacity=0.2, line_width=0)
    st.plotly_chart(fig)
    st.caption('Red = alert raised by the detector. Green = fault planted by the simulator.')

with score:
    for p in sorted((Path(__file__).parent.parent / 'docs').glob('results_*.txt')):
        st.code(p.read_text(encoding='utf-8'))