import json, html, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from run_sql import build, questions
R = json.load(open('outputs/results.json')); con = build(); Q = questions(con)
ss = getSampleStyleSheet(); B = ss['BodyText']; B.fontSize=9; B.leading=12
S = ss['BodyText'].clone('s', fontSize=7.5, leading=9); code = ss['Code'].clone('c', fontSize=6, leading=7, leftIndent=0)
P = lambda t, s=B: Paragraph(t, s); H = lambda t: Paragraph(t, ss['Heading2']); story = []
def T(rows, widths):
    t = Table([[c if not isinstance(c,str) else P(c,S) for c in r] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.3,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8f0')),('VALIGN',(0,0),(-1,-1),'TOP')]))
    return t
# ---- CFO memo
story += [Paragraph('CFO memo: Zippto Night Owl', ss['Title']),
 P('<b>Decision.</b> Stop free night delivery now and charge the Rs 25 night fee. Keep night delivery in Bengaluru and Mumbai. In Gurugram and Hyderabad, either pause it or run a 4-week trial with 2 night stores instead of 4, closing if the trial keeps less than 89% (Gurugram) or 85% (Hyderabad) of paid-fee demand.'),
 H('Evidence'),
 P('<b>1. Night loses money.</b> Contribution is Rs -21.52 per night order against Rs +97.17 by day, a loss of Rs 6.3 lakh in the 8 weeks since launch. Orders cover rider and packaging (+Rs 48.71) but not store cost (Rs 70.23).'),
 P('<b>2. Free delivery costs more than it brings.</b> It raised night orders per user by 14.9% but did not raise the share of users ordering at night (p=0.38). Total margin per user fell Rs 7.47 (95% CI -13.77 to -1.16), about Rs 1.6 lakh over 8 weeks. The order lift fell from 37% in week 1 to 0% in week 8.'),
 P('<b>3. The problem is concentrated.</b> Margin per night order: Bengaluru -1.77, Mumbai -9.41, Gurugram -50.65, Hyderabad -52.14. Gurugram and Hyderabad have about 23 orders per store-night; break-even at Rs 25 needs about 36 to 38.'),
 H('Expected effect per 8 weeks (modelled from the control group)'),
 T([['Option','Night contribution (Rs)'],['Today (actual)','-631,513'],['Rs 25 fee, all cities','-368,266'],['Rs 25 fee, Bengaluru and Mumbai only','+69,345 (about Rs 46 lakh a year better than today, if run-rate holds)']],[190,320]),
 H('Risks'),
 P('• Removing a free benefit may hurt more than never offering it. The experiment never tested withdrawal. Watch night and day orders of the free group weekly.'),
 P('• Mumbai is only at break-even (Rs -6,086 per 8 weeks at Rs 25). Review it after 8 weeks. Bengaluru’s margin is thin.'),
 P('• Night service is slow: only 28% arrive within 10 minutes (day 67%). The 80% night on-time figure relies on a 15-minute promise. Night refunds are also higher (2.72% vs 1.81%).'),
 P('• With 2 stores, longer distances may cut demand or raise rider cost. Pausing may also lose loyalty effects that 8 weeks of data cannot show.'), PageBreak()]
# ---- 12 answers
def fmt(df): return '<br/>'.join(', '.join(f'{k}={v:,}' if not isinstance(v,str) else f'{k}={v}' for k,v in r.items()) for r in df.to_dict('records'))
story += [H('The 12 questions'), P('Queries run in DuckDB on the tables built by sql/01_clean.sql. “orders” holds clean delivered orders.'),
 T([['Question','Answer','Query']] + [[h, fmt(d), Preformatted(__import__('textwrap').fill(q, 68, replace_whitespace=False), code)] for h,q,d in Q], [85,160,270]),
 P('Q6 and Q7 follow the cost sheet, which does not deduct refunds. Deducting margin on refunds (22%) gives night Rs -24.36; deducting the full refunded value gives Rs -34.44. All 896 store-nights had orders, so there were no empty store-nights to add. Q10 is 3,685 if test-order duplicates are excluded.'),
 H('Data quality'),
 T([['Issue','Rows affected','Fix'],
 ['Duplicate order_id: 2,155 same-source copies and 1,547 app/legacy_pos pairs for the same instant','3,702 removed','One row per order_id, app copy preferred'],
 ['legacy_pos stamped in UTC, app in IST','102,224 raw rows','Add 5h30. Ignoring this gives 23,793 night orders since launch instead of 29,343'],
 ['City aliases (Bombay, mumbai, Bangalore, BLR, bengaluru, Gurgaon, gurugram, hyderabad, Hyd; some with trailing spaces)','13 spellings to 4','Trim, lower-case, map'],
 ['Test orders (is_test, customer C_TEST_QA, Rs 1, T- IDs)','917 raw, 900 after dedup','Excluded'],
 ['Refunds are negative rows with ID suffix -R, stamped 6 hours after the order','10,128 raw, 10,005 after dedup','Strip -R, join to original; night/day follows the original order. Using refund time would report night refunds of Rs 506,574 instead of Rs 378,998'],
 ['Cancelled orders','8,661 after dedup','Excluded']],[240,85,190]),
 P('Counts: 340,249 raw, 336,547 after dedup, 335,647 without test rows, 326,986 without cancellations, 316,981 delivered orders (the 10,005 refund rows become a column).')]
# ---- unit economics
ue = pd.DataFrame(R['ue'])
story += [H('Unit economics since launch (Rs per order)'),
 T([['Hour band','Orders','GMV','Discount','Net revenue','Rider','Packaging','Store','Margin']]+[[r.band, f'{r.orders:,}']+[f'{r[c]:.2f}' for c in ['gmv','discount','net_rev','rider','packaging','store_cost','cm']] for _,r in ue.iterrows()], [70,50,50,48,58,40,50,40,45]), Spacer(1,6),
 T([['Margin by band and city','Bengaluru','Gurugram','Hyderabad','Mumbai']]+[[r['band']]+[f'{r[c]:.2f}' for c in ['Bengaluru','Gurugram','Hyderabad','Mumbai']] for r in R['uecity']], [150,80,80,80,80]),
 P('Net revenue = 22% × (GMV − discount) + delivery fee. No orders fall between 04:00 and 06:00. <b>Night is margin-positive before store cost and negative after it.</b>'),
 H('Experiment: free night delivery vs control'),
 P(f"Randomisation: {R['n'][1]:,} free and {R['n'][0]:,} control users. Sample-ratio test p={R['srm']:.2f}; city mix p={R['city_p']:.2f}. Pre-launch behaviour is balanced:")]
def eff(rows): return T([['Metric','Control','Free','Difference (95% CI)','p']]+[[r['metric'],f"{r['control']:.4g}",f"{r['free']:.4g}",f"{r['diff']:.4g} ({r['lo']:.4g} to {r['hi']:.4g})",'<0.001' if r['p']<.001 else f"{r['p']:.3f}"] for r in rows],[190,55,55,160,45])
story += [eff(R['balance']), Spacer(1,6), eff(R['effects']),
 P('Intention-to-treat over all assigned users. Ratio metrics use delta-method errors clustered by user. Margin per user excludes fixed store cost, which does not change with group. CUPED uses pre-launch margin. Conversion means at least one night order. Day effects are not statistically significant.')]
w = pd.DataFrame(R['weekly'])
fig, ax = plt.subplots(figsize=(7,2.6)); ax.errorbar(w.week, 100*w['diff']/w.control, yerr=100*(w.hi-w['diff'])/w.control, marker='o', capsize=3)
ax.axhline(0, color='grey', lw=.8); ax.set_xlabel('Week since launch'); ax.set_ylabel('Night order lift %'); fig.tight_layout(); fig.savefig('outputs/novelty.png', dpi=180)
s = R['novelty'][0]
story += [CondPageBreak(260), H('Novelty effect'), Image('outputs/novelty.png', 500, 186),
 P(f"The absolute lift shrinks by {-s['diff']:.4f} orders per user each week (95% CI {-s['hi']:.4f} to {-s['lo']:.4f}). The 8-week average of 14.9% overstates the lasting effect. Weekly intervals are scaled by the control mean."),
 H('Could the result be wrong?'),
 P('• Eight weeks may not show long-run habit. Festival or seasonal effects are not separated.'),
 P('• Users in one area share stores and riders, so the groups could affect each other.'),
 P('• The NIGHT15 promo also exists at night; the experiment measures the fee on top of it.'),
 P('• City results are exploratory (no multiple-testing correction). Only Hyderabad shows a clear fall in total margin (Rs -22.99 per user).'),
 P('• The fee-25 scenarios assume all users would behave like control. Store consolidation is untested.'),
 H('Bonus 1: do night users order more by day?')]
d = R['did']
story += [P(f"Day orders per user per week. Night users: {d['True']['pre_n']:.3f} before launch, {d['True']['day_n']:.3f} after. Others: {d['False']['pre_n']:.3f} before, {d['False']['day_n']:.3f} after. The difference-in-differences is {d['True']['change']-d['False']['change']:+.3f}, so there is no sign that night users order more by day. This comparison is observational and has no significance test."),
 H('Bonus 2: 4-week night demand forecast'),
 T([['Week from','Bengaluru','Gurugram','Hyderabad','Mumbai']]+[[k]+[f'{v[c]:,.0f}' for c in ['Bengaluru','Gurugram','Hyderabad','Mumbai']] for k,v in R['forecast'].items()],[120,90,90,90,90]),
 P(f"Recent 4-week level × weekday factor, so the weeks are flat by design. On a 14-day holdout the daily city error (WAPE) is {100*R['wape']:.1f}%, no better than repeating the previous week ({100*R['naive']:.1f}%). It assumes current pricing and stores and ignores holidays; re-run it after any fee change. Data ends 22 November 2026."),
 H('AI judgment'),
 P('<b>Where AI helped:</b> an AI assistant (Claude) profiled the files, wrote the cleaning SQL, the analysis, the dashboard and this report.'),
 P('<b>How it was checked:</b> row counts reconcile from raw to clean; city was compared with the store’s city; refunds were all matched to a delivered order; store cost equals 16 stores × 56 nights × Rs 2,300; the dashboard’s since-launch night figures match Q4, Q5 and Q8.'),
 P('<b>Where it was wrong:</b> the city mapping in its first profiling check missed “Hyd” (8,341 delivered rows disagreed with the store’s city). Its first refund check joined on order_id without removing -R and matched none of the 10,128 refunds. Both were caught and fixed before any answer was reported.')]
SimpleDocTemplate('report/Zippto_Night_Owl_report.pdf', pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36).build(story)
