// ── System: Health Check Tests ───────────────────────────────────────
pm.test('Returns 200 OK', function () {
    pm.response.to.have.status(200);
});
pm.test('Status is ok', function () {
    const json = pm.response.json();
    pm.expect(json.status).to.eql('ok');
    console.log('App:', json.app, '| Env:', json.env);
});
