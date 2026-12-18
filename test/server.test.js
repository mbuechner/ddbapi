const { test } = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { once } = require('node:events');

test('readiness and Swagger assets at the root and behind a proxy', { timeout: 15000 }, async t => {
    const server = spawn(process.execPath, ['server.js'], {
        env: { ...process.env, PORT: '8080', BASE_PATH: 'app/ddbapi/', LOG_LEVEL: 'info' },
        stdio: ['ignore', 'pipe', 'inherit']
    });
    t.after(() => server.kill());
    const [startup] = await once(server.stdout, 'data', { signal: t.signal });
    assert.match(startup.toString(), /ddbapi server listening/);

    const get = path => fetch('http://127.0.0.1:8080' + path, { redirect: 'manual' });
    const health = await get('/health');
    assert.equal(health.status, 200);
    assert.equal(await health.text(), 'OK');

    for (const prefix of ['', '/app/ddbapi']) {
        const page = await get(prefix + '/');
        assert.equal(page.status, 200);
        assert.match(await page.text(), /SwaggerUIBundle/);
        for (const asset of ['swagger-ui/swagger-ui.css', 'scripts/ddb-plugins.js']) {
            const response = await get(prefix + '/' + asset);
            assert.equal(response.status, 200);
            assert.ok((await response.text()).length);
        }
    }
    const redirect = await get('/app/ddbapi?x=1');
    assert.equal(redirect.status, 308);
    assert.equal(redirect.headers.get('location'), '/app/ddbapi/?x=1');
});
