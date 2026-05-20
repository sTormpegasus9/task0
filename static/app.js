/**
 * GreenPack EPR Frontend Application Logic
 * Implements strict error handling, state management, and API integration.
 */

const API_BASE_URL = 'http://127.0.0.1:8000';

// --- UI Utility Functions ---

/**
 * Displays a toast notification.
 * @param {string} message 
 * @param {'success' | 'error'} type 
 */
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s cubic-bezier(0.4, 0, 0.2, 1) forwards';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

/**
 * Toggles button loading state.
 * @param {HTMLButtonElement} btn 
 * @param {boolean} isLoading 
 */
function setLoading(btn, isLoading) {
    const textSpan = btn.querySelector('.btn-text');
    const spinner = btn.querySelector('.spinner');

    if (isLoading) {
        btn.disabled = true;
        if (textSpan) textSpan.style.opacity = '0';
        if (spinner) spinner.classList.remove('hidden');
    } else {
        btn.disabled = false;
        if (textSpan) textSpan.style.opacity = '1';
        if (spinner) spinner.classList.add('hidden');
    }
}

// --- Navigation Logic ---
document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        // Remove active class from all
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));

        // Add active to clicked
        const targetId = e.target.getAttribute('data-target');
        e.target.classList.add('active');
        document.getElementById(targetId).classList.add('active');
    });
});

// --- View 1: Submit Declaration ---
document.getElementById('form-submit').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const btn = document.getElementById('btn-submit');

    const payload = {
        producer_id: form.producer_id.value.trim(),
        month: form.month.value.trim(),
        declared_quantities_kg: {
            rigid_plastic: parseFloat(form.rigid_plastic_kg.value),
            flexible_plastic: parseFloat(form.flexible_plastic_kg.value),
            multilayer_plastic: parseFloat(form.multilayer_plastic_kg.value)
        }
    };

    try {
        setLoading(btn, true);
        const res = await fetch(`${API_BASE_URL}/submit/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await res.json();

        if (!res.ok) {
            const errMsg = typeof data.detail === 'string'
                ? data.detail
                : Array.isArray(data.detail)
                    ? data.detail.map(e => e.msg).join(', ')
                    : 'Failed to submit declaration';
            throw new Error(errMsg);
        }

        showToast(`Success! Record ID: ${data.record_id.split('-')[0]}...`);
        form.reset();
        // Restore default values for demo convenience
        form.producer_id.value = 'GP-001';

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        setLoading(btn, false);
    }
});

// --- View 2: ERP Reconciliation ---
document.getElementById('form-summary').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('btn-summary');
    const producer_id = document.getElementById('summary-producer-id').value.trim();
    const month = document.getElementById('summary-month').value.trim();
    const resultsContainer = document.getElementById('summary-results');

    try {
        setLoading(btn, true);
        resultsContainer.classList.add('hidden'); // Hide previous results

        const res = await fetch(`${API_BASE_URL}/summary/${producer_id}/${month}`);
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || 'Failed to fetch summary');
        }

        // Render Results
        const isCompliant = data.reconciliation_data.overall_status === 'COMPLIANT';
        const banner = document.getElementById('summary-status-banner');

        banner.className = `status-banner ${isCompliant ? 'status-compliant' : 'status-discrepancy'}`;
        banner.innerHTML = isCompliant
            ? '✅ Status: Fully Compliant (Within 5% Variance)'
            : '⚠️ Status: Discrepancies Found';

        document.getElementById('summary-narrative').textContent = data.llm_narrative;

        const tbody = document.getElementById('summary-table-body');
        tbody.innerHTML = '';

        for (const [matType, details] of Object.entries(data.reconciliation_data.details)) {
            const tr = document.createElement('tr');

            const diffSign = details.difference_kg > 0 ? '+' : '';
            const statusBadge = details.flagged
                ? `<span class="badge flagged">Flagged (>5%)</span>`
                : `<span class="badge ok">OK</span>`;

            tr.innerHTML = `
                <td style="text-transform: capitalize;">${matType}</td>
                <td>${details.declared_kg.toLocaleString()}</td>
                <td>${details.procured_kg.toLocaleString()}</td>
                <td style="color: ${details.difference_kg < 0 ? 'var(--error)' : 'inherit'}">
                    ${diffSign}${details.difference_kg.toLocaleString()} (${details.difference_percent}%)
                </td>
                <td>${statusBadge}</td>
            `;
            tbody.appendChild(tr);
        }

        resultsContainer.classList.remove('hidden');
        showToast('Reconciliation complete');

    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        setLoading(btn, false);
    }
});

// --- View 3: Knowledge Base (RAG) ---
document.getElementById('form-ask').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const input = document.getElementById('ask-question');
    const btn = document.getElementById('btn-ask');
    const history = document.getElementById('chat-history');
    const question = input.value.trim();

    if (!question) return;

    // Append User Message
    const userMsg = document.createElement('div');
    userMsg.className = 'chat-message user';
    userMsg.innerHTML = `<div class="message-content">${escapeHTML(question)}</div>`;
    history.appendChild(userMsg);

    input.value = '';
    history.scrollTop = history.scrollHeight;

    try {
        setLoading(btn, true);

        const res = await fetch(`${API_BASE_URL}/ask/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question })
        });

        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'QA failed');

        // Append System Response
        const sysMsg = document.createElement('div');
        sysMsg.className = 'chat-message system';

        let citationsHTML = '';
        if (data.citations && data.citations.length > 0) {
            citationsHTML = `<div class="citations-box">
                <strong>Sources:</strong><br>
                ${data.citations.map(c => `• ${c.source}`).join('<br>')}
            </div>`;
        }

        sysMsg.innerHTML = `
            <div class="message-content">
                ${escapeHTML(data.answer).replace(/\n/g, '<br>')}
                ${citationsHTML}
            </div>
        `;
        history.appendChild(sysMsg);

    } catch (err) {
        const errMsg = document.createElement('div');
        errMsg.className = 'chat-message system';
        errMsg.innerHTML = `<div class="message-content" style="color: var(--error)">Error: ${escapeHTML(err.message)}</div>`;
        history.appendChild(errMsg);
    } finally {
        setLoading(btn, false);
        history.scrollTop = history.scrollHeight;
    }
});

// Basic XSS protection
function escapeHTML(str) {
    return str.replace(/[&<>'"]/g,
        tag => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            "'": '&#39;',
            '"': '&quot;'
        }[tag] || tag)
    );
}
