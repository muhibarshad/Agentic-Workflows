// ── Chat: Ask Question Pre-request ───────────────────────────────────
const token = pm.environment.get('access_token');
const wid   = pm.environment.get('website_id');

if (!token) {
    console.error('❌ access_token missing. Run Login first!');
}
if (!wid) {
    console.warn('⚠️  website_id not set. Create & ingest a website first.');
} else {
    // Dynamically inject website_id into the request body
    const body = JSON.parse(pm.request.body.raw);
    body.website_id = wid;
    pm.request.body.raw = JSON.stringify(body, null, 2);
    console.log('✅ Injected website_id:', wid);
}
