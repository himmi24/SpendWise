const STORAGE_KEYS = {
  users: "spendwise_users",
  currentUser: "spendwise_current_user",
  expenses: "spendwise_expenses"
};

const authCard = document.getElementById("authCard");
const dashboard = document.getElementById("dashboard");
const authForm = document.getElementById("authForm");
const authTitle = document.getElementById("authTitle");
const authSubtitle = document.getElementById("authSubtitle");
const authSubmit = document.getElementById("authSubmit");
const authToggle = document.getElementById("authToggle");
const authMessage = document.getElementById("authMessage");
const authName = document.getElementById("authName");

const welcomeTitle = document.getElementById("welcomeTitle");
const welcomeText = document.getElementById("welcomeText");
const expenseForm = document.getElementById("expenseForm");
const expenseTableBody = document.getElementById("expenseTableBody");
const categoryChart = document.getElementById("categoryChart");
const insightList = document.getElementById("insightList");
const printReport = document.getElementById("printReport");

const monthlyTotal = document.getElementById("monthlyTotal");
const monthlyTrend = document.getElementById("monthlyTrend");
const transactionCount = document.getElementById("transactionCount");
const averageSpend = document.getElementById("averageSpend");
const topCategory = document.getElementById("topCategory");
const topCategorySpend = document.getElementById("topCategorySpend");
const highestExpense = document.getElementById("highestExpense");
const highestExpenseLabel = document.getElementById("highestExpenseLabel");
const insightTemplate = document.getElementById("insightTemplate");

const defaultCategories = [
  "Food",
  "Transport",
  "Shopping",
  "Bills",
  "Health",
  "Entertainment",
  "Education",
  "Other"
];

const demoExpenses = [
  { title: "Groceries", amount: 2400, category: "Food", paymentMethod: "UPI", notes: "Weekly supplies", dateOffsetMonths: 0, day: 5 },
  { title: "Cab ride", amount: 380, category: "Transport", paymentMethod: "Card", notes: "Office commute", dateOffsetMonths: 0, day: 8 },
  { title: "Electricity bill", amount: 1850, category: "Bills", paymentMethod: "Net Banking", notes: "Monthly utility", dateOffsetMonths: 0, day: 3 },
  { title: "Coffee & snacks", amount: 620, category: "Food", paymentMethod: "UPI", notes: "Weekend treat", dateOffsetMonths: 0, day: 11 },
  { title: "Movie night", amount: 900, category: "Entertainment", paymentMethod: "Card", notes: "Tickets", dateOffsetMonths: 0, day: 14 },
  { title: "Groceries", amount: 1900, category: "Food", paymentMethod: "UPI", notes: "Last month baseline", dateOffsetMonths: -1, day: 4 },
  { title: "Metro pass", amount: 700, category: "Transport", paymentMethod: "Wallet", notes: "Monthly pass", dateOffsetMonths: -1, day: 7 },
  { title: "Doctor visit", amount: 1200, category: "Health", paymentMethod: "Cash", notes: "Routine checkup", dateOffsetMonths: -1, day: 18 }
];

let isLoginMode = false;

document.getElementById("logoutBtn").addEventListener("click", handleLogout);
document.getElementById("exportPdfBtn").addEventListener("click", exportPdfReport);
authToggle.addEventListener("click", toggleAuthMode);
authForm.addEventListener("submit", handleAuthSubmit);
expenseForm.addEventListener("submit", handleExpenseSubmit);
expenseTableBody.addEventListener("click", handleDeleteExpense);

initialize();

function initialize() {
  document.getElementById("expenseDate").value = formatDateInput(new Date());
  syncUI();
}

function syncUI() {
  const currentUser = getCurrentUser();

  if (!currentUser) {
    authCard.classList.remove("hidden");
    dashboard.classList.add("hidden");
    return;
  }

  authCard.classList.add("hidden");
  dashboard.classList.remove("hidden");
  welcomeTitle.textContent = `Hello, ${currentUser.name.split(" ")[0]}`;
  welcomeText.textContent = `You are tracking ${getUserExpenses(currentUser.id).length} expenses across your personal dashboard.`;
  renderDashboard();
}

function toggleAuthMode() {
  isLoginMode = !isLoginMode;
  authName.parentElement.classList.toggle("hidden", isLoginMode);
  authTitle.textContent = isLoginMode ? "Log into SpendWise" : "Create your account";
  authSubtitle.textContent = isLoginMode
    ? "Welcome back. Continue where you left off."
    : "Start tracking expenses with a modern dashboard built for clarity.";
  authSubmit.textContent = isLoginMode ? "Log in" : "Sign up";
  authToggle.textContent = isLoginMode ? "Need an account? Sign up" : "Already have an account? Log in";
  authMessage.textContent = "";
  authForm.reset();
}

function handleAuthSubmit(event) {
  event.preventDefault();

  const formData = new FormData(authForm);
  const name = formData.get("name")?.toString().trim() || "";
  const email = formData.get("email")?.toString().trim().toLowerCase() || "";
  const password = formData.get("password")?.toString() || "";

  if (password.length < 6) {
    authMessage.textContent = "Password must be at least 6 characters.";
    return;
  }

  const users = getUsers();

  if (isLoginMode) {
    const user = users.find((entry) => entry.email === email && entry.password === password);

    if (!user) {
      authMessage.textContent = "Invalid email or password.";
      return;
    }

    localStorage.setItem(STORAGE_KEYS.currentUser, JSON.stringify(user));
    authMessage.textContent = "";
    syncUI();
    return;
  }

  if (!name) {
    authMessage.textContent = "Please enter your full name.";
    return;
  }

  if (users.some((entry) => entry.email === email)) {
    authMessage.textContent = "An account with this email already exists.";
    return;
  }

  const user = {
    id: crypto.randomUUID(),
    name,
    email,
    password,
    joinedAt: new Date().toISOString()
  };

  users.push(user);
  saveUsers(users);
  seedDemoExpenses(user.id);
  localStorage.setItem(STORAGE_KEYS.currentUser, JSON.stringify(user));
  authMessage.textContent = "";
  syncUI();
}

function handleLogout() {
  localStorage.removeItem(STORAGE_KEYS.currentUser);
  authForm.reset();
  syncUI();
}

function handleExpenseSubmit(event) {
  event.preventDefault();

  const currentUser = getCurrentUser();
  if (!currentUser) {
    return;
  }

  const formData = new FormData(expenseForm);
  const expense = {
    id: crypto.randomUUID(),
    userId: currentUser.id,
    title: formData.get("title").toString().trim(),
    amount: Number(formData.get("amount")),
    category: formData.get("category").toString(),
    date: formData.get("date").toString(),
    paymentMethod: formData.get("paymentMethod").toString(),
    notes: formData.get("notes").toString().trim()
  };

  if (!expense.title || !expense.category || !expense.date || expense.amount <= 0) {
    return;
  }

  const allExpenses = getExpenses();
  allExpenses.unshift(expense);
  saveExpenses(allExpenses);
  expenseForm.reset();
  document.getElementById("expenseDate").value = formatDateInput(new Date());
  document.getElementById("expensePayment").value = "UPI";
  renderDashboard();
}

function handleDeleteExpense(event) {
  const button = event.target.closest("[data-delete-id]");
  if (!button) {
    return;
  }

  const deleteId = button.dataset.deleteId;
  const filteredExpenses = getExpenses().filter((expense) => expense.id !== deleteId);
  saveExpenses(filteredExpenses);
  renderDashboard();
}

function renderDashboard() {
  const currentUser = getCurrentUser();
  if (!currentUser) {
    return;
  }

  const expenses = getUserExpenses(currentUser.id);
  const now = new Date();
  const currentMonthExpenses = expenses.filter((expense) => isInMonth(expense.date, now));
  const previousMonthExpenses = expenses.filter((expense) => isInMonth(expense.date, addMonths(now, -1)));

  renderSummary(currentMonthExpenses, previousMonthExpenses);
  renderInsights(currentMonthExpenses, previousMonthExpenses, expenses);
  renderCategoryChart(currentMonthExpenses);
  renderExpenseTable(expenses);
}

function renderSummary(currentMonthExpenses, previousMonthExpenses) {
  const currentTotal = sumExpenses(currentMonthExpenses);
  const previousTotal = sumExpenses(previousMonthExpenses);
  const trend = previousTotal > 0 ? (((currentTotal - previousTotal) / previousTotal) * 100) : 0;

  monthlyTotal.textContent = formatCurrency(currentTotal);
  monthlyTrend.textContent = previousTotal > 0
    ? `${trend >= 0 ? "+" : ""}${trend.toFixed(1)}% vs last month`
    : "Start tracking to compare monthly changes";

  transactionCount.textContent = currentMonthExpenses.length.toString();
  averageSpend.textContent = `Avg ${formatCurrency(currentMonthExpenses.length ? currentTotal / currentMonthExpenses.length : 0)}`;

  const currentCategoryTotals = getCategoryTotals(currentMonthExpenses);
  const topEntry = Object.entries(currentCategoryTotals).sort((a, b) => b[1] - a[1])[0];
  topCategory.textContent = topEntry && topEntry[1] > 0 ? topEntry[0] : "None yet";
  topCategorySpend.textContent = topEntry && topEntry[1] > 0 ? `${formatCurrency(topEntry[1])} spent` : "No category data";

  const highest = [...currentMonthExpenses].sort((a, b) => b.amount - a.amount)[0];
  highestExpense.textContent = highest ? formatCurrency(highest.amount) : formatCurrency(0);
  highestExpenseLabel.textContent = highest ? `${highest.title} - ${highest.category}` : "Add a transaction";
}

function renderInsights(currentMonthExpenses, previousMonthExpenses, allExpenses) {
  insightList.innerHTML = "";
  const insights = buildInsights(currentMonthExpenses, previousMonthExpenses, allExpenses);

  insights.forEach((insight) => {
    const node = insightTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector(".insight-pill").textContent = insight.label;
    node.querySelector(".insight-text").textContent = insight.text;
    insightList.appendChild(node);
  });
}

function renderCategoryChart(currentMonthExpenses) {
  categoryChart.innerHTML = "";

  const totals = getCategoryTotals(currentMonthExpenses);
  const entries = Object.entries(totals).filter(([, total]) => total > 0).sort((a, b) => b[1] - a[1]);

  if (!entries.length) {
    categoryChart.innerHTML = `<p class="insight-text">Add a few expenses to see a category breakdown.</p>`;
    return;
  }

  const maxValue = entries[0][1];

  entries.forEach(([category, total]) => {
    const wrapper = document.createElement("article");
    wrapper.className = "category-bar";
    wrapper.innerHTML = `
      <div class="category-bar-header">
        <span>${category}</span>
        <span>${formatCurrency(total)}</span>
      </div>
      <div class="category-bar-track">
        <div class="category-bar-fill" style="width: ${(total / maxValue) * 100}%"></div>
      </div>
    `;
    categoryChart.appendChild(wrapper);
  });
}

function renderExpenseTable(expenses) {
  expenseTableBody.innerHTML = "";

  if (!expenses.length) {
    expenseTableBody.innerHTML = `
      <tr>
        <td colspan="5">No expenses yet. Add your first one to start building insights.</td>
      </tr>
    `;
    return;
  }

  expenses
    .sort((a, b) => new Date(b.date) - new Date(a.date))
    .slice(0, 8)
    .forEach((expense) => {
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>
          <strong>${escapeHtml(expense.title)}</strong>
          <span>${escapeHtml(expense.paymentMethod)}</span>
        </td>
        <td>${escapeHtml(expense.category)}</td>
        <td>${formatDisplayDate(expense.date)}</td>
        <td>${formatCurrency(expense.amount)}</td>
        <td><button class="delete-btn" data-delete-id="${expense.id}" type="button">Delete</button></td>
      `;
      expenseTableBody.appendChild(row);
    });
}

function exportPdfReport() {
  const currentUser = getCurrentUser();
  if (!currentUser) {
    return;
  }

  const expenses = getUserExpenses(currentUser.id);
  const now = new Date();
  const currentMonthExpenses = expenses.filter((expense) => isInMonth(expense.date, now));
  const previousMonthExpenses = expenses.filter((expense) => isInMonth(expense.date, addMonths(now, -1)));
  const insights = buildInsights(currentMonthExpenses, previousMonthExpenses, expenses);
  const topCategories = Object.entries(getCategoryTotals(currentMonthExpenses))
    .filter(([, total]) => total > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5);

  printReport.innerHTML = `
    <h1>SpendWise Monthly Report</h1>
    <p>${escapeHtml(currentUser.name)} - ${new Date().toLocaleDateString("en-IN", { month: "long", year: "numeric" })}</p>
    <p>Generated on ${new Date().toLocaleString("en-IN")}</p>
    <div class="report-grid">
      <div class="report-card">
        <h2>Total spend</h2>
        <p>${formatCurrency(sumExpenses(currentMonthExpenses))}</p>
      </div>
      <div class="report-card">
        <h2>Transactions</h2>
        <p>${currentMonthExpenses.length}</p>
      </div>
      <div class="report-card">
        <h2>Top category</h2>
        <p>${topCategories[0] ? `${escapeHtml(topCategories[0][0])} (${formatCurrency(topCategories[0][1])})` : "No data yet"}</p>
      </div>
    </div>
    <h2>Smart insights</h2>
    <ul>
      ${insights.map((insight) => `<li>${escapeHtml(insight.text)}</li>`).join("")}
    </ul>
    <h2>Top categories</h2>
    <table>
      <thead>
        <tr>
          <th>Category</th>
          <th>Amount</th>
        </tr>
      </thead>
      <tbody>
        ${topCategories.map(([category, total]) => `
          <tr>
            <td>${escapeHtml(category)}</td>
            <td>${formatCurrency(total)}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>
    <h2>Recent transactions</h2>
    <table>
      <thead>
        <tr>
          <th>Expense</th>
          <th>Date</th>
          <th>Category</th>
          <th>Amount</th>
        </tr>
      </thead>
      <tbody>
        ${expenses
          .sort((a, b) => new Date(b.date) - new Date(a.date))
          .slice(0, 10)
          .map((expense) => `
            <tr>
              <td>${escapeHtml(expense.title)}</td>
              <td>${formatDisplayDate(expense.date)}</td>
              <td>${escapeHtml(expense.category)}</td>
              <td>${formatCurrency(expense.amount)}</td>
            </tr>
          `)
          .join("")}
      </tbody>
    </table>
  `;

  window.print();
}

function buildInsights(currentMonthExpenses, previousMonthExpenses, allExpenses) {
  if (!allExpenses.length) {
    return [
      {
        label: "Ready",
        text: "Add your first expenses to unlock category trends, monthly comparisons, and savings insights."
      }
    ];
  }

  const insights = [];
  const currentTotal = sumExpenses(currentMonthExpenses);
  const previousTotals = getCategoryTotals(previousMonthExpenses);
  const currentTotals = getCategoryTotals(currentMonthExpenses);

  const strongestCategoryShift = Object.entries(currentTotals)
    .filter(([, total]) => total > 0)
    .map(([category, currentValue]) => {
      const previousValue = previousTotals[category] || 0;
      const percentageChange = previousValue > 0 ? ((currentValue - previousValue) / previousValue) * 100 : 100;
      return { category, currentValue, previousValue, percentageChange };
    })
    .sort((a, b) => Math.abs(b.percentageChange) - Math.abs(a.percentageChange))[0];

  if (strongestCategoryShift && strongestCategoryShift.currentValue > 0) {
    insights.push({
      label: "Comparison",
      text: strongestCategoryShift.previousValue > 0
        ? `You spent ${Math.abs(strongestCategoryShift.percentageChange).toFixed(0)}% ${strongestCategoryShift.percentageChange >= 0 ? "more" : "less"} on ${strongestCategoryShift.category.toLowerCase()} this month.`
        : `${strongestCategoryShift.category} spending appeared for the first time this month at ${formatCurrency(strongestCategoryShift.currentValue)}.`
    });
  }

  const dailyTotals = currentMonthExpenses.reduce((accumulator, expense) => {
    accumulator[expense.date] = (accumulator[expense.date] || 0) + expense.amount;
    return accumulator;
  }, {});

  const biggestDay = Object.entries(dailyTotals).sort((a, b) => b[1] - a[1])[0];
  if (biggestDay) {
    insights.push({
      label: "Peak day",
      text: `${formatDisplayDate(biggestDay[0])} was your highest spending day this month at ${formatCurrency(biggestDay[1])}.`
    });
  }

  const topCategoryEntry = Object.entries(currentTotals).filter(([, total]) => total > 0).sort((a, b) => b[1] - a[1])[0];
  if (topCategoryEntry && currentTotal > 0) {
    const share = (topCategoryEntry[1] / currentTotal) * 100;
    insights.push({
      label: "Focus",
      text: `${topCategoryEntry[0]} makes up ${share.toFixed(0)}% of your spending this month, so it is the best place to optimize first.`
    });
  }

  const recentThreeExpenses = [...allExpenses]
    .sort((a, b) => new Date(b.date) - new Date(a.date))
    .slice(0, 3);
  const recentAverage = recentThreeExpenses.length ? sumExpenses(recentThreeExpenses) / recentThreeExpenses.length : 0;
  const overallAverage = allExpenses.length ? sumExpenses(allExpenses) / allExpenses.length : 0;

  if (recentAverage && overallAverage) {
    insights.push({
      label: "Momentum",
      text: recentAverage > overallAverage
        ? `Your last three expenses averaged ${formatCurrency(recentAverage)}, which is above your overall average of ${formatCurrency(overallAverage)}.`
        : `Your recent spending pace is calmer, with the last three expenses averaging ${formatCurrency(recentAverage)}.`
    });
  }

  return insights.slice(0, 4);
}

function seedDemoExpenses(userId) {
  const expenses = getExpenses();
  const seeded = demoExpenses.map((expense) => ({
    id: crypto.randomUUID(),
    userId,
    title: expense.title,
    amount: expense.amount,
    category: expense.category,
    paymentMethod: expense.paymentMethod,
    notes: expense.notes,
    date: buildSeedDate(expense.dateOffsetMonths, expense.day)
  }));
  saveExpenses([...seeded, ...expenses]);
}

function getUsers() {
  return JSON.parse(localStorage.getItem(STORAGE_KEYS.users) || "[]");
}

function saveUsers(users) {
  localStorage.setItem(STORAGE_KEYS.users, JSON.stringify(users));
}

function getExpenses() {
  return JSON.parse(localStorage.getItem(STORAGE_KEYS.expenses) || "[]");
}

function saveExpenses(expenses) {
  localStorage.setItem(STORAGE_KEYS.expenses, JSON.stringify(expenses));
}

function getCurrentUser() {
  return JSON.parse(localStorage.getItem(STORAGE_KEYS.currentUser) || "null");
}

function getUserExpenses(userId) {
  return getExpenses().filter((expense) => expense.userId === userId);
}

function getCategoryTotals(expenses) {
  return expenses.reduce((accumulator, expense) => {
    accumulator[expense.category] = (accumulator[expense.category] || 0) + expense.amount;
    return accumulator;
  }, {});
}

function sumExpenses(expenses) {
  return expenses.reduce((total, expense) => total + expense.amount, 0);
}

function isInMonth(dateString, monthDate) {
  const date = new Date(dateString);
  return date.getMonth() === monthDate.getMonth() && date.getFullYear() === monthDate.getFullYear();
}

function addMonths(date, months) {
  const result = new Date(date);
  result.setMonth(result.getMonth() + months);
  return result;
}

function buildSeedDate(monthOffset, day) {
  const date = addMonths(new Date(), monthOffset);
  date.setDate(day);
  return formatDateInput(date);
}

function formatCurrency(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0
  }).format(value || 0);
}

function formatDateInput(date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function formatDisplayDate(dateString) {
  return new Date(dateString).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric"
  });
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("\"", "&quot;")
    .replaceAll("'", "&#39;");
}
