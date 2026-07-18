// ── Chat: History Tests ──────────────────────────────────────────────
pm.test('Returns 200 OK', function () {
    pm.response.to.have.status(200);
});
pm.test('Response has items array and count', function () {
    const json = pm.response.json();
    pm.expect(json).to.have.property('items');
    pm.expect(json).to.have.property('count');
    pm.expect(json.items).to.be.an('array');
    console.log('Total chat messages:', json.count);
});
