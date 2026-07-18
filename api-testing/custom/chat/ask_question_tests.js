// ── Chat: Ask Question Tests ─────────────────────────────────────────
if (pm.response.code === 201) {
    const json = pm.response.json();

    pm.environment.set('chat_id', json.id);
    console.log('✅ chat_id saved:', json.id);

    pm.test('Returns 201 Created', function () {
        pm.response.to.have.status(201);
    });
    pm.test('Response has question and answer', function () {
        pm.expect(json).to.have.property('question');
        pm.expect(json).to.have.property('answer');
        pm.expect(json.answer).to.be.a('string').and.not.empty;
    });
    pm.test('Response has retrieved_context field', function () {
        pm.expect(json).to.have.property('retrieved_context');
    });
}
