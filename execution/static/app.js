/**
 * app.js — Frontend logic per Parole di Gesù
 * Gestisce ricerca, rendering risultati, storico, condivisione
 */

// ─── Inizializzazione ─────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    // Inizializza Lucide Icons
    if (typeof lucide !== 'undefined') {
        lucide.createIcons();
    }

    // Elementi DOM
    const searchForm = document.getElementById('search-form');
    const searchInput = document.getElementById('search-input');
    const searchButton = document.getElementById('search-button');
    const heroSection = document.getElementById('hero-section');
    const loadingSection = document.getElementById('loading-section');
    const resultsSection = document.getElementById('results-section');
    const resultsTitle = document.getElementById('results-title');
    const resultsCount = document.getElementById('results-count');
    const summaryText = document.getElementById('summary-text');
    const citationsGrid = document.getElementById('citations-grid');
    const noResults = document.getElementById('no-results');
    const noResultsText = document.getElementById('no-results-text');
    const summaryCard = document.getElementById('summary-card');
    const backButton = document.getElementById('back-button');
    const shareButton = document.getElementById('share-button');
    const copyButton = document.getElementById('copy-button');
    const historyToggle = document.getElementById('history-toggle');
    const historySidebar = document.getElementById('history-sidebar');
    const sidebarOverlay = document.getElementById('sidebar-overlay');
    const sidebarClose = document.getElementById('sidebar-close');
    const sidebarContent = document.getElementById('sidebar-content');
    const sidebarEmpty = document.getElementById('sidebar-empty');
    const historyBadge = document.getElementById('history-badge');
    const logo = document.getElementById('logo');

    // State
    let currentResult = null;
    let isSearching = false;

    // ─── Search ────────────────────────────────────────────────────────────────
    searchForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const topic = searchInput.value.trim();
        if (!topic || isSearching) return;
        await performSearch(topic);
    });

    // Suggestion chips
    document.querySelectorAll('.suggestion-chip').forEach(chip => {
        chip.addEventListener('click', async () => {
            const topic = chip.dataset.topic;
            searchInput.value = topic;
            await performSearch(topic);
        });
    });

    async function performSearch(topic) {
        isSearching = true;
        searchButton.disabled = true;

        // Show loading
        heroSection.style.display = 'none';
        resultsSection.style.display = 'none';
        loadingSection.style.display = 'block';

        // Re-init icons for loading section
        lucide.createIcons();

        try {
            const response = await fetch('/api/search', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ topic })
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Errore del server');
            }

            const result = await response.json();
            currentResult = result;
            displayResults(result);
            loadHistory(); // Update sidebar

        } catch (error) {
            console.error('Search error:', error);
            showToast(`Errore: ${error.message}`);
            showHero();
        } finally {
            isSearching = false;
            searchButton.disabled = false;
        }
    }

    function displayResults(result) {
        loadingSection.style.display = 'none';
        resultsSection.style.display = 'block';

        // Title & count
        resultsTitle.textContent = `"${result.topic}"`;
        const count = result.citations ? result.citations.length : 0;
        resultsCount.textContent = count > 0
            ? `${count} citazion${count === 1 ? 'e' : 'i'} trovat${count === 1 ? 'a' : 'e'}`
            : 'Nessuna citazione diretta';

        // Summary
        summaryText.textContent = result.summary || '';
        summaryCard.style.display = result.summary ? 'flex' : 'none';

        // Citations
        citationsGrid.innerHTML = '';
        if (result.found && result.citations && result.citations.length > 0) {
            noResults.style.display = 'none';
            result.citations.forEach((citation, index) => {
                const card = createCitationCard(citation, index);
                citationsGrid.appendChild(card);
            });
        } else {
            noResults.style.display = 'block';
            noResultsText.textContent = result.summary || 'Non sono state trovate parole di Gesù su questo argomento nei testi sacri.';
        }

        // Re-init icons
        lucide.createIcons();

        // Scroll to top smoothly
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    function createCitationCard(citation, index) {
        const card = document.createElement('div');
        card.className = 'citation-card';
        card.style.animationDelay = `${0.1 + index * 0.08}s`;

        card.innerHTML = `
            <div class="citation-reference">
                <i data-lucide="bookmark"></i>
                ${escapeHtml(citation.reference)}
            </div>
            <div class="citation-text">
                ${escapeHtml(citation.text)}
            </div>
            <div class="citation-context">
                <i data-lucide="info"></i>
                <span>${escapeHtml(citation.context)}</span>
            </div>
            ${citation.book ? `<div class="citation-book">${escapeHtml(citation.book)}</div>` : ''}
        `;

        return card;
    }


    // ─── Navigation ────────────────────────────────────────────────────────────
    function showHero() {
        loadingSection.style.display = 'none';
        resultsSection.style.display = 'none';
        heroSection.style.display = 'block';
        searchInput.value = '';
        searchInput.focus();
    }

    backButton.addEventListener('click', showHero);
    logo.addEventListener('click', showHero);


    // ─── Share & Copy ──────────────────────────────────────────────────────────
    shareButton.addEventListener('click', () => {
        if (!currentResult) return;
        const text = formatResultsForShare(currentResult);

        if (navigator.share) {
            navigator.share({
                title: `Parole di Gesù: ${currentResult.topic}`,
                text: text
            }).catch(() => {});
        } else {
            copyToClipboard(text);
            showToast('Risultati copiati negli appunti!');
        }
    });

    copyButton.addEventListener('click', () => {
        if (!currentResult) return;
        const text = formatResultsForShare(currentResult);
        copyToClipboard(text);
        showToast('Risultati copiati negli appunti!');
    });

    function formatResultsForShare(result) {
        let text = `📖 PAROLE DI GESÙ: "${result.topic}"\n\n`;
        text += `${result.summary}\n\n`;
        text += `━━━━━━━━━━━━━━━━━━━━\n\n`;

        if (result.citations && result.citations.length > 0) {
            result.citations.forEach((c, i) => {
                text += `${i + 1}. ${c.reference}\n`;
                text += `«${c.text}»\n`;
                text += `📌 ${c.context}\n\n`;
            });
        }

        text += `\n— Generato con Parole di Gesù`;
        return text;
    }

    function copyToClipboard(text) {
        if (navigator.clipboard) {
            navigator.clipboard.writeText(text).catch(() => {
                fallbackCopy(text);
            });
        } else {
            fallbackCopy(text);
        }
    }

    function fallbackCopy(text) {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
    }


    // ─── History Sidebar ───────────────────────────────────────────────────────
    historyToggle.addEventListener('click', () => {
        toggleSidebar(true);
        loadHistory();
    });

    sidebarClose.addEventListener('click', () => toggleSidebar(false));
    sidebarOverlay.addEventListener('click', () => toggleSidebar(false));

    function toggleSidebar(open) {
        historySidebar.classList.toggle('active', open);
        sidebarOverlay.classList.toggle('active', open);
        document.body.style.overflow = open ? 'hidden' : '';
    }

    async function loadHistory() {
        try {
            const response = await fetch('/api/history');
            if (!response.ok) return;

            const data = await response.json();
            const history = data.history || [];

            // Update badge
            if (history.length > 0) {
                historyBadge.textContent = history.length;
                historyBadge.style.display = 'flex';
            } else {
                historyBadge.style.display = 'none';
            }

            // Render history items
            renderHistory(history);

        } catch (error) {
            console.error('History error:', error);
        }
    }

    function renderHistory(history) {
        // Remove old items, keep empty state
        const oldItems = sidebarContent.querySelectorAll('.history-item');
        oldItems.forEach(item => item.remove());

        if (history.length === 0) {
            sidebarEmpty.style.display = 'flex';
            return;
        }

        sidebarEmpty.style.display = 'none';

        history.forEach(item => {
            const el = document.createElement('div');
            el.className = 'history-item';

            const citationCount = item.result?.citations?.length || 0;
            const date = formatDate(item.created_at);

            el.innerHTML = `
                <div class="history-item-icon">
                    <i data-lucide="search"></i>
                </div>
                <div class="history-item-content">
                    <div class="history-item-topic">${escapeHtml(item.topic)}</div>
                    <div class="history-item-date">${date}</div>
                    <div class="history-item-count">${citationCount} citazion${citationCount === 1 ? 'e' : 'i'}</div>
                </div>
                <button class="history-item-delete" data-id="${item.id}" aria-label="Elimina ricerca">
                    <i data-lucide="trash-2"></i>
                </button>
            `;

            // Click to load result
            el.addEventListener('click', (e) => {
                if (e.target.closest('.history-item-delete')) return;
                currentResult = item.result;
                currentResult.topic = item.topic;
                displayResults(currentResult);
                toggleSidebar(false);
            });

            // Delete button
            const deleteBtn = el.querySelector('.history-item-delete');
            deleteBtn.addEventListener('click', async (e) => {
                e.stopPropagation();
                await deleteHistoryItem(item.id);
                el.style.transform = 'translateX(100%)';
                el.style.opacity = '0';
                el.style.transition = 'all 0.3s ease';
                setTimeout(() => {
                    el.remove();
                    loadHistory();
                }, 300);
            });

            sidebarContent.appendChild(el);
        });

        // Re-init icons
        lucide.createIcons();
    }

    async function deleteHistoryItem(id) {
        try {
            await fetch(`/api/history/${id}`, { method: 'DELETE' });
            showToast('Ricerca eliminata');
        } catch (error) {
            console.error('Delete error:', error);
        }
    }


    // ─── Utils ─────────────────────────────────────────────────────────────────
    function escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function formatDate(isoString) {
        if (!isoString) return '';
        try {
            const date = new Date(isoString);
            const now = new Date();
            const diffMs = now - date;
            const diffMin = Math.floor(diffMs / 60000);
            const diffHours = Math.floor(diffMs / 3600000);
            const diffDays = Math.floor(diffMs / 86400000);

            if (diffMin < 1) return 'Adesso';
            if (diffMin < 60) return `${diffMin} min fa`;
            if (diffHours < 24) return `${diffHours} or${diffHours === 1 ? 'a' : 'e'} fa`;
            if (diffDays < 7) return `${diffDays} giorn${diffDays === 1 ? 'o' : 'i'} fa`;

            return date.toLocaleDateString('it-IT', {
                day: 'numeric',
                month: 'short',
                year: date.getFullYear() !== now.getFullYear() ? 'numeric' : undefined
            });
        } catch {
            return '';
        }
    }

    function showToast(message) {
        const toast = document.getElementById('toast');
        const toastMessage = document.getElementById('toast-message');
        toastMessage.textContent = message;
        toast.classList.add('active');
        setTimeout(() => toast.classList.remove('active'), 3000);
    }


    // ─── Initial Load ──────────────────────────────────────────────────────────
    loadHistory();
    searchInput.focus();
});
