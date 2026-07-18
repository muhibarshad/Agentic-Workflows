// ── Auth: Signup Tests ───────────────────────────────────────────────
if (pm.response.code === 201) {
    const json = pm.response.json();

    // Auto-save token
    pm.environment.set('access_token', json.access_token);
    console.log('✅ Token saved to environment: access_token');

    // Auto-save user_id
    if (json.user && json.user.id) {
        pm.environment.set('user_id', json.user.id);
        console.log('✅ User ID saved:', json.user.id);
    }

    pm.test('Signup returns 201 Created', function () {
        pm.response.to.have.status(201);
    });
    pm.test('Response has access_token', function () {
        pm.expect(json).to.have.property('access_token');
    });
    pm.test('Response has user object', function () {
        pm.expect(json).to.have.property('user');
        pm.expect(json.user).to.have.property('id');
        pm.expect(json.user).to.have.property('email');
    });
} else {
    console.warn('⚠️  Signup did not return 201. Token NOT saved.');
}
