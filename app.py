import pandas as pd, streamlit as st, plotly.express as px
st.set_page_config(page_title='Zippto Night Owl', layout='wide')

@st.cache_data
def load():
    d = pd.read_parquet('data/orders_dash.parquet')
    d['band'] = pd.cut(d.hr, [-1,3,11,16,21,23], labels=['00-04 night','06-12','12-17','17-22','22-24']).astype(str)
    d['week'] = pd.to_datetime(d.week).dt.strftime('%Y-%m-%d')
    d['group'] = d.grp
    return d

d = load()
st.title('Zippto Night Owl')
st.caption('Cleaned delivered orders, IST. Margin = 22% × (GMV − discount) + delivery fee − rider − packaging − night store cost. '
           'Store cost is spread over each city-week’s night orders, so hour-band and group filters carry a pro-rata share.')
for col, label in [('city','City'), ('band','Hour band'), ('week','Week (Monday)'), ('group','Experiment group')]:
    pick = st.sidebar.multiselect(label, sorted(d[col].unique()), help='Empty = all')
    if pick: d = d[d[col].isin(pick)]
if st.sidebar.checkbox('Only since launch (28 Sep)'): d = d[d.post]
if d.empty: st.info('No orders match these filters.'); st.stop()

def kpis(g):
    cust = g.groupby('customer_id').size()
    return {'Orders': len(g), 'GMV (Rs)': g.gmv.sum(), 'Net GMV (Rs)': g.gmv.sum()-g.refunded.sum(), 'AOV (Rs)': g.gmv.mean(),
            'Margin/order (Rs)': g.cm.mean(), 'Repeat rate %': 100*(cust>=2).mean(), 'On-time %': 100*g.on_time.mean()}
k = kpis(d)
cols = st.columns(4) + st.columns(4)
for c, (name, v) in zip(cols, k.items()):
    if 'GMV' in name: text = f'{v/1e7:,.2f} Cr' if v >= 1e7 else f'{v/1e5:,.1f} L'
    elif name == 'Orders': text = f'{v:,.0f}'
    else: text = f'{v:,.1f}'
    c.metric(name, text)

def table(by):
    return pd.DataFrame({key: kpis(g) for key, g in d.groupby(by)}).T.rename_axis(by).reset_index()
metric = st.selectbox('Chart metric', list(k))
split = st.radio('Split by', ['city','band','group'], horizontal=True)
w = pd.DataFrame([{'week':a, split:b, **kpis(g)} for (a,b), g in d.groupby(['week',split])])
st.plotly_chart(px.line(w, x='week', y=metric, color=split, markers=True), width='stretch')

st.subheader('Drill-down: city → store → orders')
st.dataframe(table('city').round(1), hide_index=True, width='stretch')
city = st.selectbox('City', sorted(d.city.unique())); d = d[d.city==city]
st.dataframe(table('store_id').round(1), hide_index=True, width='stretch')
store = st.selectbox('Store', sorted(d.store_id.unique()))
o = d[d.store_id==store].sort_values('ts_ist', ascending=False)
st.dataframe(o[['order_id','ts_ist','band','group','gmv','discount','delivery_fee','refunded','on_time','cm']].head(500), hide_index=True, width='stretch')
