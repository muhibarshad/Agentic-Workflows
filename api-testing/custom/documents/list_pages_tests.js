// ── Documents: List Pages Tests ──────────────────────────────────────
pm.test('Returns 200 OK', function () {
    pm.response.to.have.status(200);
});
pm.test('Response has items array and count', function () {
    const json = pm.response.json();
    pm.expect(json).to.have.property('items');
    pm.expect(json).to.have.property('count');
});

// Auto-save first page_id if available
const json = pm.response.json();
if (json.items && json.items.length > 0) {
    pm.environment.set('page_id', json.items[0].id);
    console.log('✅ page_id saved:', json.items[0].id);
}
