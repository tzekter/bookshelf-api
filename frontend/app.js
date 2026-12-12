const API_BASE_URL = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
    ? "http://127.0.0.1:8000"
    : `${window.location.protocol}//api.${window.location.hostname}`;

const apiKeyInput = document.getElementById("api-key-input");
const toastBox = document.getElementById("alert-box");
let currentStatusFilter = "";

const TAB_TITLES = {
    library: "Моя книжкова полиця",
    discover: "Каталог OpenLibrary",
    collections: "Тематичні підбірки",
    logs: "Моніторинг API"
};

apiKeyInput.value = localStorage.getItem("bookshelf_api_key") || "";

function showToast(message, isError = false) {
    toastBox.textContent = message;
    toastBox.className = isError ? "toast error" : "toast";
    setTimeout(() => toastBox.classList.add("hidden"), 4500);
}

async function apiFetch(path, options = {}) {
    const key = apiKeyInput.value.trim();
    const headers = {
        "Content-Type": "application/json",
        ...(key ? { "X-API-Key": key } : {}),
        ...(options.headers || {}),
    };
    const res = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
    if (res.status === 204) return null;
    const data = await res.json();
    if (!res.ok) throw new Error(`[${res.status}] ${data.detail || "Помилка запиту"}`);
    return data;
}

document.querySelectorAll(".nav-item").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".view-section").forEach(v => v.classList.remove("active"));
        btn.classList.add("active");

        const tabName = btn.dataset.tab;
        document.getElementById(`tab-${tabName}`).classList.add("active");
        document.getElementById("page-title").textContent = TAB_TITLES[tabName];

        if (tabName === "collections") loadCollections();
        if (tabName === "logs") loadLogs();
    });
});

async function checkServerStatus() {
    const badge = document.getElementById("server-status");
    try {
        const [health, ver] = await Promise.all([
            fetch(`${API_BASE_URL}/health`).then(r => r.json()),
            fetch(`${API_BASE_URL}/version`).then(r => r.json()),
        ]);
        badge.innerHTML = `<span class="dot"></span> ${health.status.toUpperCase()} • v${ver.version} (${ver.git_commit})`;
    } catch {
        badge.innerHTML = `<span class="dot" style="background:#b91c1c"></span> Офлайн`;
    }
}

async function loadStats() {
    try {
        const s = await apiFetch("/stats");
        document.getElementById("stat-total").textContent = s.total_books;
        document.getElementById("stat-rating").textContent = s.average_rating ? `${s.average_rating}` : "—";
        document.getElementById("stat-reviews").textContent = s.total_reviews;
        document.getElementById("stat-collections").textContent = s.total_collections;
    } catch (e) {
        console.warn(e.message);
    }
}

async function loadBooks() {
    const author = document.getElementById("author-filter").value.trim();
    const params = new URLSearchParams();
    if (currentStatusFilter) params.append("status", currentStatusFilter);
    if (author) params.append("author", author);

    const container = document.getElementById("my-books-list");
    try {
        const books = await apiFetch(`/books?${params.toString()}`);
        if (!books.length) {
            container.innerHTML = `<p class="muted-text">На цій полиці поки порожньо. Знайдіть книгу в каталозі OpenLibrary!</p>`;
            return;
        }
        container.innerHTML = books.map(b => `
            <article class="book-item">
                <div class="book-cover-stage">
                    <img class="book-cover" src="${b.cover_url || 'https://placehold.co/300x450/efece4/52525b?text=No+Cover'}" alt="${b.title}">
                    ${b.rating ? `<span class="score-tag">★ ${b.rating}</span>` : ""}
                </div>
                <h3 class="book-title">${b.title}</h3>
                <p class="book-author">${b.author}${b.publish_year ? ` · ${b.publish_year}` : ""}</p>
                <div class="book-controls">
                    <div class="control-pair">
                        <select onchange="updateBook(${b.id}, {status: this.value})">
                            <option value="planned" ${b.status === "planned" ? "selected" : ""}>У планах</option>
                            <option value="reading" ${b.status === "reading" ? "selected" : ""}>Читаю</option>
                            <option value="completed" ${b.status === "completed" ? "selected" : ""}>Прочитано</option>
                            <option value="dropped" ${b.status === "dropped" ? "selected" : ""}>Відкладено</option>
                        </select>
                        <select onchange="updateBook(${b.id}, {rating: this.value ? Number(this.value) : null})">
                            <option value="">Оцінка</option>
                            ${[10,9,8,7,6,5,4,3,2,1].map(n => `<option value="${n}" ${b.rating === n ? "selected" : ""}>★ ${n}</option>`).join("")}
                        </select>
                    </div>
                    <div class="control-pair">
                        <button class="btn btn-ghost btn-sm" style="flex:1" onclick="openBookModal(${b.id})">Відгуки (${b.reviews.length})</button>
                        <button class="btn btn-danger btn-sm" onclick="deleteBook(${b.id})">✕</button>
                    </div>
                </div>
            </article>
        `).join("");
    } catch (err) {
        container.innerHTML = `<p class="muted-text">${err.message}</p>`;
    }
}

document.querySelectorAll(".seg-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentStatusFilter = btn.dataset.status;
        loadBooks();
    });
});

document.getElementById("author-filter").addEventListener("input", loadBooks);

async function updateBook(id, payload) {
    try {
        await apiFetch(`/books/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
        showToast("Оновлено");
        loadBooks();
        loadStats();
    } catch (err) {
        showToast(err.message, true);
    }
}

async function deleteBook(id) {
    try {
        await apiFetch(`/books/${id}`, { method: "DELETE" });
        showToast("Книгу прибрано з полиці");
        loadBooks();
        loadStats();
    } catch (err) {
        showToast(err.message, true);
    }
}

document.getElementById("search-btn").addEventListener("click", async () => {
    const q = document.getElementById("search-input").value.trim();
    if (!q) return;
    const box = document.getElementById("external-results");
    box.innerHTML = `<p class="muted-text">Пошук у OpenLibrary...</p>`;

    try {
        const data = await apiFetch(`/external/search?q=${encodeURIComponent(q)}&limit=8`);
        if (!data.results.length) {
            box.innerHTML = `<p class="muted-text">Нічого не знайдено.</p>`;
            return;
        }
        box.innerHTML = data.results.map(b => `
            <article class="book-item">
                <div class="book-cover-stage">
                    <img class="book-cover" src="${b.cover_url || 'https://placehold.co/300x450/efece4/52525b?text=No+Cover'}" alt="${b.title}">
                    <span class="score-tag">${data.cached ? "Кеш" : "OpenLibrary"}</span>
                </div>
                <h3 class="book-title">${b.title}</h3>
                <p class="book-author">${b.author}${b.publish_year ? ` · ${b.publish_year}` : ""}</p>
                <button class="btn btn-dark" style="margin-top:auto" onclick='addBookFromExternal(${JSON.stringify(b).replace(/'/g, "&#39;")})'>
                    + На полицю
                </button>
            </article>
        `).join("");
    } catch (err) {
        box.innerHTML = "";
        showToast(err.message, true);
    }
});

async function addBookFromExternal(book) {
    try {
        await apiFetch("/books", {
            method: "POST",
            body: JSON.stringify({
                title: book.title,
                author: book.author,
                publish_year: book.publish_year,
                openlibrary_key: book.openlibrary_key,
                cover_url: book.cover_url,
                status: "planned",
            }),
        });
        showToast(`«${book.title}» додано на полицю`);
        loadBooks();
        loadStats();
    } catch (err) {
        showToast(err.message, true);
    }
}

async function openBookModal(bookId) {
    try {
        const [book, cols] = await Promise.all([
            apiFetch(`/books/${bookId}`),
            apiFetch("/collections"),
        ]);
        const modal = document.getElementById("book-modal");
        document.getElementById("modal-body").innerHTML = `
            <div class="drawer-book-head">
                <img src="${book.cover_url || 'https://placehold.co/300x450/efece4/52525b?text=No+Cover'}" alt="${book.title}">
                <div style="flex:1">
                    <h2 style="font-family:'Cormorant Garamond',serif; font-size:1.7rem; line-height:1.15; margin-bottom:4px">${book.title}</h2>
                    <p style="color:var(--accent); font-weight:600; font-size:0.9rem; margin-bottom:10px">${book.author} ${book.publish_year ? `(${book.publish_year})` : ""}</p>
                    <p class="muted-text" style="margin-bottom:14px">${book.description || "Опис відсутній."}</p>
                    <div class="control-pair">
                        <select id="modal-col-select">
                            <option value="">Додати в підбірку...</option>
                            ${cols.map(c => `<option value="${c.id}">${c.name}</option>`).join("")}
                        </select>
                        <button class="btn btn-dark btn-sm" onclick="assignToCollection(${book.id})">Додати</button>
                    </div>
                </div>
            </div>

            <hr style="border:none; border-top:1px solid var(--border); margin:20px 0">

            <h3 style="font-family:'Cormorant Garamond',serif; font-size:1.35rem; margin-bottom:10px">Нотатка або відгук</h3>
            <textarea id="rev-content" rows="2" style="width:100%; margin-bottom:8px" placeholder="Ваші враження від прочитаного..."></textarea>
            <input type="text" id="rev-quote" style="width:100%; margin-bottom:10px" placeholder="Цитата з книги (необов'язково)">
            <button class="btn btn-accent btn-sm" onclick="submitReview(${book.id})">Опублікувати</button>

            <h3 style="font-family:'Cormorant Garamond',serif; font-size:1.35rem; margin:24px 0 12px">Відгуки (${book.reviews.length})</h3>
            <div>
                ${book.reviews.length ? book.reviews.map(r => `
                    <div class="review-card">
                        <div style="font-size:0.9rem">${r.content}</div>
                        ${r.quote ? `<div class="quote-block">«${r.quote}»</div>` : ""}
                    </div>
                `).join("") : `<p class="muted-text">Поки що немає жодного відгуку.</p>`}
            </div>
        `;
        modal.classList.remove("hidden");
    } catch (err) {
        showToast(err.message, true);
    }
}

function closeModal() {
    document.getElementById("book-modal").classList.add("hidden");
}

async function submitReview(bookId) {
    const content = document.getElementById("rev-content").value.trim();
    const quote = document.getElementById("rev-quote").value.trim();
    if (!content) return;
    try {
        await apiFetch(`/books/${bookId}/reviews`, {
            method: "POST",
            body: JSON.stringify({ content, quote: quote || null }),
        });
        showToast("Відгук збережено");
        openBookModal(bookId);
        loadBooks();
        loadStats();
    } catch (err) {
        showToast(err.message, true);
    }
}

async function assignToCollection(bookId) {
    const colId = document.getElementById("modal-col-select").value;
    if (!colId) return;
    try {
        const res = await apiFetch(`/collections/${colId}/books/${bookId}`, { method: "POST" });
        showToast(res.message);
        loadCollections();
    } catch (err) {
        showToast(err.message, true);
    }
}

async function assignBookFromColTab(colId) {
    const select = document.getElementById(`col-book-select-${colId}`);
    const bookId = select ? select.value : "";
    if (!bookId) return;
    try {
        const res = await apiFetch(`/collections/${colId}/books/${bookId}`, { method: "POST" });
        showToast(res.message);
        loadCollections();
    } catch (err) {
        showToast(err.message, true);
    }
}

async function loadCollections() {
    const box = document.getElementById("collections-list");
    try {
        const [cols, books] = await Promise.all([
            apiFetch("/collections"),
            apiFetch("/books"),
        ]);
        const colsWithBooks = await Promise.all(
            cols.map(async c => {
                const colBooks = await apiFetch(`/collections/${c.id}/books`).catch(() => []);
                return { ...c, books: colBooks };
            })
        );
        const bookOptions = books.map(b => `<option value="${b.id}">${b.title}</option>`).join("");
        box.innerHTML = colsWithBooks.length ? colsWithBooks.map(c => `
            <div class="col-card">
                <h3>${c.name}</h3>
                <p>${c.description || "Без опису"}</p>
                <span class="count-chip">${c.books.length} книг</span>
                ${c.books.length ? `
                    <ul style="margin: 12px 0 0; padding-left: 18px; font-size: 0.88rem; color: var(--text-muted); line-height: 1.6;">
                        ${c.books.map(b => `<li style="cursor:pointer; text-decoration:underline;" onclick="openBookModal(${b.id})">${b.title}</li>`).join("")}
                    </ul>
                ` : ""}
                <div class="control-pair" style="margin-top:14px">
                    <select id="col-book-select-${c.id}" style="flex:1">
                        <option value="">Оберіть книгу...</option>
                        ${bookOptions}
                    </select>
                    <button class="btn btn-dark btn-sm" onclick="assignBookFromColTab(${c.id})">+ Додати</button>
                </div>
            </div>
        `).join("") : `<p class="muted-text">Створіть першу тематичну підбірку.</p>`;
    } catch (err) {
        showToast(err.message, true);
    }
}

document.getElementById("create-col-btn").addEventListener("click", async () => {
    const name = document.getElementById("col-name").value.trim();
    const description = document.getElementById("col-desc").value.trim();
    if (!name) return;
    try {
        await apiFetch("/collections", {
            method: "POST",
            body: JSON.stringify({ name, description: description || null }),
        });
        document.getElementById("col-name").value = "";
        document.getElementById("col-desc").value = "";
        showToast(`Підбірку «${name}» створено`);
        loadCollections();
        loadStats();
    } catch (err) {
        showToast(err.message, true);
    }
});

async function loadLogs() {
    const tbody = document.getElementById("logs-tbody");
    try {
        const data = await apiFetch("/logs/me?limit=15");
        tbody.innerHTML = data.recent_requests.map(l => `
            <tr>
                <td>#${l.id}</td>
                <td><strong>${l.method}</strong></td>
                <td><code>${l.endpoint}</code></td>
                <td><span class="status-pill-code ${l.status_code < 400 ? 'ok-code' : 'err-code'}">${l.status_code}</span></td>
                <td>${l.response_time_ms} мс</td>
                <td>${new Date(l.timestamp).toLocaleTimeString()}</td>
            </tr>
        `).join("");
    } catch (err) {
        showToast(err.message, true);
    }
}

document.getElementById("refresh-logs-btn").addEventListener("click", loadLogs);

document.getElementById("test-rate-limit-btn").addEventListener("click", async () => {
    showToast("Надсилаємо 35 запитів...");
    for (let i = 1; i <= 35; i++) {
        const res = await fetch(`${API_BASE_URL}/stats`, {
            headers: { "X-API-Key": apiKeyInput.value.trim() },
        });
        if (res.status === 429) {
            const err = await res.json();
            showToast(`Спрацював захист на запиті #${i}: [429] ${err.detail}`, true);
            loadLogs();
            return;
        }
    }
});

document.getElementById("save-key-btn").addEventListener("click", () => {
    localStorage.setItem("bookshelf_api_key", apiKeyInput.value.trim());
    showToast("API-ключ підключено");
    loadStats();
    loadBooks();
});

checkServerStatus();
if (apiKeyInput.value) {
    loadStats();
    loadBooks();
}