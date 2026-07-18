// ── Auth: Get Me Tests ───────────────────────────────────────────────
pm.test('Returns 200 OK', function () {
    pm.response.to.have.status(200);
});
pm.test('Response has user id, email, full_name', function () {
    const json = pm.response.json();
    pm.expect(json).to.have.property('id');
    pm.expect(json).to.have.property('email');
    pm.expect(json).to.have.property('full_name');
    pm.expect(json).to.have.property('is_active');
});
