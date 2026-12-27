/* Storage-aware settings renderer, loaded after app.js in the existing vanilla UI.
   This replaces only its global settings renderer; all other screens stay untouched.
   The server supplies the backend label, so legacy rollback is never labelled SQL Server. */
'use strict';
settings = function storageSettings() {
  const meta = state.meta;
  return heading('Account & workspace', 'Registered access to the configured project database.',
      '<a class="primary" href="#overview">Back to overview</a>') +
    `<div class="metrics">${metric('Runtime','Local','Python + HTML / CSS / JS')}
    ${metric('Database',meta.database_engine || 'Unavailable','Reported by the server')}
    ${metric('Forecast horizon','61 days','Saved project experiment')}
    ${metric('Access','Signed in','Server-side account session')}</div>
    <section class="panel"><h2>Your account</h2><p><strong>${e(state.user?.name)}</strong> · ${e(state.user?.email)}</p>
    <p class="description">Accounts using this database share one project workspace. Email ownership is not verified.
    Sessions expire after 30 minutes of inactivity or 8 hours in total.</p>
    <button type="button" class="secondary" data-action="logout">Sign out</button></section>
    <section class="panel table-panel"><h2>Workspace configuration</h2>
    ${table(['Setting','Value','Notes'],[
      ['Database backend',e(meta.database_engine || 'Unavailable'),'No silent fallback'],
      ['Account storage',e(meta.account_storage || 'Unavailable'),'Separate tables from retail data'],
      ['Inventory snapshot',e(meta.as_of),'Saved snapshot, not live inventory'],
      ['Decision date',e(meta.decision_date),'No supplier orders are sent'],
      ['Selected model',e(modelName(meta.model)),'Original experiment results'],
      ['Saved forecasts and reports','CSV / JSON files','Not recalculated by database migration'],
      ['Network access','127.0.0.1 only','Do not expose this development server publicly']
    ],'Read-only storage configuration')}
    <div class="filterbar"><label for="density">Display density</label><select id="density">
    ${options([['comfortable','Comfortable'],['compact','Compact']],state.density,null)}</select>
    <button class="secondary" data-action="clear">Reset filters</button></div></section>
    <section class="panel"><h2>Deployment boundaries</h2><p class="description">
    Registration and password sign-in are implemented. Public hosting, HTTPS, email verification,
    password recovery, role separation and supplier integration require separate implementation.
    Never upload database backups, account records or credentials to GitHub.</p>
    <button class="text-button" data-action="retry">Reload project results</button></section>`;
};
// A cached, already-rendered settings route should also use the new renderer.
if (!state.loading && !state.error && state.route === 'settings' && state.meta) render();
