let categories = null;
let pollingTimer = null;

const selectL1 = document.getElementById('category-l1');
const selectL2 = document.getElementById('category-l2');
const selectL3 = document.getElementById('category-l3');
const form = document.getElementById('report-form');
const resultMsg = document.getElementById('result-message');
const taskList = document.getElementById('task-list');

// ── 类别级联 ──

async function loadCategories() {
    try {
        const res = await fetch('/api/categories');
        categories = await res.json();
        populateLevel1();
    } catch (err) {
        console.error('加载类别数据失败:', err);
        showResult('加载类别数据失败，请刷新页面重试', 'error');
    }
}

function populateSelect(selectEl, nodes) {
    selectEl.innerHTML = '';
    for (const [key, node] of Object.entries(nodes)) {
        const opt = document.createElement('option');
        opt.value = key;
        opt.textContent = node.label;
        selectEl.appendChild(opt);
    }
}

function getChildren(keyPath) {
    let node = categories;
    for (const key of keyPath) {
        if (!node || !node[key]) return null;
        node = node[key].children;
    }
    return node;
}

function populateLevel1() {
    populateSelect(selectL1, categories);
    selectL1.dispatchEvent(new Event('change'));
}

function hideSelect(selectEl) {
    selectEl.classList.add('hidden');
    selectEl.value = '';
}

function showSelect(selectEl) {
    selectEl.classList.remove('hidden');
}

selectL1.addEventListener('change', () => {
    hideSelect(selectL2);
    hideSelect(selectL3);

    const key = selectL1.value;
    if (!key) return;

    const children = getChildren([key]);
    if (!children || Object.keys(children).length === 0) return;

    populateSelect(selectL2, children);
    showSelect(selectL2);
    selectL2.dispatchEvent(new Event('change'));
});

selectL2.addEventListener('change', () => {
    hideSelect(selectL3);

    const l1 = selectL1.value;
    const l2 = selectL2.value;
    if (!l1 || !l2) return;

    const children = getChildren([l1, l2]);
    if (!children || Object.keys(children).length === 0) return;

    populateSelect(selectL3, children);
    showSelect(selectL3);
});

// ── 表单提交 ──

function showResult(msg, type) {
    resultMsg.textContent = msg;
    resultMsg.className = 'result-message ' + type;
    resultMsg.classList.remove('hidden');
}

form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const l1 = selectL1.value;
    const l2 = selectL2.value || null;
    const l3 = selectL3.value || null;
    const url = document.getElementById('report-url').value.trim();
    const count = parseInt(document.getElementById('report-count').value, 10);
    const concurrency = parseInt(document.getElementById('report-concurrency').value, 10);
    const retryCount = parseInt(document.getElementById('report-retry-count').value, 10);
    const details = document.getElementById('report-details').value.trim();

    if (!l1) { showResult('请选择举报类别', 'error'); return; }
    if (!url) { showResult('请输入要举报的网址', 'error'); return; }
    if (isNaN(count) || count < 1 || count > 1000) { showResult('举报次数需在 1 到 1000 之间', 'error'); return; }
    if (isNaN(concurrency) || concurrency < 1 || concurrency > 20) { showResult('并发数量需在 1 到 20 之间', 'error'); return; }
    if (isNaN(retryCount) || retryCount < 0 || retryCount > 10) { showResult('失败重试次数需在 0 到 10 之间', 'error'); return; }

    const categoryKey = [l1, l2, l3].filter(Boolean).join('/');

    const payload = { category: categoryKey, url, count, concurrency, retry_count: retryCount, details };

    try {
        const res = await fetch('/api/report', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (res.ok) {
            const data = await res.json();
            showResult(`任务 #${data.task_id} 已提交`, 'success');
            form.reset();
            hideSelect(selectL2);
            hideSelect(selectL3);
            setTimeout(() => selectL1.dispatchEvent(new Event('change')), 0);
            loadTasks();
        } else {
            const data = await res.json();
            showResult(data.detail || '提交失败，请重试', 'error');
        }
    } catch (err) {
        console.error('提交举报失败:', err);
        showResult('网络错误，提交失败，请重试', 'error');
    }
});

form.addEventListener('reset', () => {
    setTimeout(() => {
        hideSelect(selectL2);
        hideSelect(selectL3);
        resultMsg.classList.add('hidden');
        selectL1.dispatchEvent(new Event('change'));
    }, 0);
});

// ── 任务列表 ──

const expandedTasks = new Set();

const STATUS_MAP = {
    queued: '排队中',
    running: '执行中',
    completed: '已完成',
    cancelled: '已取消',
};

function statusClass(t) {
    if (t.status === 'running' || t.status === 'queued') return 'status-active';
    if (t.status === 'completed') {
        if (t.failure_count === 0) return 'status-ok';
        if (t.success_count === 0) return 'status-fail';
        return 'status-warn';
    }
    return 'status-end';
}

function barClass(t) {
    if (t.status === 'running' || t.status === 'queued') return 'bar-active';
    if (t.status === 'completed') {
        if (t.failure_count === 0) return 'bar-ok';
        if (t.success_count === 0) return 'bar-fail';
        return 'bar-warn';
    }
    return 'bar-end';
}

function fmtTime(ts) {
    if (!ts) return '-';
    const d = new Date(ts + 'Z');
    return d.toLocaleString('zh-CN');
}

async function loadTasks() {
    try {
        const res = await fetch('/api/tasks?size=50');
        const data = await res.json();
        renderTasks(data.tasks);
    } catch (err) {
        console.error('加载任务列表失败:', err);
    }
}

function renderTasks(tasks) {
    if (!tasks || tasks.length === 0) {
        taskList.innerHTML = '<div class="task-empty">暂无任务</div>';
        return;
    }

    const hasRunning = tasks.some(t => t.status === 'running' || t.status === 'queued');

    taskList.innerHTML = tasks.map(t => {
        const done = t.success_count + t.failure_count;
        const pct = t.total_count > 0 ? Math.round(done / t.total_count * 100) : 0;

        const isActive = t.status === 'running' || t.status === 'queued';
        const cancelBtn = isActive ? `<button class="btn-cancel" onclick="event.stopPropagation(); cancelTask(${t.id})">取消</button>` : '';

        return `
        <div class="task-card" data-id="${t.id}">
            <div class="task-head" onclick="toggleTask(${t.id})">
                <div class="task-info">
                    <span class="task-id">#${t.id}</span>
                    <span class="task-url" title="${esc(t.url)}">${esc(t.url)}</span>
                    <span class="task-category" title="${esc(t.category)}">${esc(resolveCategoryLabel(t.category))}</span>
                    <span class="task-badge ${statusClass(t)}">${STATUS_MAP[t.status] || t.status}</span>
                </div>
                <div class="task-meta">
                    ${cancelBtn}
                    <span class="task-time">${fmtTime(t.created_at)}</span>
                    <span class="task-arrow" id="arrow-${t.id}">&#9660;</span>
                </div>
            </div>
            <div class="task-bar-bg"><div class="task-bar-fill ${barClass(t)}" style="width:${pct}%"></div></div>
            <div class="task-stats">
                <span>进度 ${done}/${t.total_count}</span>
                <span class="stat-ok">成功 ${t.success_count}</span>
                <span class="stat-fail">失败 ${t.failure_count}</span>
            </div>
            <div class="task-detail hidden" id="detail-${t.id}"></div>
        </div>`;
    }).join('');

    // 有运行中的任务就保持轮询
    if (hasRunning) {
        if (!pollingTimer) pollingTimer = setInterval(loadTasks, 2000);
    } else {
        if (pollingTimer) { clearInterval(pollingTimer); pollingTimer = null; }
    }

    // 重新展开之前已展开的任务
    for (const id of expandedTasks) {
        loadLogs(id);
    }
}

function resolveCategoryLabel(keyPath) {
    if (!categories || !keyPath) return keyPath || '';
    const keys = keyPath.split('/');
    const labels = [];
    let node = categories;
    for (const key of keys) {
        if (!node || !node[key]) { labels.push(key); continue; }
        labels.push(node[key].label);
        node = node[key].children;
    }
    return labels.join(' / ');
}

function esc(s) {
    const el = document.createElement('span');
    el.textContent = s;
    return el.innerHTML;
}

// ── 展开日志 ──

async function loadLogs(taskId) {
    const detail = document.getElementById('detail-' + taskId);
    const arrow = document.getElementById('arrow-' + taskId);
    if (!detail) return;

    detail.classList.remove('hidden');
    detail.innerHTML = '<div class="log-loading">加载中...</div>';
    if (arrow) arrow.textContent = '▲';

    try {
        const res = await fetch('/api/tasks/' + taskId + '/logs');
        const logs = await res.json();

        // 重新获取 DOM，防止轮询刷新导致元素被替换
        const cur = document.getElementById('detail-' + taskId);
        if (!cur) return;

        if (logs.length === 0) {
            cur.innerHTML = '<div class="log-empty">暂无日志</div>';
            return;
        }

        cur.innerHTML = logs.map(l => {
            const icon = l.success ? '✅' : '❌';
            const css = l.success ? 'log-ok' : 'log-fail';
            return `<div class="log-row ${css}">
                <span class="log-icon">${icon}</span>
                <span class="log-msg">${esc(l.message) || (l.success ? '成功' : '失败')}</span>
                <span class="log-count">x${l.count}</span>
            </div>`;
        }).join('');
    } catch (err) {
        const cur = document.getElementById('detail-' + taskId);
        if (cur) cur.innerHTML = '<div class="log-empty">加载失败</div>';
    }
}

async function toggleTask(taskId) {
    if (expandedTasks.has(taskId)) {
        expandedTasks.delete(taskId);
        const detail = document.getElementById('detail-' + taskId);
        const arrow = document.getElementById('arrow-' + taskId);
        if (detail) detail.classList.add('hidden');
        if (arrow) arrow.textContent = '▼';
        return;
    }

    expandedTasks.add(taskId);
    await loadLogs(taskId);
}

// ── 取消任务 ──

async function cancelTask(taskId) {
    try {
        const res = await fetch(`/api/tasks/${taskId}/cancel`, { method: 'POST' });
        if (res.ok) {
            loadTasks();
        } else {
            const data = await res.json();
            console.error('取消失败:', data.detail);
        }
    } catch (err) {
        console.error('取消任务失败:', err);
    }
}

// ── 初始化 ──

loadCategories();
loadTasks();
