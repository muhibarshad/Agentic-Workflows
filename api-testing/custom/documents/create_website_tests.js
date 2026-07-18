// ── Documents: Create Website Tests ──────────────────────────────────
if (pm.response.code === 201) {
    const json = pm.response.json();

    pm.environment.set('website_id', json.id);
    console.log('✅ website_id saved:', json.id);

    pm.test('Returns 201 Created', function () {
        pm.response.to.have.status(201);
    });
    pm.test('Response has id and base_url', function () {
        pm.expect(json).to.have.property('id');
        pm.expect(json).to.have.property('base_url');
    });
}
