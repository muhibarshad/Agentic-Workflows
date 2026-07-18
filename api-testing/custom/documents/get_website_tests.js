// ── Documents: Get Website Tests ─────────────────────────────────────
pm.test('Returns 200 OK', function () {
    pm.response.to.have.status(200);
});
pm.test('Website ID matches requested ID', function () {
    const json = pm.response.json();
    pm.expect(json.id).to.eql(pm.environment.get('website_id'));
});
