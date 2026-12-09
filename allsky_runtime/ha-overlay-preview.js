/* Native editor adapter: explicit preview slot and restricted draft persistence. */
(() => {
    'use strict';
    const page = new URL(document.location.href);
    const preview = page.searchParams.get('preview') === 'night' ? 'night' : 'day';
    const endpoint = new URL('includes/overlayutil.php', document.baseURI);
    const user = 'overlay-ha-ZWO.json';
    const bases = new Map();
    const status = text => {
        const node = document.getElementById('ha-overlay-preview-status');
        if (node) node.textContent = text;
    };
    jQuery.ajaxPrefilter((options, original, xhr) => {
        const url = new URL(options.url, document.baseURI);
        if (url.origin !== endpoint.origin || url.pathname !== endpoint.pathname) return;
        const request = url.searchParams.get('request');
        const method = (options.type || 'GET').toUpperCase();
        if (method === 'GET') {
            url.searchParams.set('preview', preview);
            options.url = url.href;
            if (request === 'LoadOverlay' && url.searchParams.get('overlay') === user) {
                bases.delete(user);
                xhr.done(() => {
                    const base = xhr.getResponseHeader('X-Allsky-Overlay-Base');
                    const token = xhr.getResponseHeader('X-Allsky-CSRF');
                    if (/^(source|draft):[a-f0-9]{64}$/.test(base||'') && /^[a-f0-9]{64}$/.test(token||''))
                        bases.set(user,{base,token});
                });
            }
        }
        if (method !== 'POST' || request !== 'Config') return;
        const name = original.data?.overlay?.name;
        const snapshot = bases.get(name);
        if (name === user && snapshot) {
            xhr.setRequestHeader('X-Allsky-CSRF',snapshot.token);
            xhr.setRequestHeader('X-Allsky-Overlay-Base',snapshot.base);
        }
        status('Saving text and layout draft…');
        const failed = () => {
            status('Draft NOT saved. Reload the user template before retrying.');
            const config = window.oedi?.get('config');
            if (config?.selectedOverlay?.name === name) {
                config.dirty = true;
                window.oedi.get('uimanager')?.updateToolbar();
            }
        };
        xhr.done(result => {
            if (name === user && snapshot && result?.ok === true && result.staged === true &&
                /^draft:[a-f0-9]{64}$/.test(result.base||'')) {
                bases.set(user,{base:result.base,token:snapshot.token});
                status('Text and supported layout draft saved. Other changes are NOT saved; active template unchanged.');
            } else failed();
        });
        xhr.fail(failed);
    });
})();
