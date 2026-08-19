const API_BASE = window.location.origin;

let sandboxSessionId = "sandbox-" + Math.random().toString(36).substring(2, 10);

function switchSimulator(mode) {
    document.getElementById('tab-web').classList.toggle('active', mode === 'web');
    document.getElementById('tab-wa').classList.toggle('active', mode === 'wa');
    document.getElementById('pane-web').classList.toggle('active', mode === 'web');
    document.getElementById('pane-wa').classList.toggle('active', mode === 'wa');
}

function handleKey(e, mode) {
    if (e.key === 'Enter') {
        e.preventDefault();
        sendChatMessage(mode);
    }
}

function fillAndSend(mode, text) {
    const input = document.getElementById(mode === 'web' ? 'web-input' : 'wa-input');
    input.value = text;
    sendChatMessage(mode);
}

function escapeHTML(str) {
    const d = document.createElement('div');
    d.appendChild(document.createTextNode(str));
    return d.innerHTML;
}

function formatMarkdown(text) {
    text = escapeHTML(text);
    text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');
    text = text.replace(/^[\-\*] (.+)$/gm, '<li>$1</li>');
    text = text.replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>');
    text = text.replace(/\n/g, '<br>');
    return text;
}

function getTimestamp() {
    return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

async function sendChatMessage(mode) {
    const isWeb = mode === 'web';
    const input = document.getElementById(isWeb ? 'web-input' : 'wa-input');
    const chatBody = document.getElementById(isWeb ? 'web-chat-body' : 'wa-chat-body');
    const query = input.value.trim();
    if (!query) return;

    input.value = '';
    const ts = getTimestamp();

    if (isWeb) {
        chatBody.insertAdjacentHTML('beforeend', `
            <div class="msg-bubble-wrap user">
                <div class="bubble-txt">${escapeHTML(query)}</div>
            </div>`);
    } else {
        chatBody.insertAdjacentHTML('beforeend', `
            <div class="wa-bubble-wrap user">
                <div class="wa-bubble">${escapeHTML(query)}</div>
                <div class="wa-time-row"><span>${ts}</span> <span>✓✓</span></div>
            </div>`);
    }
    chatBody.scrollTop = chatBody.scrollHeight;

    const typingId = 'typing-' + Date.now();
    if (isWeb) {
        chatBody.insertAdjacentHTML('beforeend', `
            <div class="msg-bubble-wrap ai" id="${typingId}">
                <div class="bubble-txt" style="color:var(--text-muted); font-style:italic;">Thinking...</div>
            </div>`);
    } else {
        chatBody.insertAdjacentHTML('beforeend', `
            <div class="wa-bubble-wrap ai" id="${typingId}">
                <div class="wa-bubble" style="color:#6B7280; font-style:italic;">typing...</div>
            </div>`);
    }
    chatBody.scrollTop = chatBody.scrollHeight;

    try {
        const res = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: query, session_id: sandboxSessionId })
        });
        const data = await res.json();
        document.getElementById(typingId)?.remove();

        const formatted = formatMarkdown(data.answer || data.detail || 'Service response received.');

        if (isWeb) {
            chatBody.insertAdjacentHTML('beforeend', `
                <div class="msg-bubble-wrap ai">
                    <div class="bubble-txt">${formatted}</div>
                </div>`);
        } else {
            chatBody.insertAdjacentHTML('beforeend', `
                <div class="wa-bubble-wrap ai">
                    <div class="wa-bubble">${formatted}</div>
                    <div class="wa-time-row"><span>${getTimestamp()}</span></div>
                </div>`);
        }
    } catch (err) {
        document.getElementById(typingId)?.remove();
        const errHtml = 'Unable to reach backend server.';
        if (isWeb) {
            chatBody.insertAdjacentHTML('beforeend', `<div class="msg-bubble-wrap ai"><div class="bubble-txt" style="color:#DC2626;">${errHtml}</div></div>`);
        } else {
            chatBody.insertAdjacentHTML('beforeend', `<div class="wa-bubble-wrap ai"><div class="wa-bubble" style="color:#DC2626;">${errHtml}</div></div>`);
        }
    }
    chatBody.scrollTop = chatBody.scrollHeight;
}

async function handleDocumentUpload() {
    const fi = document.getElementById('multi-file-input');
    const statusEl = document.getElementById('upload-status');
    const btn = document.getElementById('btn-upload-docs');

    if (!fi.files.length) {
        statusEl.textContent = 'Please select at least one document (PDF, DOCX, TXT, MD, Images).';
        statusEl.className = 'status-badge error';
        statusEl.style.display = 'block';
        return;
    }

    const fd = new FormData();
    for (let i = 0; i < fi.files.length; i++) {
        fd.append('files', fi.files[i]);
    }
    fd.append('session_id', sandboxSessionId);

    btn.disabled = true;
    statusEl.textContent = `Parsing & embedding ${fi.files.length} document(s) in session RAM...`;
    statusEl.className = 'status-badge loading';
    statusEl.style.display = 'block';

    try {
        const res = await fetch(`${API_BASE}/admin/upload-document`, { method: 'POST', body: fd });
        const data = await res.json();
        if (res.ok) {
            statusEl.textContent = '✓ ' + (data.message || 'Indexed in session RAM.');
            statusEl.className = 'status-badge success';
        } else {
            statusEl.textContent = data.detail || 'Upload failed.';
            statusEl.className = 'status-badge error';
        }
    } catch (e) {
        statusEl.textContent = 'Connection error occurred.';
        statusEl.className = 'status-badge error';
    } finally {
        btn.disabled = false;
        fi.value = '';
    }
}

async function handleWebScrape() {
    const urlInput = document.getElementById('scrape-url-input');
    const statusEl = document.getElementById('scrape-status');
    const btn = document.getElementById('btn-scrape-url');
    const url = urlInput.value.trim();

    if (!url) {
        statusEl.textContent = 'Please enter a valid website URL.';
        statusEl.className = 'status-badge error';
        statusEl.style.display = 'block';
        return;
    }

    btn.disabled = true;
    statusEl.textContent = `Crawling ${url} and building hybrid vectors in session RAM...`;
    statusEl.className = 'status-badge loading';
    statusEl.style.display = 'block';

    try {
        const res = await fetch(`${API_BASE}/admin/scrape`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url, session_id: sandboxSessionId })
        });
        const data = await res.json();
        if (res.ok) {
            statusEl.textContent = '✓ ' + (data.message || 'Scraped into session RAM.');
            statusEl.className = 'status-badge success';
        } else {
            statusEl.textContent = data.detail || 'Scraping failed.';
            statusEl.className = 'status-badge error';
        }
    } catch (e) {
        statusEl.textContent = 'Connection error occurred.';
        statusEl.className = 'status-badge error';
    } finally {
        btn.disabled = false;
        urlInput.value = '';
    }
}

async function resetSandbox() {
    const oldSession = sandboxSessionId;
    sandboxSessionId = "sandbox-" + Math.random().toString(36).substring(2, 10);
    
    try {
        fetch(`${API_BASE}/admin/clear-session?session_id=${oldSession}`, { method: 'POST' });
    } catch (e) {}

    const webBody = document.getElementById('web-chat-body');
    if (webBody) {
        webBody.innerHTML = `
            <div class="msg-bubble-wrap ai">
                <div class="bubble-txt">
                    <strong>Sandbox Cleared! 🧹</strong> Your session documents have been wiped from memory. Upload new documents or enter a website URL above to test.
                </div>
            </div>`;
    }

    const waBody = document.getElementById('wa-chat-body');
    if (waBody) {
        waBody.innerHTML = `
            <div class="wa-bubble-wrap ai">
                <div class="wa-bubble">
                    <strong>Sandbox Reset! 🧹</strong> Ready for fresh document testing.
                </div>
                <div class="wa-time-row"><span>Just now</span></div>
            </div>`;
    }

    const upStatus = document.getElementById('upload-status');
    if (upStatus) {
        upStatus.textContent = '✓ Session Sandbox reset. Please upload a new file to test.';
        upStatus.className = 'status-badge success';
        upStatus.style.display = 'block';
        setTimeout(() => { upStatus.style.display = 'none'; }, 4000);
    }
    const scrStatus = document.getElementById('scrape-status');
    if (scrStatus) { scrStatus.style.display = 'none'; }
}

window.addEventListener('beforeunload', function() {
    if (sandboxSessionId) {
        navigator.sendBeacon(`${API_BASE}/admin/clear-session?session_id=${sandboxSessionId}`);
    }
});

function bookSetupEmail() {
    const subject = encodeURIComponent("Inquiry for Nexus AI Setup (Web + WhatsApp)");
    const body = encodeURIComponent(
        "Hi Aravind,\n\n" +
        "I am interested in setting up Nexus AI for my business.\n\n" +
        "Company Name:\n" +
        "Industry (Hospital / Real Estate / B2B / Retail / Other):\n" +
        "Contact Number:\n" +
        "Key Requirements & Documents:\n\n" +
        "Looking forward to hearing from you."
    );
    window.location.href = `mailto:aravindsumathi97@gmail.com?subject=${subject}&body=${body}`;
}
