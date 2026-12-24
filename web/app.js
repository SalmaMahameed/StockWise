/* Read-only StockWise presentation. Forecasts and recommendations come from saved outputs. */
'use strict';
const $ = selector => document.querySelector(selector);
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const e = escapeHTML;
const number = (value, digits = 0) => value === '' || value == null || !Number.isFinite(Number(value)) ? '—' : Number(value).toLocaleString('en-US', {maximumFractionDigits: digits, minimumFractionDigits: digits});
const amount = value => `₪${number(value, 2)}`;
const sum = (rows, key) => rows.reduce((total, row) => total + (Number(row[key]) || 0), 0);
const unique = (rows, key) => new Set(rows.map(row => row[key])).size;
const MODELS = {seasonal_naive:'Seasonal naive', weekday_mean4:'Four-week weekday mean', lightgbm:'LightGBM', xgboost:'XGBoost'};
const LABELS = {healthy:'Within plan', low:'Low stock', excess:'Above target', blocked:'Data review'};
const COLORS = {healthy:'#387ac8',low:'#a84c1d',excess:'#19785f',blocked:'#6253a8'};
const TITLES = {overview:'Overview',inventory:'Inventory management',forecast:'Forecasting analytics',purchase:'Purchase plan',performance:'Reports & data quality',branches:'Branches',settings:'Settings & prototype scope',home:'StockWise',signin:'Prototype access'};
const PAGE_SIZE = 5;
const state = {meta:null, rows:[], performance:null, loading:true, error:'', route:'overview',
  store:'', product:'', category:'', status:'', query:'', page:1, onlyOrders:false, fold:3,
  from:'2026-06-01', to:'2026-10-31', renderId:0, forecasts:new Map(), density:'comfortable'};
try { state.density = localStorage.getItem('stockwise-density') || 'comfortable'; } catch (_) { /* Storage is optional. */ }

async function api(path) {
  const response = await fetch(path, {headers:{Accept:'application/json'}});
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status}).`);
  return payload;
}
function modelName(key) { return MODELS[key] || key || 'Unavailable'; }
function pairKey(row) { return `${row.store_id}|${row.product_id}`; }
function isBlocked(row) {
  const reported = Number(row.in_transit_units), pending = Number(row.pending_orders_units);
  return !Number.isFinite(reported) || !Number.isFinite(pending) || Math.abs(reported - pending) > 1e-6;
}
function statusOf(row) {
  if (isBlocked(row)) return 'blocked';
  if (Number(row.on_hand_days) < Number(row.nominal_lead_time_days)) return 'low';
  if (Number(row.inventory_position) > Number(row.target_stock)) return 'excess';
  return 'healthy';
}
function badge(row) { const status=statusOf(row); return `<span class="badge ${status}">${LABELS[status]}</span>`; }
function matches(row) {
  const query=state.query.trim().toLocaleLowerCase();
  const text=[row.product_id,row.store_id,row.product_name_he,row.city_he,row.supplier_name_he,row.category_he].join(' ').toLocaleLowerCase();
  return (!state.store || row.store_id===state.store) && (!state.product || row.product_id===state.product)
    && (!state.category || row.category_he===state.category)
    && (!state.status || (state.status==='attention' ? statusOf(row)!=='healthy' : statusOf(row)===state.status))
    && (!query || text.includes(query));
}
function filteredRows() { return state.rows.filter(matches); }
function selectedPair() {
  return state.rows.find(row=>(!state.store || row.store_id===state.store)&&(!state.product || row.product_id===state.product)) || state.rows[0];
}
function options(items, value, firstLabel) {
  return (firstLabel==null?'':`<option value="">${e(firstLabel)}</option>`)+items.map(([key,label])=>`<option value="${e(key)}"${key===value?' selected':''}>${e(label)}</option>`).join('');
}
function filterControls({categories=false,statuses=false,search=false,required=false}={}) {
  const meta=state.meta;
  return `<div class="filterbar"><label class="sr-only" for="store">Branch</label><select id="store" aria-label="Branch">${options(meta.stores.map(r=>[r.store_id,`${r.store_id} · ${r.city_he}`]),state.store,required?null:'All branches')}</select>
  <label class="sr-only" for="product">Product</label><select id="product" aria-label="Product">${options(meta.products.map(r=>[r.product_id,`${r.product_id} · ${r.product_name_he}`]),state.product,required?null:'All products')}</select>
  ${categories?`<label class="sr-only" for="category">Category</label><select id="category" aria-label="Category">${options((meta.categories||[]).map(x=>[x,x]),state.category,'All categories')}</select>`:''}
  ${statuses?`<label class="sr-only" for="status">Stock status</label><select id="status" aria-label="Stock status">${options(Object.entries(LABELS).concat([['attention','Needs attention']]),state.status,'All statuses')}</select>`:''}
  ${search?`<label class="sr-only" for="table-search">Search product or SKU</label><input type="search" id="table-search" placeholder="Search product or SKU..." value="${e(state.query)}">`:''}
  ${!required&&(state.store||state.product||state.category||state.status||state.query)?'<button type="button" class="text-button" data-action="clear">Clear filters</button>':''}</div>`;
}
function metric(label, value, note) {
  return `<article class="metric"><span class="metric-label">${e(label)}</span><strong class="metric-value${String(value).length>10?' long':''}">${e(value)}</strong><span class="metric-note">${e(note)}</span></article>`;
}
function heading(title, subtitle, action='') {
  return `<div class="page-heading"><div><h1>${e(title)}</h1><p>${e(subtitle)}</p></div>${action}</div>`;
}
function emptyState(title='No matching records', message='No product–store pairs match these filters. Clear the filters to restore the table.', action='clear', label='Clear filters') {
  return `<div class="state-card compact"><h2>${e(title)}</h2><p>${e(message)}</p><button type="button" class="primary" data-action="${e(action)}">${e(label)}</button></div>`;
}
function table(headers, rows, caption) {
  return `<div class="table-scroll" tabindex="0" aria-label="${e(caption)}"><table><caption class="sr-only">${e(caption)}</caption><thead><tr>${headers.map(x=>`<th scope="col">${e(x)}</th>`).join('')}</tr></thead><tbody>${rows.map(cells=>`<tr>${cells.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function paginate(rows) {
  const pages=Math.max(1,Math.ceil(rows.length/PAGE_SIZE)); state.page=Math.min(state.page,pages);
  const start=(state.page-1)*PAGE_SIZE;
  return {rows:rows.slice(start,start+PAGE_SIZE), footer:`<div class="pagination"><span>Showing ${rows.length?start+1:0}–${Math.min(start+PAGE_SIZE,rows.length)} of ${rows.length} product–store pairs</span><div class="pagination-actions"><button type="button" data-action="prev"${state.page===1?' disabled':''}>Previous</button><span>${state.page} / ${pages}</span><button type="button" data-action="next"${state.page===pages?' disabled':''}>Next</button></div></div>`};
}
function productCell(row) {
  return `<button type="button" class="text-button" data-detail="${e(pairKey(row))}" dir="auto">${e(row.product_name_he)}</button><small>${e(row.product_id)}</small>`;
}
function forecastLoading() { return '<div class="chart" id="active-chart" role="status" aria-label="Loading forecast"><div class="skeleton"></div><p class="chart-caption">Reading the saved sales history and forecast…</p></div>'; }
function chartLegend(){return '<div class="chart-legend"><span class="history-key">━ Historical sales</span><span class="forecast-key">┄ Forecast sales</span></div>';}

function overview() {
  const rows=filteredRows(), low=rows.filter(r=>statusOf(r)==='low'), above=rows.filter(r=>statusOf(r)==='excess'), blocked=rows.filter(isBlocked);
  const pair=selectedPair();
  const ready=rows.filter(r=>!isBlocked(r)&&Number(r.recommended_units)>0).sort((a,b)=>b.estimated_purchase_cost_ils-a.estimated_purchase_cost_ils);
  const alerts=[...blocked,...low,...above].slice(0,3);
  const counts=Object.keys(LABELS).map(key=>[key,rows.filter(r=>statusOf(r)===key).length]);
  let cursor=0; const segments=counts.map(([key,count])=>{const from=cursor;cursor+=rows.length?count/rows.length*100:0;return `${COLORS[key]} ${from}% ${cursor}%`;}).join(',');
  return `<div class="hero-banner"><div><h1>Your inventory, in a clearer view.</h1><p>Review stock, forecast sales and plan your next purchase.</p></div><span class="pill">Snapshot · ${e(state.meta.as_of)}</span></div>
  <div class="metrics">${metric('Products',number(unique(rows,'product_id')),'In the selected scope')}${metric('Branches',number(unique(rows,'store_id')),'Synthetic retail network')}${metric('Low stock',number(low.length),'Coverage below lead time')}${metric('Above target',number(above.length),'Inventory position exceeds target')}</div>
  ${state.store||state.product||state.query?`<div class="notice">This overview follows your current filters. <button class="text-button" data-action="clear">Show all branches and products</button></div>`:''}
  <div class="two-col overview-top"><section class="panel chart-panel"><div class="panel-heading"><h2>Sales forecast</h2><button class="text-button" data-open-forecast="${e(pairKey(pair))}">View forecast</button></div><p class="description" dir="auto">${e(pair.product_name_he)} · ${e(pair.city_he)} · ${e(pair.product_id)}</p>${chartLegend()}${forecastLoading()}<p class="chart-caption">Representative product–store series, not a network total. Saved ${e(modelName(state.meta.model))} forecast.</p></section>
  <section class="panel"><div class="panel-heading"><h2>Stock alerts</h2><button class="text-button" data-action="alerts">View all</button></div><div class="alert-list">${alerts.length?alerts.map(row=>`<button class="alert ${isBlocked(row)?'blocked':''}" data-detail="${e(pairKey(row))}"><strong dir="auto">${e(row.product_name_he)} · ${e(row.city_he)}</strong><small>${isBlocked(row)?'Recommendation blocked · in-transit discrepancy':statusOf(row)==='low'?`${number(row.on_hand_days,1)} days on hand · ${number(row.nominal_lead_time_days)}-day lead time`:'Above the policy target · review stock levels'}</small></button>`).join(''):'<p class="description">No stock alerts in the selected scope.</p>'}</div><small>${number(blocked.length)} pairs require data reconciliation.</small></section></div>
  <div class="two-col reverse overview-bottom"><section class="panel"><h2>Inventory status</h2><div class="status-layout"><div class="donut" style="background:conic-gradient(${rows.length?segments:'var(--cloud) 0% 100%'})" role="img" aria-label="${e(counts.map(([k,v])=>`${LABELS[k]}: ${v}`).join(', '))}"><div class="donut-center"><strong>${rows.length}</strong><small>pairs</small></div></div><div class="status-legend">${counts.map(([key,count])=>`<div class="status-line"><span><span class="dot" style="background:${COLORS[key]}"></span>${LABELS[key]}</span><strong>${count}</strong></div>`).join('')}</div></div></section>
  <section class="panel"><div class="panel-heading"><h2>Recommended purchases</h2><a class="text-button" href="#purchase">View plan</a></div><div class="recommendations">${ready.slice(0,3).map(row=>`<div class="recommendation"><div><strong dir="auto">${e(row.product_name_he)} · ${e(row.city_he)}</strong><small>${number(row.recommended_units)} units · ${e(row.recommended_order_date||'No order date')}</small></div><button class="text-button" data-detail="${e(pairKey(row))}">View details</button></div>`).join('')||'<p class="description">No verified positive order suggestions in this scope.</p>'}</div><small>Recommendations only. No orders are sent to suppliers.</small></section></div>`;
}
function inventory() {
  const rows=filteredRows(), paged=paginate(rows);
  return heading('Inventory management','Manage stock visibility by product and branch.','<button class="primary" data-action="export-inventory">Export inventory</button>')+
    `<div class="metrics">${metric('Products',number(unique(rows,'product_id')),'In the selected scope')}${metric('Within plan',number(rows.filter(r=>statusOf(r)==='healthy').length),'Product–store pairs')}${metric('Low stock',number(rows.filter(r=>statusOf(r)==='low').length),'Coverage below lead time')}${metric('Data review',number(rows.filter(isBlocked).length),'Blocked recommendations')}</div>
    <section class="panel table-panel">${filterControls({categories:true,statuses:true,search:true})}${rows.length?table(['Product','Category','Branch','On hand','7-day forecast','Status'],paged.rows.map(r=>[productCell(r),`<span dir="auto">${e(r.category_he)}</span>`,`<span dir="auto">${e(r.city_he)}</span><small>${e(r.store_id)}</small>`,`<span class="numeric">${number(r.closing_stock_units)}</span>`,`<span class="numeric">${number(r.forecast_7d,1)}</span>`,badge(r)]),'Inventory by product and branch')+paged.footer:emptyState()}</section>
    <p class="chart-caption">Display rules: “Low stock” means on-hand days are below nominal lead time; “Above target” means inventory position exceeds the saved policy target. “Data review” overrides both when in-transit units differ from open orders. These labels do not change the purchasing model.</p>`;
}
function purchase() {
  let rows=filteredRows();if(state.onlyOrders)rows=rows.filter(r=>!isBlocked(r)&&Number(r.recommended_units)>0);
  const valid=rows.filter(r=>!isBlocked(r)&&Number(r.recommended_units)>0), paged=paginate(rows);
  return heading('Purchase plan','Review suggested orders, arrival dates and data checks.','<button class="primary" data-action="export-purchase">Export filtered CSV</button>')+
    `<div class="metrics">${metric('Recommended orders',number(valid.length),'Verified positive suggestions')}${metric('Suggested units',number(sum(valid,'recommended_units')),'Rounded to pack size')}${metric('Blocked pairs',number(rows.filter(isBlocked).length),'Resolve data discrepancies')}${metric('Estimated cost',amount(sum(valid,'estimated_purchase_cost_ils')),'ILS · planning only')}</div>
    <section class="panel table-panel"><h2>Recommendations ready for review</h2>${filterControls({statuses:true,search:true})}<label class="filterbar inline-label"><input type="checkbox" id="onlyorders"${state.onlyOrders?' checked':''}>Show only verified positive suggestions</label>
    ${rows.length?table(['Product','Branch / supplier','Quantity','Order date','Expected arrival','Decision'],paged.rows.map(r=>[productCell(r),`<span dir="auto">${e(r.city_he)}</span><small dir="auto">${e(r.supplier_name_he)}</small>`,`<strong>${isBlocked(r)?'—':number(r.recommended_units)}</strong><small>Pack of ${number(r.order_pack_size)}</small>`,e(isBlocked(r)?'—':r.recommended_order_date||'—'),e(isBlocked(r)?'—':r.expected_arrival_date||'—'),`<span class="badge ${isBlocked(r)?'blocked':Number(r.recommended_units)>0?'low':'healthy'}">${isBlocked(r)?'Blocked':Number(r.recommended_units)>0?'Review suggestion':'No order needed'}</span>`]),'Purchase planning suggestions')+paged.footer:emptyState('No matching recommendations','There are no recommendations matching the selected filters. Clear the filters or include zero and blocked rows.')}
    </section><div class="notice">Forecast over lead time + safety stock, existing stock, open orders and pack size are considered. A blocked result is not a zero-demand decision. Select a product to inspect its calculation and warnings.</div>`;
}
function recommendationCard(row) {
  const blocked=isBlocked(row), count=Number(row.recommended_units);
  return `<section class="panel purchase-summary${blocked?' blocked':''}"><h2>Purchase recommendation</h2>${badge(row)}<h3>${blocked?'Review required':count>0?`Order ${number(count)} units`:'No order needed'}</h3><p class="description">${blocked?'In-transit stock differs from open orders.':count>0?`Suggested date: ${e(row.recommended_order_date)}`:'Inventory position is above the reorder point.'}</p><p class="description">On hand ${number(row.closing_stock_units)} / reorder point ${number(row.reorder_point,1)}</p><button class="primary" data-detail="${e(pairKey(row))}">${blocked?'Review discrepancy':'View order details'}</button><small>Planning only · not an executed order</small></section>`;
}
function forecast() {
  if(!state.store)state.store=state.meta.stores[0].store_id;
  if(!state.product)state.product=state.meta.products[0].product_id;
  const row=selectedPair();
  return heading('Forecasting analytics','Observed sales and saved forecasts, with an explicit historical cut-off.','<button class="primary" data-action="export-forecast">Export forecast</button>')+
    `<div class="metrics">${metric('Selected model',modelName(state.meta.model),'Selected on validation folds 1–2')}${metric('7-day forecast',number(row.forecast_7d,1),'First 7 days of closed holdout')}${metric('Reorder point',number(row.reorder_point,1),'Expected lead-time sales + buffer')}${metric('On-hand coverage',number(row.on_hand_days,1),'Days · saved recommendation')}</div>
    <section class="panel">${filterControls({required:true})}<div class="chart-filters"><label for="from">From<input id="from" type="date" min="2026-06-01" max="${e(state.meta.forecast_end)}" value="${e(state.from)}"></label><label for="to">To<input id="to" type="date" min="2026-06-01" max="${e(state.meta.forecast_end)}" value="${e(state.to)}"></label><button class="secondary" data-action="dates">Apply dates</button><button class="text-button" data-action="reset-dates">Reset range</button><span id="date-error" role="alert" class="muted"></span></div></section>
    <div class="two-col"><section class="panel chart-panel"><div class="panel-heading"><h2 dir="auto">${e(row.product_name_he)} · ${e(row.city_he)}</h2><span class="pill">${e(row.product_id)}</span></div>${chartLegend()}${forecastLoading()}<p class="chart-caption">History ends ${e(state.meta.as_of)}. Closed-holdout forecasts have no observed truth labels.</p></section>${recommendationCard(row)}</div>
    <section class="panel"><h2>Forecast details</h2><p class="description">The first seven forecast dates are shown below. Export contains all available forecast dates for this pair, not the display date filter.</p><div id="forecast-table" role="status">Loading daily predictions…</div></section>`;
}
function performance() {
  const data=state.performance, metrics=data.metrics.filter(r=>Number(r.fold)===state.fold), selected=metrics.find(r=>r.model===state.meta.model), maxWape=Math.max(1,...metrics.map(r=>Number(r.WAPE)||0));
  const issues=data.quality.filter(r=>Number(r.exceptions)>0);
  return heading('Reports & data quality','Evaluate forecasts and operational outcomes without using closed-holdout labels.','<button class="primary" data-action="export-metrics">Export metrics</button>')+
    `<div class="metrics">${metric('Selected model',modelName(state.meta.model),'Chosen on folds 1 and 2')}${metric('WAPE',selected?number(selected.WAPE,2)+'%':'—',`Validation window ${state.fold}`)}${metric('MAE',selected?number(selected.MAE,2):'—','Units per observation')}${metric('Bias',selected?number(selected.Bias,2):'—','Positive = overforecast')}</div>
    <section class="panel table-panel"><div class="panel-heading"><h2>Model comparison</h2><label>Validation window <select id="fold" aria-label="Validation window">${options([[1,'1 · March–April'],[2,'2 · May–June'],[3,'3 · July–August']],state.fold,null)}</select></label></div>
    ${table(['Model','MAE','WAPE','Bias','Observations','Evaluation'],metrics.map(r=>[`${e(modelName(r.model))}${r.model===state.meta.model?'<small>Selected model</small>':''}`,number(r.MAE,2),number(r.WAPE,2)+'%',number(r.Bias,2),number(r.n),'Validation only']),'Chronological validation metrics')}
    <div class="model-bars" role="img" aria-label="WAPE comparison; lower is better">${metrics.map(r=>`<div class="model-bar"><span>${e(modelName(r.model))}</span><div><span style="width:${Math.max(0,Number(r.WAPE))/maxWape*100}%"></span></div><strong>${number(r.WAPE,2)}%</strong></div>`).join('')}</div>
    <p class="chart-caption">Lower WAPE is better. Bias can cancel opposite errors, so it must not replace MAE/WAPE. Window 3 was not used to select the model.</p></section>
    <section class="panel table-panel"><h2>Inventory-policy simulation</h2><div class="notice warning">Scenario outcomes on synthetic data, not proven business savings. ${e(data.simulation_assumptions.included_series??'See assumptions')} series included; ${e(data.simulation_assumptions.excluded_inconsistent_series??'see assumptions')} excluded because of initial-state discrepancies.</div>
    ${table(['Policy','Operating cost proxy','Unfilled units','Stockout observations','Waste units','Orders'],data.simulation.map(r=>[e(r.policy),amount(r.operating_cost_proxy),number(r.unfilled_units),number(r.stockout_observations),number(r.waste_units),number(r.orders)]),'Inventory policy simulation')}
    <details><summary>View simulation assumptions</summary><pre class="json-preview">${e(JSON.stringify(data.simulation_assumptions,null,2))}</pre></details></section>
    <section class="panel report-section" id="quality-section"><div class="panel-heading"><h2>Data quality</h2><span class="pill">${data.quality.length} checks</span></div><p class="description">${issues.length} checks report non-zero counts. Some are expected missing values or warnings; inspect the source status and explanation rather than treating every count as a failure.</p>
    <details><summary>Inspect all checks and explanations</summary>${table(['Check','Exceptions','Source status','Details'],data.quality.map(r=>[`<span dir="auto">${e(r.check)}</span>`,number(r.exceptions),`<span dir="auto">${e(r.status)}</span>`,`<span dir="auto">${e(r.details)}</span>`]),'Data-quality checks')}</details></section>
    <section class="panel"><h2>Exploratory insights</h2><p class="description">Text is preserved from the local generated report and may use the source language.</p>${(data.insights||[]).map(r=>`<details><summary dir="auto">${e(r.title||'Data insight')}</summary><p dir="auto">${e(r.text||r.description||'')}</p></details>`).join('')}</section>`;
}
function branches() {
  const all=state.rows, grouped=state.meta.stores.map(store=>({...store,rows:all.filter(r=>r.store_id===store.store_id)}));
  return heading('Branches','Explore the supplied synthetic retail network.','<a class="primary" href="#inventory">Open inventory</a>')+
    `<div class="metrics">${metric('Branches',number(grouped.length),'Supervisor-provided dataset')}${metric('Catalog products',number(unique(all,'product_id')),'Original product identifiers')}${metric('Product–store pairs',number(all.length),'One row per combination')}${metric('Snapshot',state.meta.as_of,'Not live inventory')}</div>
    <section class="panel table-panel"><h2>Branch summary</h2>${table(['Branch','Store ID','Products','On-hand units','Low-stock pairs','Data review'],grouped.map(r=>[`<button class="text-button" data-branch="${e(r.store_id)}" dir="auto">${e(r.city_he)}</button>`,e(r.store_id),number(unique(r.rows,'product_id')),number(sum(r.rows,'closing_stock_units')),number(r.rows.filter(x=>statusOf(x)==='low').length),number(r.rows.filter(isBlocked).length)]),'Branch inventory summary')}<p class="description">Choose a branch to open inventory filtered to that branch. Source names are preserved. Counts are computed from the saved recommendation snapshot.</p></section>`;
}
function settings() {
  return heading('Settings & prototype scope','Read-only configuration and reproducibility details.','<a class="primary" href="#overview">Back to overview</a>')+
    `<div class="metrics">${metric('Runtime','Local','Python + HTML / CSS / JS')}${metric('Database','SQLite','Local demonstration')}${metric('Forecast horizon','61 days','September–October 2026')}${metric('Access','Demo','No production authentication')}</div>
    <section class="panel table-panel"><h2>Workspace configuration</h2>${table(['Setting','Value','Editable here','Notes'],[
      ['Inventory snapshot',e(state.meta.as_of),'No','Saved outputs, not live stock'],['Decision date',e(state.meta.decision_date),'No','No orders are sent'],['Selected model',e(modelName(state.meta.model)),'No','Selection recorded in local reports'],['Data source','Supervisor-provided synthetic data','No','No real customer transactions'],['Network access','127.0.0.1 only','No','Do not expose this development server publicly']
    ],'Read-only workspace configuration')}
    <div class="filterbar"><label for="density">Display density</label><select id="density">${options([['comfortable','Comfortable'],['compact','Compact']],state.density,null)}</select><button class="secondary" data-action="clear">Reset filters</button></div><p class="description">Display density is stored only in this browser. It does not change model parameters or data.</p></section>
    <section class="panel"><h2>Before commercial use</h2><p class="description">Authentication, authorization, secure deployment and supplier integrations are not implemented. The sign-in screen is an explicitly labelled visual prototype and accepts no credentials.</p><div class="link-group"><a href="#home">Project home</a><a href="#signin">View prototype access screen</a><button class="text-button" data-action="retry">Reload local results</button></div></section>`;
}
function brand() { return '<a class="brand" href="#home"><img src="/assets/cloud.svg" width="32" height="32" alt=""><span>StockWise</span></a>'; }
function home() {
  const ready=!!state.meta, low=state.rows.filter(r=>statusOf(r)==='low').length;
  return `<main class="landing"><nav class="site-nav" aria-label="Website navigation">${brand()}<div class="site-links"><a class="active" href="#home">Home</a><a href="#home" data-scroll="features">Features</a><a href="#home" data-scroll="how-it-works">How it works</a><a href="#home" data-scroll="about">About</a></div><a class="primary" href="#signin">Sign in · demo</a></nav>
    <section class="landing-hero"><div class="hero-copy"><span class="pill" style="background:var(--sky)">SMART INVENTORY MANAGEMENT</span><h1>Smarter inventory.<br>More accurate demand.</h1><p>Forecast sales, optimize stock and plan purchases with confidence — across every branch, in one workspace.</p><div class="hero-actions"><a class="primary" href="#signin">Explore StockWise</a><a class="pill" href="#home" data-scroll="how-it-works">See how it works</a></div><small>Built for inventory managers · Academic prototype</small></div>
    <div class="panel preview-card"><div class="panel-heading">${brand()}<span class="pill">Local demo</span></div><h2>Your inventory at a glance</h2><div class="metrics">${metric('Products',ready?number(state.meta.products.length):'—','Synthetic catalog')}${metric('Branches',ready?number(state.meta.stores.length):'—','Retail network')}${metric('Stock alerts',ready?number(low):'—','Coverage below lead time')}</div>${ready?forecastLoading():`<p class="description">${e(state.error||'Loading the local results…')}</p>`}<small>Preview uses loaded outputs, not illustrative model scores.</small></div></section>
    <h2 class="features-title" id="features">Everything you need to stay in stock</h2><section class="features"><article class="feature"><span class="number">01</span><h3>Demand forecasting</h3><p>Predict sales by product and branch.</p></article><article class="feature"><span class="number">02</span><h3>Inventory alerts</h3><p>Identify shortages and stock above target.</p></article><article class="feature"><span class="number">03</span><h3>Purchase planning</h3><p>Prioritize what to order and when.</p></article></section>
    <section class="public-scope" id="how-it-works"><h2>From history to an informed decision</h2><p>Validate the data, compare forecasts chronologically and review the resulting stock recommendations. The local dashboard reads existing outputs, opening a screen never trains a model or sends an order.</p></section>
    <footer class="public-footer" id="about">StockWise · Inventory & sales forecasting · Ruppin academic project 23. Synthetic data; no production authentication or supplier integration.</footer></main>`;
}
function signin() {
  return `<main class="login-layout"><section class="login-art">${brand()}<h1>Manage your inventory<br>smarter with StockWise.</h1><p class="muted">One workspace for inventory, forecasts and purchasing decisions.</p><div class="notice">Academic prototype · The local application does not implement accounts or authentication.</div><a href="#home">Back to project home</a></section><section class="login-panel"><div class="login-card">${brand()}<h1>Welcome back!</h1><p>Explore the local StockWise demonstration.</p><label>Email address<input type="email" placeholder="Not collected in this prototype" disabled autocomplete="off"></label><label>Password<input type="password" placeholder="Not collected in this prototype" disabled autocomplete="off"></label><div class="login-meta"><span>Accounts are not enabled</span><a href="#settings">View scope</a></div><a class="primary" href="#overview">Open demo workspace</a><p>Account creation and password recovery are planned, not implemented.</p><small>Prototype only · no live authentication · no credentials are sent or stored.</small></div></section></main>`;
}

function drawChart(data, from, to) {
  const actual=data.history.filter(r=>r.date>=from&&r.date<=to).map(r=>({date:r.date,value:Number(r.units_sold)}));
  const predicted=data.forecast.filter(r=>r.date>=from&&r.date<=to).map(r=>({date:r.date,value:Number(r.predicted_units_sold)}));
  const combined=[...actual,...predicted];
  if(!combined.length)return '<div class="notice">No saved values exist within this date range. Choose a range between June and October 2026.</div>';
  const W=674,H=180,L=42,R=12,T=12,B=27, yBase=H-B;
  const min=Date.parse(from+'T00:00:00Z'),max=Math.max(min+86400000,Date.parse(to+'T00:00:00Z'));
  const yMax=Math.max(1,...combined.map(r=>r.value))*1.08;
  const x=d=>L+(Date.parse(d+'T00:00:00Z')-min)/(max-min)*(W-L-R),y=v=>yBase-v/yMax*(yBase-T);
  const line=rows=>rows.map((r,i)=>`${i?'L':'M'}${x(r.date).toFixed(2)},${y(r.value).toFixed(2)}`).join(' ');
  const grid=Array.from({length:5},(_,i)=>{const value=yMax*i/4,yy=y(value);return `<line x1="${L}" x2="${W-R}" y1="${yy}" y2="${yy}" stroke="#dde7f3"/><text x="${L-7}" y="${yy+3}" text-anchor="end" fill="#60738f" font-size="10">${number(value,0)}</text>`;}).join('');
  const ticks=Array.from({length:5},(_,i)=>{const stamp=min+(max-min)*i/4, date=new Date(stamp),label=date.toLocaleDateString('en-GB',{month:'short',day:'numeric',timeZone:'UTC'});return `<text x="${L+(W-L-R)*i/4}" y="${H-4}" text-anchor="${i===0?'start':i===4?'end':'middle'}" fill="#60738f" font-size="10">${e(label)}</text>`;}).join('');
  const fill=actual.length?`<path d="${line(actual)} L${x(actual.at(-1).date)},${yBase} L${x(actual[0].date)},${yBase} Z" fill="#dcebfc" opacity=".85"/>`:'';
  const cut=Date.parse(data.as_of+'T00:00:00Z'),separator=cut>min&&cut<max?`<line x1="${x(data.as_of)}" x2="${x(data.as_of)}" y1="${T}" y2="${yBase}" stroke="#60738f" opacity=".5" stroke-dasharray="3 4"/>`:'';
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Historical and forecast sales from ${e(from)} to ${e(to)}"><title>Daily sales: observed history and saved forecast</title><desc>Solid blue is observed sales. Dashed green is the model forecast; no holdout truth is available.</desc>${grid}${fill}${separator}${actual.length?`<path d="${line(actual)}" stroke="#387ac8" stroke-width="2.4" fill="none"/>`:''}${predicted.length?`<path d="${line(predicted)}" stroke="#19785f" stroke-width="2.4" stroke-dasharray="6 4" fill="none"/>`:''}${ticks}</svg>`;
}
async function getForecast(row) {
  const key=pairKey(row);
  if(!state.forecasts.has(key))state.forecasts.set(key,api(`/api/forecast?store=${encodeURIComponent(row.store_id)}&product=${encodeURIComponent(row.product_id)}`).catch(error=>{state.forecasts.delete(key);throw error;}));
  return state.forecasts.get(key);
}
async function loadChart(renderId) {
  const row=selectedPair(); if(!row)return;
  try {
    const data=await getForecast(row);
    if(renderId!==state.renderId)return;
    const chart=$('#active-chart');if(!chart)return;
    let from=state.from,to=state.to;
    if(state.route==='overview'||state.route==='home'){from='2026-08-18';to='2026-09-14';}
    chart.innerHTML=drawChart(data,from,to);chart.removeAttribute('role');
    if(state.route==='forecast'){
      const daily=$('#forecast-table');if(daily)daily.innerHTML=table(['Date','Forecast units','Evaluation status'],data.forecast.slice(0,7).map(r=>[e(r.date),number(r.predicted_units_sold,2),'Closed holdout · truth unavailable']),'First seven forecast days');
    }
  }catch(error){if(renderId!==state.renderId)return;const chart=$('#active-chart');if(chart)chart.innerHTML=`<div class="notice warning" role="alert">${e(error.message)} <button class="text-button" data-action="retry-chart">Retry chart</button></div>`;const daily=$('#forecast-table');if(daily)daily.textContent='Forecast data unavailable. No values have been substituted.';}
}
function render() {
  const route=state.route, publicRoute=route==='home'||route==='signin';
  const renderId=++state.renderId;
  $('#app').hidden=publicRoute;$('#public-view').hidden=!publicRoute;
  document.body.classList.toggle('compact-density',state.density==='compact');
  document.title=`${TITLES[route]} · StockWise`;
  if(publicRoute){$('#public-view').innerHTML=route==='home'?home():signin();if(route==='home'&&state.meta)loadChart(renderId);return;}
  document.querySelectorAll('#navigation a').forEach(a=>{if(a.dataset.page===route)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  const view=$('#view');view.setAttribute('aria-busy',String(state.loading));
  if(state.loading){view.innerHTML='<div class="state-card" role="status"><h1>Loading workspace</h1><p>Reading the local demonstration outputs. Metrics will appear only after the request succeeds.</p><div class="skeleton"></div><div class="skeleton short"></div></div>';return;}
  if(state.error){view.innerHTML=`<div class="state-card" role="alert"><span class="badge low">Data unavailable</span><h1>The workspace needs its local data</h1><p>${e(state.error)}</p><p>From the project directory, run <code>python prepare_demo.py</code> using your project environment. Then retry this page. Do not enter passwords or upload credentials.</p><button type="button" class="primary" data-action="retry">Retry loading data</button></div>`;return;}
  const renderers={overview,inventory,forecast,purchase,performance,branches,settings};
  view.innerHTML=renderers[route]();
  $('#alert-count').textContent=`(${state.rows.filter(r=>statusOf(r)!=='healthy').length})`;
  $('#workspace-footer').textContent=`LOCAL DEMO · Synthetic data · Snapshot ${state.meta.as_of} · No supplier orders are sent. Source product and branch names are preserved.`;
  if(route==='overview'||route==='forecast')loadChart(renderId);
}
function readRoute() {
  const value=location.hash.slice(1).split('?')[0]||'overview';state.route=TITLES[value]?value:'overview';state.page=1;
  document.body.classList.remove('nav-open');$('.menu-toggle').setAttribute('aria-expanded','false');render();
}
function navigate(route) { if(state.route===route){render();}else{location.hash=route;} }
function resetFilters() { Object.assign(state,{store:'',product:'',category:'',status:'',query:'',page:1,onlyOrders:false});$('#global-search').value=''; }
async function loadAll() {
  state.loading=true;state.error='';state.forecasts.clear();render();
  try{
    const [meta,rows,performance]=await Promise.all([api('/api/meta'),api('/api/inventory'),api('/api/performance')]);
    if(!meta.stores?.length||!meta.products?.length||!rows.length)throw new Error('The local outputs contain no usable products or branches.');
    Object.assign(state,{meta,rows,performance});state.to=meta.forecast_end;
  }catch(error){state.error=error.message;}finally{state.loading=false;render();}
}
function openDetails(key) {
  const row=state.rows.find(r=>pairKey(r)===key);if(!row)return;
  const blocked=isBlocked(row),quantity=Number(row.recommended_units);
  $('#details-title').textContent=blocked?'Recommendation blocked':'Purchase recommendation';
  $('#details-content').innerHTML=`<p dir="auto"><strong>${e(row.product_name_he)} · ${e(row.city_he)}</strong> <span class="muted">${e(row.product_id)} / ${e(row.store_id)}</span></p>
    <div class="notice ${blocked?'blocked':''}">${blocked?'No trusted purchase quantity is shown. Reported in-transit stock differs from open purchase orders. Reconcile the source data before using an automated recommendation.':quantity>0?`Suggested purchase: ${number(quantity)} units in packs of ${number(row.order_pack_size)}. Review the suggestion before taking any action.`:'No order is recommended at this snapshot. This is a model output, not a guarantee of future availability.'}</div>
    <dl class="definition-grid">${[['On-hand units',number(row.closing_stock_units)],['Reported in transit',number(row.in_transit_units)],['Open-order units',number(row.pending_orders_units)],['Lead time',number(row.nominal_lead_time_days)+' days'],['Forecast over lead time',number(row.lead_demand,2)],['Safety stock',number(row.safety_stock,2)],['Reorder point',number(row.reorder_point,2)],['Inventory position',number(row.inventory_position,2)],['Target stock',number(row.target_stock,2)],['Suggested order date',blocked?'—':row.recommended_order_date||'—'],['Expected arrival',blocked?'—':row.expected_arrival_date||'—'],['Estimated purchase cost',blocked?'—':amount(row.estimated_purchase_cost_ils)]].map(([k,v])=>`<div><dt>${e(k)}</dt><dd>${e(v)}</dd></div>`).join('')}</dl>
    <details><summary>Source explanation and warnings</summary><p dir="auto">${e(row.reason_he)}</p><p dir="auto">${e(row.warnings_he||'No additional source warnings.')}</p></details>
    <div class="link-group"><button class="primary" data-open-forecast="${e(pairKey(row))}">View forecast</button>${blocked?'<button class="secondary" data-action="quality">Review data checks</button>':''}</div><small>Local planning output only. This dialog does not create or send purchase orders.</small>`;
  $('#details-dialog').showModal();
}
function csvDownload(filename, rows) {
  if(!rows.length)return;
  const fields=Object.keys(rows[0]);
  const cell=value=>{let text=String(value??'');if(typeof value==='string'&&/^[\s]*[=+@-]/.test(text))text="'"+text;return '"'+text.replace(/"/g,'""')+'"';};
  const content='\ufeff'+[fields.map(cell).join(','),...rows.map(row=>fields.map(key=>cell(row[key])).join(','))].join('\r\n');
  const url=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download=filename;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function action(name) {
  if(name==='clear'){resetFilters();render();}
  else if(name==='prev'){state.page=Math.max(1,state.page-1);render();}
  else if(name==='next'){state.page++;render();}
  else if(name==='retry'){await loadAll();}
  else if(name==='retry-chart'){loadChart(state.renderId);}
  else if(name==='alerts'){resetFilters();state.status='attention';navigate('inventory');}
  else if(name==='quality'){if($('#details-dialog').open)$('#details-dialog').close();navigate('performance');setTimeout(()=>$('#quality-section')?.scrollIntoView({block:'start'}),50);}
  else if(name==='dates'){
    const from=$('#from').value,to=$('#to').value;
    if(!from||!to||from>to){$('#date-error').textContent='Choose a valid start date not later than the end date.';return;}
    if(from<'2026-06-01'||to>state.meta.forecast_end){$('#date-error').textContent='Choose dates within the available history and forecast.';return;}
    state.from=from;state.to=to;render();
  }else if(name==='reset-dates'){state.from='2026-06-01';state.to=state.meta.forecast_end;render();}
  else if(name==='export-inventory'){csvDownload('stockwise_inventory.csv',filteredRows().map(r=>({store_id:r.store_id,city:r.city_he,product_id:r.product_id,product:r.product_name_he,category:r.category_he,on_hand:r.closing_stock_units,in_transit:r.in_transit_units,forecast_7d:r.forecast_7d,display_status:LABELS[statusOf(r)]})));}
  else if(name==='export-purchase'){let rows=filteredRows();if(state.onlyOrders)rows=rows.filter(r=>!isBlocked(r)&&Number(r.recommended_units)>0);csvDownload('stockwise_purchase_plan.csv',rows.map(r=>({store_id:r.store_id,product_id:r.product_id,supplier:r.supplier_name_he,blocked:isBlocked(r),recommended_units:isBlocked(r)?'':r.recommended_units,order_date:isBlocked(r)?'':r.recommended_order_date,expected_arrival:isBlocked(r)?'':r.expected_arrival_date,source_reason:r.reason_he,source_warnings:r.warnings_he})));}
  else if(name==='export-metrics'){csvDownload('stockwise_validation_metrics.csv',state.performance.metrics.filter(r=>Number(r.fold)===state.fold));}
  else if(name==='export-forecast'){try{const row=selectedPair(),data=await getForecast(row);csvDownload(`stockwise_forecast_${row.store_id}_${row.product_id}.csv`,data.forecast.map(r=>({date:r.date,store_id:row.store_id,product_id:row.product_id,predicted_units_sold:r.predicted_units_sold})));}catch(error){const box=$('#date-error');if(box)box.textContent=error.message;}}
}
document.addEventListener('click',event=>{
  const target=event.target.closest('[data-action],[data-detail],[data-open-forecast],[data-branch],[data-scroll]');if(!target)return;
  event.preventDefault();
  if(target.dataset.action){action(target.dataset.action);}
  else if(target.dataset.detail){openDetails(target.dataset.detail);}
  else if(target.dataset.openForecast){const [store,product]=target.dataset.openForecast.split('|');Object.assign(state,{store,product});if($('#details-dialog').open)$('#details-dialog').close();navigate('forecast');}
  else if(target.dataset.branch){resetFilters();state.store=target.dataset.branch;navigate('inventory');}
  else if(target.dataset.scroll){document.getElementById(target.dataset.scroll)?.scrollIntoView({behavior:'smooth'});}
});
document.addEventListener('change',event=>{
  const target=event.target;
  if(['store','product','category','status'].includes(target.id)){state[target.id]=target.value;state.page=1;render();}
  else if(target.id==='onlyorders'){state.onlyOrders=target.checked;state.page=1;render();}
  else if(target.id==='fold'){state.fold=Number(target.value);render();}
  else if(target.id==='density'){state.density=target.value;try{localStorage.setItem('stockwise-density',state.density);}catch(_){}render();}
});
let searchTimer;
document.addEventListener('input',event=>{
  if(!['global-search','table-search'].includes(event.target.id))return;
  const input=event.target,id=input.id,value=input.value;
  clearTimeout(searchTimer);searchTimer=setTimeout(()=>{state.query=value;state.page=1;$('#global-search').value=value;if(state.route!=='inventory'&&state.route!=='purchase')navigate('inventory');else{render();if(id==='table-search'){const next=$('#table-search');next?.focus();}}},180);
});
$('#global-search-form').addEventListener('submit',event=>{event.preventDefault();clearTimeout(searchTimer);const query=$('#global-search').value.trim().toLowerCase();if(query==='reports'||query==='report'){state.query='';navigate('performance');}else{state.query=$('#global-search').value;state.page=1;navigate('inventory');}});
$('#notifications').addEventListener('click',()=>action('alerts'));
$('.menu-toggle').addEventListener('click',()=>{const open=document.body.classList.toggle('nav-open');$('.menu-toggle').setAttribute('aria-expanded',String(open));});
$('#close-dialog').addEventListener('click',()=>$('#details-dialog').close());
$('#details-dialog').addEventListener('click',event=>{if(event.target===$('#details-dialog')){const r=event.target.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)event.target.close();}});
window.addEventListener('hashchange',readRoute);
readRoute();loadAll();
