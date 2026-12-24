/* Home IMDb List - simple movie search and shared Home Assistant watchlist. */
class HomeIMDbListCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this._tab = 'search';
    this._query = '';
    this._results = [];
    this._items = [];
    this._ratings = new Map();
    this._busy = new Set();
    this._loading = false;
    this._error = '';
    this._searchSequence = 0;
    this._timer = null;
    this._initialized = false;
    this.shadowRoot.innerHTML =
      '<style>' +
      ':host{display:block;color:var(--primary-text-color)}' +
      'ha-card{display:block;overflow:hidden;padding:20px;background:var(--ha-card-background,var(--card-background-color));border-radius:var(--ha-card-border-radius,18px)}' +
      '.title{display:flex;align-items:center;gap:10px;font-size:23px;font-weight:700;margin:0 0 20px}' +
      '.title svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}' +
      '.tabs{display:flex;gap:8px;margin-bottom:16px}' +
      '.tab{flex:1;padding:12px 4px;font-size:13px;border-radius:11px;border:1px solid var(--divider-color);background:transparent;color:var(--secondary-text-color);cursor:pointer;font:inherit;font-weight:600}' +
      '.tab.selected{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:var(--primary-color)}' +
      '.searchbox{box-sizing:border-box;width:100%;border:1px solid var(--divider-color);border-radius:11px;padding:14px 16px;background:var(--secondary-background-color,var(--card-background-color));color:var(--primary-text-color);font:inherit;font-size:16px;outline:none}' +
      '.searchbox:focus{border-color:var(--primary-color)}' +
      '.searchwrap{margin:0 0 14px}' +
      '.movie{display:flex;align-items:center;gap:14px;padding:13px 0;border-bottom:1px solid var(--divider-color)}' +
      '.movie:last-child{border-bottom:none}' +
      '.poster{width:53px;height:79px;object-fit:cover;border-radius:7px;background:var(--secondary-background-color);flex:none}' +
      '.no-poster{width:53px;height:79px;display:grid;place-items:center;border-radius:7px;background:var(--secondary-background-color);color:var(--secondary-text-color);flex:none;font-size:24px}' +
      '.info{min-width:0;flex:1}' +
      '.name{font-weight:650;line-height:1.3;overflow-wrap:anywhere}' +
      '.year{color:var(--secondary-text-color);font-size:13px;margin-top:4px}' +
      '.rate{background:none;border:0;padding:7px 0 0;color:var(--secondary-text-color);font:inherit;font-size:13px;cursor:pointer;text-align:left}' +
      '.rate.visible{color:#e9b949}' +
      '.add{width:38px;height:38px;border-radius:10px;background:transparent;border:1px solid var(--divider-color);color:var(--primary-text-color);font-size:23px;cursor:pointer;flex:none}' +
      '.add.saved{color:var(--success-color,#4caf50)}' +
      'button:disabled{opacity:.5;cursor:wait}' +
      '.status{padding:30px 8px;color:var(--secondary-text-color);text-align:center;font-size:14px}' +
      '.error{color:var(--error-color,#ef5350)}' +
      '@media(max-width:450px){ha-card{padding:15px}.movie{gap:10px}.poster,.no-poster{width:46px;height:69px}.title{font-size:21px}}' +
      '</style>' +
      '<ha-card><div class="title">' +
      '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="15" rx="2"/><path d="M3 6l4-4m2 4l4-4m2 4l4-4"/></svg>' +
      'Movies to Watch</div>' +
      '<div class="tabs"><button class="tab selected" data-tab="search">Search</button>' +
      '<button class="tab" data-tab="saved">Watchlist (0)</button><button class="tab" data-tab="watched">Watched (0)</button></div>' +
      '<div class="searchwrap"><input class="searchbox" type="search" placeholder="Search for movies..." aria-label="Search movie titles" autocomplete="off"></div>' +
      '<div class="results" aria-live="polite"></div></ha-card>';
    this.shadowRoot.addEventListener('input', (event) => {
      if (event.target.classList.contains('searchbox')) {
        this._query = event.target.value;
        this._queueSearch();
      }
    });
    this.shadowRoot.addEventListener('click', (event) => this._click(event));
    this._render();
  }

  setConfig(config) {
    this._config = config;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._initialized) {
      this._initialized = true;
      this._loadSaved();
    }
  }

  getCardSize() { return 5; }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: 5, min_rows: 3 };
  }

  static getStubConfig() { return {}; }

  _escape(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[ch]);
  }

  _message(error) {
    return error && (error.message || error.error || String(error)) || 'Unknown error';
  }

  async _loadSaved() {
    try {
      const data = await this._hass.callWS({ type: 'homeimdblist/list' });
      this._items = data.items || [];
      this._error = '';
    } catch (error) {
      this._error = this._message(error);
    }
    this._render();
  }

  _queueSearch() {
    clearTimeout(this._timer);
    this._searchSequence += 1;
    this._results = [];
    this._error = '';
    this._loading = false;
    const text = this._query.trim();
    if (text.length >= 2) {
      this._loading = true;
      const seq = this._searchSequence;
      this._timer = setTimeout(() => this._search(text, seq), 400);
    }
    this._renderResults();
  }

  async _search(text, seq) {
    try {
      const response = await this._hass.callWS({
        type: 'homeimdblist/search', query: text
      });
      if (seq !== this._searchSequence) return;
      this._results = response.movies || [];
      this._error = '';
    } catch (error) {
      if (seq !== this._searchSequence) return;
      this._error = this._message(error);
    } finally {
      if (seq === this._searchSequence) {
        this._loading = false;
        this._renderResults();
      }
    }
  }

  async _click(event) {
    const tab = event.target.closest('[data-tab]');
    if (tab) {
      this._tab = tab.dataset.tab;
      this._ratings.clear();
      if (this._tab !== 'search') await this._loadSaved();
      this._render();
      return;
    }
    const action = event.target.closest('[data-action]');
    if (!action || !this._hass) return;
    const id = action.dataset.id;
    if (!/^tt[0-9]+$/.test(id) || this._busy.has(id)) return;
    if (action.dataset.action === 'rating') {
      if (this._ratings.has(id)) {
        this._ratings.delete(id);
        this._renderResults();
        return;
      }
      this._busy.add(id);
      this._renderResults();
      try {
        const response = await this._hass.callWS({
          type: 'homeimdblist/rating', imdb_id: id
        });
        this._ratings.set(id, response.rating || 'N/A');
        this._error = '';
      } catch (error) {
        this._error = this._message(error);
      } finally {
        this._busy.delete(id);
        this._renderResults();
      }
    } else if (['toggle','watched','saved'].includes(action.dataset.action)) {
      this._busy.add(id);
      this._renderResults();
      try {
        const response = await this._hass.callWS({
          type: action.dataset.action === 'toggle' ? 'homeimdblist/toggle' : 'homeimdblist/status', imdb_id: id,
          ...(action.dataset.action === 'toggle' ? {} : {status: action.dataset.action})
        });
        this._items = response.items || [];
        this._error = '';
      } catch (error) {
        this._error = this._message(error);
      } finally {
        this._busy.delete(id);
        this._render();
      }
    }
  }

  _render() {
    if (!this.shadowRoot) return;
    const tabs = this.shadowRoot.querySelectorAll('[data-tab]');
    tabs.forEach((button) => {
      button.classList.toggle('selected', button.dataset.tab === this._tab);
      if (button.dataset.tab === 'saved') {
        button.textContent = 'Watchlist (' + this._items.filter(m=>m.status !== 'watched').length + ')';
      } else if (button.dataset.tab === 'watched') {
        button.textContent = 'Watched (' + this._items.filter(m=>m.status === 'watched').length + ')';
      }
    });
    this.shadowRoot.querySelector('.searchwrap').hidden = this._tab !== 'search';
    this._renderResults();
  }

  _renderResults() {
    if (!this.shadowRoot) return;
    const root = this.shadowRoot.querySelector('.results');
    if (!root) return;
    const movies = this._tab === 'search' ? this._results : this._items.filter(m => (m.status || 'saved') === this._tab);
    let html = '';
    if (this._error) html += '<div class="status error">' + this._escape(this._error) + '</div>';
    if (this._tab === 'search' && this._query.trim().length < 2) {
      html += '<div class="status">Type at least 2 letters to find movies.</div>';
    } else if (this._loading && this._tab === 'search') {
      html += '<div class="status">Searching...</div>';
    } else if (movies.length === 0 && !this._error) {
      html += '<div class="status">' +
        (this._tab === 'saved' ? 'No movies in your watchlist yet.' : this._tab === 'watched' ? 'No watched movies yet.' : 'No movies found starting with that title.') +
        '</div>';
    } else if (!this._loading || this._tab !== 'search') {
      const saved = new Map(this._items.map(item => [item.imdbID, item.status || 'saved']));
      html += movies.map((movie) => {
        const id = this._escape(movie.imdbID);
        const poster = typeof movie.Poster === 'string' && /^https:\/\//i.test(movie.Poster)
          ? '<img class="poster" alt="" loading="lazy" src="' + this._escape(movie.Poster) + '">'
          : '<div class="no-poster" aria-hidden="true">🎬</div>';
        const isSaved = saved.get(movie.imdbID) === 'saved';
        const watched = saved.get(movie.imdbID) === 'watched';
        const showing = this._ratings.has(movie.imdbID);
        const rating = showing
          ? '★ ' + this._escape(this._ratings.get(movie.imdbID)) + '/10 · Hide rating'
          : '◉ Show IMDb rating';
        const busy = this._busy.has(movie.imdbID) ? ' disabled' : '';
        return '<div class="movie">' + poster + '<div class="info">' +
          '<div class="name">' + this._escape(movie.Title) + '</div>' +
          '<div class="year">' + this._escape(movie.Year) + '</div>' +
          '<button class="rate' + (showing ? ' visible' : '') + '" data-action="rating" data-id="' + id + '"' + busy + '>' +
          rating + '</button>' + (watched ? '<div class="year">✓ Watched</div>' : '') + '</div>' +
          (watched
            ? '<button class="add saved" data-action="saved" data-id="' + id + '"' + busy + ' title="Move back to watchlist" aria-label="Move back to watchlist">↶</button>'
            : '<button class="add saved" data-action="watched" data-id="' + id + '"' + busy + ' title="Mark as watched" aria-label="Mark as watched">✓</button>' +
              '<button class="add" data-action="toggle" data-id="' + id + '"' + busy + ' title="' + (isSaved ? 'Remove from watchlist' : 'Add to watchlist') + '" aria-label="' + (isSaved ? 'Remove from watchlist' : 'Add to watchlist') + '">' + (isSaved ? '−' : '+') + '</button>') + '</div>';
      }).join('');
    }
    root.innerHTML = html;
  }
}

if (!customElements.get('homeimdblist-card')) {
  customElements.define('homeimdblist-card', HomeIMDbListCard);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === 'homeimdblist-card')) {
  window.customCards.push({
    type: 'homeimdblist-card',
    name: 'Movies to Watch',
    description: 'Live movie search and shared watchlist with hidden IMDb ratings.'
  });
}
