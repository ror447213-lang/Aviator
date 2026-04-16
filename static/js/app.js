const API = '';
const token = localStorage.getItem('token');

function authHeaders(extra = {}) {
  return { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...extra };
}

function showToast(message) {
  const toast = document.getElementById('toast');
  if (!toast) return;
  toast.textContent = message;
  toast.style.display = 'block';
  setTimeout(() => (toast.style.display = 'none'), 2200);
}

async function request(path, options = {}) {
  const res = await fetch(API + path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || 'Request failed');
  return data;
}

async function signup(e) {
  e.preventDefault();
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value;
  const data = await request('/signup', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password })
  });
  localStorage.setItem('token', data.access_token);
  window.location.href = '/dashboard';
}

async function login(e) {
  e.preventDefault();
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value;
  const data = await request('/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password })
  });
  localStorage.setItem('token', data.access_token);
  window.location.href = '/dashboard';
}

function logout() {
  localStorage.removeItem('token');
  window.location.href = '/login-page';
}

async function loadBalance() {
  const data = await request('/balance', { headers: authHeaders() });
  document.getElementById('balance').textContent = `₹${data.balance.toFixed(2)}`;
  if (document.getElementById('usernameLabel')) {
    document.getElementById('usernameLabel').textContent = data.username;
  }
}

async function pollGame() {
  const data = await request('/game');
  document.getElementById('multiplier').textContent = `${Number(data.multiplier).toFixed(2)}x`;
  document.getElementById('roundState').textContent = data.crashed
    ? `Crashed at ${data.crash_point.toFixed(2)}x | next in ${data.next_round_in}s`
    : `Round #${data.round_id} live`;
}

async function placeBet() {
  const amount = Number(document.getElementById('betAmount').value || 0);
  if (!amount) return showToast('Enter bet amount');
  try {
    const data = await request('/bet', {
      method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ amount })
    });
    showToast(data.message);
    await loadBalance();
    await loadHistory();
  } catch (err) { showToast(err.message); }
}

async function cashout() {
  try {
    const data = await request('/cashout', { method: 'POST', headers: authHeaders() });
    showToast(`Payout ₹${data.payout.toFixed(2)} at ${data.multiplier}x`);
    await loadBalance();
    await loadHistory();
  } catch (err) { showToast(err.message); }
}

function setAmount(v) { document.getElementById('depositAmount').value = v; }

async function submitDeposit() {
  const amount = Number(document.getElementById('depositAmount').value || 0);
  const utr = document.getElementById('utr').value.trim();
  try {
    const data = await request('/deposit/submit', {
      method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ amount, utr })
    });
    showToast(data.message);
    document.getElementById('utr').value = '';
    await loadHistory();
  } catch (err) { showToast(err.message); }
}

async function loadHistory() {
  const data = await request('/history', { headers: authHeaders() });
  const holder = document.getElementById('historyBody');
  if (!holder) return;
  holder.innerHTML = '';
  [...data.deposits.map(d => ({
    type: `Deposit (${d.status})`,
    info: `₹${d.amount.toFixed(2)} / UTR: ${d.utr}`,
    time: new Date(d.created_at).toLocaleString()
  })), ...data.bets.map(b => ({
    type: `Bet (${b.status})`,
    info: `₹${b.amount.toFixed(2)} R#${b.round_id} ${b.payout ? '→ ₹' + b.payout.toFixed(2) : ''}`,
    time: new Date(b.created_at).toLocaleString()
  }))].slice(0, 25).forEach(row => {
    holder.innerHTML += `<tr><td>${row.type}</td><td>${row.info}</td><td>${row.time}</td></tr>`;
  });
}

async function initDashboard() {
  if (!token) return (window.location.href = '/login-page');
  await loadBalance();
  await loadHistory();
  setInterval(pollGame, 600);
  pollGame();
}

async function adminLoad() {
  const key = localStorage.getItem('adminKey') || document.getElementById('adminKey').value.trim();
  if (!key) return showToast('Enter admin key');
  localStorage.setItem('adminKey', key);
  try {
    const rows = await request('/admin/deposits', { headers: { 'x-admin-key': key } });
    const body = document.getElementById('adminBody');
    body.innerHTML = '';
    rows.forEach(r => {
      body.innerHTML += `<tr>
        <td>${r.username}</td><td>₹${r.amount.toFixed(2)}</td><td>${r.utr}</td><td>${r.status}</td>
        <td>
          <button onclick="adminAction('approve', ${r.id})" ${r.status !== 'pending' ? 'disabled' : ''}>Approve</button>
          <button class="danger" onclick="adminAction('reject', ${r.id})" ${r.status !== 'pending' ? 'disabled' : ''}>Reject</button>
        </td>
      </tr>`;
    });
  } catch (err) { showToast(err.message); }
}

async function adminAction(action, id) {
  const key = localStorage.getItem('adminKey');
  try {
    const data = await request(`/admin/${action}/${id}`, { method: 'POST', headers: { 'x-admin-key': key } });
    showToast(data.message);
    adminLoad();
  } catch (err) { showToast(err.message); }
}
