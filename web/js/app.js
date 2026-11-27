const tg = window.Telegram?.WebApp;

if (tg) {
    tg.ready();
    tg.expand();
    tg.setHeaderColor("#09090b");
    tg.setBackgroundColor("#09090b");
}

const API_URL = window.NC_API_URL || "";

const content = document.getElementById("page-content");
const balanceElement = document.getElementById("balance");
const usernameElement = document.getElementById("username");
const avatarElement = document.getElementById("avatar");

let currentPage = "leaders";
let currentUser = null;

function formatNC(value) {
    return Number(value || 0).toLocaleString("ru-RU").replace(/\u00a0/g, " ");
}

function showPage(page) {
    currentPage = page;

    document.querySelectorAll(".navigation button").forEach(button => {
        button.classList.toggle("active", button.dataset.page === page);
    });

    const pages = {
        leaders: `
            <h2>🏆 Лидеры</h2>
            <p>Рейтинг лучших игроков NC.</p>
            <div class="feature-card">
                <strong>Рейтинг игроков</strong>
                <p>Скоро здесь появятся аватары, места и балансы игроков.</p>
            </div>
        `,
        market: `
            <h2>🛍️ Маркет</h2>
            <p>Украшай свой профиль.</p>
            <div class="feature-card">
                <strong>Коллекция шапок</strong>
                <p>Скоро здесь появятся эксклюзивные предметы.</p>
            </div>
        `,
        games: `
            <h2>🎮 Игры NC</h2>
            <p>Выбирай игру и испытывай удачу.</p>
            <div id="mines-game"></div>
            <div class="feature-card">
                <strong>🎰 Другие игры</strong>
                <p>Новые игровые режимы появятся позже.</p>
            </div>
        `,
        wallet: `
            <h2>👛 Кошелёк</h2>
            <div class="feature-card">
                <strong>История операций</strong>
                <p id="transactions">Загрузка операций...</p>
            </div>
        `,
        other: `
            <h2>📦 Прочее</h2>
            <p>Здесь пока ничего нет.</p>
        `,
        friends: `
            <h2>👥 Друзья</h2>
            <div class="feature-card">
                <strong>Приглашай друзей</strong>
                <p>Твоя персональная реферальная ссылка появится здесь.</p>
                <button class="action-button" id="invite-button">Пригласить</button>
            </div>
        `
    };

    content.innerHTML = pages[page] || pages.leaders;
    
    if (page === "games") {
        renderMines();
    }

    if (page === "wallet") {
        loadTransactions();
    }

    if (page === "leaders") {
        loadLeaderboard();
    }

    if (page === "friends") {
        document.getElementById("invite-button")?.addEventListener("click", () => {
            const botUsername = "nightappbot";
            const link = `https://t.me/${botUsername}?start=ref_${currentUser?.id || ""}`;

            if (tg) {
                tg.openTelegramLink(
                    `https://t.me/share/url?url=${encodeURIComponent(link)}`
                );
            } else {
                navigator.clipboard?.writeText(link);
            }
        });
    }
}

let minesGame = {
    active: false,
    opened: [],
    mines: [],
    multiplier: 1,
    potentialWin: 0
};

function renderMines(message = "") {
    const root = document.getElementById("mines-game");
    if (!root) return;

    root.innerHTML = `
        <div class="feature-card">
            <h3>💣 Мины 5×5</h3>
            <div class="mines-controls">
                <label>Ставка NC</label>
                <input id="mines-bet" type="number"
                    min="1" max="1000000000" value="100">
                <label>Количество мин</label>
                <select id="mines-count">
                    ${[1,2,3,4,5,6,7,8,9,10,12,15,20,24]
                        .map(n => `<option value="${n}" ${n === 5 ? "selected" : ""}>${n}</option>`)
                        .join("")}
                </select>
                <button class="action-button" id="mines-start"
                    ${minesGame.active ? "disabled" : ""}>
                    Начать игру
                </button>
            </div>

            <div class="mines-grid" id="mines-grid">
                ${Array.from({length: 25}, (_, i) => `
                    <button class="mine-cell"
                        data-cell="${i}"
                        ${!minesGame.active || minesGame.opened.includes(i) ? "disabled" : ""}>
                        ${minesGame.opened.includes(i) ? "💎" : "?"}
                    </button>
                `).join("")}
            </div>

            <div id="mines-info">
                ${minesGame.active
                    ? `Множитель: ${minesGame.multiplier}x · Выигрыш: ${formatNC(minesGame.potentialWin)} NC`
                    : "Настрой ставку и начинай игру."}
            </div>

            <button class="action-button" id="mines-cashout"
                ${!minesGame.active || !minesGame.opened.length ? "disabled" : ""}>
                💰 Забрать выигрыш
            </button>

            <p id="mines-message">${message}</p>
        </div>
    `;

    document.getElementById("mines-start").addEventListener("click", startMines);

    document.querySelectorAll(".mine-cell").forEach(button => {
        button.addEventListener("click", () => {
            openMinesCell(Number(button.dataset.cell));
        });
    });

    document.getElementById("mines-cashout")
        .addEventListener("click", cashoutMines);
}

async function startMines() {
    const bet = Number(document.getElementById("mines-bet").value);
    const mines = Number(document.getElementById("mines-count").value);
    const message = document.getElementById("mines-message");

    if (!Number.isSafeInteger(bet) || bet <= 0 || bet > 1000000000) {
        message.textContent = "Некорректная ставка.";
        return;
    }

    try {
        const result = await apiPost("/api/mines/start", {bet, mines});

        minesGame = {
            active: true,
            opened: [],
            mines: [],
            multiplier: 1,
            potentialWin: 0
        };

        await loadProfile();
        renderMines("Игра началась! Выбирай клетку.");
    } catch (error) {
        message.textContent = error.message;
    }
}

async function openMinesCell(cell) {
    if (!minesGame.active || minesGame.opened.includes(cell)) return;

    try {
        const result = await apiPost("/api/mines/open", {cell});

        if (result.result === "mine") {
            minesGame.active = false;
            minesGame.mines = result.mines || [];
            renderMines("💥 Мина! Ты проиграл. Попробуй ещё раз.");

            document.querySelectorAll(".mine-cell").forEach(button => {
                const index = Number(button.dataset.cell);
                if (minesGame.mines.includes(index)) {
                    button.textContent = "💣";
                    button.classList.add("danger");
                }
                button.disabled = true;
            });

            await loadProfile();
            return;
        }

        minesGame.opened.push(cell);
        minesGame.multiplier = result.multiplier;
        minesGame.potentialWin = result.potential_win;

        renderMines("💎 Безопасно! Можешь продолжить или забрать выигрыш.");

        const openedButton = document.querySelector(
            `.mine-cell[data-cell="${cell}"]`
        );
        if (openedButton) openedButton.classList.add("safe");

    } catch (error) {
        renderMines("Ошибка: " + error.message);
    }
}

async function cashoutMines() {
    if (!minesGame.active || !minesGame.opened.length) return;

    try {
        const result = await apiPost("/api/mines/cashout", {});

        minesGame.active = false;

        await loadProfile();
        renderMines(
            `🎉 Выплата: ${formatNC(result.payout)} NC. Игра завершена!`
        );
    } catch (error) {
        renderMines("Ошибка: " + error.message);
    }
}

async function apiPost(path, body = {}) {
    if (!tg?.initData) {
        throw new Error("Открой приложение через Telegram");
    }

    if (!API_URL) {
        throw new Error("API ещё не опубликован");
    }

    const response = await fetch(`${API_URL}${path}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            Authorization: `tma ${tg.initData}`
        },
        body: JSON.stringify(body)
    });

    const data = await response.json();

    if (!response.ok || !data.success) {
        throw new Error(data.error || "Ошибка сервера");
    }

    return data;
}

async function apiRequest(path) {
    if (!tg?.initData) {
        throw new Error("Открой приложение через Telegram");
    }

    if (!API_URL) {
        throw new Error("API ещё не опубликован");
    }

    const response = await fetch(`${API_URL}${path}`, {
        headers: {
            Authorization: `tma ${tg.initData}`
        }
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Ошибка сервера");
    }

    return data;
}

async function loadProfile() {
    try {
        if (!tg?.initData) {
            usernameElement.textContent = "Открой через Telegram";
            return;
        }

        const result = await apiRequest("/api/me");
        currentUser = result.user;

        balanceElement.textContent =
            `${formatNC(currentUser.balance)} NC`;

        usernameElement.textContent =
            currentUser.first_name || currentUser.username || "Игрок";

        const telegramUser = tg.initDataUnsafe?.user;

        if (telegramUser?.photo_url) {
            avatarElement.innerHTML = "";
            const img = document.createElement("img");
            img.src = telegramUser.photo_url;
            img.alt = "Avatar";
            avatarElement.appendChild(img);
        } else {
            avatarElement.textContent =
                (currentUser.first_name || "N")[0].toUpperCase();
        }

    } catch (error) {
        usernameElement.textContent = error.message;
        console.error(error);
    }
}


async function loadLeaderboard() {
    content.innerHTML = `
        <h2>🏆 Лидеры NC</h2>
        <p>Сильнейшие игроки платформы</p>
        <input
            id="player-search"
            placeholder="🔎 Поиск игрока..."
            autocomplete="off"
            style="width:100%;padding:15px;margin:18px 0;
            border-radius:13px;border:1px solid #38332a;
            background:#151518;color:white;font-size:15px"
        >
        <div id="leader-list">
            <p>Загружаем рейтинг...</p>
        </div>
    `;

    const list = document.getElementById("leader-list");
    const search = document.getElementById("player-search");

    try {
        const result = await apiRequest("/api/leaderboard");
        list.innerHTML = "";

        result.players.forEach(player => {
            const card = document.createElement("div");
            card.className = "feature-card";
            card.style.display = "flex";
            card.style.alignItems = "center";
            card.style.gap = "13px";
            card.style.cursor = "pointer";

            const avatar = document.createElement("div");
            avatar.className = "avatar";
            avatar.style.flexShrink = "0";
            avatar.textContent =
                (player.first_name || player.username || "N")[0].toUpperCase();

            const info = document.createElement("div");
            info.style.flex = "1";
            info.style.minWidth = "0";

            const name = document.createElement("strong");
            name.textContent =
                `${player.rank}. ${player.first_name || player.username || "Игрок"}`;

            const amount = document.createElement("p");
            amount.textContent =
                `${formatNC(player.balance)} NC`;

            info.append(name, amount);
            card.append(avatar, info);

            if (player.rank <= 3) {
                card.style.borderColor = "#b88b3f";
                name.style.color = "#f3ca76";
            }

            card.addEventListener("click", () => {
                loadPlayerProfile(player.id);
            });

            list.appendChild(card);
        });

        if (!result.players.length) {
            list.textContent = "Игроков пока нет.";
        }

    } catch (error) {
        list.textContent = error.message;
    }

    let searchTimer;

    search.addEventListener("input", () => {
        clearTimeout(searchTimer);

        searchTimer = setTimeout(async () => {
            const query = search.value.trim();

            if (query.length < 2) {
                loadLeaderboard();
                return;
            }

            try {
                const result = await apiRequest(
                    `/api/search?q=${encodeURIComponent(query)}`
                );

                list.innerHTML = "";

                result.players.forEach(player => {
                    const card = document.createElement("div");
                    card.className = "feature-card";
                    card.style.cursor = "pointer";

                    const name = document.createElement("strong");
                    name.textContent =
                        player.first_name || player.username || "Игрок";

                    const balance = document.createElement("p");
                    balance.textContent =
                        `${formatNC(player.balance)} NC`;

                    card.append(name, balance);
                    card.addEventListener("click", () => {
                        loadPlayerProfile(player.id);
                    });

                    list.appendChild(card);
                });

                if (!result.players.length) {
                    list.textContent = "Ничего не найдено.";
                }

            } catch (error) {
                list.textContent = error.message;
            }
        }, 350);
    });
}


async function loadPlayerProfile(playerId) {
    content.innerHTML = "<p>Загружаем профиль...</p>";

    try {
        const result = await apiRequest(
            `/api/profile/${encodeURIComponent(playerId)}`
        );

        const player = result.player;

        content.innerHTML = `
            <button id="profile-back" class="action-button">
                ← Назад к рейтингу
            </button>
            <div class="feature-card" style="text-align:center;padding:28px">
                <div class="avatar" style="width:76px;height:76px;
                    margin:0 auto 18px;font-size:28px">
                    ${(player.first_name || player.username || "N")[0]}
                </div>
                <h2 id="profile-name"></h2>
                <p id="profile-username"></p>
                <div style="margin-top:25px">
                    <div class="muted">БАЛАНС ИГРОКА</div>
                    <div class="balance" id="profile-balance"></div>
                    <p id="profile-reputation"></p>
                </div>
            </div>
        `;

        document.getElementById("profile-name").textContent =
            player.first_name || "Игрок";

        document.getElementById("profile-username").textContent =
            player.username ? `@${player.username}` : `ID: ${player.id}`;

        document.getElementById("profile-balance").textContent =
            `${player.formatted_balance} NC`;

        document.getElementById("profile-reputation").textContent =
            `🌟 Репутация: ${player.reputation}`;

        document.getElementById("profile-back").addEventListener(
            "click",
            loadLeaderboard
        );

    } catch (error) {
        content.textContent = error.message;
    }
}


async function loadTransactions() {
    const element = document.getElementById("transactions");

    if (!element) return;

    try {
        const result = await apiRequest("/api/transactions");

        if (!result.transactions.length) {
            element.textContent = "Операций пока нет.";
            return;
        }

        element.innerHTML = "";

        result.transactions.forEach(tx => {
            const item = document.createElement("div");
            item.className = "feature-card";

            const direction = String(tx.receiver) === String(currentUser.id)
                ? "+"
                : "-";

            const amount = document.createElement("strong");
            amount.textContent =
                `${direction}${formatNC(tx.amount)} NC`;

            const description = document.createElement("p");
            description.textContent =
                tx.type === "transfer" ? "Перевод" : "Операция";

            item.append(amount, description);
            element.appendChild(item);
        });

    } catch (error) {
        element.textContent = error.message;
    }
}

document.querySelectorAll(".navigation button").forEach(button => {
    button.addEventListener("click", () => {
        showPage(button.dataset.page);
    });
});

showPage("leaders");
loadProfile();
