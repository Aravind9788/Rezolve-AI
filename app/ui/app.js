const API_BASE = window.location.origin;

let sessionWeb = "web-sim-" + Math.random().toString(36).substring(2, 10);
let sessionWA = "9198765" + Math.floor(10000 + Math.random() * 90000);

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
        const targetSession = isWeb ? sessionWeb : sessionWA;
        const res = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: query, session_id: targetSession })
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
        statusEl.textContent = 'Please select at least one document.';
        statusEl.className = 'status-badge error';
        statusEl.style.display = 'block';
        return;
    }

    const fd = new FormData();
    for (let i = 0; i < fi.files.length; i++) {
        fd.append('files', fi.files[i]);
    }

    btn.disabled = true;
    statusEl.textContent = `Ingesting ${fi.files.length} document(s) directly into vector RAM...`;
    statusEl.className = 'status-badge loading';
    statusEl.style.display = 'block';

    try {
        const res = await fetch(`${API_BASE}/admin/upload-document`, { method: 'POST', body: fd });
        const data = await res.json();
        if (res.ok) {
            statusEl.textContent = '✓ ' + (data.message || 'Indexed successfully.');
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
    statusEl.textContent = `Crawling ${url} and building hybrid vectors...`;
    statusEl.className = 'status-badge loading';
    statusEl.style.display = 'block';

    try {
        const res = await fetch(`${API_BASE}/admin/scrape`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url })
        });
        const data = await res.json();
        if (res.ok) {
            statusEl.textContent = '✓ ' + (data.message || 'Scraped successfully.');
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
