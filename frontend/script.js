const urlInput = document.getElementById('urlInput');
const queryInput = document.getElementById('queryInput');
const statusEl = document.getElementById('status');
const loadingStageEl = document.getElementById('loadingStage');
const loadingMessageEl = document.getElementById('loadingMessage');
const emptyStateEl = document.getElementById('emptyState');
const answerCardEl = document.getElementById('answerCard');
const answerContentEl = document.getElementById('answerContent');
const sourcesListEl = document.getElementById('sourcesList');
const historyListEl = document.getElementById('historyList');
const toastEl = document.getElementById('toast');
const crawlBtn = document.getElementById('crawlBtn');
const searchBtn = document.getElementById('searchBtn');
const clearBtn = document.getElementById('clearBtn');

let activeRequestId = 0;
let history = [];

const setStatus = (message) => {
  statusEl.textContent = message;
};

const showToast = (message, success = false) => {
  toastEl.textContent = message;
  toastEl.className = `toast ${success ? 'success' : ''} show`;
  clearTimeout(showToast.timeoutId);
  showToast.timeoutId = window.setTimeout(() => {
    toastEl.classList.remove('show');
  }, 2800);
};

const toggleLoading = (on, message = 'Preparing workspace…') => {
  loadingMessageEl.textContent = message;
  loadingStageEl.classList.toggle('hidden', !on);
  crawlBtn.disabled = on;
  searchBtn.disabled = on;
};

const resetAnswer = () => {
  answerContentEl.innerHTML = '';
  sourcesListEl.innerHTML = '';
  answerCardEl.classList.add('hidden');
  emptyStateEl.classList.remove('hidden');
};

const renderEmptyState = () => {
  resetAnswer();
  emptyStateEl.classList.remove('hidden');
};

const renderHistory = () => {
  if (!history.length) {
    historyListEl.innerHTML = '<div class="history-item">No recent searches yet.</div>';
    return;
  }

  historyListEl.innerHTML = history
    .map((item) => `
      <button class="history-item" type="button" data-query="${item.replace(/"/g, '&quot;')}">
        ${item}
      </button>
    `)
    .join('');

  historyListEl.querySelectorAll('.history-item').forEach((button) => {
    button.addEventListener('click', () => {
      queryInput.value = button.dataset.query;
      queryInput.focus();
    });
  });
};

const renderAnswer = (payload) => {
  emptyStateEl.classList.add('hidden');
  answerCardEl.classList.remove('hidden');

  const answerText = payload.answer || "I couldn't find this information on the crawled website.";
  answerContentEl.innerHTML = renderMarkdown(answerText);

  const sources = Array.isArray(payload.sources) ? payload.sources : [];
  if (!sources.length) {
    sourcesListEl.innerHTML = '<p class="history-item">No sources available.</p>';
  } else {
    sourcesListEl.innerHTML = sources
      .map((source) => {
        const safeSource = source.source || '';
        let host = 'source';
        if (safeSource) {
          try {
            host = new URL(safeSource).hostname.replace(/^www\./, '');
          } catch {
            host = 'source';
          }
        }
        return `
          <a class="source-card" href="${safeSource}" target="_blank" rel="noreferrer">
            <div class="source-card__favicon">${host.charAt(0).toUpperCase()}</div>
            <div class="source-card__meta">
              <strong>${source.title || 'Source'}</strong>
              <span>${safeSource}</span>
            </div>
          </a>
        `;
      })
      .join('');
  }

  answerCardEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

const sanitizeText = (value) => value.replace(/\s+/g, ' ').trim();

const escapeHtml = (value) => value
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;');

const renderMarkdown = (raw) => {
  const lines = raw.split('\n');
  const blocks = [];
  let currentList = [];

  const flushList = () => {
    if (currentList.length) {
      blocks.push(`<ul>${currentList.map((item) => `<li>${formatInline(item)}</li>`).join('')}</ul>`);
      currentList = [];
    }
  };

  lines.forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      return;
    }
    if (/^#{1,3}\s+/.test(trimmed)) {
      flushList();
      const level = trimmed.match(/^#+/)[0].length;
      const text = trimmed.replace(/^#{1,3}\s+/, '');
      blocks.push(`<h${Math.min(level + 1, 3)}>${formatInline(text)}</h${Math.min(level + 1, 3)}>`);
      return;
    }
    if (/^[-*]\s+/.test(trimmed)) {
      currentList.push(trimmed.replace(/^[-*]\s+/, ''));
      return;
    }
    if (/^\|/.test(trimmed) && trimmed.includes('|')) {
      flushList();
      const cells = trimmed.split('|').map((cell) => cell.trim()).filter(Boolean);
      if (cells.length > 1) {
        blocks.push(`<table><tr>${cells.map((cell) => `<th>${formatInline(cell)}</th>`).join('')}</tr></table>`);
      }
      return;
    }
    flushList();
    blocks.push(`<p>${formatInline(trimmed)}</p>`);
  });

  flushList();
  return blocks.join('');
};

const formatInline = (value) => {
  let formatted = escapeHtml(value);
  formatted = formatted.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  formatted = formatted.replace(/`([^`]+)`/g, '<code>$1</code>');
  formatted = formatted.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>');
  return formatted;
};

const parseResponse = async (response) => {
  const text = await response.text();
  try {
    return JSON.parse(text);
  } catch {
    throw new Error('Sorry, something went wrong.');
  }
};

const runCrawl = async () => {
  const url = urlInput.value.trim();
  if (!url) {
    showToast('Please enter a website URL.', false);
    setStatus('Please enter a website URL.');
    return;
  }

  const requestId = ++activeRequestId;
  toggleLoading(true, 'Crawling website…');
  setStatus('Crawling website…');
  resetAnswer();

  try {
    const response = await fetch('/crawl', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    const payload = await parseResponse(response);
    if (!response.ok || !payload.success) throw new Error('Sorry, something went wrong.');

    if (requestId !== activeRequestId) return;

    loadingMessageEl.textContent = 'Creating embeddings…';
    setStatus('Website Indexed Successfully');
    showToast('Website Indexed Successfully', true);
    toggleLoading(false);
  } catch {
    if (requestId !== activeRequestId) return;
    setStatus('Sorry, something went wrong.');
    showToast('Sorry, something went wrong.');
    toggleLoading(false);
    renderEmptyState();
  }
};

const runSearch = async () => {
  const query = queryInput.value.trim();
  if (!query) {
    showToast('Please enter a question.', false);
    setStatus('Please enter a question.');
    return;
  }

  const requestId = ++activeRequestId;
  toggleLoading(true, 'Searching knowledge…');
  setStatus('Searching knowledge…');
  resetAnswer();

  try {
    const response = await fetch('/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query }),
    });
    const payload = await parseResponse(response);
    if (!response.ok || !payload.success) throw new Error('Sorry, something went wrong.');

    if (requestId !== activeRequestId) return;

    const data = payload.data || {};
    loadingMessageEl.textContent = 'Generating AI answer…';
    renderAnswer({ answer: data.answer || '', sources: data.sources || [] });
    setStatus('Generating AI answer…');
    if (query && !history.includes(query)) {
      history = [query, ...history].slice(0, 6);
      renderHistory();
    }
    toggleLoading(false);
  } catch {
    if (requestId !== activeRequestId) return;
    setStatus('Sorry, something went wrong.');
    showToast('Sorry, something went wrong.');
    toggleLoading(false);
    renderEmptyState();
  }
};

const resetWorkspace = () => {
  activeRequestId += 1;
  urlInput.value = '';
  queryInput.value = '';
  setStatus('Start by entering a website URL.');
  toggleLoading(false);
  renderEmptyState();
  history = [];
  renderHistory();
};

crawlBtn.addEventListener('click', runCrawl);
searchBtn.addEventListener('click', runSearch);
clearBtn.addEventListener('click', resetWorkspace);

renderEmptyState();
renderHistory();

const statCards = Array.from(document.querySelectorAll('.stat-card strong'));
statCards.forEach((card, index) => {
  const target = Number(card.dataset.count || '0');
  const start = performance.now();
  const duration = 900 + index * 180;
  const step = (now) => {
    const progress = Math.min(1, (now - start) / duration);
    const value = Math.round(progress * target);
    card.textContent = `${value}`;
    if (progress < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
});
