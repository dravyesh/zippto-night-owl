import numpy as np, pandas as pd, json
from scipy import stats
from run_sql import build
con = build(); f = con.execute('select * exclude (wk), wk as week from fact').df()
con.execute("copy (select order_id,customer_id,store_id,city,ts_ist,wk as week,hr,night,post,grp,gmv,discount,delivery_fee,refunded,on_time,net_rev,rider,packaging,store_cost,cm from fact) to 'data/orders_dash.parquet' (format parquet, compression zstd)")
e = pd.read_csv('raw/experiment_assignment.csv').merge(pd.read_csv('raw/customers.csv'), on='customer_id')
f['vcm'] = f.net_rev - f.rider - f.packaging
def per_user(d, p):
    g = d.groupby('customer_id')
    return pd.DataFrame({p+'n': g.size(), p+'gmv': g.gmv.sum(), p+'vcm': g.vcm.sum(), p+'ref': g.refunded.sum()})
u = e.set_index('customer_id')
for p, d in [('pre_', f[~f.post]), ('night_', f[f.post & f.night]), ('day_', f[f.post & ~f.night])]:
    u = u.join(per_user(d, p))
u = u.fillna({c: 0 for c in u.columns if c.startswith(('pre_','night_','day_'))})
u['conv'] = (u.night_n > 0).astype(float); u['total_vcm'] = u.night_vcm + u.day_vcm
u['total_vcm_net_ref'] = u.total_vcm - 0.22*(u.night_ref + u.day_ref)
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
def row(name, a, va, b, vb):   # difference free - control with 95% CI
    d = a-b; se = np.sqrt(va+vb); p = 2*stats.norm.sf(abs(d/se))
    return dict(metric=name, control=b, free=a, diff=d, lo=d-1.96*se, hi=d+1.96*se, lift_pct=100*d/b if b else 0, p=p)
def mean(name, col): return row(name, T[col].mean(), T[col].var()/len(T), C[col].mean(), C[col].var()/len(C))
def ratio(name, num, den):     # order-level ratio, delta method clustered by user
    out = []
    for g in (T, C):
        r = g[num].sum()/g[den].sum(); res = g[num]-r*g[den]; out += [r, res.var()/len(g)/g[den].mean()**2]
    return row(name, *out)
effects = [mean('Night conversion (share of users)', 'conv'), mean('Night orders per assigned user', 'night_n'),
  ratio('Night AOV (Rs)', 'night_gmv', 'night_n'), ratio('Margin per night order, before store cost (Rs)', 'night_vcm', 'night_n'),
  mean('Night margin per user (Rs)', 'night_vcm'), mean('Day orders per user', 'day_n'),
  mean('Day margin per user (Rs)', 'day_vcm'), mean('Total margin per user (Rs)', 'total_vcm'),
  mean('Total margin per user, refunds deducted (Rs)', 'total_vcm_net_ref')]
# randomisation
srm = stats.chisquare([len(C), len(T)]).pvalue
balance = [mean('Pre-launch orders per user','pre_n'), mean('Pre-launch GMV per user','pre_gmv'), mean('Pre-launch margin per user','pre_vcm')]
u['old'] = (pd.to_datetime(u.signup_date) < '2026-02-01').astype(float); T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
balance.append(mean('Signed up before Feb 2026 (share)','old'))
city_p = stats.chi2_contingency(pd.crosstab(u.city, u.experiment_group)).pvalue
# CUPED on total margin per user
th = np.cov(u.total_vcm, u.pre_vcm)[0,1]/u.pre_vcm.var(); u['cuped'] = u.total_vcm - th*(u.pre_vcm-u.pre_vcm.mean())
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
effects.append(mean('Total margin per user, CUPED-adjusted (Rs)','cuped'))
# novelty: weekly lift, plus a per-user slope (handles repeat users correctly)
w = f[f.post & f.night].pivot_table(index='customer_id', columns='week', values='order_id', aggfunc='count').reindex(u.index).fillna(0)
w.columns = range(1, w.shape[1]+1)
weekly = []
for k in w.columns:
    u['wk'] = w[k]; T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
    weekly.append(dict(week=int(k), **mean('wk','wk')))
x = np.array(w.columns) - np.mean(w.columns); u['slope'] = w.values @ x / (x**2).sum()
u['early_late'] = w[[1,2]].mean(axis=1) - w[[7,8]].mean(axis=1)
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
novelty = [mean('Change in orders per user per week (slope)','slope'), mean('Weeks 1-2 minus weeks 7-8','early_late')]
bycity = []
for c_, g in u.groupby('city'):
    T, C = g[g.experiment_group=='free_delivery'], g[g.experiment_group=='control']
    bycity.append(dict(city=c_, orders=mean('', 'night_n'), margin=mean('', 'total_vcm')))
# night P&L scenarios over the 8 weeks, scaled to all assigned users
store = con.execute('select city, sum(cost) c from store_nights group by city').df().set_index('city').c
scen = []
for c_, g in list(u.groupby('city')) + [('All', u)]:
    cost = store.sum() if c_=='All' else store[c_]
    r = dict(city=c_, store_cost=cost)
    for arm, k in [('control','fee25'), ('free_delivery','free')]:
        a = g[g.experiment_group==arm]; n = a.night_n.mean()*len(g); v = a.night_vcm.sum()/a.night_n.sum()
        r[k+'_orders'] = n; r[k+'_pnl'] = n*v-cost; r[k+'_breakeven_orders'] = cost/v
    d = f[f.post & f.night & ((f.city==c_) | (c_=='All'))]; r['actual_pnl'] = d.cm.sum()
    scen.append(r)
# hour band x city unit economics
f['band'] = pd.cut(f.hr, [-1,3,11,16,21,23], labels=['00-04 night','06-12','12-17','17-22','22-24'])
cols = ['gmv','discount','net_rev','rider','packaging','store_cost','cm']
ue = f[f.post].groupby('band', observed=True)[cols].mean().reset_index(); ue['orders'] = f[f.post].groupby('band', observed=True).size().values
uecity = f[f.post].pivot_table(index='band', columns='city', values='cm', observed=True).reset_index()
stores_ = f[f.post & f.night].groupby(['city','store_id']).agg(orders=('order_id','size'), vcm=('vcm','sum')).reset_index()
stores_['orders_per_night'] = stores_.orders/56; stores_['pnl'] = stores_.vcm - 56*2300
ontime = f[f.post].groupby('night').agg(promised_met=('on_time','mean')).reset_index()
lat = con.execute("select hour(ts_ist)<4 night, avg(delivered) mins, avg((delivered<=10)::int) w10, avg((delivered<=15)::int) w15 from dedup where status='DELIVERED' and not is_test and ts_ist>='2026-09-28' group by 1 order by 1").df()
# bonus 1: do night users order more in the day? difference-in-differences
u['night_user'] = u.night_n > 0
did = u.groupby('night_user')[['pre_n','day_n']].mean()/8; did['change'] = did.day_n - did.pre_n
# bonus 2: 4-week night demand forecast (weekday factors x recent level, per city)
d = f[f.post & f.night].groupby([f.ts_ist.dt.floor('D'),'city']).size().unstack().asfreq('D', fill_value=0)
def fc(train, days):
    out = {}
    for c_ in train:
        s = train[c_]; dow = s.groupby(s.index.dayofweek).mean()/s.mean(); level = (s/s.index.dayofweek.map(dow)).tail(28).mean()
        out[c_] = level*days.dayofweek.map(dow).values
    return pd.DataFrame(out, index=days)
test = d.tail(14); pred = fc(d.iloc[:-14], test.index)
wape = float(abs(pred-test).values.sum()/test.values.sum()); naive = float(abs(d.iloc[-21:-14].values.tolist()*np.ones(1) if False else np.vstack([d.iloc[-21:-14].values]*2)-test.values).sum()/test.values.sum())
days = pd.date_range(d.index.max()+pd.Timedelta(days=1), periods=28); fut = fc(d, days); fut.round(1).to_csv('outputs/night_forecast.csv', index_label='date')
weekly_fc = fut.groupby(np.arange(28)//7).sum(); weekly_fc.index = [str(days[i*7].date()) for i in range(4)]
hist = d.groupby(np.arange(len(d))//7).sum()
rec = lambda x: json.loads(x.to_json(orient='records'))
json.dump(dict(effects=effects, balance=balance, srm=srm, city_p=city_p, n=[len(u[u.experiment_group=='control']), len(u[u.experiment_group=='free_delivery'])],
  weekly=weekly, novelty=novelty, bycity=bycity, scen=scen, ue=rec(ue), uecity=rec(uecity), stores=rec(stores_), lat=rec(lat),
  did={str(k): v for k,v in did.to_dict('index').items()}, wape=wape, naive=naive, forecast=json.loads(weekly_fc.to_json(orient='index')),
  hist=hist.sum(axis=1).tolist()), open('outputs/results.json','w'), default=float, indent=1)
